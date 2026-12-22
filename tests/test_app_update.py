"""Tests for Vicehub's own updates. No network and no installer is started."""
import importlib.util, io, json, sys, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('hub_update', ROOT / 'server.py')
hub = importlib.util.module_from_spec(spec); sys.modules['hub_update'] = hub; spec.loader.exec_module(hub)
up = hub.app_update


class UpdateTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.root = Path(t.name)
        hub.DATA = self.root / 'data'; hub.DATA.mkdir(); hub.CONFIG = hub.DATA / 'state.json'; hub.state = hub.initial()
        (self.root / 'VERSION').write_text('1.9.0\n'); (self.root / 'python-path.txt').write_text('x')
        self.tags = ['v1.9.0', 'v1.10.0', 'v2.0.0-beta', 'notes']
        self.started = []
        for target, name, value in ((up, 'HOME', self.root), (up.mm, 'fetch', lambda url: json.dumps([{'name': t} for t in self.tags]).encode()),
                                    (up.mm, 'download', self.download), (up.subprocess, 'Popen', lambda *a, **k: self.started.append(a[0]))):
            p = patch.object(target, name, value); p.start(); self.addCleanup(p.stop)
        self.files = {n: 'x' for n in up.NEEDED}; self.files['VERSION'] = '1.10.0\n'

    def download(self, url, folder, limit):
        self.url = url; path = Path(folder) / 'a.partial'
        with zipfile.ZipFile(path, 'w') as z:
            for k, v in self.files.items(): z.writestr('Vicehub-1.10.0/' + k, v)
        return path

    def test_newest_plain_version_wins(self):
        v = up.view(hub); self.assertEqual((v['version'], v['latest'], v['available']), ('1.9.0', '1.10.0', True))
        self.tags = ['v1.8.0']; self.assertTrue(up.view(hub)['available'])  # cached
        self.assertFalse(up.view(hub, force=True)['available'])

    def test_install_hands_over_to_new_installer(self):
        self.assertEqual(up.install(hub), '1.10.0'); cmd = self.started[0]
        self.assertTrue(self.url.endswith('/maddenaims/Vicehub/zip/refs/tags/v1.10.0')); self.assertIn('-Update', cmd)
        self.assertTrue(Path(cmd[cmd.index('-File') + 1]).is_file()); self.assertEqual(cmd[cmd.index('-InstallDir') + 1], str(self.root))

    def test_skip_mistagged_release(self):
        self.tags = ['v2.6.3', 'v2.7.0']
        self.assertEqual(up.latest(), '2.6.3')
        self.tags.append('v2.7.1')
        self.assertEqual(up.latest(), '2.7.1')

    def test_bad_downloads_are_refused(self):
        for change in ({'VERSION': '1.0.0'}, {'install.ps1': None}, {'../../evil.py': 'x'}):
            files = dict(self.files, **change); self.files, keep = {k: v for k, v in files.items() if v is not None}, self.files
            with self.assertRaises(ValueError): up.install(hub)
            self.files = keep
        self.assertEqual(self.started, [])

    def test_refuses_dev_copy_and_current_version(self):
        (self.root / '.git').mkdir()
        with self.assertRaisesRegex(ValueError, 'development'): up.install(hub)
        (self.root / '.git').rmdir(); self.tags = ['v1.9.0']
        with self.assertRaisesRegex(ValueError, 'up to date'): up.install(hub)

    def test_every_app_file_is_installed(self):
        script = (ROOT / 'install.ps1').read_text(encoding='utf-8'); gone = (ROOT / 'uninstall.ps1').read_text(encoding='utf-8')
        for f in [*ROOT.glob('*.py'), *ROOT.glob('*.js'), ROOT / 'VERSION']:
            if f.name.startswith('test_'):
                self.assertNotIn("'" + f.name + "'", script)
                continue
            self.assertIn("'" + f.name + "'", script); self.assertIn("'" + f.name + "'", gone)

    def test_standalone_bundled_python_can_self_update(self):
        (self.root / 'python-path.txt').unlink()
        self.assertTrue(up.blocked())
        (self.root / 'python').mkdir()
        (self.root / 'python' / 'python.exe').write_text('py')
        self.assertEqual(up.blocked(), '')


if __name__ == '__main__': unittest.main()
