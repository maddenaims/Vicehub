"""The in-app patch notes must stay short and link to the full release page (see RELEASING.md)."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class PatchNotesTests(unittest.TestCase):
    def test_newest_notes_are_short_and_link_to_details(self):
        version = (ROOT / 'VERSION').read_text(encoding='utf-8').strip()
        text = (ROOT / 'CHANGELOG.md').read_text(encoding='utf-8')
        first = text.split('\n## ')[1]
        heading, _, body = first.partition('\n')
        self.assertEqual(heading.strip(), version)
        lines = [line for line in body.splitlines() if line.strip()]
        bullets, link = lines[:-1], lines[-1]
        self.assertTrue(1 <= len(bullets) <= 5, bullets)
        for line in bullets:
            self.assertTrue(line.startswith('- ') and len(line) <= 82, line)
        self.assertEqual(link, f'More details: https://github.com/maddenaims/Vicehub/releases/tag/v{version}')
        self.assertTrue((ROOT / 'release-notes' / f'v{version}.md').is_file())


if __name__ == '__main__':
    unittest.main()
