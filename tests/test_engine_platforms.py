import asyncio
import shutil
import unittest
from pathlib import Path


class EnginePlatformIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = Path('tests/.tmp/engine-platforms')
        self.temp_dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_search_posts_returns_zhihu_posts(self):
        from src.core.engine import AutoReplyEngine
        async def _run():
            engine = AutoReplyEngine(config={}, dry_run=True)
            await engine.start()
            try:
                posts = await engine.search_posts('zhihu', ['Python'], limit=2)
                self.assertEqual(2, len(posts))
                self.assertTrue(all(post.platform == 'zhihu' for post in posts))
            finally:
                await engine.stop()
        asyncio.run(_run())

    def test_search_posts_returns_xiaohongshu_posts(self):
        from src.core.engine import AutoReplyEngine
        async def _run():
            engine = AutoReplyEngine(config={}, dry_run=True)
            await engine.start()
            try:
                posts = await engine.search_posts('xiaohongshu', ['digital'], limit=2)
                self.assertEqual(2, len(posts))
                self.assertTrue(all(post.platform == 'xiaohongshu' for post in posts))
            finally:
                await engine.stop()
        asyncio.run(_run())

    def test_generate_reply_uses_post_context(self):
        from src.core.context import Post
        from src.core.engine import AutoReplyEngine
        async def _run():
            engine = AutoReplyEngine(config={}, dry_run=True)
            reply = await engine.generate_reply(Post(platform='zhihu', post_id='1', title='Python reply flow', content='Need a maintainable Python reply workflow', url='https://example.com/post/1', author='dev'))
            self.assertIn('Python reply flow', reply)
            self.assertIn('dev', reply)
        asyncio.run(_run())

    def test_send_reply_rejects_live_mode(self):
        from src.core.context import Post
        from src.core.engine import AutoReplyEngine
        from src.core.exceptions import AutoReplyError
        async def _run():
            engine = AutoReplyEngine(config={}, dry_run=False)
            with self.assertRaises(AutoReplyError):
                await engine.send_reply(Post(platform='zhihu', post_id='1', title='test', content='test', url='https://example.com/post/1'), 'reply')
        asyncio.run(_run())

    def test_preview_platform_session_registers_browser_meta(self):
        from src.browser.manager import BrowserManager
        from src.core.engine import AutoReplyEngine
        engine = AutoReplyEngine(config={}, dry_run=True)
        manager = BrowserManager({'user_data_dir': str(self.temp_dir)})
        plan = engine.preview_platform_session('zhihu', ['Python'], manager)
        self.assertEqual('zhihu-readonly', plan.context_name)
        self.assertEqual('zhihu', manager.get_context_meta('zhihu-readonly')['platform'])

    def test_preview_manual_login_registers_browser_meta(self):
        from src.browser.manager import BrowserManager
        from src.core.engine import AutoReplyEngine
        engine = AutoReplyEngine(config={}, dry_run=True)
        manager = BrowserManager({'user_data_dir': str(self.temp_dir)})
        plan = engine.preview_manual_login('zhihu', manager)
        self.assertEqual('zhihu-manual-auth', plan.context_name)
        self.assertTrue(plan.storage_state_path.endswith('zhihu.json'))
        self.assertEqual('manual_auth', manager.get_context_meta('zhihu-manual-auth')['mode'])

    def test_manual_login_handoff_returns_session_and_instructions(self):
        from src.browser.manager import BrowserManager
        from src.core.engine import AutoReplyEngine
        async def _run():
            engine = AutoReplyEngine(config={}, dry_run=True)
            manager = BrowserManager({'session_mode': 'fake', 'user_data_dir': str(self.temp_dir)})
            result = await engine.manual_login_handoff('zhihu', manager)
            self.assertEqual('manual_auth_only', result['safe_mode'])
            self.assertEqual('fake', result['snapshot'].mode)
            self.assertTrue(len(result['instructions']) >= 3)
            path = await result['session'].export_storage_state()
            self.assertTrue(Path(path).exists())
            await result['session'].close()
        asyncio.run(_run())

    def test_readonly_search_flow_returns_snapshot_and_parsed_posts(self):
        from src.browser.manager import BrowserManager
        from src.core.engine import AutoReplyEngine
        async def _run():
            engine = AutoReplyEngine(config={}, dry_run=True)
            manager = BrowserManager({'session_mode': 'fake', 'user_data_dir': str(self.temp_dir)})
            result = await engine.readonly_search('zhihu', 'Python', manager, limit=2)
            self.assertEqual('fake', result['snapshot'].mode)
            self.assertEqual(2, len(result['posts']))
            self.assertEqual('fixtures', result['parse_meta']['strategy'])
            self.assertEqual(result['snapshot'].url, result['parse_meta']['snapshot_url'])
            self.assertEqual(2, len(result['parse_meta']['matched_post_ids']))
        asyncio.run(_run())

    def test_readonly_search_flow_can_parse_real_snapshot(self):
        from src.browser.manager import BrowserManager, PageSnapshot
        from src.core.engine import AutoReplyEngine
        html = '<html><body><script id="js-initialData" type="application/json">{"data": {"search": [{"id": "zh-real-2", "title": "Real search result", "excerpt": "From real page snapshot", "url": "https://www.zhihu.com/question/654321", "author": {"name": "real_author"}, "voteup_count": 9, "comment_count": 2}]}}</script></body></html>'
        class _StubSession:
            async def open_search(self, keyword: str):
                return PageSnapshot(url='https://www.zhihu.com/search?type=content&q=Python', title='search', html=html, mode='real', context_name='zhihu-readonly')
            async def close(self):
                return None
        async def _run():
            engine = AutoReplyEngine(config={}, dry_run=True)
            manager = BrowserManager({'session_mode': 'fake', 'user_data_dir': str(self.temp_dir)})
            async def _create_readonly_session(plan):
                return _StubSession()
            manager.create_readonly_session = _create_readonly_session
            result = await engine.readonly_search('zhihu', 'Python', manager, limit=2)
            self.assertEqual('real', result['snapshot'].mode)
            self.assertEqual(1, len(result['posts']))
            self.assertEqual('zh-real-2', result['posts'][0].post_id)
            self.assertEqual('real_snapshot', result['parse_meta']['strategy'])
            self.assertEqual(['zh-real-2'], result['parse_meta']['matched_post_ids'])
        asyncio.run(_run())

    def test_prepare_reply_review_contains_persona_meta(self):
        from src.browser.manager import BrowserManager
        from src.core.context import Post
        from src.core.engine import AutoReplyEngine

        persona_dir = self.temp_dir / 'personas'
        persona_dir.mkdir(parents=True, exist_ok=True)
        (persona_dir / 'warm.yaml').write_text(
            '\n'.join([
                'name: "小暖"',
                'bio: "偏温柔、鼓励式的交流风格"',
                'personality:',
                '  tone: "轻松真诚"',
                'language:',
                '  expressions:',
                '    - "嘿"',
            ]),
            encoding='utf-8',
        )

        async def _run():
            engine = AutoReplyEngine(config={'ai': {'provider': 'mock', 'persona': 'warm', 'persona_dir': str(persona_dir)}}, dry_run=True)
            manager = BrowserManager({'session_mode': 'fake', 'user_data_dir': str(self.temp_dir)})
            post = Post(platform='zhihu', post_id='zh1', title='Zhihu topic', content='Need a reasoned answer', url='https://example.com/zh/1', author='alice')
            reply = await engine.generate_reply(post)
            review = await engine.prepare_reply_review(post, reply, browser_manager=manager)
            self.assertEqual('warm', review['review_meta']['persona'])
            self.assertEqual('小暖', review['review_meta']['persona_name'])
            self.assertTrue(review['review_meta']['persona_resolved'])

        asyncio.run(_run())

    def test_prepare_reply_review_contains_platform_specific_template(self):
        from src.browser.manager import BrowserManager
        from src.core.context import Post
        from src.core.engine import AutoReplyEngine
        async def _run():
            engine = AutoReplyEngine(config={}, dry_run=True)
            manager = BrowserManager({'session_mode': 'fake', 'user_data_dir': str(self.temp_dir)})
            zh_post = Post(platform='zhihu', post_id='zh1', title='Zhihu topic', content='Need a reasoned answer', url='https://example.com/zh/1', author='alice')
            xhs_post = Post(platform='xiaohongshu', post_id='x1', title='XHS topic', content='Need a short lifestyle reply', url='https://example.com/xhs/1', author='bob')
            zh = await engine.prepare_reply_review(zh_post, 'zh reply', browser_manager=manager)
            xhs = await engine.prepare_reply_review(xhs_post, 'xhs reply', browser_manager=manager)
            self.assertIn('观点', ''.join(zh['draft']['platform_review_points']))
            self.assertIn('钩子', ''.join(xhs['draft']['platform_review_points']))
        asyncio.run(_run())

    def test_prepare_batch_reply_reviews_returns_multiple_drafts(self):
        from src.browser.manager import BrowserManager
        from src.core.engine import AutoReplyEngine
        async def _run():
            engine = AutoReplyEngine(config={}, dry_run=True)
            manager = BrowserManager({'session_mode': 'fake', 'user_data_dir': str(self.temp_dir)})
            results = await engine.prepare_batch_reply_reviews('zhihu', 'Python', browser_manager=manager, limit=2)
            self.assertEqual(2, len(results['items']))
            self.assertEqual('zhihu', results['platform'])
            self.assertEqual('Python', results['keyword'])
            self.assertTrue(all(item['draft']['platform'] == 'zhihu' for item in results['items']))
        asyncio.run(_run())

    def test_prepare_multi_keyword_reply_reviews_returns_keyword_groups(self):
        from src.browser.manager import BrowserManager
        from src.core.engine import AutoReplyEngine
        async def _run():
            engine = AutoReplyEngine(config={}, dry_run=True)
            manager = BrowserManager({'session_mode': 'fake', 'user_data_dir': str(self.temp_dir)})
            results = await engine.prepare_multi_keyword_reply_reviews('zhihu', ['Python', 'AI'], browser_manager=manager, limit_per_keyword=1, persona='expert')
            self.assertEqual('zhihu', results['platform'])
            self.assertEqual(2, len(results['keywords']))
            self.assertEqual(2, len(results['items']))
            self.assertEqual(2, results['stats']['keyword_count'])
            self.assertTrue(all(item['keyword'] in {'Python', 'AI'} for item in results['items']))
            self.assertGreaterEqual(results['stats']['fallback_count'], 0)
        asyncio.run(_run())
