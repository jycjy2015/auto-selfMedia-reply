"""知乎平台适配器。"""
from urllib.parse import quote

from .dry_run import DryRunPlatform
from .fixtures import PLATFORM_FIXTURES
from .parser import ZhihuSearchResultParser


class ZhihuPlatform(DryRunPlatform):
    """知乎演练模式平台实现。"""

    name = "zhihu"
    display_name = "Zhihu"
    base_url = "https://www.zhihu.com"
    fixtures = PLATFORM_FIXTURES["zhihu"]

    def get_login_url(self) -> str:
        return self.config.get("login_url") or f"{self.get_home_url()}/signin"

    def get_platform_review_points(self):
        return [
            "回复应有观点、有帮助，并符合问答社区的讨论语境。",
            "优先给出明确立场，再补充一到两个支撑点，避免空泛口号式表达。",
            "当证据不足时，避免过度营销或表达得过于绝对。",
        ]

    def build_search_url(self, keyword: str) -> str:
        return f"{self.get_home_url()}/search?type=content&q={quote(keyword)}"

    def create_search_parser(self) -> ZhihuSearchResultParser:
        return ZhihuSearchResultParser(platform=self.name, fixtures=self.fixtures)
