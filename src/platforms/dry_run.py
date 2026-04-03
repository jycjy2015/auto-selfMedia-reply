"""通用 dry-run 平台适配器。"""
import logging
from dataclasses import asdict, dataclass, field
from typing import Iterable, List, Optional

from src.core.exceptions import AutoReplyError

from .base import BasePlatform, Post
from .parser import SearchResultParser

logger = logging.getLogger(__name__)


@dataclass
class ReadonlySessionPlan:
    context_name: str
    platform: str
    mode: str
    home_url: str
    search_urls: List[str]
    user_data_dir: str


@dataclass
class ManualAuthSessionPlan:
    context_name: str
    platform: str
    mode: str
    login_url: str
    home_url: str
    user_data_dir: str
    storage_state_path: str


@dataclass
class ReplyReviewDraft:
    platform: str
    post_id: str
    post_url: str
    title: str
    author: str
    suggested_reply: str
    send_mode: str
    checklist: List[str]
    warnings: List[str]
    platform_review_points: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


class DryRunPlatform(BasePlatform):
    fixtures: Iterable[dict] = ()
    browse_mode = "readonly"

    def __init__(self, context=None, config=None, dry_run: bool = True):
        super().__init__(context=context, config=config, dry_run=dry_run)
        self._started = False
        self._logged_in = False

    def get_context_name(self) -> str:
        return f"{self.name}-{self.browse_mode}"

    def get_home_url(self) -> str:
        return self.config.get("base_url") or self.base_url

    def get_login_url(self) -> str:
        return self.config.get("login_url") or self.get_home_url()

    def get_manual_auth_context_name(self) -> str:
        return f"{self.name}-manual-auth"

    def get_manual_review_context_name(self) -> str:
        return f"{self.name}-manual-review"

    def get_platform_review_points(self) -> List[str]:
        return [
            "保持回复准确、礼貌，并在发送前经过人工审核。",
            "避免夸大表述、无依据承诺或无人值守的批量操作。",
        ]

    def build_search_url(self, keyword: str) -> str:
        return self.get_home_url()

    def get_session_preview(self, keywords: Optional[List[str]] = None) -> dict:
        keywords = keywords or []
        return {
            "context_name": self.get_context_name(),
            "mode": self.browse_mode,
            "home_url": self.get_home_url(),
            "search_urls": [self.build_search_url(keyword) for keyword in keywords],
        }

    def plan_readonly_session(self, browser_manager, keywords: Optional[List[str]] = None) -> ReadonlySessionPlan:
        preview = self.get_session_preview(keywords)
        session_dir = browser_manager.resolve_user_data_dir(preview["context_name"])
        browser_manager.register_context_meta(
            preview["context_name"],
            platform=self.name,
            mode=preview["mode"],
            user_data_dir=str(session_dir),
            home_url=preview["home_url"],
            search_urls=preview["search_urls"],
            storage_state_path=str(browser_manager.resolve_platform_storage_state_path(self.name)),
        )
        return ReadonlySessionPlan(preview["context_name"], self.name, preview["mode"], preview["home_url"], list(preview["search_urls"]), str(session_dir))

    def plan_manual_auth_session(self, browser_manager) -> ManualAuthSessionPlan:
        context_name = self.get_manual_auth_context_name()
        session_dir = browser_manager.resolve_user_data_dir(context_name)
        storage_state_path = browser_manager.resolve_platform_storage_state_path(self.name)
        browser_manager.register_context_meta(
            context_name,
            platform=self.name,
            mode="manual_auth",
            user_data_dir=str(session_dir),
            login_url=self.get_login_url(),
            home_url=self.get_home_url(),
            storage_state_path=str(storage_state_path),
        )
        return ManualAuthSessionPlan(
            context_name=context_name,
            platform=self.name,
            mode="manual_auth",
            login_url=self.get_login_url(),
            home_url=self.get_home_url(),
            user_data_dir=str(session_dir),
            storage_state_path=str(storage_state_path),
        )

    def plan_manual_review_session(self, browser_manager, post: Post) -> ReadonlySessionPlan:
        context_name = self.get_manual_review_context_name()
        session_dir = browser_manager.resolve_user_data_dir(context_name)
        browser_manager.register_context_meta(
            context_name,
            platform=self.name,
            mode="manual_review",
            user_data_dir=str(session_dir),
            home_url=post.url,
            search_urls=[post.url],
            storage_state_path=str(browser_manager.resolve_platform_storage_state_path(self.name)),
        )
        return ReadonlySessionPlan(context_name, self.name, "manual_review", post.url, [post.url], str(session_dir))

    def build_manual_login_instructions(self, plan: ManualAuthSessionPlan) -> List[str]:
        return [
            f"打开登录页面：{plan.login_url}",
            "请在浏览器窗口中手动完成登录。",
            "登录成功后导出会话状态，供后续只读复用。",
            "不要自动化处理验证码、短信校验、设备校验或风控流程。",
        ]

    def build_reply_review(self, post: Post, reply: str) -> ReplyReviewDraft:
        checklist = [
            "打开目标帖子页面，并手动定位回复框。",
            "检查生成回复，如语气、事实或合规性需要调整，请先手动修改。",
            "发送前确认账号、对象与帖子都符合你的实际意图。",
            "仅在人工确认后再手动点击发送。",
        ]
        warnings = [
            "当前安全版本不会替你点击发送按钮。",
            "避免批量发布、绕过限制逻辑或无人值守自动化。",
        ]
        return ReplyReviewDraft(
            platform=self.name,
            post_id=post.post_id,
            post_url=post.url,
            title=post.title,
            author=post.author,
            suggested_reply=reply,
            send_mode="manual_only",
            checklist=checklist,
            warnings=warnings,
            platform_review_points=self.get_platform_review_points(),
        )

    def create_search_parser(self) -> SearchResultParser:
        return SearchResultParser(platform=self.name, fixtures=self.fixtures)

    def parse_search_snapshot_debug(self, snapshot, limit: Optional[int] = None) -> dict:
        parser = self.create_search_parser()
        posts = parser.parse(snapshot)
        limited_posts = posts[:limit] if limit else posts
        meta = dict(getattr(parser, "last_parse_meta", {}) or {})
        meta.setdefault("parser_class", parser.__class__.__name__)
        meta.setdefault("platform", self.name)
        meta.setdefault("snapshot_mode", getattr(snapshot, "mode", "unknown"))
        meta.setdefault("snapshot_url", getattr(snapshot, "url", ""))
        meta.setdefault("snapshot_title", getattr(snapshot, "title", ""))
        meta["source_posts_count"] = len(posts)
        meta["returned_count"] = len(limited_posts)
        meta["matched_post_ids"] = [post.post_id for post in limited_posts]
        return {"posts": limited_posts, "parse_meta": meta}

    def parse_search_snapshot(self, snapshot, limit: Optional[int] = None) -> List[Post]:
        return self.parse_search_snapshot_debug(snapshot, limit=limit)["posts"]

    async def open_home(self, session):
        return await session.open_home()

    async def open_search(self, session, keyword: str):
        return await session.open_search(keyword)

    async def start(self):
        self._started = True
        logger.info("%s dry-run 适配器已启动", self.display_name)

    async def stop(self):
        self._started = False
        logger.info("%s dry-run 适配器已停止", self.display_name)

    async def login(self) -> bool:
        self._logged_in = self.dry_run
        return self._logged_in

    async def is_logged_in(self) -> bool:
        return self._logged_in

    async def search(self, keyword: str, limit: int = 10) -> List[Post]:
        if not self._started:
            await self.start()
        normalized = (keyword or "").strip().lower()
        matched = []
        for item in self.fixtures:
            haystack = " ".join([item.get("title", ""), item.get("content", ""), item.get("author", ""), " ".join(item.get("tags", []))]).lower()
            if not normalized or normalized in haystack:
                matched.append(self._to_post(item))
        if not matched:
            matched = [self._to_post(item) for item in list(self.fixtures)[:limit]]
        return matched[:limit]

    async def get_post_detail(self, post_id: str) -> Optional[Post]:
        for item in self.fixtures:
            if item.get("post_id") == post_id:
                return self._to_post(item)
        return None

    async def reply(self, post: Post, content: str) -> bool:
        if not self.dry_run:
            raise AutoReplyError("当前安全版本不支持真实平台回复发送。")
        logger.info("[dry_run][%s] 模拟回复 %s", self.name, post.post_id)
        return True

    def _to_post(self, item: dict) -> Post:
        return Post(platform=self.name, post_id=item["post_id"], title=item["title"], content=item["content"], url=item["url"], author=item.get("author", ""), likes=item.get("likes", 0), comments=item.get("comments", 0), raw_data={"tags": item.get("tags", [])})
