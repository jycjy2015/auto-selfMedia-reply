"""项目自定义异常类型。"""


class AutoReplyError(Exception):
    """项目基础异常。"""
    pass


class LoginError(AutoReplyError):
    """项目基础异常。"""
    pass


class SearchError(AutoReplyError):
    """项目基础异常。"""
    pass


class ReplyError(AutoReplyError):
    """项目基础异常。"""
    pass


class PlatformError(AutoReplyError):
    """配置错误异常。"""
    pass


class ConfigError(AutoReplyError):
    """项目基础异常。"""
    pass


class AIGenerateError(AutoReplyError):
    """AI 生成失败异常。"""
    pass


class ValidationError(AutoReplyError):
    """配置错误异常。"""
    pass
