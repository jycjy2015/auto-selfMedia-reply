import unittest


class ParserDebugSampleTests(unittest.TestCase):
    def test_can_list_platform_parser_debug_samples(self):
        from src.platforms.debug_samples import list_parser_debug_samples

        zhihu_samples = list_parser_debug_samples(platform='zhihu')
        sample_names = [item['name'] for item in zhihu_samples]
        self.assertIn('zhihu-real-basic', sample_names)
        self.assertIn('zhihu-next-data', sample_names)

    def test_can_filter_parser_debug_samples_by_tag_and_category(self):
        from src.platforms.debug_samples import list_parser_debug_samples

        fallback_samples = list_parser_debug_samples(platform='zhihu', tag='fallback')
        self.assertEqual(['zhihu-fallback-no-json'], [item['name'] for item in fallback_samples])

        next_data_samples = list_parser_debug_samples(platform='zhihu', category='next_data')
        self.assertEqual(['zhihu-next-data'], [item['name'] for item in next_data_samples])

    def test_can_run_single_parser_debug_sample(self):
        from src.platforms.debug_samples import run_parser_debug_sample

        result = run_parser_debug_sample('xiaohongshu', 'xiaohongshu-note-card')
        self.assertEqual('xiaohongshu', result['platform'])
        self.assertEqual('xiaohongshu-note-card', result['sample_name'])
        self.assertEqual(1, result['count'])
        self.assertEqual('real_snapshot', result['parse_meta']['strategy'])
        self.assertTrue(result['matched'])

    def test_fallback_parser_debug_sample_can_match_expected(self):
        from src.platforms.debug_samples import run_parser_debug_sample

        result = run_parser_debug_sample('zhihu', 'zhihu-fallback-no-json')
        self.assertEqual('fixtures_fallback', result['parse_meta']['strategy'])
        self.assertTrue(result['parse_meta']['fallback_used'])
        self.assertTrue(result['matched'])
