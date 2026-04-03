# 核心模块
from .context import Context, Post
from .exceptions import (
    AutoReplyError,
    LoginError,
    SearchError,
    ReplyError,
    PlatformError,
    ConfigError,
    AIGenerateError,
    ValidationError,
)


def __getattr__(name):
    if name == "AutoReplyEngine":
        from .engine import AutoReplyEngine
        return AutoReplyEngine
    raise AttributeError(name)


__all__ = [
    "AutoReplyEngine",
    "Context",
    "Post",
    "AutoReplyError",
    "LoginError",
    "SearchError",
    "ReplyError",
    "PlatformError",
    "ConfigError",
    "AIGenerateError",
    "ValidationError",
]
