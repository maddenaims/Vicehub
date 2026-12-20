"""Tests for GitHub mods. No network: GitHub's replies and downloads are faked."""
import hashlib, importlib.util, io, sys, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE if (HERE / 'server.py').exists() else HERE.parent
spec = importlib.util.spec_from_file_location('hub_github', ROOT / 'server.py')
hub = importlib.util.module_from_spec(spec); sys.modules['hub_github'] = hub; spec.loader.exec_module(hub)
gm, mm = hub.github_mods, hub.mod_manager


def mkzip(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w') as z:
        for k, v in files.items(): z.writestr(k, v)
    return b.getvalue()


class GithubTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.root = Path(t.name).resolve()
        hub.DATA = self.root / 'data'; hub.DATA.mkdir(); hub.CONFIG = hub.DATA / 'state.json'; hub.LIB = hub.DATA / 'mods'; hub.LIB.mkdir()
        hub.state = dict(profiles=[], events=[], conflicts=[])
        self.releases, self.blobs = [], {}
        def api(path):
            if 'releases' in path: return self.releases
            if '/commits/' in path: return {'sha': 'a' * 40, 'commit': {'committer': {'date': '2026-01-01T00:00:00Z'}}}
            return {'default_branch': 'main'}
        def download(url, folder, limit=0, zip_only=True):
            p = Path(folder) / 'dl.partial'; p.write_bytes(self.blobs[url]); return p
        for target, name, fake in ((gm, 'api', api), (mm, 'download', download)):
            x = patch.object(target, name, fake); x.start(); self.addCleanup(x.stop)

    def profile(self, name):
        mods = self.root / name / 'mods'; mods.mkdir(parents=True)
        p = dict(id=name, name=name, exe=str(self.root / name / 'launcher.exe'), mods=str(mods), saves='', sync=False, baseline={}); hub.state['profiles'].append(p); return mods

    def release(self, tag, files, day, pre=False):
        assets = []
        for name, blob in files.items():
            url = f'https://github.com/o/mod/releases/download/{tag}/{name}'; self.blobs[url] = blob
            assets.append(dict(id=len(self.blobs) + 100 * day, name=name, size=len(blob), browser_download_url=url, digest='sha256:' + hashlib.sha256(blob).hexdigest()))
        self.releases.append(dict(tag_name=tag, published_at=f'2026-01-{day:02}T00:00:00Z', prerelease=pre, draft=False, assets=assets))

    def add(self, **extra):
        i = gm.info('o/mod'); return gm.add(hub, dict(url=i['url'], choice=i['selected'], **extra))[1]
    def data(self, pid): return mm.package(hub, pid)[1]

    def test_links(self):
        for raw in ('o/mod', 'https://github.com/o/mod', 'github.com/o/mod.git', 'https://www.github.com/o/mod/tree/main?x=1#y'): self.assertEqual(gm.parse(raw), ('o/mod', '', ''))
        self.assertEqual(gm.parse('https://github.com/o/mod/releases/tag/v1.0'), ('o/mod', 'v1.0', ''))
        self.assertEqual(gm.parse('https://github.com/o/mod/releases/download/v1/My%20Mod.zip'), ('o/mod', 'v1', 'My Mod.zip'))
        for raw in ('', 'o', 'https://evil.com/o/mod', 'https://github.com.evil.com/o/mod', 'o/..', 'file:///c:/x'):
            with self.assertRaises(ValueError, msg=raw): gm.parse(raw)

    def test_add_check_update_everywhere(self):
        a, b = self.profile('a'), self.profile('b')
        (a / 'shared.dll').write_text('original'); (b / 'other.txt').write_text('mine')
        self.release('v1.0', {'Mod-1.0.zip': mkzip({'Mod-1.0/m.asi': 'one', 'Mod-1.0/m/set.ini': 'x=1', 'Mod-1.0/m/skin.ini': 's=1', 'Mod-1.0/gone.txt': 'old', 'Mod-1.0/shared.dll': 'd1'})}, 1)
        pid = self.add()
        for p in 'ab': mm.install(hub, dict(mod=pid, profile=p, prefix='Mod-1.0'))
        self.assertEqual(gm.check(hub), {}); self.assertFalse(self.data(pid)['latest']['available'])
        (a / 'm/set.ini').write_text('x=99')
        self.release('v1.1', {'Mod-1.1.zip': mkzip({'Mod-1.1/m.asi': 'two', 'Mod-1.1/m/set.ini': 'x=2', 'Mod-1.1/m/skin.ini': 's=2', 'Mod-1.1/new.txt': 'new', 'Mod-1.1/shared.dll': 'd2'})}, 2)
        gm.check(hub); self.assertEqual((self.data(pid)['latest']['available'], self.data(pid)['latest']['tag']), (True, 'v1.1'))
        self.assertEqual((a / 'm.asi').read_text(), 'one')  # checking installs nothing
        report = gm.update(hub, {}); self.assertIn('v1.0 → v1.1 in a, b', report[0]); self.assertIn('Kept 1 file you edited', report[0])
        for d in (a, b): self.assertEqual(((d / 'm.asi').read_text(), (d / 'm/skin.ini').read_text(), (d / 'new.txt').read_text(), (d / 'gone.txt').exists()), ('two', 's=2', 'new', False))
        self.assertEqual(((a / 'm/set.ini').read_text(), (b / 'm/set.ini').read_text()), ('x=99', 'x=2'))
        self.assertFalse(self.data(pid)['latest']['available'])
        old = next(c for c in gm.choices('o/mod') if c['tag'] == 'v1.0')
        self.assertEqual(gm.update(hub, {}), ['No newer version was found.'])
        gm.add(hub, dict(url='o/mod', choice=old['id'], mod=pid)); self.assertEqual((b / 'm.asi').read_text(), 'one'); self.assertTrue(self.data(pid)['latest']['available'])  # going back
        gm.update(hub, dict(mod=pid)); self.assertEqual((b / 'm.asi').read_text(), 'two')
        self.assertEqual([p.name for p in (hub.DATA / 'packages' / pid).iterdir() if p.name.startswith('update-')], [])
        (a / 'm/set.ini').write_text('x=2'); mm.remove(hub, dict(mod=pid, profile='a'))
        self.assertEqual((a / 'shared.dll').read_text(), 'original'); self.assertFalse((a / 'm.asi').exists())

    def test_failure_changes_nothing(self):
        a, b = self.profile('a'), self.profile('b')
        self.release('v1', {'M.zip': mkzip({'m.asi': 'one', 'k.txt': '1'})}, 1); pid = self.add()
        for p in 'ab': mm.install(hub, dict(mod=pid, profile=p))
        self.release('v2', {'M.zip': mkzip({'m.asi': 'two', 'k.txt': '2'})}, 2); before = self.data(pid)
        real = hub.backup_copy
        def locked(src, dest):
            if Path(dest) == b / 'k.txt' and Path(src).read_text() == '2': raise PermissionError('in use')
            return real(src, dest)
        with patch.object(hub, 'backup_copy', locked), self.assertRaisesRegex(ValueError, 'Close the game'): gm.update(hub, dict(mod=pid))
        for d in (a, b): self.assertEqual(((d / 'm.asi').read_text(), (d / 'k.txt').read_text()), ('one', '1'))
        after = self.data(pid); self.assertEqual((after['github'], after['installations']), (before['github'], before['installations']))
        self.assertEqual((hub.DATA / 'packages' / pid / 'content/m.asi').read_text(), 'one')
        self.assertIn('v2', gm.update(hub, dict(mod=pid))[0])

    def test_changed_layout_is_refused(self):
        a = self.profile('a'); self.release('v1', {'M.zip': mkzip({'m.asi': 'one'})}, 1); pid = self.add(); mm.install(hub, dict(mod=pid, profile='a'))
        self.release('v2', {'M.zip': mkzip({'larp/m.asi': 'L', 'vodka/m.asi': 'V'})}, 2)
        with self.assertRaisesRegex(ValueError, 'several matching folders'): gm.update(hub, dict(mod=pid))
        self.assertEqual((a / 'm.asi').read_text(), 'one')

    def test_variants_and_prereleases(self):
        self.release('v1', {'M-vodka-1.zip': mkzip({'m.asi': '1'}), 'M-larp-1.zip': mkzip({'m.asi': '1'})}, 1); pid = self.add()
        self.release('v2', {'M-larp-2.zip': mkzip({'m.asi': '2'})}, 2)
        gm.check(hub); l = self.data(pid)['latest']; self.assertFalse(l['available']); self.assertIn('Choose version', l['note'])
        self.release('v3', {'M-vodka-3.zip': mkzip({'m.asi': '3'})}, 3, pre=True)
        gm.check(hub); self.assertFalse(self.data(pid)['latest']['available'])

    def test_connect_older_install_and_bare_asi(self):
        a = self.profile('a'); data = mm.import_zip(hub, mkzip({'mods/m.asi': 'zero'}), 'Old'); mm.install(hub, dict(mod=data['id'], profile='a', prefix='mods'))
        root, d = mm.package(hub, data['id'])
        for k in ('mode', 'prefix'): d['installations'][0].pop(k)
        mm.save(root, d)
        self.release('v5', {'m.asi': b'plugin'}, 5); self.assertEqual(self.add(mod=data['id']), data['id'])
        self.assertEqual((a / 'm.asi').read_bytes(), b'plugin'); self.assertEqual(self.data(data['id'])['github']['tag'], 'v5'); self.assertEqual(len(mm.listing(hub)), 1)

    def test_moved_launcher_and_legacy_record(self):
        a = self.profile('a'); data = mm.import_zip(hub, mkzip({'mods/m.asi': 'one', 'mods/m/s.ini': 'x=1'}), 'Old'); mm.install(hub, dict(mod=data['id'], profile='a', prefix='mods'))
        root, d = mm.package(hub, data['id'])
        for k in ('mode', 'prefix'): d['installations'][0].pop(k)
        mm.save(root, d)
        (self.root / 'a').rename(self.root / 'moved'); moved = self.root / 'moved/mods'; (moved / 'm/s.ini').write_text('x=9')
        hub.state['profiles'][0].update(exe=str(self.root / 'moved/launcher.exe'), mods=str(moved))
        self.release('v2', {'M.zip': mkzip({'mods/m.asi': 'two', 'mods/m/s.ini': 'x=2', 'README.md': ''})}, 2); self.add(mod=data['id'])
        self.assertEqual(((moved / 'm.asi').read_text(), (moved / 'm/s.ini').read_text(), a.exists()), ('two', 'x=9', False))
        self.assertTrue(all(r['previous'] is None and Path(r['target']).is_relative_to(moved) for r in self.data(data['id'])['installations'][0]['files']))

    def test_source_only_and_bad_digest(self):
        self.blobs['https://codeload.github.com/o/mod/zip/' + 'a' * 40] = mkzip({'mod-aaa/m.asi': 'src'})
        pid = self.add(); self.assertEqual(self.data(pid)['github']['kind'], 'source')
        self.release('v1', {'M.zip': mkzip({'m.asi': '1'})}, 1); self.releases[0]['assets'][0]['digest'] = 'sha256:' + '0' * 64
        with self.assertRaisesRegex(ValueError, 'does not match'): self.add()
        self.assertEqual(len(mm.listing(hub)), 1); self.assertEqual(list((hub.DATA / 'packages').glob('*partial*')), [])


if __name__ == '__main__': unittest.main()
