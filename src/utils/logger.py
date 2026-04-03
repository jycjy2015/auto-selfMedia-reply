"""日志辅助函数。"""
import logging
import sys
from pathlib import Path
from typing import Optional


class SafeConsoleHandler(logging.StreamHandler):
    """尽量兼容 UTF-8 / GBK 终端输出的控制台处理器。"""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = self.format(record)
            try:
                self.stream.write(msg + self.terminator)
            except UnicodeEncodeError:
                encoding = getattr(self.stream, "encoding", None) or "utf-8"
                safe_msg = (msg + self.terminator).encode(encoding, errors="replace").decode(encoding, errors="replace")
                self.stream.write(safe_msg)
            self.flush()
        except RecursionError:
            raise
        except Exception:
            self.handleError(record)


def setup_logger(name: str = "auto_reply", log_file: Optional[str] = None, level: int = logging.INFO, console: bool = True) -> logging.Logger:
    """初始化日志器，并按需挂载控制台与文件处理器。"""
    logger = logging.getLogger(name)
    logger.setLevel(level)
    if logger.handlers:
        return logger

    formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s", datefmt="%Y-%m-%d %H:%M:%S")

    if console:
        handler = SafeConsoleHandler(sys.stdout)
        handler.setLevel(level)
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    if log_file:
        path = Path(log_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger


def get_logger(name: str = "auto_reply") -> logging.Logger:
    """按名称获取已初始化的日志器。"""
    return logging.getLogger(name)
