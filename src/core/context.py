"""运行时上下文模型。"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, Optional


@dataclass
class Post:
    """统一的帖子数据模型。"""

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


@dataclass
class Context:
    """运行时上下文与统计计数器。"""

    config: Dict[str, Any] = field(default_factory=dict)
    current_platform: Optional[str] = None
    current_account: Optional[str] = None
    stats: Dict[str, Any] = field(default_factory=dict)
    posts_processed: int = 0
    replies_sent: int = 0
    errors: int = 0

    def increment_posts(self):
        self.posts_processed += 1

    def increment_replies(self):
        self.replies_sent += 1

    def increment_errors(self):
        self.errors += 1

    def get_stats(self) -> Dict[str, Any]:
        return {
            "posts_processed": self.posts_processed,
            "replies_sent": self.replies_sent,
            "errors": self.errors,
            "current_platform": self.current_platform,
            "current_account": self.current_account,
        }
