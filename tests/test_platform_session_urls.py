import unittest
from urllib.parse import unquote

from src.browser.manager import BrowserManager


class PlatformSessionUrlTests(unittest.TestCase):
    def test_zhihu_platform_builds_readonly_urls(self):
        from src.platforms.zhihu import ZhihuPlatform
        platform = ZhihuPlatform()
        self.assertEqual('zhihu-readonly', platform.get_context_name())
        self.assertIn('zhihu.com', platform.get_home_url())
        self.assertIn('Python', unquote(platform.build_search_url('Python')))

    def test_xiaohongshu_platform_builds_readonly_urls(self):
        from src.platforms.xiaohongshu import XiaohongshuPlatform
        platform = XiaohongshuPlatform()
        self.assertEqual('xiaohongshu-readonly', platform.get_context_name())
        self.assertIn('xiaohongshu.com', platform.get_home_url())
        self.assertIn('digital', unquote(platform.build_search_url('digital')))

    def test_platform_can_plan_readonly_session_with_browser_manager(self):
        from src.platforms.zhihu import ZhihuPlatform
        manager = BrowserManager({'user_data_dir': 'tests/.tmp/session-plans'})
        plan = ZhihuPlatform().plan_readonly_session(manager, ['Python', 'AI'])
        self.assertEqual('zhihu-readonly', plan.context_name)
        self.assertEqual('readonly', plan.mode)
        self.assertEqual(2, len(plan.search_urls))
        self.assertEqual('zhihu', manager.get_context_meta('zhihu-readonly')['platform'])
