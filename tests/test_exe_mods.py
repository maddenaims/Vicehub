"""Tests for EXE-based mod installers/updaters (import, GitHub releases, tracked runs, share folder)."""
import hashlib, importlib.util, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE if (HERE / 'server.py').exists() else HERE.parent
spec = importlib.util.spec_from_file_location('hub_exe_mods', ROOT / 'server.py')
hub = importlib.util.module_from_spec(spec); sys.modules['hub_exe_mods'] = hub; spec.loader.exec_module(hub)
gm, mm = hub.github_mods, hub.mod_manager

GH_BASE = 'https://' + 'github.com/'
SITE_BASE = 'https://' + 'gta6-mods.fr/'


def fake_exe(tag=b'v1'):
    return b'MZ' + b'\x90' * 126 + tag


class FakeProc:
    def __init__(self, pid=4321, code=0):
        self.pid = pid
        self._code = code
        self.exited = False

    def poll(self):
        return self._code if self.exited else None


class ExeModTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.root = Path(t.name).resolve()
        hub.DATA = self.root / 'data'; hub.DATA.mkdir()
        hub.CONFIG = hub.DATA / 'state.json'; hub.LIB = hub.DATA / 'mods'; hub.LIB.mkdir()
        hub.state = dict(profiles=[], events=[], conflicts=[])
        mm._installer_sessions.clear()
        self.releases, self.blobs = [], {}

        def api(path, host='github.com'):
            self.assertEqual(host,'github.com')
            if 'releases' in path: return self.releases
            if '/commits/' in path: return {'sha': 'a' * 40, 'commit': {'committer': {'date': '2026-01-01T00:00:00Z'}}}
            return {'default_branch': 'main'}

        def download(url, folder, limit=0, zip_only=True, allow_exe=False):
            p = Path(folder) / 'dl.partial'; p.write_bytes(self.blobs[url]); return p

        for target, name, fake in ((gm, 'api', api), (mm, 'download', download)):
            x = patch.object(target, name, fake); x.start(); self.addCleanup(x.stop)

    def profile(self, name):
        mods = self.root / name / 'mods'; mods.mkdir(parents=True)
        exe = self.root / name / 'launcher.exe'; exe.write_bytes(fake_exe(b'launcher'))
        p = dict(id=name, name=name, exe=str(exe), mods=str(mods), saves='', sync=False, baseline={})
        hub.state['profiles'].append(p)
        return mods

    def release(self, tag, files, day):
        assets = []
        for name, blob in files.items():
            url = f'{GH_BASE}o/homestead/releases/download/{tag}/{name}'
            self.blobs[url] = blob
            assets.append(dict(id=len(self.blobs) + 100 * day, name=name, size=len(blob),
                               browser_download_url=url, digest='sha256:' + hashlib.sha256(blob).hexdigest()))
        self.releases.append(dict(tag_name=tag, published_at=f'2026-01-{day:02}T00:00:00Z', prerelease=False, draft=False, assets=assets))

    def test_import_exe_validation_and_guards(self):
        self.profile('VODKA')
        with self.assertRaises(ValueError):
            mm.import_package(hub, b'not a zip or exe', 'Bad', 'bad.exe')
        data = mm.import_package(hub, fake_exe(b'homestead1'), 'Homestead', 'Homestead.exe')
        self.assertEqual(data['kind'], 'installer')
        self.assertEqual(data['installer'], 'Homestead.exe')
        self.assertTrue((hub.DATA / 'packages' / data['id'] / 'installer' / 'Homestead.exe').is_file())
        with self.assertRaisesRegex(ValueError, 'Run installer'):
            mm.plan(hub, data['id'], 'VODKA')

    def test_run_installer_snapshot_diff_and_untrack_or_remove(self):
        mods = self.profile('VODKA')
        (mods / 'existing.asi').write_text('keep me')
        data = mm.import_exe(hub, fake_exe(b'h1'), 'Homestead', 'Homestead.exe')
        pid = data['id']

        launched = {}
        proc = FakeProc(pid=999, code=0)
        def fake_popen(cmd, cwd=None):
            launched['cmd'] = cmd; launched['cwd'] = cwd
            return proc

        with patch.object(mm.subprocess, 'Popen', side_effect=fake_popen):
            sess = mm.run_installer(hub, dict(mod=pid, profile='VODKA', args='--install --mods "{mods}"'))
        self.assertTrue(sess['running'])
        self.assertEqual(launched['cmd'][1:], ['--install', '--mods', str(mods)])

        # Simulate Homestead.exe installing files into mods/
        (mods / 'Homestead.asi').write_text('plugin-v1')
        (mods / 'Homestead').mkdir()
        (mods / 'Homestead' / 'config.ini').write_text('key=H')
        proc.exited = True
        st = mm.installer_status(hub)
        self.assertEqual(len(st), 1)
        self.assertFalse(st[0]['running'])
        self.assertEqual(st[0]['exitCode'], 0)

        res = mm.finish_installer(hub, dict(session=sess['id']))
        self.assertEqual((res['added'], res['modified'], res['removed'], res['total']), (2, 0, 0, 2))
        pkg = mm.package(hub, pid)[1]
        self.assertEqual(len(pkg['installations']), 1)
        self.assertEqual(pkg['installations'][0]['managedBy'], 'installer')
        self.assertIn('Homestead.asi', hub.state['profiles'][0]['syncExcluded'])

        # Untrack only leaves files on disk
        mm.remove(hub, dict(mod=pid, profile='VODKA', untrackOnly=True))
        self.assertEqual(mm.package(hub, pid)[1]['installations'], [])
        self.assertTrue((mods / 'Homestead.asi').is_file())

        # Re-run and simulate installer updating + removing files
        proc2 = FakeProc(pid=1000, code=0)
        with patch.object(mm.subprocess, 'Popen', return_value=proc2):
            sess2 = mm.run_installer(hub, dict(mod=pid, profile='VODKA'))
        (mods / 'Homestead.asi').write_text('plugin-v2')
        res2 = mm.finish_installer(hub, dict(session=sess2['id']))
        self.assertEqual((res2['added'], res2['modified'], res2['total']), (0, 1, 1))

        # Full remove deletes tracked file while leaving untouched existing.asi alone
        mm.remove(hub, dict(mod=pid, profile='VODKA'))
        self.assertFalse((mods / 'Homestead.asi').exists())
        self.assertTrue((mods / 'existing.asi').exists())

    def test_github_exe_release_add_check_update_without_autorun(self):
        mods = self.profile('VODKA')
        self.release('v1.0', {'Homestead.exe': fake_exe(b'v1.0')}, 1)
        info = gm.info('o/homestead')
        self.assertTrue(info['choices'][0]['installer'])
        msgs, pid = gm.add(hub, dict(url=info['url'], choice=info['selected']))
        self.assertIn('Run installer', msgs[0])
        pkg = mm.package(hub, pid)[1]
        self.assertEqual(pkg['kind'], 'installer')

        # Simulate an installation so update marks pendingRun=True
        proc = FakeProc()
        with patch.object(mm.subprocess, 'Popen', return_value=proc):
            sess = mm.run_installer(hub, dict(mod=pid, profile='VODKA'))
        (mods / 'Homestead.asi').write_text('v1')
        mm.finish_installer(hub, dict(session=sess['id']))

        # New GitHub release with updated EXE
        self.release('v1.1', {'Homestead.exe': fake_exe(b'v1.1')}, 2)
        gm.check_all(hub)
        self.assertTrue(mm.package(hub, pid)[1]['latest']['available'])

        with patch.object(mm.subprocess, 'Popen', side_effect=AssertionError('must not auto-run exe')):
            report = gm.update_all(hub, {})
        self.assertIn('v1.0 → v1.1', report[0])
        self.assertIn('Run the installer', report[0])
        updated = mm.package(hub, pid)[1]
        self.assertTrue(updated['pendingRun'])
        self.assertEqual(updated['github']['tag'], 'v1.1')
        self.assertEqual((hub.DATA / 'packages' / pid / 'installer' / 'Homestead.exe').read_bytes(), fake_exe(b'v1.1'))

    def test_share_folder_and_site_browser_exe_link(self):
        data = mm.import_exe(hub, fake_exe(b'share'), 'Homestead', 'Homestead.exe')
        out, names = mm.share_folder(hub)
        self.assertEqual(names[data['id']], 'Homestead.exe')
        self.assertTrue((out / 'Homestead.exe').is_file())

        import site_browser
        html = f'<h1>Homestead</h1><div role="tabpanel" aria-labelledby="t1">Desc</div><a href="{SITE_BASE}files/Homestead.exe">Download EXE</a>'
        det = site_browser.detail(html, SITE_BASE + 'en/homestead/')
        self.assertEqual(len(det['downloads']), 1)
        self.assertTrue(det['downloads'][0]['exe'])


if __name__ == '__main__':
    unittest.main()
