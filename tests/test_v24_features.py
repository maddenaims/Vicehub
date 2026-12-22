"""Tests for Vicehub v2.4 features: Smart Dependency Checks, Update Diff + Rollback, Shader/Storage Manager, and Optional GitHub Token."""
import json
import os
import shutil
import tempfile
import threading
import time
import unittest
import urllib.request
import zipfile
from pathlib import Path
from unittest import mock

import diagnostics
import launcher_updates
import mod_manager


class FakeHub:
    def __init__(self, root: Path):
        self.HOME = root / 'hub'
        self.DATA = self.HOME / 'data'
        for sub in ('mods', 'saves', 'packages', 'backups', 'presets', 'staging', 'thumbs'):
            (self.DATA / sub).mkdir(parents=True, exist_ok=True)
        self.LOCK = threading.RLock()
        self.time = time
        self.state = {'profiles': [], 'events': []}
        self.events = []

    def event(self, msg):
        self.events.append(msg)
        self.state['events'].insert(0, {'time': '2026-12-21 20:00:00', 'message': msg})

    def persist(self):
        pass

    def directory(self, path):
        p = Path(path)
        p.mkdir(parents=True, exist_ok=True)
        return p.resolve()

    def backup_copy(self, src, dest):
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)

    def digest(self, path):
        import hashlib
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class TestV24Features(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='vh-v24-'))
        self.hub = FakeHub(self.tmp)
        self.launcher_dir = self.tmp / 'LMB'
        self.launcher_dir.mkdir(parents=True)
        (self.launcher_dir / 'larp-launcher.exe').write_bytes(b'MZ-old-exe')
        (self.launcher_dir / 'lmb.toml').write_text('fps = 60\n', encoding='utf-8')
        (self.launcher_dir / 'settings.json').write_text('{"v":1}\n', encoding='utf-8')
        (self.launcher_dir / 'mods').mkdir()
        (self.launcher_dir / 'data').mkdir()
        (self.launcher_dir / 'data' / 'save1.dat').write_bytes(b'save-data')
        self.profile = {
            'id': 'p1',
            'name': 'Larp More Better',
            'exe': str(self.launcher_dir / 'larp-launcher.exe'),
            'mods': str(self.launcher_dir / 'mods'),
            'saves': str(self.launcher_dir / 'data'),
            'installedVersion': 'v0.8.0',
            'releaseUrl': 'https://git.gtahub.st/larp-more-better/larp-more-better/releases',
        }
        self.hub.state['profiles'].append(self.profile)

    def tearDown(self):
        mod_manager.set_github_token_file(None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    # -------------------------------------------------------- 1. Optional GitHub Token
    def test_github_token_storage_and_host_scoping(self):
        tok_file = self.hub.DATA / 'github-token.txt'
        mod_manager.set_github_token_file(tok_file)
        with mock.patch.dict(os.environ, {'VICEHUB_GITHUB_TOKEN': ''}, clear=False):
            self.assertFalse(mod_manager.github_token_status()['configured'])
            st = mod_manager.set_github_token('ghp_1234567890abcdef1234')
            self.assertTrue(st['configured'])
            self.assertEqual(st['source'], 'saved')
            self.assertIn('...', st['masked'])
            # Auth header only added for GitHub hosts
            hdrs_gh = mod_manager.github_auth_headers('https://api.github.com/repos/a/b')
            self.assertIn('Authorization', hdrs_gh)
            self.assertEqual(mod_manager.github_auth_headers('https://gta6-mods.fr/en/'), {})
            # Clear removes file
            st2 = mod_manager.clear_github_token()
            self.assertFalse(st2['configured'])
            self.assertFalse(tok_file.exists())

    def test_github_token_rejects_bad_format(self):
        mod_manager.set_github_token_file(self.hub.DATA / 'github-token.txt')
        with self.assertRaises(ValueError):
            mod_manager.set_github_token('short')
        with self.assertRaises(ValueError):
            mod_manager.set_github_token('ghp_has space in token')

    # -------------------------------------------------------- 2. Smart Dependency Checks
    def test_detect_and_install_dependencies_from_library(self):
        # Package 1: ViceHook loader in library
        vh_zip = self.tmp / 'vicehook.zip'
        with zipfile.ZipFile(vh_zip, 'w') as zf:
            zf.writestr('ViceHook.dll', b'MZ-vicehook')
            zf.writestr('ViceLuau.asi', b'MZ-viceluau')
        vh_pkg = mod_manager.import_package(self.hub, vh_zip, 'ViceHook Loader', 'vicehook.zip')

        # Package 2: vi_radio framework in library
        vr_zip = self.tmp / 'vi_radio.zip'
        with zipfile.ZipFile(vr_zip, 'w') as zf:
            zf.writestr('vi_radio.asi', b'MZ-viradio-core')
        mod_manager.import_package(self.hub, vr_zip, 'VI Radio', 'vi_radio.zip')

        # Package 3: AppleMusicVI (requires ViceHook/VISE + vi_radio)
        am_zip = self.tmp / 'applemusicvi.zip'
        with zipfile.ZipFile(am_zip, 'w') as zf:
            zf.writestr('AppleMusicVI.asi', b'MZ\x00vicehook.dll\x00vi_radio\x00')
        am_pkg = mod_manager.import_package(self.hub, am_zip, 'Apple Music VI', 'applemusicvi.zip')

        deps = mod_manager.check_dependencies(self.hub, am_pkg, self.profile)
        self.assertFalse(deps['ok'])
        missing_ids = {d['id'] for d in deps['missing']}
        self.assertIn('vicehook', missing_ids)
        self.assertIn('vi_radio', missing_ids)
        vh_missing = next(d for d in deps['missing'] if d['id'] == 'vicehook')
        self.assertEqual(vh_missing['libraryId'], vh_pkg['id'])

        # One-click install ViceHook & vi_radio from library
        r1 = mod_manager.install_dependency(self.hub, {'dep': 'vicehook', 'profile': 'p1'})
        self.assertTrue(r1['ok'])
        self.assertEqual(r1['source'], 'library')
        r2 = mod_manager.install_dependency(self.hub, {'dep': 'vi_radio', 'profile': 'p1'})
        self.assertTrue(r2['ok'])

        deps_after = mod_manager.check_dependencies(self.hub, am_pkg, self.profile)
        self.assertTrue(deps_after['ok'])
        self.assertEqual(deps_after['missing'], [])

    # -------------------------------------------------------- 3. Update Diff Preview & Rollback
    def test_launcher_update_diff_and_rollback(self):
        upd_zip = self.tmp / 'lmb-0.8.1.zip'
        with zipfile.ZipFile(upd_zip, 'w') as zf:
            zf.writestr('larp-launcher.exe', b'MZ-new-exe-081')
            zf.writestr('lmb.toml', b'fps = 120\n')
            zf.writestr('settings.json', b'{"v":2}\n')
            zf.writestr('new_helper.dll', b'new-dll')

        with zipfile.ZipFile(upd_zip, 'r') as zf:
            ov, add, pres, plan_entries = launcher_updates._inspect_update_zip(
                zf, Path(self.profile['exe']), self.launcher_dir.resolve(), True, 'full', 'lmb-0.8.1.zip'
            )
        self.assertEqual({x['rel'] for x in ov}, {'larp-launcher.exe', 'settings.json'})
        self.assertTrue(any(x['rel'] == 'settings.json' and x['isConfig'] for x in ov))
        self.assertEqual({x['rel'] for x in add}, {'new_helper.dll'})
        self.assertEqual({x['rel'] for x in pres}, {'lmb.toml'})

        # Snapshot + simulate update extraction
        snap = launcher_updates._create_rollback_snapshot(
            self.hub, self.profile, self.launcher_dir.resolve(), 'v0.8.0', 'v0.8.1',
            [x['rel'] for x in ov], [x['rel'] for x in add]
        )
        (self.launcher_dir / 'larp-launcher.exe').write_bytes(b'MZ-new-exe-081')
        (self.launcher_dir / 'settings.json').write_text('{"v":2}\n', encoding='utf-8')
        (self.launcher_dir / 'new_helper.dll').write_bytes(b'new-dll')
        self.profile['installedVersion'] = 'v0.8.1'

        snaps = launcher_updates.list_rollbacks(self.hub, 'p1')
        self.assertEqual(len(snaps), 1)
        self.assertEqual(snaps[0]['fromVersion'], 'v0.8.0')

        # Roll back
        with mock.patch.object(launcher_updates, '_is_exe_running', return_value=False):
            rb = launcher_updates.rollback_update(self.hub, 'p1', snap['id'])
        self.assertTrue(rb['ok'])
        self.assertEqual(rb['restored'], 2)
        self.assertEqual(rb['removed'], 1)
        self.assertEqual((self.launcher_dir / 'larp-launcher.exe').read_bytes(), b'MZ-old-exe')
        self.assertEqual((self.launcher_dir / 'settings.json').read_text(encoding='utf-8'), '{"v":1}\n')
        self.assertFalse((self.launcher_dir / 'new_helper.dll').exists())
        self.assertEqual((self.launcher_dir / 'lmb.toml').read_text(encoding='utf-8'), 'fps = 60\n')
        self.assertEqual(self.profile['installedVersion'], 'v0.8.0')

    # -------------------------------------------------------- 4. Shader Cache & Storage Manager
    def test_shader_cache_and_storage_manager(self):
        cache_dir = self.launcher_dir / 'shader_cache'
        cache_dir.mkdir()
        (cache_dir / 'pipe1.bin').write_bytes(b'x' * 4096)

        sc = diagnostics.scan_shader_caches(self.hub)
        launcher_bucket = next((b for b in sc['buckets'] if b['id'] == 'launcher-p1'), None)
        self.assertIsNotNone(launcher_bucket)
        self.assertEqual(launcher_bucket['files'], 1)
        self.assertEqual(launcher_bucket['bytes'], 4096)

        clr = diagnostics.clear_shader_caches(self.hub, ['launcher-p1'])
        self.assertTrue(clr['ok'])
        self.assertEqual(clr['removedFiles'], 1)
        self.assertFalse((cache_dir / 'pipe1.bin').exists())

        # Storage breakdown & safe clean
        (self.hub.DATA / 'staging' / 'tmp.zip').write_bytes(b'z' * 2048)
        st = diagnostics.storage_breakdown(self.hub)
        staging_b = next(b for b in st['buckets'] if b['id'] == 'staging')
        self.assertEqual(staging_b['bytes'], 2048)
        self.assertTrue(staging_b['cleanable'])

        res = diagnostics.clean_storage(self.hub, 'staging')
        self.assertTrue(res['ok'])
        self.assertEqual(res['files'], 1)
        self.assertFalse((self.hub.DATA / 'staging' / 'tmp.zip').exists())

        with self.assertRaises(ValueError):
            diagnostics.clean_storage(self.hub, 'saves')
        with self.assertRaises(ValueError):
            diagnostics.clean_storage(self.hub, 'mods')


if __name__ == '__main__':
    unittest.main()
