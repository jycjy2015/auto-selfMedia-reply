import io
import logging
import unittest


class GbkStrictStream(io.StringIO):
    encoding = "gbk"

    def write(self, s):
        s.encode(self.encoding, errors="strict")
        return super().write(s)


class LoggerCompatibilityTests(unittest.TestCase):
    def test_safe_console_handler_can_fallback_when_stream_cannot_encode(self):
        from src.utils.logger import SafeConsoleHandler

        stream = GbkStrictStream()
        handler = SafeConsoleHandler(stream)
        handler.setFormatter(logging.Formatter("%(message)s"))
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="✓ 配置加载成功",
            args=(),
            exc_info=None,
        )

        handler.emit(record)

        output = stream.getvalue()
        self.assertIn("配置加载成功", output)

    def test_setup_logger_uses_safe_console_handler(self):
        from src.utils.logger import SafeConsoleHandler, setup_logger

        logger = setup_logger("logger_test_case", console=True)
        self.assertTrue(
            any(isinstance(handler, SafeConsoleHandler) for handler in logger.handlers)
        )
