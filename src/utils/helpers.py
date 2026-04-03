"""常用辅助函数。"""
import random
import asyncio
from pathlib import Path


async def random_sleep(min_sec: float = 1.0, max_sec: float = 5.0):
    """在指定范围内随机等待一段时间。"""
    delay = random.uniform(min_sec, max_sec)
    await asyncio.sleep(delay)


def random_delay(min_ms: int = 100, max_ms: int = 1000) -> float:
    """生成随机延迟秒数，便于模拟更自然的节奏。"""
    return random.uniform(min_ms, max_ms) / 1000.0


def ensure_dir(path: str):
    """确保目录存在，不存在时自动创建。"""
    Path(path).mkdir(parents=True, exist_ok=True)


def truncate_text(text: str, max_length: int = 100, suffix: str = "...") -> str:
    """按最大长度截断文本，并在末尾追加后缀。"""
    if len(text) <= max_length:
        return text
    return text[:max_length - len(suffix)] + suffix
