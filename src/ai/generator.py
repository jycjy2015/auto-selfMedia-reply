"""AI 回复生成器。"""
import logging
from typing import Any, Dict, Optional

from src.config.personas import load_persona_profile

from .providers import BaseProvider, create_provider

logger = logging.getLogger(__name__)


class AIGenerator:
    """统一封装 AI 提供方调用与回退回复生成。"""

    def __init__(self, config: Dict[str, Any]):
        self.config = config or {}
        self.provider = self.config.get('provider', 'mock')
        self.model = self.config.get('model', 'local-placeholder')
        self.temperature = self.config.get('temperature', 0.7)
        self.max_tokens = self.config.get('max_tokens', 500)
        self.persona = self.config.get('persona', 'default')
        self.persona_dir = self.config.get('persona_dir')
        self._persona_profile = load_persona_profile(self.persona, self.persona_dir)
        self._provider_client: BaseProvider = create_provider(self.config)
        logger.info('AI 生成器已就绪：提供方=%s 模型=%s', self.provider, self.model)

    def get_provider_status(self) -> Dict[str, Any]:
        """返回当前提供方的可用状态。"""
        return self._provider_client.get_status().to_dict()

    def get_persona_status(self, persona: Optional[str] = None) -> Dict[str, Any]:
        """\u8fd4\u56de\u5f53\u524d\u4eba\u8bbe\u89e3\u6790\u72b6\u6001\uff0c\u4fbf\u4e8e\u8c03\u8bd5\u4e0e\u5ba1\u6838\u8f93\u51fa\u3002"""
        target_persona = (persona or self.persona).strip() or self.persona
        profile = self._resolve_persona_profile(target_persona) if target_persona != self.persona else (self._persona_profile or {})
        return {
            'persona': target_persona,
            'profile_name': profile.get('name') or target_persona,
            'resolved': bool(profile.get('_resolved')),
            'persona_dir': profile.get('_persona_dir') or self.persona_dir,
            'source_file': profile.get('_source_file', ''),
        }

    async def generate(self, post_content: str, post_title: str = '', author_name: str = '', persona: Optional[str] = None, **kwargs) -> str:
        """优先调用已配置提供方，失败时安全回退到本地模拟回复。"""
        use_persona = persona or self.persona
        persona_profile = self._resolve_persona_profile(use_persona)
        system_prompt, user_prompt = self._build_prompts(post_content, post_title, author_name, use_persona, persona_profile)
        if self.provider != 'mock':
            status = self._provider_client.get_status()
            if status.configured and status.available:
                try:
                    text = await self._provider_client.generate(system_prompt, user_prompt)
                    if text:
                        return text
                except Exception as exc:
                    logger.warning('AI 提供方调用失败，已回退到本地模拟回复：%s', exc)
        return self._build_contextual_reply(post_content, post_title, author_name, use_persona, persona_profile)

    async def generate_candidates(self, post_content: str, num_candidates: int = 3, **kwargs) -> list:
        """生成多个候选回复。"""
        return [f"候选{index + 1}：{await self.generate(post_content, **kwargs)}" for index in range(num_candidates)]

    def select_best(self, candidates: list, post_content: str) -> str:
        """从候选回复中选择当前最佳结果。"""
        return candidates[0] if candidates else ''

    def set_persona(self, persona: str):
        self.persona = persona
        self._persona_profile = load_persona_profile(self.persona, self.persona_dir)

    def _resolve_persona_profile(self, persona: str) -> Dict[str, Any]:
        normalized = (persona or self.persona).strip() or self.persona
        if normalized == self.persona:
            return self._persona_profile
        return load_persona_profile(normalized, self.persona_dir)

    def _build_prompts(self, post_content: str, post_title: str, author_name: str, persona: str, persona_profile: Dict[str, Any]):
        profile_name = persona_profile.get('name') or persona
        bio = persona_profile.get('bio') or '自然、简洁、友好'
        tone = (persona_profile.get('personality') or {}).get('tone') or '自然友好'
        expressions = (persona_profile.get('language') or {}).get('expressions') or []
        expression_hint = f" 可自然带入这些表达：{', '.join(expressions[:3])}。" if expressions else ''
        system_prompt = f'你是一名中文社区助手，人设为 {profile_name}（标识：{persona}）。背景：{bio}。语气：{tone}。请保持回复自然、简洁、友好。{expression_hint}'
        user_prompt = (
            f"标题：{post_title or '未提供'}\n"
            f"作者：{author_name or '匿名作者'}\n"
            f"内容：{post_content or '未提供'}\n"
            '请生成一条有帮助的简短回复。'
        )
        return system_prompt, user_prompt

    def _build_contextual_reply(self, post_content: str, post_title: str, author_name: str, persona: str, persona_profile: Dict[str, Any]) -> str:
        summary = self._summarize(post_content)
        author_text = author_name or '这位作者'
        title_text = post_title or '这条内容'
        profile_name = persona_profile.get('name') or persona
        tone = (persona_profile.get('personality') or {}).get('tone') or '自然友好'
        expressions = (persona_profile.get('language') or {}).get('expressions') or []
        opener = expressions[0] if expressions else '我觉得'
        return (
            f'{opener}，我是 {profile_name}（{persona}）。'
            f'我看到你在《{title_text}》里提到了：{summary}。'
            f'以 {tone} 的方式来看，{author_text} 的方向已经不错了，可以先从一个小而可验证的步骤开始，'
            '跑通后再逐步扩展。'
        )

    def _summarize(self, content: str, max_length: int = 48) -> str:
        clean = ' '.join((content or '').split())
        return clean if len(clean) <= max_length else clean[: max_length - 3] + '...'
