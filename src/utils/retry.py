"""同步 / 异步重试装饰器。"""
import time
import asyncio
from functools import wraps
from typing import Callable, Type, Tuple, Union
import logging

logger = logging.getLogger(__name__)


def retry(
    max_attempts: int = 3,
    delay: float = 1.0,
    backoff: float = 2.0,
    exceptions: Union[Type[Exception], Tuple[Type[Exception], ...]] = Exception,
    on_exception: Callable = None,
):
    """为同步函数提供重试能力。"""

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            current_delay = delay

            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if on_exception:
                        on_exception(e, attempt + 1)

                    if attempt < max_attempts - 1:
                        logger.warning(
                            f"{func.__name__} 尝试 {attempt + 1}/{max_attempts} 失败: {e}, "
                            f"{current_delay:.1f} 秒后重试..."
                        )
                        time.sleep(current_delay)
                        current_delay *= backoff

            logger.error(f"{func.__name__} 在 {max_attempts} 次尝试后仍然失败")
            raise last_exception

        return wrapper

    return decorator


def async_retry(
    max_attempts: int = 3,
    delay: float = 1.0,
    backoff: float = 2.0,
    exceptions: Union[Type[Exception], Tuple[Type[Exception], ...]] = Exception,
    on_exception: Callable = None,
):
    """为异步函数提供重试能力。"""

    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            last_exception = None
            current_delay = delay

            for attempt in range(max_attempts):
                try:
                    return await func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if on_exception:
                        on_exception(e, attempt + 1)

                    if attempt < max_attempts - 1:
                        logger.warning(
                            f"{func.__name__} 尝试 {attempt + 1}/{max_attempts} 失败: {e}, "
                            f"{current_delay:.1f} 秒后重试..."
                        )
                        await asyncio.sleep(current_delay)
                        current_delay *= backoff

            logger.error(f"{func.__name__} 在 {max_attempts} 次尝试后仍然失败")
            raise last_exception

        return wrapper

    return decorator
