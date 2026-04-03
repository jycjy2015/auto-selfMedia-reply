import unittest


class PlatformParserTests(unittest.TestCase):
    def test_platform_can_create_search_parser(self):
        from src.platforms.zhihu import ZhihuPlatform
        self.assertEqual('zhihu', ZhihuPlatform().create_search_parser().platform)

    def test_fake_snapshot_can_be_parsed_into_post_list(self):
        from src.browser.manager import PageSnapshot
        from src.platforms.xiaohongshu import XiaohongshuPlatform
        parser = XiaohongshuPlatform().create_search_parser()
        posts = parser.parse(PageSnapshot(url='https://www.xiaohongshu.com/search_result?keyword=digital', title='fake', html='<html></html>', mode='fake', context_name='xiaohongshu-readonly'))
        self.assertTrue(len(posts) >= 1)
        self.assertTrue(all(post.platform == 'xiaohongshu' for post in posts))
        self.assertEqual('fixtures', parser.last_parse_meta['strategy'])
        self.assertEqual('XiaohongshuSearchResultParser', parser.last_parse_meta['parser_class'])
        self.assertEqual('fake', parser.last_parse_meta['snapshot_mode'])
        self.assertEqual(0, parser.last_parse_meta['payload_hit_count'])

    def test_zhihu_real_snapshot_html_can_be_parsed(self):
        from src.browser.manager import PageSnapshot
        from src.platforms.zhihu import ZhihuPlatform
        html = '<html><body><script id="js-initialData" type="application/json">{"data": {"search": [{"id": "zh-real-1", "title": "Real zhihu title", "excerpt": "Real zhihu summary", "url": "https://www.zhihu.com/question/123456", "author": {"name": "zh_author"}, "voteup_count": 12, "comment_count": 3}]}}</script></body></html>'
        parser = ZhihuPlatform().create_search_parser()
        posts = parser.parse(PageSnapshot(url='https://www.zhihu.com/search?type=content&q=Python', title='search', html=html, mode='real', context_name='zhihu-readonly'))
        self.assertEqual(1, len(posts))
        self.assertEqual('zh-real-1', posts[0].post_id)
        self.assertEqual('zh_author', posts[0].author)
        self.assertEqual('real_snapshot', parser.last_parse_meta['strategy'])

    def test_zhihu_next_data_target_structure_can_be_parsed(self):
        from src.browser.manager import PageSnapshot
        from src.platforms.zhihu import ZhihuPlatform
        html = '<html><body><script>window.__NEXT_DATA__ = {"props": {"pageProps": {"results": [{"id": "zh-next-1", "target": {"titleArea": {"text": "Nested zhihu title"}, "excerptArea": {"text": "Nested zhihu summary"}, "link": {"url": "https://www.zhihu.com/question/777"}, "author": {"name": "nested_author"}, "metrics": {"voteupCount": 88, "commentCount": 6}}}]}}};</script></body></html>'
        parser = ZhihuPlatform().create_search_parser()
        posts = parser.parse(PageSnapshot(url='https://www.zhihu.com/search?type=content&q=Python', title='search', html=html, mode='real', context_name='zhihu-readonly'))
        self.assertEqual(1, len(posts))
        self.assertEqual('Nested zhihu title', posts[0].title)
        self.assertEqual('nested_author', posts[0].author)
        self.assertEqual(88, posts[0].likes)
        self.assertEqual(6, posts[0].comments)

    def test_xiaohongshu_real_snapshot_html_can_be_parsed(self):
        from src.browser.manager import PageSnapshot
        from src.platforms.xiaohongshu import XiaohongshuPlatform
        html = '<html><body><script>window.__INITIAL_STATE__ = {"notes": [{"noteId": "xhs-real-1", "displayTitle": "Real xhs title", "desc": "Real xhs summary", "url": "https://www.xiaohongshu.com/explore/xhs-real-1", "user": {"nickname": "xhs_author"}, "interaction": {"likedCount": 23, "commentCount": 5}}]};</script></body></html>'
        parser = XiaohongshuPlatform().create_search_parser()
        posts = parser.parse(PageSnapshot(url='https://www.xiaohongshu.com/search_result?keyword=digital', title='search', html=html, mode='real', context_name='xiaohongshu-readonly'))
        self.assertEqual(1, len(posts))
        self.assertEqual('xhs-real-1', posts[0].post_id)
        self.assertEqual('xhs_author', posts[0].author)
        self.assertEqual('real_snapshot', parser.last_parse_meta['strategy'])

    def test_xiaohongshu_note_card_structure_can_be_parsed(self):
        from src.browser.manager import PageSnapshot
        from src.platforms.xiaohongshu import XiaohongshuPlatform
        html = '<html><body><script type="application/json">{"data": {"items": [{"note_card": {"note_id": "xhs-note-card-1", "display_title": "Nested xhs title", "desc": "Nested xhs summary", "user": {"nick_name": "nested_xhs_author"}, "interact_info": {"liked_count": 77, "comment_count": 12}, "share_info": {"link": "https://www.xiaohongshu.com/explore/xhs-note-card-1"}}}]}}</script></body></html>'
        parser = XiaohongshuPlatform().create_search_parser()
        posts = parser.parse(PageSnapshot(url='https://www.xiaohongshu.com/search_result?keyword=digital', title='search', html=html, mode='real', context_name='xiaohongshu-readonly'))
        self.assertEqual(1, len(posts))
        self.assertEqual('Nested xhs title', posts[0].title)
        self.assertEqual('nested_xhs_author', posts[0].author)
        self.assertEqual(77, posts[0].likes)
        self.assertEqual(12, posts[0].comments)

    def test_real_snapshot_without_known_structure_falls_back_to_fixtures(self):
        from src.browser.manager import PageSnapshot
        from src.platforms.zhihu import ZhihuPlatform
        debug = ZhihuPlatform().parse_search_snapshot_debug(PageSnapshot(url='https://www.zhihu.com/search?type=content&q=Python', title='unknown', html='<html><body><div>no structured data</div></body></html>', mode='real', context_name='zhihu-readonly'), limit=2)
        self.assertEqual(2, len(debug['posts']))
        self.assertEqual('fixtures_fallback', debug['parse_meta']['strategy'])
        self.assertTrue(debug['parse_meta']['fallback_used'])
        self.assertEqual('ZhihuSearchResultParser', debug['parse_meta']['parser_class'])
        self.assertEqual('real', debug['parse_meta']['snapshot_mode'])
        self.assertEqual('no_json_payloads', debug['parse_meta']['fallback_reason'])
        self.assertEqual(3, debug['parse_meta']['source_posts_count'])
        self.assertEqual(2, debug['parse_meta']['returned_count'])
