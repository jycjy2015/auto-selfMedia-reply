"""启动引擎。"""
import asyncio
import logging
from typing import Any, Dict, List, Optional

from src.ai.generator import AIGenerator
from src.platforms.registry import create_platform

from .context import Context, Post
from .exceptions import AutoReplyError

logger = logging.getLogger(__name__)


class AutoReplyEngine:
    """负责串联平台、浏览器、AI 与导出流程的核心调度器。"""
    def __init__(self, config: Dict[str, Any], dry_run: bool = True):
        self.config = config or {}
        self.dry_run = dry_run
        self.context = Context(config=self.config)
        self._running = False
        self._platforms = {}
        self._platform_configs = self.config.get("platforms", {})
        self._ai_generator = AIGenerator(self.config.get("ai", {}))

    async def start(self):
        """启动引擎。"""
        self._running = True

    async def stop(self):
        """停止引擎并关闭已创建的平台实例。"""
        self._running = False
        for platform in self._platforms.values():
            try:
                await platform.stop()
            except Exception:
                pass

    def preview_platform_session(self, platform: str, keywords: List[str], browser_manager):
        return self._build_platform(platform).plan_readonly_session(browser_manager, keywords)

    def preview_manual_login(self, platform: str, browser_manager):
        return self._build_platform(platform).plan_manual_auth_session(browser_manager)

    async def manual_login_handoff(self, platform: str, browser_manager) -> Dict[str, Any]:
        """构造人工登录接管所需的会话与说明。"""
        adapter = self._build_platform(platform)
        plan = adapter.plan_manual_auth_session(browser_manager)
        session = await browser_manager.create_manual_auth_session(plan)
        snapshot = await session.open_login()
        return {
            "platform": platform,
            "plan": plan,
            "snapshot": snapshot,
            "session": session,
            "instructions": adapter.build_manual_login_instructions(plan),
            "safe_mode": "manual_auth_only",
            "storage_state_exists": browser_manager.storage_state_exists(platform=platform),
        }

    async def readonly_home(self, platform: str, browser_manager) -> Dict[str, Any]:
        adapter = self._build_platform(platform)
        plan = adapter.plan_readonly_session(browser_manager, [])
        session = await browser_manager.create_readonly_session(plan)
        try:
            snapshot = await adapter.open_home(session)
            return {"platform": platform, "plan": plan, "snapshot": snapshot, "posts": [], "parse_meta": {}}
        finally:
            await session.close()

    async def readonly_search(self, platform: str, keyword: str, browser_manager, limit: int = 10) -> Dict[str, Any]:
        """执行只读搜索，并把快照解析成统一帖子列表。"""
        adapter = self._build_platform(platform)
        plan = adapter.plan_readonly_session(browser_manager, [keyword])
        session = await browser_manager.create_readonly_session(plan)
        try:
            snapshot = await adapter.open_search(session, keyword)
            parsed = adapter.parse_search_snapshot_debug(snapshot, limit=limit)
            return {"platform": platform, "keyword": keyword, "plan": plan, "snapshot": snapshot, "posts": [self._convert_post(item) for item in parsed["posts"]], "parse_meta": parsed.get("parse_meta", {})}
        finally:
            await session.close()

    async def prepare_reply_review(self, post: Post, reply: str, browser_manager=None, persona: Optional[str] = None) -> Dict[str, Any]:
        """生成人工审核所需的回复草稿与审核元信息。"""
        adapter = await self._get_platform(post.platform)
        platform_post = self._convert_to_platform_post(post)
        draft = adapter.build_reply_review(platform_post, reply).to_dict()
        persona_status = self._ai_generator.get_persona_status(persona)
        review_meta = {
            "storage_state_exists": browser_manager.storage_state_exists(platform=post.platform) if browser_manager else False,
            "has_browser_manager": bool(browser_manager),
            "reply_length": len(reply or ""),
            "persona": persona_status.get("persona", ""),
            "persona_name": persona_status.get("profile_name", ""),
            "persona_resolved": bool(persona_status.get("resolved")),
        }
        result = {
            "platform": post.platform,
            "post_id": post.post_id,
            "safe_mode": "manual_review_only",
            "draft": draft,
            "review_meta": review_meta,
            "storage_state_exists": review_meta["storage_state_exists"],
        }
        if browser_manager:
            plan = adapter.plan_manual_review_session(browser_manager, platform_post)
            session = await browser_manager.create_readonly_session(plan)
            try:
                snapshot = await session.open_url(post.url)
            finally:
                await session.close()
            result["plan"] = plan
            result["snapshot"] = snapshot
        return result

    async def prepare_batch_reply_reviews(self, platform: str, keyword: str, browser_manager, limit: int = 3, persona: Optional[str] = None) -> Dict[str, Any]:
        """围绕单个关键词批量准备回复审核草稿。"""
        search_result = await self.readonly_search(platform, keyword, browser_manager, limit=limit)
        items = []
        for post in search_result["posts"]:
            reply = await self.generate_reply(post, persona=persona)
            review = await self.prepare_reply_review(post, reply, browser_manager=browser_manager, persona=persona)
            items.append({
                "keyword": keyword,
                "post": post,
                "draft": review["draft"],
                "review_meta": review.get("review_meta", {}),
                "snapshot": review.get("snapshot"),
                "plan": review.get("plan"),
                "parse_meta": search_result.get("parse_meta", {}),
                "fallback_used": bool(search_result.get("parse_meta", {}).get("fallback_used")),
            })
        return {
            "platform": platform,
            "keyword": keyword,
            "parse_meta": search_result.get("parse_meta", {}),
            "search_snapshot": search_result.get("snapshot"),
            "items": items,
        }

    async def prepare_multi_keyword_reply_reviews(self, platform: str, keywords: List[str], browser_manager, limit_per_keyword: int = 1, persona: Optional[str] = None) -> Dict[str, Any]:
        """围绕单个关键词批量准备回复审核草稿。"""
        items = []
        errors = []
        fallback_count = 0
        for keyword in keywords:
            try:
                result = await self.prepare_batch_reply_reviews(platform, keyword, browser_manager=browser_manager, limit=limit_per_keyword, persona=persona)
                keyword_items = result.get("items", [])
                items.extend(keyword_items)
                fallback_count += sum(1 for item in keyword_items if item.get("fallback_used"))
            except Exception as exc:
                errors.append({"keyword": keyword, "reason": str(exc)})
        return {
            "platform": platform,
            "keywords": list(keywords),
            "items": items,
            "errors": errors,
            "stats": {
                "keyword_count": len(list(keywords)),
                "item_count": len(items),
                "fallback_count": fallback_count,
                "error_count": len(errors),
            },
        }

    async def search_posts(self, platform: str, keywords: List[str], limit: int = 10) -> List[Post]:
        """在 dry-run 模式下执行搜索并聚合帖子结果。"""
        if not self._running:
            raise AutoReplyError("引擎尚未启动。")
        self.context.current_platform = platform
        adapter = await self._get_platform(platform)
        collected: List[Post] = []
        seen_ids = set()
        for keyword in keywords:
            for item in await adapter.search(keyword, limit=limit):
                if item.post_id in seen_ids:
                    continue
                seen_ids.add(item.post_id)
                collected.append(self._convert_post(item))
                if len(collected) >= limit:
                    break
            if len(collected) >= limit:
                break
        self.context.posts_processed += len(collected)
        return collected

    async def generate_reply(self, post: Post, persona: Optional[str] = None) -> str:
        """为指定帖子生成回复草稿。"""
        return await self._ai_generator.generate(post_content=post.content, post_title=post.title, author_name=post.author, persona=persona)

    async def send_reply(self, post: Post, reply: str) -> bool:
        """执行回复发送；安全构建中仅允许 dry-run。"""
        if self.dry_run:
            adapter = await self._get_platform(post.platform)
            success = await adapter.reply(self._convert_to_platform_post(post), reply)
            if success:
                self.context.replies_sent += 1
            return success
        raise AutoReplyError("当前安全版本不支持真实平台回复发送。")

    async def run_task(self, platform: str, keywords: List[str], max_replies: int = 5):
        posts = await self.search_posts(platform, keywords, limit=max_replies * 2)
        replies_sent = 0
        for post in posts:
            if replies_sent >= max_replies:
                break
            try:
                reply = await self.generate_reply(post)
                if await self.send_reply(post, reply):
                    replies_sent += 1
                await asyncio.sleep(0.05)
            except Exception:
                self.context.increment_errors()

    def _build_platform(self, platform_name: str):
        try:
            return create_platform(platform_name, config=self._platform_configs.get(platform_name, {}), dry_run=self.dry_run)
        except ValueError as exc:
            raise AutoReplyError(str(exc)) from exc

    async def _get_platform(self, platform_name: str):
        if platform_name not in self._platforms:
            platform = self._build_platform(platform_name)
            await platform.start()
            self._platforms[platform_name] = platform
        return self._platforms[platform_name]

    def _convert_post(self, platform_post) -> Post:
        return Post(platform=platform_post.platform, post_id=platform_post.post_id, title=platform_post.title, content=platform_post.content, url=platform_post.url, author=platform_post.author, likes=platform_post.likes, comments=platform_post.comments, raw_data=platform_post.raw_data)

    def _convert_to_platform_post(self, core_post: Post):
        from src.platforms.base import Post as PlatformPost
        return PlatformPost(platform=core_post.platform, post_id=core_post.post_id, title=core_post.title, content=core_post.content, url=core_post.url, author=core_post.author, likes=core_post.likes, comments=core_post.comments, raw_data=core_post.raw_data)

    def get_provider_status(self) -> Dict[str, Any]:
        return self._ai_generator.get_provider_status()

    def get_persona_status(self) -> Dict[str, Any]:
        return self._ai_generator.get_persona_status()

    def is_running(self) -> bool:
        return self._running

    def get_stats(self) -> Dict[str, Any]:
        return self.context.get_stats()
