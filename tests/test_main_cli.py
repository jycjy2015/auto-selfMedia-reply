import json
import os
import shutil
import subprocess
import sys
import unittest
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


class MainCliTests(unittest.TestCase):
    def setUp(self):
        self.outputs_dir = ROOT / 'tests' / '.tmp' / 'main-cli-outputs'
        self.outputs_dir.mkdir(parents=True, exist_ok=True)
        self.config_dir = ROOT / 'tests' / '.tmp' / 'main-cli-config'
        self.config_dir.mkdir(parents=True, exist_ok=True)
        (self.config_dir / 'settings.yaml').write_text('global:\n  dry_run: true\nbrowser:\n  session_mode: "fake"\n', encoding='utf-8')
        (self.config_dir / 'keywords.yaml').write_text(
            'keywords:\n'
            '  - platform: zhihu\n'
            '    categories:\n'
            '      - name: "AI"\n'
            '        enabled: true\n'
            '        words: ["Python", "AI"]\n',
            encoding='utf-8'
        )

    def tearDown(self):
        shutil.rmtree(self.outputs_dir, ignore_errors=True)
        shutil.rmtree(self.config_dir, ignore_errors=True)

    def _run(self, *args, use_temp_config=False):
        env = {**os.environ, 'PYTHONIOENCODING': 'utf-8', 'OUTPUT_DIR': str(self.outputs_dir)}
        if use_temp_config:
            env['CONFIG_DIR'] = str(self.config_dir)
        return subprocess.run(
            [sys.executable, 'main.py', *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            env=env,
        )

    def test_manual_login_command_runs(self):
        result = self._run('manual-login', 'zhihu')
        self.assertEqual(0, result.returncode, msg=f"stdout:\n{result.stdout}\n\nstderr:\n{result.stderr}")
        self.assertIn('人工登录接管已就绪', result.stdout)
        self.assertIn('会话状态已导出', result.stdout)

    def test_doctor_command_reports_project_status(self):
        result = self._run('doctor')
        self.assertEqual(0, result.returncode, msg=f"stdout:\n{result.stdout}\n\nstderr:\n{result.stderr}")
        self.assertIn('项目自检报告', result.stdout)
        self.assertIn('Dry run：True', result.stdout)
        self.assertIn('浏览器实际模式：fake', result.stdout)
        self.assertIn('AI 提供方：mock', result.stdout)
        self.assertIn('输出目录：', result.stdout)

    def test_doctor_command_supports_temp_config_keyword_summary(self):
        result = self._run('doctor', use_temp_config=True)
        self.assertEqual(0, result.returncode, msg=f"stdout:\n{result.stdout}\n\nstderr:\n{result.stderr}")
        self.assertIn('配置目录：', result.stdout)
        self.assertIn('settings.yaml：已存在', result.stdout)
        self.assertIn('keywords.yaml：已存在', result.stdout)
        self.assertIn('已启用关键词 [zhihu]：2', result.stdout)

    def test_doctor_command_can_export_json_and_markdown(self):
        custom_dir = self.outputs_dir / 'doctor-export'
        result = self._run('doctor', '--json', '--md', '--output-dir', str(custom_dir), use_temp_config=True)
        self.assertEqual(0, result.returncode, msg=f"stdout:\n{result.stdout}\n\nstderr:\n{result.stderr}")
        self.assertIn('自检 JSON：', result.stdout)
        self.assertIn('自检 Markdown：', result.stdout)
        doctor_json = custom_dir / 'doctor.json'
        doctor_md = custom_dir / 'doctor.md'
        self.assertTrue(doctor_json.exists())
        self.assertTrue(doctor_md.exists())
        payload = json.loads(doctor_json.read_text(encoding='utf-8'))
        self.assertIn('validation', payload)
        self.assertEqual('fake', payload['browser']['effective_mode'])
        self.assertEqual('mock', payload['ai']['provider'])
        markdown = doctor_md.read_text(encoding='utf-8')
        self.assertIn('# 项目自检报告', markdown)
        self.assertIn('## 校验结果', markdown)

    def test_doctor_command_can_export_html(self):
        custom_dir = self.outputs_dir / 'doctor-html-export'
        result = self._run('doctor', '--html', '--output-dir', str(custom_dir), use_temp_config=True)
        self.assertEqual(0, result.returncode, msg=f"stdout:\n{result.stdout}\n\nstderr:\n{result.stderr}")
        self.assertIn('自检 HTML：', result.stdout)
        doctor_html = custom_dir / 'doctor.html'
        self.assertTrue(doctor_html.exists())
        html = doctor_html.read_text(encoding='utf-8')
        self.assertIn('<title>项目自检报告</title>', html)
        self.assertIn('项目自检报告', html)
        self.assertIn('校验结果', html)
        self.assertIn('浏览器', html)

    def test_doctor_command_reports_validation_summary(self):
        result = self._run('doctor', use_temp_config=True)
        self.assertEqual(0, result.returncode, msg=f"stdout:\n{result.stdout}\n\nstderr:\n{result.stderr}")
        self.assertIn('校验警告数：', result.stdout)
        self.assertIn('校验错误数：', result.stdout)

    def test_doctor_command_reports_persona_status(self):
        (self.config_dir / 'settings.yaml').write_text(
            """global:
  dry_run: true
browser:
  session_mode: "fake"
ai:
  provider: "mock"
  persona: "default"
  persona_dir: "./config/personas"
""",
            encoding='utf-8',
        )
        result = self._run('doctor', use_temp_config=True)
        self.assertEqual(0, result.returncode, msg=f"stdout:\n{result.stdout}\n\nstderr:\n{result.stderr}")
        self.assertIn('AI 人设：default', result.stdout)
        self.assertIn('AI 人设名称：普通用户', result.stdout)
    def test_review_draft_command_exports_files(self):
        custom_dir = self.outputs_dir / 'single-custom'
        result = self._run('review-draft', 'zhihu', 'Python', '--persona', 'expert', '--output-dir', str(custom_dir), '--limit', '1')
        self.assertEqual(0, result.returncode, msg=f"stdout:\n{result.stdout}\n\nstderr:\n{result.stderr}")
        self.assertIn('回复审核草稿已导出', result.stdout)
        exported_json = list(custom_dir.rglob('*.json'))
        exported_md = list(custom_dir.rglob('*.md'))
        self.assertTrue(exported_json)
        self.assertTrue(exported_md)
        payload = json.loads(exported_json[0].read_text(encoding='utf-8'))
        self.assertIn('parse_meta', payload)
        self.assertIn('review_meta', payload)
        self.assertIn('manual_notes_template', payload)
        self.assertIn('expert', payload['suggested_reply'])
        self.assertEqual('expert', payload['review_meta']['persona'])
        self.assertIn('persona_name', payload['review_meta'])
        today = datetime.now().strftime('%Y%m%d')
        self.assertIn(f"{today}/zhihu", exported_json[0].as_posix())
        self.assertIn('python', exported_json[0].stem)

    def test_review_draft_batch_command_exports_multiple_files_and_manifest(self):
        custom_dir = self.outputs_dir / 'batch-custom'
        result = self._run('review-draft-batch', 'zhihu', 'Python', '--limit', '2', '--persona', 'expert', '--output-dir', str(custom_dir))
        self.assertEqual(0, result.returncode, msg=f"stdout:\n{result.stdout}\n\nstderr:\n{result.stderr}")
        self.assertIn('批量回复审核草稿已导出', result.stdout)
        exported_json = [path for path in custom_dir.rglob('*.json') if path.name not in {'manifest.json', 'history.json', 'dashboard.json'}]
        exported_md = [path for path in custom_dir.rglob('*.md') if path.name not in {'manifest.md', 'history.md', 'dashboard.md'}]
        manifest = next(custom_dir.rglob('manifest.json'))
        self.assertEqual(2, len(exported_json))
        self.assertEqual(2, len(exported_md))
        self.assertTrue(manifest.exists())
        self.assertTrue(manifest.with_suffix('.md').exists())
        history_json = custom_dir / 'history.json'
        history_md = custom_dir / 'history.md'
        dashboard_json = custom_dir / 'dashboard.json'
        dashboard_md = custom_dir / 'dashboard.md'
        dashboard_html = custom_dir / 'dashboard.html'
        self.assertTrue(history_json.exists())
        self.assertTrue(history_md.exists())
        self.assertTrue(dashboard_json.exists())
        self.assertTrue(dashboard_md.exists())
        self.assertTrue(dashboard_html.exists())
        manifest_payload = json.loads(manifest.read_text(encoding='utf-8'))
        self.assertEqual(2, manifest_payload['count'])
        self.assertEqual('zhihu', manifest_payload['platform'])
        self.assertEqual(2, manifest_payload['stats']['json_file_count'])
        self.assertEqual(2, manifest_payload['stats']['markdown_file_count'])
        self.assertGreaterEqual(manifest_payload['stats']['parser_class_count'], 1)
        self.assertGreaterEqual(manifest_payload['stats']['fallback_reason_count'], 0)
        self.assertIn('Python', manifest_payload['by_keyword'])
        self.assertTrue(manifest_payload['by_parser'])
        self.assertTrue(manifest_payload['by_snapshot_mode'])
        self.assertTrue(manifest_payload['by_strategy'])
        self.assertIn('by_fallback_reason', manifest_payload)

    def test_review_draft_batch_supports_multiple_keywords(self):
        custom_dir = self.outputs_dir / 'batch-multi'
        result = self._run('review-draft-batch', 'zhihu', '--keywords', 'Python,AI', '--limit', '1', '--output-dir', str(custom_dir))
        self.assertEqual(0, result.returncode, msg=f"stdout:\n{result.stdout}\n\nstderr:\n{result.stderr}")
        self.assertIn('批量回复审核草稿已导出', result.stdout)
        manifest = next(custom_dir.rglob('manifest.json'))
        manifest_payload = json.loads(manifest.read_text(encoding='utf-8'))
        self.assertEqual(2, manifest_payload['stats']['keyword_count'])
        self.assertIn('Python', manifest_payload['keywords'])
        self.assertIn('AI', manifest_payload['keywords'])
        self.assertIn('Python', manifest_payload['by_keyword'])
        self.assertIn('AI', manifest_payload['by_keyword'])

    def test_parser_sample_command_runs_platform_samples(self):
        result = self._run('parser-sample', 'zhihu')
        self.assertEqual(0, result.returncode, msg=f"stdout:\n{result.stdout}\n\nstderr:\n{result.stderr}")
        self.assertIn('Parser 调试样例执行完成', result.stdout)
        self.assertIn('zhihu-real-basic', result.stdout)
        self.assertIn('zhihu-next-data', result.stdout)

    def test_parser_sample_command_can_export_json_and_markdown(self):
        custom_dir = self.outputs_dir / 'parser-sample-export'
        result = self._run('parser-sample', 'zhihu', '--json', '--md', '--output-dir', str(custom_dir))
        self.assertEqual(0, result.returncode, msg=f"stdout:\n{result.stdout}\n\nstderr:\n{result.stderr}")
        self.assertIn('Parser 调试样例 JSON：', result.stdout)
        self.assertIn('Parser 调试样例 Markdown：', result.stdout)
        exported_json = custom_dir / 'parser-samples-zhihu.json'
        exported_md = custom_dir / 'parser-samples-zhihu.md'
        self.assertTrue(exported_json.exists())
        self.assertTrue(exported_md.exists())
        payload = json.loads(exported_json.read_text(encoding='utf-8'))
        self.assertEqual('zhihu', payload['platform'])
        self.assertGreaterEqual(payload['summary']['sample_count'], 1)

    def test_parser_sample_command_supports_tag_filter_and_html_export(self):
        custom_dir = self.outputs_dir / 'parser-sample-html'
        result = self._run('parser-sample', 'zhihu', '--tag', 'fallback', '--html', '--output-dir', str(custom_dir))
        self.assertEqual(0, result.returncode, msg=f"stdout:\n{result.stdout}\n\nstderr:\n{result.stderr}")
        self.assertIn('Parser 调试样例 HTML：', result.stdout)
        self.assertIn('zhihu-fallback-no-json', result.stdout)
        self.assertNotIn('zhihu-next-data', result.stdout)
        exported_html = custom_dir / 'parser-samples-zhihu-tag-fallback.html'
        self.assertTrue(exported_html.exists())
        html = exported_html.read_text(encoding='utf-8')
        self.assertIn('zhihu-fallback-no-json', html)
        self.assertNotIn('zhihu-next-data', html)
        exported_html = custom_dir / 'parser-samples-zhihu-tag-fallback.html'
        self.assertTrue(exported_html.exists())
        html = exported_html.read_text(encoding='utf-8')
        self.assertIn('zhihu-fallback-no-json', html)
        self.assertNotIn('zhihu-next-data', html)

    def test_snapshot_debug_command_exports_readonly_bundle(self):
        custom_dir = self.outputs_dir / 'snapshot-debug-custom'
        result = self._run('snapshot-debug', 'zhihu', 'Python', '--limit', '2', '--output-dir', str(custom_dir))
        self.assertEqual(0, result.returncode, msg=f"stdout:\n{result.stdout}\n\nstderr:\n{result.stderr}")
        self.assertIn('只读快照调试包已导出', result.stdout)
        self.assertIn('命中帖子数：2', result.stdout)

        today = datetime.now().strftime('%Y%m%d')
        bundle_dir = custom_dir / today / 'zhihu' / 'snapshot-debug-python'
        self.assertTrue(bundle_dir.exists())
        self.assertTrue((bundle_dir / 'snapshot.html').exists())
        self.assertTrue((bundle_dir / 'parse_meta.json').exists())
        self.assertTrue((bundle_dir / 'posts.json').exists())
        self.assertTrue((bundle_dir / 'summary.md').exists())

        parse_payload = json.loads((bundle_dir / 'parse_meta.json').read_text(encoding='utf-8'))
        self.assertIn('parser_class', parse_payload)
        posts_payload = json.loads((bundle_dir / 'posts.json').read_text(encoding='utf-8'))
        self.assertEqual(2, len(posts_payload))
        summary = (bundle_dir / 'summary.md').read_text(encoding='utf-8')
        self.assertIn('# 只读快照调试包', summary)
        self.assertIn('关键词：Python', summary)

    def test_review_draft_batch_can_load_keywords_from_config(self):
        custom_dir = self.outputs_dir / 'batch-config'
        result = self._run('review-draft-batch', 'zhihu', '--from-config', '--limit', '1', '--output-dir', str(custom_dir), use_temp_config=True)
        self.assertEqual(0, result.returncode, msg=f"stdout:\n{result.stdout}\n\nstderr:\n{result.stderr}")
        self.assertIn('批量回复审核草稿已导出', result.stdout)
        manifest = next(custom_dir.rglob('manifest.json'))
        manifest_payload = json.loads(manifest.read_text(encoding='utf-8'))
        self.assertIn('Python', manifest_payload['keywords'])
        self.assertIn('AI', manifest_payload['keywords'])



    def test_review_history_command_rebuilds_history_index(self):
        custom_dir = self.outputs_dir / 'history-custom'
        batch_result = self._run('review-draft-batch', 'zhihu', '--keywords', 'Python,AI', '--limit', '1', '--output-dir', str(custom_dir))
        self.assertEqual(0, batch_result.returncode, msg=f"stdout:\n{batch_result.stdout}\n\nstderr:\n{batch_result.stderr}")

        history_json = custom_dir / 'history.json'
        history_md = custom_dir / 'history.md'
        if history_json.exists():
            history_json.unlink()
        if history_md.exists():
            history_md.unlink()

        result = self._run('review-history', '--output-dir', str(custom_dir))
        self.assertEqual(0, result.returncode, msg=f"stdout:\n{result.stdout}\n\nstderr:\n{result.stderr}")
        self.assertIn('审核导出历史索引已重建', result.stdout)
        self.assertTrue(history_json.exists())
        self.assertTrue(history_md.exists())
        payload = json.loads(history_json.read_text(encoding='utf-8'))
        self.assertIn('zhihu', payload['by_platform'])
        self.assertGreaterEqual(payload['by_platform']['zhihu']['manifest_count'], 1)


    def test_review_history_command_supports_platform_filter(self):
        custom_dir = self.outputs_dir / 'history-filter-custom'
        batch_result = self._run('review-draft-batch', 'zhihu', '--keywords', 'Python,AI', '--limit', '1', '--output-dir', str(custom_dir))
        self.assertEqual(0, batch_result.returncode, msg=f"stdout:\n{batch_result.stdout}\n\nstderr:\n{batch_result.stderr}")

        extra_dir = custom_dir / '20260330' / 'xiaohongshu'
        extra_dir.mkdir(parents=True, exist_ok=True)
        extra_manifest = {
            'platform': 'xiaohongshu',
            'keywords': ['digital'],
            'count': 3,
            'stats': {'fallback_count': 1, 'error_count': 1},
            'exported_at': '2026-03-30T12:00:00',
        }
        (extra_dir / 'manifest.json').write_text(json.dumps(extra_manifest, ensure_ascii=False, indent=2), encoding='utf-8')

        result = self._run('review-history', '--output-dir', str(custom_dir), '--platform', 'zhihu')
        self.assertEqual(0, result.returncode, msg=f"stdout:\n{result.stdout}\n\nstderr:\n{result.stderr}")
        self.assertIn("平台列表：['zhihu']", result.stdout)
        history_json = custom_dir / 'history-zhihu.json'
        self.assertTrue(history_json.exists())
        payload = json.loads(history_json.read_text(encoding='utf-8'))
        self.assertEqual(['zhihu'], payload['platforms'])
        self.assertEqual(1, payload['manifest_count'])


    def test_review_history_command_supports_limit(self):
        custom_dir = self.outputs_dir / 'history-limit-custom'

        first = self._run('review-draft-batch', 'zhihu', '--keywords', 'Python', '--limit', '1', '--output-dir', str(custom_dir))
        self.assertEqual(0, first.returncode, msg=f"stdout:\n{first.stdout}\n\nstderr:\n{first.stderr}")

        extra_old = custom_dir / '20260330' / 'xiaohongshu'
        extra_old.mkdir(parents=True, exist_ok=True)
        old_manifest = {
            'platform': 'xiaohongshu',
            'keywords': ['digital'],
            'count': 3,
            'stats': {'fallback_count': 1, 'error_count': 1},
            'exported_at': '2026-03-30T12:00:00',
        }
        (extra_old / 'manifest.json').write_text(json.dumps(old_manifest, ensure_ascii=False, indent=2), encoding='utf-8')

        extra_new = custom_dir / '20260401' / 'zhihu'
        extra_new.mkdir(parents=True, exist_ok=True)
        new_manifest = {
            'platform': 'zhihu',
            'keywords': ['AI'],
            'count': 5,
            'stats': {'fallback_count': 0, 'error_count': 0},
            'exported_at': '2026-04-01T12:00:00',
        }
        (extra_new / 'manifest.json').write_text(json.dumps(new_manifest, ensure_ascii=False, indent=2), encoding='utf-8')

        result = self._run('review-history', '--output-dir', str(custom_dir), '--limit', '1')
        self.assertEqual(0, result.returncode, msg=f"stdout:\n{result.stdout}\n\nstderr:\n{result.stderr}")
        self.assertIn('清单数量：1', result.stdout)
        history_json = custom_dir / 'history-limit-1.json'
        self.assertTrue(history_json.exists())
        payload = json.loads(history_json.read_text(encoding='utf-8'))
        self.assertEqual(1, payload['manifest_count'])
        expected_latest_date = max(datetime.now().strftime('%Y%m%d'), '20260401')
        self.assertEqual(expected_latest_date, payload['entries'][0]['date'])
        self.assertEqual(1, payload['filters']['limit'])


    def test_review_history_command_supports_keyword_filter(self):
        custom_dir = self.outputs_dir / 'history-keyword-custom'
        batch_result = self._run('review-draft-batch', 'zhihu', '--keywords', 'Python,AI', '--limit', '1', '--output-dir', str(custom_dir))
        self.assertEqual(0, batch_result.returncode, msg=f"stdout:\n{batch_result.stdout}\n\nstderr:\n{batch_result.stderr}")

        extra_dir = custom_dir / '20260330' / 'xiaohongshu'
        extra_dir.mkdir(parents=True, exist_ok=True)
        extra_manifest = {
            'platform': 'xiaohongshu',
            'keywords': ['digital'],
            'count': 3,
            'stats': {'fallback_count': 1, 'error_count': 1},
            'exported_at': '2026-03-30T12:00:00',
        }
        (extra_dir / 'manifest.json').write_text(json.dumps(extra_manifest, ensure_ascii=False, indent=2), encoding='utf-8')

        result = self._run('review-history', '--output-dir', str(custom_dir), '--keyword', 'Python')
        self.assertEqual(0, result.returncode, msg=f"stdout:\n{result.stdout}\n\nstderr:\n{result.stderr}")
        self.assertIn('关键词筛选：Python', result.stdout)
        history_json = custom_dir / 'history-keyword-python.json'
        self.assertTrue(history_json.exists())
        payload = json.loads(history_json.read_text(encoding='utf-8'))
        self.assertEqual('Python', payload['filters']['keyword'])
        self.assertEqual(['zhihu'], payload['platforms'])
        self.assertEqual(1, payload['manifest_count'])


    def test_review_dashboard_command_rebuilds_dashboard(self):
        custom_dir = self.outputs_dir / 'dashboard-custom'
        batch_result = self._run('review-draft-batch', 'zhihu', '--keywords', 'Python,AI', '--limit', '1', '--output-dir', str(custom_dir))
        self.assertEqual(0, batch_result.returncode, msg=f"stdout:\n{batch_result.stdout}\n\nstderr:\n{batch_result.stderr}")

        dashboard_json = custom_dir / 'dashboard.json'
        dashboard_md = custom_dir / 'dashboard.md'
        dashboard_html = custom_dir / 'dashboard.html'
        if dashboard_json.exists():
            dashboard_json.unlink()
        if dashboard_md.exists():
            dashboard_md.unlink()
        if dashboard_html.exists():
            dashboard_html.unlink()

        result = self._run('review-dashboard', '--output-dir', str(custom_dir))
        self.assertEqual(0, result.returncode, msg=f"stdout:\n{result.stdout}\n\nstderr:\n{result.stderr}")
        self.assertIn('审核导出仪表盘已重建', result.stdout)
        self.assertTrue(dashboard_json.exists())
        self.assertTrue(dashboard_md.exists())
        self.assertTrue(dashboard_html.exists())
        payload = json.loads(dashboard_json.read_text(encoding='utf-8'))
        self.assertIn('summary', payload)
        self.assertIn('top_keywords', payload)
        self.assertGreaterEqual(payload['summary']['manifest_count'], 1)
