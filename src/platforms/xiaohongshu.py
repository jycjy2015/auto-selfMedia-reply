"""小红书平台适配器。"""
from urllib.parse import quote

from .dry_run import DryRunPlatform
from .fixtures import PLATFORM_FIXTURES
from .parser import XiaohongshuSearchResultParser


class XiaohongshuPlatform(DryRunPlatform):
    """小红书演练模式平台实现。"""

    name = "xiaohongshu"
    display_name = "Xiaohongshu"
    base_url = "https://www.xiaohongshu.com"
    fixtures = PLATFORM_FIXTURES["xiaohongshu"]

    def get_login_url(self) -> str:
        return self.config.get("login_url") or self.get_home_url()

    def get_platform_review_points(self):
        return [
            "开头最好短、直接，并具备可快速扫读的钩子感。",
            "语气尽量实用、友好，围绕一个清晰结论展开，不要写成长篇大论。",
            "避免夸张承诺、刷屏式引导语或重复堆砌标签。",
        ]

    def build_search_url(self, keyword: str) -> str:
        return f"{self.get_home_url()}/search_result?keyword={quote(keyword)}"

    def create_search_parser(self) -> XiaohongshuSearchResultParser:
        return XiaohongshuSearchResultParser(platform=self.name, fixtures=self.fixtures)
