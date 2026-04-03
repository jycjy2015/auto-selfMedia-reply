"""AI 提供方适配层。"""
from __future__ import annotations

import asyncio
import json
import os
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from typing import Any, Dict, Optional


class ProviderRequestError(RuntimeError):
    pass


@dataclass
class ProviderStatus:
    provider: str
    model: str
    configured: bool
    available: bool
    reason: str = ''

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class BaseProvider:
    """所有 AI 提供方的基础接口。"""
    provider_name = 'mock'

    def __init__(self, config: Optional[dict]):
        self.config = config or {}
        self.model = self.config.get('model', '')

    @property
    def configured(self) -> bool:
        return False

    @property
    def available(self) -> bool:
        return True

    @property
    def reason(self) -> str:
        return ''

    @property
    def is_ready(self) -> bool:
        return self.configured and self.available

    def get_status(self) -> ProviderStatus:
        return ProviderStatus(self.provider_name, self.model or '', self.configured, self.available, self.reason)

    async def generate(self, system_prompt: str, user_prompt: str) -> str:
        raise NotImplementedError


class MockProvider(BaseProvider):
    """用于本地开发与兜底回退的模拟提供方。"""
    provider_name = 'mock'

    @property
    def configured(self) -> bool:
        return True

    async def generate(self, system_prompt: str, user_prompt: str) -> str:
        return ''


class HttpProvider(BaseProvider):
    """基于 HTTP 的通用提供方实现。"""
    timeout = 60

    async def _post_json(self, url: str, payload: Dict[str, Any], headers: Dict[str, str]) -> Dict[str, Any]:
        timeout = int(self.config.get('timeout', self.timeout))
        return await asyncio.to_thread(self._sync_post_json, url, payload, headers, timeout)

    def _sync_post_json(self, url: str, payload: Dict[str, Any], headers: Dict[str, str], timeout: int) -> Dict[str, Any]:
        request = urllib.request.Request(
            url=url,
            data=json.dumps(payload).encode('utf-8'),
            headers={'Content-Type': 'application/json', **headers},
            method='POST',
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                body = response.read().decode('utf-8')
        except urllib.error.HTTPError as exc:
            try:
                detail = exc.read().decode('utf-8', errors='replace')
            except Exception:
                detail = str(exc)
            raise ProviderRequestError(f'HTTP {exc.code}: {detail}') from exc
        except urllib.error.URLError as exc:
            raise ProviderRequestError(f'网络请求失败：{exc.reason}') from exc
        try:
            return json.loads(body or '{}')
        except json.JSONDecodeError as exc:
            raise ProviderRequestError('提供方返回了无效的 JSON') from exc


class OpenAIProvider(HttpProvider):
    """OpenAI 的 HTTP 适配器。"""
    provider_name = 'openai'

    def __init__(self, config: Optional[dict]):
        super().__init__(config)
        self.api_key = self.config.get('openai_api_key') or os.getenv('OPENAI_API_KEY')
        self.base_url = self.config.get('openai_base_url') or os.getenv('OPENAI_BASE_URL') or 'https://api.openai.com/v1'
        if not self.model:
            self.model = self.config.get('openai_model') or os.getenv('OPENAI_MODEL') or 'gpt-4o-mini'

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    @property
    def reason(self) -> str:
        return '' if self.configured else 'missing_openai_api_key'

    async def generate(self, system_prompt: str, user_prompt: str) -> str:
        if not self.is_ready:
            raise ProviderRequestError(self.reason or 'OpenAI 提供方尚未就绪')
        payload = {
            'model': self.model,
            'temperature': self.config.get('temperature', 0.7),
            'max_tokens': self.config.get('max_tokens', 300),
            'messages': [
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': user_prompt},
            ],
        }
        data = await self._post_json(self.base_url.rstrip('/') + '/chat/completions', payload, {'Authorization': f'Bearer {self.api_key}'})
        choices = data.get('choices') or []
        if not choices:
            raise ProviderRequestError('OpenAI 返回结果中缺少候选项')
        message = (choices[0] or {}).get('message') or {}
        content = message.get('content', '')
        if isinstance(content, list):
            return ''.join(item.get('text', '') for item in content if isinstance(item, dict)).strip()
        return str(content or '').strip()


class AnthropicProvider(HttpProvider):
    """Anthropic 的 HTTP 适配器。"""
    provider_name = 'anthropic'

    def __init__(self, config: Optional[dict]):
        super().__init__(config)
        self.api_key = self.config.get('anthropic_api_key') or os.getenv('ANTHROPIC_API_KEY')
        self.base_url = self.config.get('anthropic_base_url') or os.getenv('ANTHROPIC_BASE_URL') or 'https://api.anthropic.com'
        self.api_version = self.config.get('anthropic_version') or os.getenv('ANTHROPIC_VERSION') or '2023-06-01'
        if not self.model:
            self.model = self.config.get('anthropic_model') or os.getenv('ANTHROPIC_MODEL') or 'claude-3-5-sonnet-latest'

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    @property
    def reason(self) -> str:
        return '' if self.configured else 'missing_anthropic_api_key'

    async def generate(self, system_prompt: str, user_prompt: str) -> str:
        if not self.is_ready:
            raise ProviderRequestError(self.reason or 'Anthropic 提供方尚未就绪')
        payload = {
            'model': self.model,
            'max_tokens': self.config.get('max_tokens', 300),
            'system': system_prompt,
            'messages': [{'role': 'user', 'content': user_prompt}],
        }
        data = await self._post_json(self.base_url.rstrip('/') + '/v1/messages', payload, {'x-api-key': self.api_key, 'anthropic-version': self.api_version})
        blocks = data.get('content') or []
        text = '\n'.join(block.get('text', '') for block in blocks if isinstance(block, dict) and block.get('type') == 'text').strip()
        if not text:
            raise ProviderRequestError('Anthropic 返回结果中缺少文本内容')
        return text


class OllamaProvider(HttpProvider):
    """Ollama 的 HTTP 适配器。"""
    provider_name = 'ollama'

    def __init__(self, config: Optional[dict]):
        super().__init__(config)
        self.base_url = self.config.get('ollama_base_url') or os.getenv('OLLAMA_BASE_URL')
        if not self.model:
            self.model = self.config.get('ollama_model') or os.getenv('OLLAMA_MODEL') or 'llama3'

    @property
    def configured(self) -> bool:
        return bool(self.base_url)

    @property
    def reason(self) -> str:
        return '' if self.configured else 'missing_ollama_base_url'

    async def generate(self, system_prompt: str, user_prompt: str) -> str:
        if not self.is_ready:
            raise ProviderRequestError(self.reason or 'Ollama 提供方尚未就绪')
        payload = {'model': self.model, 'prompt': f'{system_prompt}\n\n{user_prompt}', 'stream': False}
        data = await self._post_json(self.base_url.rstrip('/') + '/api/generate', payload, {})
        result = str(data.get('response') or '').strip()
        if not result:
            raise ProviderRequestError('Ollama 返回结果中缺少内容')
        return result


def create_provider(config: Optional[dict]):
    """根据配置选择并创建具体 AI 提供方。"""
    provider = ((config or {}).get('provider') or 'mock').strip().lower()
    if provider == 'openai':
        return OpenAIProvider(config)
    if provider == 'anthropic':
        return AnthropicProvider(config)
    if provider == 'ollama':
        return OllamaProvider(config)
    return MockProvider(config)
