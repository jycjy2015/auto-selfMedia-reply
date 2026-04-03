import unittest


class PlatformRegistryTests(unittest.TestCase):
    def test_supported_platforms_include_zhihu_and_xiaohongshu(self):
        from src.platforms.registry import get_supported_platforms

        platforms = get_supported_platforms()

        self.assertIn("zhihu", platforms)
        self.assertIn("xiaohongshu", platforms)

    def test_create_platform_returns_expected_adapter(self):
        from src.platforms.registry import create_platform

        zhihu = create_platform("zhihu", config={"base_url": "https://www.zhihu.com"})
        xhs = create_platform(
            "xiaohongshu", config={"base_url": "https://www.xiaohongshu.com"}
        )

        self.assertEqual("zhihu", zhihu.name)
        self.assertEqual("xiaohongshu", xhs.name)
