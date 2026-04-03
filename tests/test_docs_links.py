import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
LINK_PATTERN = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


class MarkdownLinkTests(unittest.TestCase):
    def test_markdown_internal_links_exist(self):
        missing_links = []

        for md_file in ROOT.rglob("*.md"):
            text = md_file.read_text(encoding="utf-8")
            for target in LINK_PATTERN.findall(text):
                if target.startswith(("http://", "https://", "mailto:", "#")):
                    continue

                cleaned = target.split("#", 1)[0].split("?", 1)[0]
                if not cleaned:
                    continue

                target_path = (md_file.parent / cleaned).resolve()
                if not target_path.exists():
                    missing_links.append(f"{md_file.relative_to(ROOT)} -> {cleaned}")

        self.assertEqual([], missing_links, msg="\n".join(missing_links))
