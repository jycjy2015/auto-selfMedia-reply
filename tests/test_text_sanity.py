import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEXT_SUFFIXES = {'.py', '.md', '.yaml', '.yml', '.txt', '.example'}
SKIP_PARTS = {'__pycache__', '.tmp', 'browser_data', 'logs'}
SKIP_FILES = {'test_text_sanity.py'}
COMMON_MOJIBAKE_MARKERS = {'浠诲', '閰嶇', '鍗犱綅', '寮€鍙', '鍒濆', '鍚姩', '鍏抽棴'}


class TextSanityTests(unittest.TestCase):
    def test_project_text_files_do_not_contain_bad_markers(self):
        bad_files = []
        for path in ROOT.rglob('*'):
            if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
                continue
            if path.name in SKIP_FILES:
                continue
            if any(part in SKIP_PARTS for part in path.parts):
                continue
            text = path.read_text(encoding='utf-8')
            has_known_mojibake = any(marker in text for marker in COMMON_MOJIBAKE_MARKERS)
            if '??' in text or '\x07' in text or has_known_mojibake:
                bad_files.append(str(path.relative_to(ROOT)))
        self.assertEqual([], bad_files, msg='Files still containing bad markers:\n' + '\n'.join(bad_files))
