import json
import shutil
import unittest
from datetime import datetime
from pathlib import Path


class ReviewExporterTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = Path('tests/.tmp/review-exporter')
        self.temp_dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_export_parser_sample_report_can_write_html(self):
        from src.utils.exporters import export_parser_sample_report

        results = [
            {
                'platform': 'zhihu',
                'sample_name': 'zhihu-next-data',
                'sample_path': 'examples/parser_samples/zhihu/zhihu-next-data.json',
                'count': 1,
                'matched': True,
                'mismatches': [],
                'parse_meta': {'strategy': 'real_snapshot', 'parser_class': 'ZhihuSearchResultParser', 'fallback_used': False},
                'posts': [{'post_id': 'zh-next-1', 'title': 'Nested zhihu title', 'author': 'nested_author'}],
            }
        ]

        exported = export_parser_sample_report(results, output_dir=self.temp_dir, platform='zhihu', export_html=True)
        self.assertTrue(Path(exported['json_path']).exists())
        self.assertTrue(Path(exported['markdown_path']).exists())
        self.assertTrue(Path(exported['html_path']).exists())
        html = Path(exported['html_path']).read_text(encoding='utf-8')
        self.assertIn('<title>Parser 调试样例报告</title>', html)
        self.assertIn('zhihu-next-data', html)
        self.assertIn('Nested zhihu title', html)

    def test_export_review_bundle_writes_json_and_markdown(self):
        from src.utils.exporters import export_review_bundle

        draft = {
            'platform': 'zhihu',
            'keyword': 'Python',
            'post_id': 'p1',
            'post_url': 'https://example.com/post/1',
            'title': 'Need a safe reply',
            'author': 'alice',
            'suggested_reply': 'This is a suggested reply.',
            'send_mode': 'manual_only',
            'checklist': ['check 1', 'check 2'],
            'warnings': ['warning 1'],
            'platform_review_points': ['reasoned answer'],
            'manual_notes_template': ['fact check', 'tone review'],
            'parse_meta': {'strategy': 'real_snapshot', 'parser_class': 'ZhihuSearchResultParser'},
            'search_snapshot': {'url': 'https://example.com/search?q=python', 'mode': 'real', 'title': 'search'},
            'review_snapshot': {'url': 'https://example.com/post/1', 'mode': 'real', 'title': 'post'},
            'review_meta': {'storage_state_exists': True, 'has_browser_manager': True, 'persona': 'warm', 'persona_name': '小暖', 'persona_resolved': True},
        }

        bundle = export_review_bundle(draft, output_dir=self.temp_dir)
        today = datetime.now().strftime('%Y%m%d')

        self.assertTrue(Path(bundle['json_path']).exists())
        self.assertTrue(Path(bundle['markdown_path']).exists())
        self.assertIn(str(self.temp_dir / today / 'zhihu'), bundle['json_path'])
        self.assertIn('python', Path(bundle['json_path']).stem)

        payload = json.loads(Path(bundle['json_path']).read_text(encoding='utf-8'))
        self.assertEqual('zhihu', payload['platform'])
        self.assertEqual('manual_only', payload['send_mode'])
        self.assertTrue(payload['review_meta']['storage_state_exists'])
        self.assertEqual('real_snapshot', payload['parse_meta']['strategy'])
        self.assertEqual('warm', payload['review_meta']['persona'])

        markdown = Path(bundle['markdown_path']).read_text(encoding='utf-8')
        self.assertIn('# 回复审核草稿', markdown)
        self.assertIn('Need a safe reply', markdown)
        self.assertIn('This is a suggested reply.', markdown)
        self.assertIn('## 解析元数据', markdown)
        self.assertIn('real_snapshot', markdown)
        self.assertIn('## 人工备注模板', markdown)
        self.assertIn('fact check', markdown)
        self.assertIn('## 快照信息', markdown)
        self.assertIn('## 平台审核要点', markdown)

    def test_export_snapshot_debug_bundle_writes_expected_files(self):
        from src.browser.manager import PageSnapshot
        from src.utils.exporters import export_snapshot_debug_bundle

        snapshot = PageSnapshot(
            url='https://example.com/search?q=python',
            title='Python 搜索结果',
            html='<html><body><h1>Python</h1></body></html>',
            mode='real',
            context_name='zhihu-readonly',
            status_code=200,
        )
        parse_meta = {
            'strategy': 'real_snapshot',
            'parser_class': 'ZhihuSearchResultParser',
            'snapshot_mode': 'real',
            'matched_post_ids': ['p1', 'p2'],
        }
        posts = [
            {
                'platform': 'zhihu',
                'post_id': 'p1',
                'title': 'Python 学习路线',
                'content': '先把基础语法和项目练起来。',
                'url': 'https://example.com/p1',
                'author': 'alice',
            },
            {
                'platform': 'zhihu',
                'post_id': 'p2',
                'title': 'Python 自动化经验',
                'content': '建议先搭安全只读流程。',
                'url': 'https://example.com/p2',
                'author': 'bob',
            },
        ]

        bundle = export_snapshot_debug_bundle(
            platform='zhihu',
            keyword='Python',
            snapshot=snapshot,
            parse_meta=parse_meta,
            posts=posts,
            output_dir=self.temp_dir,
        )

        bundle_dir = Path(bundle['bundle_dir'])
        self.assertTrue(bundle_dir.exists())
        self.assertTrue((bundle_dir / 'snapshot.html').exists())
        self.assertTrue((bundle_dir / 'parse_meta.json').exists())
        self.assertTrue((bundle_dir / 'posts.json').exists())
        self.assertTrue((bundle_dir / 'summary.md').exists())

        parse_payload = json.loads((bundle_dir / 'parse_meta.json').read_text(encoding='utf-8'))
        self.assertEqual('real_snapshot', parse_payload['strategy'])
        self.assertEqual(['p1', 'p2'], parse_payload['matched_post_ids'])

        posts_payload = json.loads((bundle_dir / 'posts.json').read_text(encoding='utf-8'))
        self.assertIn('Python', posts_payload[0]['title'])
        self.assertEqual(2, len(posts_payload))

        summary = (bundle_dir / 'summary.md').read_text(encoding='utf-8')
        self.assertIn('# 只读快照调试包', summary)
        self.assertIn('平台：zhihu', summary)
        self.assertIn('关键词：Python', summary)
        self.assertIn('命中帖子数：2', summary)
        self.assertIn('ZhihuSearchResultParser', summary)

    def test_export_parser_sample_report_writes_json_and_markdown(self):
        from src.utils.exporters import export_parser_sample_report

        results = [
            {
                'platform': 'zhihu',
                'sample_name': 'zhihu-real-basic',
                'sample_path': 'examples/parser_samples/zhihu/zhihu-real-basic.json',
                'count': 1,
                'matched': True,
                'mismatches': [],
                'parse_meta': {'strategy': 'real_snapshot', 'parser_class': 'ZhihuSearchResultParser', 'fallback_used': False},
                'posts': [{'post_id': 'zh-real-1', 'title': 'Real zhihu title', 'author': 'zh_author'}],
            },
            {
                'platform': 'zhihu',
                'sample_name': 'zhihu-fallback-no-json',
                'sample_path': 'examples/parser_samples/zhihu/zhihu-fallback-no-json.json',
                'count': 2,
                'matched': True,
                'mismatches': [],
                'parse_meta': {'strategy': 'fixtures_fallback', 'parser_class': 'ZhihuSearchResultParser', 'fallback_used': True},
                'posts': [{'post_id': 'zhihu-python-1', 'title': 'Fixture post', 'author': 'alice'}],
            },
        ]

        exported = export_parser_sample_report(results, output_dir=self.temp_dir, platform='zhihu')
        self.assertTrue(Path(exported['json_path']).exists())
        self.assertTrue(Path(exported['markdown_path']).exists())

        payload = json.loads(Path(exported['json_path']).read_text(encoding='utf-8'))
        self.assertEqual('zhihu', payload['platform'])
        self.assertEqual(2, payload['summary']['sample_count'])
        self.assertEqual(2, payload['summary']['matched_count'])
        self.assertEqual(1, payload['summary']['fallback_sample_count'])
        self.assertIn('zhihu-real-basic', [item['sample_name'] for item in payload['results']])

        markdown = Path(exported['markdown_path']).read_text(encoding='utf-8')
        self.assertIn('# Parser 调试样例报告', markdown)
        self.assertIn('平台：zhihu', markdown)
        self.assertIn('zhihu-real-basic', markdown)
        self.assertIn('fixtures_fallback', markdown)

    def test_export_review_manifest_writes_stats(self):
        from src.utils.exporters import export_review_manifest

        items = [
            {'post_id': 'p1', 'author': 'alice', 'keyword': 'Python', 'json_path': 'a.json', 'markdown_path': 'a.md', 'fallback_used': False, 'parser_class': 'ZhihuSearchResultParser', 'snapshot_mode': 'real', 'strategy': 'real_snapshot', 'fallback_reason': ''},
            {'post_id': 'p2', 'author': 'bob', 'keyword': 'AI', 'json_path': 'b.json', 'markdown_path': 'b.md', 'fallback_used': True, 'parser_class': 'ZhihuSearchResultParser', 'snapshot_mode': 'real', 'strategy': 'real_snapshot', 'fallback_reason': 'fixture_default'},
        ]
        manifest_path = export_review_manifest(items, output_dir=self.temp_dir, platform='zhihu', keyword='Python,AI', errors=[{'keyword': 'AI', 'reason': 'none'}])
        payload = json.loads(Path(manifest_path).read_text(encoding='utf-8'))
        self.assertEqual(2, payload['count'])
        self.assertEqual(2, payload['stats']['json_file_count'])
        self.assertEqual(2, payload['stats']['markdown_file_count'])
        self.assertEqual(2, payload['stats']['unique_author_count'])
        self.assertEqual(2, payload['stats']['keyword_count'])
        self.assertEqual(1, payload['stats']['fallback_count'])
        self.assertEqual(1, payload['stats']['error_count'])
        self.assertEqual(1, payload['stats']['parser_class_count'])
        self.assertEqual(1, payload['stats']['snapshot_mode_count'])
        self.assertEqual(1, payload['stats']['strategy_count'])
        self.assertEqual(1, payload['stats']['fallback_reason_count'])
        self.assertEqual(1, payload['by_keyword']['Python']['item_count'])
        self.assertEqual(1, payload['by_keyword']['AI']['fallback_count'])
        self.assertEqual(2, payload['by_parser']['ZhihuSearchResultParser']['item_count'])
        self.assertEqual(2, payload['by_snapshot_mode']['real']['item_count'])
        self.assertEqual(2, payload['by_strategy']['real_snapshot']['item_count'])
        self.assertEqual(1, payload['by_fallback_reason']['fixture_default']['item_count'])
        manifest_md = Path(manifest_path).with_suffix('.md')
        self.assertTrue(manifest_md.exists())
        markdown = manifest_md.read_text(encoding='utf-8')
        self.assertIn('# 审核导出清单', markdown)
        self.assertIn('平台：zhihu', markdown)
        self.assertIn('关键词：Python, AI', markdown)
        self.assertIn('## 关键词汇总', markdown)
        self.assertIn('| Python | 1 | 0 | 0 |', markdown)
        self.assertIn('| AI | 1 | 1 | 1 |', markdown)
        self.assertIn('## 解析器汇总', markdown)
        self.assertIn('ZhihuSearchResultParser', markdown)
        self.assertIn('## 快照模式汇总', markdown)
        self.assertIn('real', markdown)
        self.assertIn('## 策略汇总', markdown)
        self.assertIn('real_snapshot', markdown)
        self.assertIn('## 回退原因汇总', markdown)
        self.assertIn('fixture_default', markdown)
        self.assertIn('## 条目列表', markdown)
        self.assertIn('alice', markdown)
        self.assertIn('## 错误列表', markdown)
        self.assertIn('none', markdown)

    def test_export_review_manifest_tracks_persona_summary(self):
        from src.utils.exporters import export_review_manifest

        items = [
            {'post_id': 'p1', 'author': 'alice', 'keyword': 'Python', 'json_path': 'a.json', 'markdown_path': 'a.md', 'fallback_used': False, 'parser_class': 'ZhihuSearchResultParser', 'snapshot_mode': 'real', 'strategy': 'real_snapshot', 'fallback_reason': '', 'persona': 'warm', 'persona_name': '小暖'},
            {'post_id': 'p2', 'author': 'bob', 'keyword': 'AI', 'json_path': 'b.json', 'markdown_path': 'b.md', 'fallback_used': True, 'parser_class': 'ZhihuSearchResultParser', 'snapshot_mode': 'real', 'strategy': 'real_snapshot', 'fallback_reason': 'fixture_default', 'persona': 'expert', 'persona_name': '专家助手'},
        ]
        manifest_path = export_review_manifest(items, output_dir=self.temp_dir, platform='zhihu', keyword='Python,AI', errors=[])
        payload = json.loads(Path(manifest_path).read_text(encoding='utf-8'))
        self.assertEqual(2, payload['stats']['persona_count'])
        self.assertEqual(2, payload['stats']['persona_name_count'])
        self.assertEqual(1, payload['by_persona']['warm']['item_count'])
        self.assertEqual(1, payload['by_persona_name']['小暖']['item_count'])
        markdown = Path(manifest_path).with_suffix('.md').read_text(encoding='utf-8')
        self.assertIn('## 人设汇总', markdown)
        self.assertIn('## 人设名称汇总', markdown)
        self.assertIn('小暖', markdown)

    def test_export_review_history_collects_manifests(self):
        from src.utils.exporters import export_review_history

        today = datetime.now().strftime('%Y%m%d')
        day_dir = self.temp_dir / today / 'zhihu'
        day_dir.mkdir(parents=True, exist_ok=True)
        manifest_payload = {
            'platform': 'zhihu',
            'keyword': 'Python,AI',
            'keywords': ['Python', 'AI'],
            'count': 2,
            'stats': {
                'json_file_count': 2,
                'markdown_file_count': 2,
                'unique_author_count': 2,
                'keyword_count': 2,
                'fallback_count': 1,
                'error_count': 1,
                'parser_class_count': 1,
                'snapshot_mode_count': 1,
                'strategy_count': 1,
                'fallback_reason_count': 1,
            },
            'by_keyword': {
                'Python': {'item_count': 1, 'fallback_count': 0, 'error_count': 0},
                'AI': {'item_count': 1, 'fallback_count': 1, 'error_count': 1},
            },
            'by_parser': {
                'ZhihuSearchResultParser': {'item_count': 2, 'fallback_count': 1, 'error_count': 1},
            },
            'by_snapshot_mode': {
                'real': {'item_count': 2, 'fallback_count': 1, 'error_count': 1},
            },
            'by_strategy': {
                'real_snapshot': {'item_count': 2, 'fallback_count': 1, 'error_count': 1},
            },
            'by_fallback_reason': {
                'fixture_default': {'item_count': 1, 'fallback_count': 1, 'error_count': 1},
            },
            'by_persona': {
                'warm': {'item_count': 2, 'fallback_count': 1, 'error_count': 1},
            },
            'by_persona_name': {
                '小暖': {'item_count': 2, 'fallback_count': 1, 'error_count': 1},
            },
            'items': [
                {'parser_class': 'ZhihuSearchResultParser', 'snapshot_mode': 'real', 'strategy': 'real_snapshot', 'fallback_reason': '', 'persona': 'warm', 'persona_name': '小暖'},
                {'parser_class': 'ZhihuSearchResultParser', 'snapshot_mode': 'real', 'strategy': 'real_snapshot', 'fallback_reason': 'fixture_default', 'persona': 'warm', 'persona_name': '小暖'},
            ],
            'errors': [{'keyword': 'AI', 'reason': 'none'}],
            'exported_at': '2026-03-31T12:00:00',
        }
        (day_dir / 'manifest.json').write_text(json.dumps(manifest_payload, ensure_ascii=False, indent=2), encoding='utf-8')

        history = export_review_history(self.temp_dir)
        self.assertTrue(Path(history['json_path']).exists())
        self.assertTrue(Path(history['markdown_path']).exists())

        payload = json.loads(Path(history['json_path']).read_text(encoding='utf-8'))
        self.assertEqual(1, payload['manifest_count'])
        self.assertEqual(2, payload['total_items'])
        self.assertEqual(1, payload['total_errors'])
        self.assertEqual(['zhihu'], payload['platforms'])
        self.assertEqual([today], payload['dates'])
        self.assertEqual(1, len(payload['entries']))
        self.assertIn('manifest.json', payload['entries'][0]['manifest_json'])
        self.assertEqual(1, payload['by_platform']['zhihu']['manifest_count'])
        self.assertEqual(2, payload['by_platform']['zhihu']['item_count'])
        self.assertEqual(1, payload['by_platform']['zhihu']['error_count'])
        self.assertEqual(1, payload['by_date'][today]['manifest_count'])
        self.assertEqual(2, payload['by_date'][today]['item_count'])
        self.assertEqual(1, payload['by_parser']['ZhihuSearchResultParser']['manifest_count'])
        self.assertEqual(2, payload['by_parser']['ZhihuSearchResultParser']['item_count'])
        self.assertEqual(1, payload['by_snapshot_mode']['real']['manifest_count'])
        self.assertEqual(1, payload['by_strategy']['real_snapshot']['manifest_count'])
        self.assertEqual(1, payload['by_fallback_reason']['fixture_default']['manifest_count'])
        self.assertEqual(1, payload['by_persona']['warm']['manifest_count'])

        markdown = Path(history['markdown_path']).read_text(encoding='utf-8')
        self.assertIn('# 审核导出历史', markdown)
        self.assertIn('## 平台汇总', markdown)
        self.assertIn('## 日期汇总', markdown)
        self.assertIn('## 解析器汇总', markdown)
        self.assertIn('## 快照模式汇总', markdown)
        self.assertIn('## 策略汇总', markdown)
        self.assertIn('## 回退原因汇总', markdown)
        self.assertIn('## 明细列表', markdown)
        self.assertIn(today, markdown)
        self.assertIn('zhihu', markdown)


    def test_export_review_history_can_filter_by_platform_and_date(self):
        from src.utils.exporters import export_review_history

        today = datetime.now().strftime('%Y%m%d')
        other_day = '20260330'
        zhihu_dir = self.temp_dir / today / 'zhihu'
        xhs_dir = self.temp_dir / other_day / 'xiaohongshu'
        zhihu_dir.mkdir(parents=True, exist_ok=True)
        xhs_dir.mkdir(parents=True, exist_ok=True)

        zhihu_manifest = {
            'platform': 'zhihu',
            'keywords': ['Python'],
            'count': 2,
            'stats': {'fallback_count': 0, 'error_count': 0},
            'exported_at': '2026-03-31T12:00:00',
        }
        xhs_manifest = {
            'platform': 'xiaohongshu',
            'keywords': ['digital'],
            'count': 3,
            'stats': {'fallback_count': 1, 'error_count': 1},
            'exported_at': '2026-03-30T12:00:00',
        }
        (zhihu_dir / 'manifest.json').write_text(json.dumps(zhihu_manifest, ensure_ascii=False, indent=2), encoding='utf-8')
        (xhs_dir / 'manifest.json').write_text(json.dumps(xhs_manifest, ensure_ascii=False, indent=2), encoding='utf-8')

        history = export_review_history(self.temp_dir, platform='zhihu', date=today)
        self.assertTrue(Path(history['json_path']).exists())
        self.assertIn('history-zhihu-' + today, Path(history['json_path']).stem)

        payload = json.loads(Path(history['json_path']).read_text(encoding='utf-8'))
        self.assertEqual(1, payload['manifest_count'])
        self.assertEqual(['zhihu'], payload['platforms'])
        self.assertEqual([today], payload['dates'])
        self.assertEqual(1, payload['by_platform']['zhihu']['manifest_count'])
        self.assertEqual(1, payload['by_date'][today]['manifest_count'])


    def test_export_review_history_sorts_latest_first_and_applies_limit(self):
        from src.utils.exporters import export_review_history

        fixtures = [
            ('20260329', 'zhihu', '2026-03-29T10:00:00', 1),
            ('20260331', 'zhihu', '2026-03-31T12:00:00', 2),
            ('20260330', 'xiaohongshu', '2026-03-30T11:00:00', 3),
        ]
        for day, platform, exported_at, count in fixtures:
            target = self.temp_dir / day / platform
            target.mkdir(parents=True, exist_ok=True)
            payload = {
                'platform': platform,
                'keywords': ['demo'],
                'count': count,
                'stats': {'fallback_count': 0, 'error_count': 0},
                'exported_at': exported_at,
            }
            (target / 'manifest.json').write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')

        history = export_review_history(self.temp_dir, limit=2)
        payload = json.loads(Path(history['json_path']).read_text(encoding='utf-8'))
        self.assertEqual(2, payload['manifest_count'])
        self.assertEqual('20260331', payload['entries'][0]['date'])
        self.assertEqual('20260330', payload['entries'][1]['date'])
        self.assertEqual(5, payload['total_items'])
        self.assertEqual(2, payload['filters']['limit'])


    def test_export_review_history_can_filter_by_keyword(self):
        from src.utils.exporters import export_review_history

        fixtures = [
            ('20260331', 'zhihu', ['Python', 'AI'], '2026-03-31T12:00:00', 2),
            ('20260330', 'xiaohongshu', ['digital'], '2026-03-30T11:00:00', 3),
        ]
        for day, platform, keywords, exported_at, count in fixtures:
            target = self.temp_dir / day / platform
            target.mkdir(parents=True, exist_ok=True)
            payload = {
                'platform': platform,
                'keywords': keywords,
                'count': count,
                'stats': {'fallback_count': 0, 'error_count': 0},
                'exported_at': exported_at,
            }
            (target / 'manifest.json').write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')

        history = export_review_history(self.temp_dir, keyword='Python')
        payload = json.loads(Path(history['json_path']).read_text(encoding='utf-8'))
        self.assertEqual(1, payload['manifest_count'])
        self.assertEqual(['zhihu'], payload['platforms'])
        self.assertEqual('20260331', payload['entries'][0]['date'])
        self.assertEqual('Python', payload['filters']['keyword'])
        self.assertIn('history-keyword-python', Path(history['json_path']).stem)


    def test_export_review_dashboard_writes_summary_files(self):
        from src.utils.exporters import export_review_dashboard

        day_dir = self.temp_dir / '20260331' / 'zhihu'
        day_dir.mkdir(parents=True, exist_ok=True)
        manifest_payload = {
            'platform': 'zhihu',
            'keyword': 'Python,AI',
            'keywords': ['Python', 'AI'],
            'count': 2,
            'stats': {
                'json_file_count': 2,
                'markdown_file_count': 2,
                'unique_author_count': 2,
                'keyword_count': 2,
                'fallback_count': 1,
                'error_count': 1,
                'parser_class_count': 1,
                'snapshot_mode_count': 1,
                'strategy_count': 1,
                'fallback_reason_count': 1,
            },
            'by_keyword': {
                'Python': {'item_count': 1, 'fallback_count': 0, 'error_count': 0},
                'AI': {'item_count': 1, 'fallback_count': 1, 'error_count': 1},
            },
            'by_parser': {
                'ZhihuSearchResultParser': {'item_count': 2, 'fallback_count': 1, 'error_count': 1},
            },
            'by_snapshot_mode': {
                'real': {'item_count': 2, 'fallback_count': 1, 'error_count': 1},
            },
            'by_strategy': {
                'real_snapshot': {'item_count': 2, 'fallback_count': 1, 'error_count': 1},
            },
            'by_fallback_reason': {
                'fixture_default': {'item_count': 1, 'fallback_count': 1, 'error_count': 1},
            },
            'by_persona': {
                'warm': {'item_count': 2, 'fallback_count': 1, 'error_count': 1},
            },
            'by_persona_name': {
                '\u5c0f\u6696': {'item_count': 2, 'fallback_count': 1, 'error_count': 1},
            },
            'items': [],
            'errors': [{'keyword': 'AI', 'reason': 'none'}],
            'exported_at': '2026-03-31T12:00:00',
        }
        (day_dir / 'manifest.json').write_text(json.dumps(manifest_payload, ensure_ascii=False, indent=2), encoding='utf-8')

        dashboard = export_review_dashboard(self.temp_dir)
        self.assertTrue(Path(dashboard['json_path']).exists())
        self.assertTrue(Path(dashboard['markdown_path']).exists())
        self.assertTrue(Path(dashboard['html_path']).exists())

        payload = json.loads(Path(dashboard['json_path']).read_text(encoding='utf-8'))
        self.assertEqual(1, payload['summary']['manifest_count'])
        self.assertEqual(2, payload['summary']['total_items'])
        self.assertEqual(2, payload['summary']['keyword_count'])
        self.assertEqual('Python', payload['top_keywords'][0]['name'])
        self.assertEqual('ZhihuSearchResultParser', payload['top_parsers'][0]['name'])
        self.assertEqual('warm', payload['top_personas'][0]['name'])
        self.assertEqual('fixture_default', payload['top_fallback_reasons'][0]['name'])

        markdown = Path(dashboard['markdown_path']).read_text(encoding='utf-8')
        self.assertIn('# 审核导出仪表盘', markdown)
        self.assertIn('## 概览', markdown)
        self.assertIn('## 高频关键词', markdown)
        self.assertIn('## 高频解析器', markdown)
        self.assertIn('## 高频回退原因', markdown)

        html = Path(dashboard['html_path']).read_text(encoding='utf-8')
        self.assertIn('<title>审核导出仪表盘</title>', html)
        self.assertIn('审核导出仪表盘', html)
        self.assertIn('高频关键词', html)
        self.assertIn('高频解析器', html)
