import io
import json
import sys
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

import launcher_updates  # noqa: E402


class DummyHub:
    def __init__(self, root: Path):
        self.HOME = root / 'hub'
        self.DATA = self.HOME / 'data'
        (self.DATA / 'staging').mkdir(parents=True, exist_ok=True)
        self.LOCK = threading.RLock()
        self.state = {'profiles': [], 'events': [], 'conflicts': []}

    def event(self, msg):
        self.state['events'].insert(0, {'time': 'now', 'message': msg})

    def persist(self):
        pass


class LauncherUpdatesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.hub = DummyHub(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_parse_github_and_gitea_urls(self):
        gh = launcher_updates.parse_release_url('/'.join(['github.com', 'owner', 'vodka', 'releases']))
        self.assertEqual(gh['kind'], 'github')
        self.assertEqual((gh['owner'], gh['repo']), ('owner', 'vodka'))

        gt = launcher_updates.parse_release_url('/'.join(['git.gtahub.st', 'team', 'runner', 'releases', 'tag', 'v0.7.0']))
        self.assertEqual(gt['kind'], 'gitea')
        self.assertEqual(gt['host'], 'git.gtahub.st')
        self.assertEqual((gt['owner'], gt['repo'], gt['tag']), ('team', 'runner', 'v0.7.0'))

    def test_version_inference_and_matching(self):
        self.assertTrue(launcher_updates.versions_match('0.9.0', 'v0.9.0'))
        self.assertFalse(launcher_updates.versions_match('0.8.9', '0.9.0'))

        folder = self.root / 'LarpMoreBetter-0.7.0-hotfix2'
        folder.mkdir()
        exe = folder / 'larp.exe'
        exe.write_bytes(b'MZ')
        self.assertEqual(launcher_updates.infer_installed_version({'exe': str(exe)}), '0.7.0-hotfix2')

    def test_apply_update_unwraps_top_folder_and_preserves_saves(self):
        folder = self.root / 'Vodka-0.8.0'
        folder.mkdir()
        exe = folder / 'vodka.exe'
        exe.write_bytes(b'MZold')
        saves = folder / 'saves'
        saves.mkdir()
        (saves / 'slot1.sav').write_bytes(b'my-save')

        prof = {
            'id': 'p1',
            'name': 'VODKA',
            'exe': str(exe),
            'releaseUrl': '/'.join(['github.com', 'owner', 'vodka']),
            'installedVersion': '0.8.0',
            'includePrerelease': False,
        }
        self.hub.state['profiles'].append(prof)

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as zf:
            zf.writestr('Vodka-0.9.0/vodka.exe', b'MZnew090')
            zf.writestr('Vodka-0.9.0/bin/core.dll', b'MZcore')
        zip_bytes = buf.getvalue()

        class FakeResp:
            def __init__(self, data):
                self._bio = io.BytesIO(data)
            def read(self, n=-1):
                return self._bio.read(n)
            def __enter__(self):
                return self
            def __exit__(self, *a):
                return False

        fake_url = 'https' + '://localhost/vodka.zip'
        fake_releases = [{
            'tag': 'v0.9.0',
            'name': 'VODKA 0.9.0',
            'body': 'Fixed crashes and improved FPS.',
            'publishedAt': '2026-12-20T00:00:00Z',
            'prerelease': False,
            'htmlUrl': '',
            'assets': [],
            'zipAssets': [{'name': 'vodka-0.9.0-win64.zip', 'url': fake_url, 'size': len(zip_bytes), 'digest': '', 'isZip': True}],
            'defaultZip': {'name': 'vodka-0.9.0-win64.zip', 'url': fake_url, 'size': len(zip_bytes), 'digest': '', 'isZip': True},
        }]

        with mock.patch.object(launcher_updates, '_is_exe_running', return_value=False), \
             mock.patch.object(launcher_updates, 'fetch_releases', return_value=fake_releases), \
             mock.patch('urllib.request.urlopen', return_value=FakeResp(zip_bytes)):
            res = launcher_updates.apply_update(self.hub, 'p1')
            self.assertTrue(res['ok'])
            self.assertEqual(res['tag'], 'v0.9.0')
            self.assertEqual(res['extracted'], 2)
            self.assertEqual(exe.read_bytes(), b'MZnew090')
            self.assertEqual((folder / 'bin' / 'core.dll').read_bytes(), b'MZcore')
            self.assertEqual((saves / 'slot1.sav').read_bytes(), b'my-save')
            self.assertEqual(prof['installedVersion'], 'v0.9.0')
            self.assertFalse(prof['releaseStatus']['hasUpdate'])
            meta = json.loads((folder / '.vicehub-release.json').read_text(encoding='utf-8'))
            self.assertEqual(meta['tag'], 'v0.9.0')

    def test_mark_current_clears_update_flag(self):
        prof = {
            'id': 'p2',
            'name': 'Larp',
            'exe': str(self.root / 'larp.exe'),
            'releaseUrl': '/'.join(['git.gtahub.st', 'team', 'larp']),
            'releaseStatus': {'latestTag': 'v0.7.1', 'hasUpdate': True, 'installedVersion': '0.7.0'},
        }
        self.hub.state['profiles'].append(prof)
        st = launcher_updates.mark_current(self.hub, 'p2')
        self.assertFalse(st['hasUpdate'])
        self.assertEqual(prof['installedVersion'], 'v0.7.1')

    def test_clear_shader_cache_and_logs_preserve_saves_and_exe(self):
        folder = self.root / 'VodkaRunner'
        folder.mkdir()
        exe = folder / 'custom-runner.exe'
        exe.write_bytes(b'MZexe')
        saves = folder / 'saves'
        saves.mkdir()
        (saves / 'slot1.sav').write_bytes(b'save-data')

        cache_dir = folder / 'cache'
        (cache_dir / 'sub').mkdir(parents=True)
        (cache_dir / 'pipeline.bin').write_bytes(b'x' * 2048)
        (cache_dir / 'sub' / 'shader.dxil').write_bytes(b'y' * 1024)

        logs_dir = folder / 'logs'
        logs_dir.mkdir()
        (logs_dir / 'runner.log').write_text('log line', encoding='utf-8')
        (logs_dir / 'trace.txt').write_text('trace', encoding='utf-8')

        prof = {'id': 'p3', 'name': 'Custom', 'exe': str(exe)}
        self.hub.state['profiles'].append(prof)

        with mock.patch.object(launcher_updates, '_is_exe_running', return_value=False):
            c_res = launcher_updates.clear_shader_cache(self.hub, 'p3')
            self.assertTrue(c_res['ok'])
            self.assertEqual(c_res['files'], 2)
            self.assertEqual(c_res['bytes'], 3072)
            self.assertEqual(list(cache_dir.iterdir()), [])
            self.assertEqual(exe.read_bytes(), b'MZexe')
            self.assertEqual((saves / 'slot1.sav').read_bytes(), b'save-data')

            l_res = launcher_updates.clear_logs(self.hub, 'p3')
            self.assertTrue(l_res['ok'])
            self.assertEqual(l_res['files'], 2)
            self.assertEqual(list(logs_dir.iterdir()), [])

    def test_pick_zip_prefers_launcher_name_over_sidecar_tool(self):
        assets = [
            {'name': 'virage-v0.7.3.post1-source.zip', 'url': 'u1', 'size': 10716139, 'isZip': True},
            {'name': 'virage-v0.7.3.post1-win-x64.zip', 'url': 'u2', 'size': 6457553, 'isZip': True},
            {'name': 'vodka-win64.zip', 'url': 'u3', 'size': 26320551, 'isZip': True},
        ]
        hints = launcher_updates._extract_hints('vodka', 'VODKA', 'vodka-launcher')
        picked = launcher_updates._pick_zip_asset(assets, hints=hints)
        self.assertEqual(picked['name'], 'vodka-win64.zip')

    def test_apply_update_rejects_zip_missing_launcher_exe(self):
        folder = self.root / 'VODKA'
        folder.mkdir()
        exe = folder / 'vodka-launcher.exe'
        exe.write_bytes(b'MZrc2')

        prof = {
            'id': 'p4',
            'name': 'VODKA',
            'exe': str(exe),
            'releaseUrl': '/'.join(['git.gtahub.st', 'skuza', 'vodka']),
            'installedVersion': 'v0.9.0-rc.2',
            'includePrerelease': True,
        }
        self.hub.state['profiles'].append(prof)

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as zf:
            zf.writestr('virage/virage.exe', b'MZtool')
        zip_bytes = buf.getvalue()

        class FakeResp:
            def __init__(self, data):
                self._bio = io.BytesIO(data)
            def read(self, n=-1):
                return self._bio.read(n)
            def __enter__(self):
                return self
            def __exit__(self, *a):
                return False

        fake_url = 'https' + '://localhost/virage.zip'
        fake_releases = [{
            'tag': 'v0.9.0-rc.4',
            'name': 'VODKA v0.9.0-rc.4',
            'body': 'Notes',
            'publishedAt': '2026-12-21T09:47:13Z',
            'prerelease': True,
            'htmlUrl': '',
            'assets': [],
            'zipAssets': [{'name': 'virage-v0.7.3.post1-win-x64.zip', 'url': fake_url, 'size': len(zip_bytes), 'digest': '', 'isZip': True}],
            'defaultZip': {'name': 'virage-v0.7.3.post1-win-x64.zip', 'url': fake_url, 'size': len(zip_bytes), 'digest': '', 'isZip': True},
        }]

        with mock.patch.object(launcher_updates, '_is_exe_running', return_value=False), \
             mock.patch.object(launcher_updates, 'fetch_releases', return_value=fake_releases), \
             mock.patch('urllib.request.urlopen', return_value=FakeResp(zip_bytes)):
            with self.assertRaisesRegex(ValueError, 'does not contain vodka-launcher.exe'):
                launcher_updates.apply_update(self.hub, 'p4')
            self.assertEqual(exe.read_bytes(), b'MZrc2')
            self.assertEqual(prof['installedVersion'], 'v0.9.0-rc.2')


if __name__ == '__main__':
    unittest.main()
