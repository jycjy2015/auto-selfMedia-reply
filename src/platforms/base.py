"""平台适配基础抽象。"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
import logging
from typing import Any, Dict, List, Optional

from playwright.async_api import BrowserContext, Page

logger = logging.getLogger(__name__)


@dataclass
class Post:
    """平台层统一帖子模型。"""

    platform: str
    post_id: str
    title: str
    content: str
    url: str
    author: str = ""
    likes: int = 0
    comments: int = 0
    created_at: datetime = field(default_factory=datetime.now)
    raw_data: Dict[str, Any] = field(default_factory=dict)


class BasePlatform(ABC):
    """所有平台适配器都需要遵循的基础接口。"""

    name: str = ""
    display_name: str = ""
    base_url: str = ""

    def __init__(self, context: Optional[BrowserContext] = None, config: Optional[dict] = None, dry_run: bool = True):
        self.context = context
        self.config = config or {}
        self.dry_run = dry_run
        self._page: Optional[Page] = None
        logger.info("初始化平台：%s（演练模式=%s）", self.display_name, dry_run)

    @abstractmethod
    async def start(self): ...

    @abstractmethod
    async def stop(self): ...

    @abstractmethod
    async def login(self) -> bool: ...

    @abstractmethod
    async def is_logged_in(self) -> bool: ...

    @abstractmethod
    async def search(self, keyword: str, limit: int = 10) -> List[Post]: ...

    @abstractmethod
    async def get_post_detail(self, post_id: str) -> Optional[Post]: ...

    @abstractmethod
    async def reply(self, post: Post, content: str) -> bool: ...

    async def like(self, post: Post) -> bool:
        logger.warning("当前平台暂未实现点赞能力：%s", self.display_name)
        return False

    async def follow(self, author: str) -> bool:
        logger.warning("当前平台暂未实现关注能力：%s", self.display_name)
        return False
