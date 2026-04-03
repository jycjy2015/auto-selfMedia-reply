"""平台注册表。"""
from typing import Dict, List, Optional, Type

from .base import BasePlatform
from .xiaohongshu import XiaohongshuPlatform
from .zhihu import ZhihuPlatform

PLATFORM_REGISTRY: Dict[str, Type[BasePlatform]] = {"zhihu": ZhihuPlatform, "xiaohongshu": XiaohongshuPlatform}


def get_supported_platforms() -> List[str]:
    """返回当前支持的平台列表。"""
    return sorted(PLATFORM_REGISTRY.keys())


def create_platform(name: str, config: Optional[dict] = None, context=None, dry_run: bool = True) -> BasePlatform:
    """根据平台名称创建适配器实例。"""
    try:
        platform_cls = PLATFORM_REGISTRY[name]
    except KeyError as exc:
        raise ValueError(f"Unsupported platform: {name}") from exc
    return platform_cls(context=context, config=config, dry_run=dry_run)
