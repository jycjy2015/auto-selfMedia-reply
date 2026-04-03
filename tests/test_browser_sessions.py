import asyncio
import shutil
import unittest
from pathlib import Path


class BrowserSessionTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = Path('tests/.tmp/browser-sessions')
        self.temp_dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_create_fake_readonly_session_returns_snapshot(self):
        from src.browser.manager import BrowserManager
        from src.platforms.dry_run import ReadonlySessionPlan

        manager = BrowserManager({"session_mode": "fake", "user_data_dir": str(self.temp_dir)})
        plan = ReadonlySessionPlan(
            context_name="zhihu-readonly",
            platform="zhihu",
            mode="readonly",
            home_url="https://www.zhihu.com",
            search_urls=["https://www.zhihu.com/search?type=content&q=Python"],
            user_data_dir=str(self.temp_dir / 'zhihu-readonly'),
        )

        async def _run():
            session = await manager.create_readonly_session(plan)
            page = await session.open_url(plan.home_url)
            self.assertEqual('fake', page.mode)
            self.assertEqual(plan.home_url, page.url)
            await session.close()

        asyncio.run(_run())

    def test_real_mode_without_browser_falls_back_to_fake(self):
        from src.browser.manager import BrowserManager
        from src.platforms.dry_run import ReadonlySessionPlan

        manager = BrowserManager({"session_mode": "real", "user_data_dir": str(self.temp_dir), "allow_real_browser": False})
        plan = ReadonlySessionPlan(
            context_name="xhs-readonly",
            platform="xiaohongshu",
            mode="readonly",
            home_url="https://www.xiaohongshu.com",
            search_urls=["https://www.xiaohongshu.com/search_result?keyword=%E6%95%B0%E7%A0%81"],
            user_data_dir=str(self.temp_dir / 'xhs-readonly'),
        )

        async def _run():
            session = await manager.create_readonly_session(plan)
            self.assertEqual('fake', session.mode)
            await session.close()

        asyncio.run(_run())

    def test_fake_manual_auth_session_can_export_storage_state(self):
        from src.browser.manager import BrowserManager
        from src.platforms.dry_run import ManualAuthSessionPlan

        manager = BrowserManager({"session_mode": "fake", "user_data_dir": str(self.temp_dir)})
        plan = ManualAuthSessionPlan(
            context_name="zhihu-manual-auth",
            platform="zhihu",
            mode="manual_auth",
            login_url="https://www.zhihu.com/signin",
            home_url="https://www.zhihu.com",
            user_data_dir=str(self.temp_dir / 'zhihu-manual-auth'),
            storage_state_path=str(self.temp_dir / 'states' / 'zhihu.json'),
        )

        async def _run():
            session = await manager.create_manual_auth_session(plan)
            snapshot = await session.open_login()
            storage_state_path = await session.export_storage_state()
            self.assertEqual('fake', snapshot.mode)
            self.assertTrue(Path(storage_state_path).exists())
            self.assertTrue(manager.storage_state_exists(platform='zhihu'))
            await session.close()

        asyncio.run(_run())
