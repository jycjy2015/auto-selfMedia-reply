import asyncio
import shutil
import unittest
from pathlib import Path


class _DummyContext:
    def __init__(self):
        self.closed = False

    async def close(self):
        self.closed = True


class BrowserManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = Path('tests/.tmp/browser-manager')
        self.temp_dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_build_launch_options_uses_config(self):
        from src.browser.manager import BrowserManager

        manager = BrowserManager(
            {
                "type": "chromium",
                "headless": True,
                "slow_mo": 250,
                "launch_args": ["--disable-blink-features=AutomationControlled"],
                "proxy": {"server": "http://127.0.0.1:7890"},
            }
        )

        options = manager.build_launch_options()

        self.assertTrue(options["headless"])
        self.assertEqual(250, options["slow_mo"])
        self.assertIn("--disable-blink-features=AutomationControlled", options["args"])
        self.assertEqual("http://127.0.0.1:7890", options["proxy"]["server"])

    def test_build_context_options_contains_defaults_and_overrides(self):
        from src.browser.manager import BrowserManager

        manager = BrowserManager(
            {
                "locale": "zh-CN",
                "timezone": "Asia/Shanghai",
                "viewport": {"width": 1440, "height": 900},
            }
        )

        options = manager.build_context_options(storage_state="state.json", color_scheme="dark")

        self.assertEqual("zh-CN", options["locale"])
        self.assertEqual("Asia/Shanghai", options["timezone_id"])
        self.assertEqual({"width": 1440, "height": 900}, options["viewport"])
        self.assertEqual("state.json", options["storage_state"])
        self.assertEqual("dark", options["color_scheme"])

    def test_resolve_user_data_dir_creates_session_directory(self):
        from src.browser.manager import BrowserManager

        manager = BrowserManager({"user_data_dir": str(self.temp_dir)})
        session_path = manager.resolve_user_data_dir("zhihu-readonly")

        self.assertTrue(session_path.exists())
        self.assertTrue(session_path.is_dir())
        self.assertTrue(str(session_path).startswith(str(self.temp_dir)))

    def test_register_context_meta_tracks_platform_and_mode(self):
        from src.browser.manager import BrowserManager

        manager = BrowserManager({"user_data_dir": str(self.temp_dir)})
        meta = manager.register_context_meta(
            name="zhihu-readonly",
            platform="zhihu",
            mode="readonly",
            user_data_dir=str(self.temp_dir / "zhihu-readonly"),
        )

        self.assertEqual("zhihu", meta["platform"])
        self.assertEqual("readonly", meta["mode"])
        self.assertEqual(meta, manager.get_context_meta("zhihu-readonly"))

    def test_ensure_context_reuses_existing_context(self):
        from src.browser.manager import BrowserManager

        manager = BrowserManager({"user_data_dir": str(self.temp_dir)})
        created = {"count": 0}
        dummy = _DummyContext()

        async def fake_create_context(name, **kwargs):
            created["count"] += 1
            manager._contexts[name] = dummy
            return dummy

        manager.create_context = fake_create_context

        async def _run():
            first = await manager.ensure_context("zhihu-readonly")
            second = await manager.ensure_context("zhihu-readonly")
            self.assertIs(first, second)

        asyncio.run(_run())
        self.assertEqual(1, created["count"])

    def test_list_context_meta_returns_registered_items(self):
        from src.browser.manager import BrowserManager

        manager = BrowserManager({"user_data_dir": str(self.temp_dir)})
        manager.register_context_meta("b", platform="xiaohongshu", mode="readonly")
        manager.register_context_meta("a", platform="zhihu", mode="readonly")

        items = manager.list_context_meta()

        self.assertEqual(["a", "b"], [item["name"] for item in items])

    def test_close_all_contexts_closes_and_clears(self):
        from src.browser.manager import BrowserManager

        manager = BrowserManager({"user_data_dir": str(self.temp_dir)})
        first = _DummyContext()
        second = _DummyContext()
        manager._contexts["a"] = first
        manager._contexts["b"] = second
        manager.register_context_meta("a", platform="zhihu")
        manager.register_context_meta("b", platform="xiaohongshu")

        async def _run():
            await manager.close_all_contexts()

        asyncio.run(_run())
        self.assertTrue(first.closed)
        self.assertTrue(second.closed)
        self.assertEqual({}, manager._contexts)
        self.assertEqual({}, manager._context_meta)
