"""平台适配器导出集合。"""
from .base import BasePlatform, Post
from .registry import create_platform, get_supported_platforms
from .xiaohongshu import XiaohongshuPlatform
from .zhihu import ZhihuPlatform

__all__ = [
    "BasePlatform",
    "Post",
    "ZhihuPlatform",
    "XiaohongshuPlatform",
    "create_platform",
    "get_supported_platforms",
]
