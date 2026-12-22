"""Unit tests for launcher_installer one-click install, dedup, and instant-play config."""
import io, json, tempfile, threading, time, unittest, zipfile
from pathlib import Path
from unittest import mock

import launcher_installer
import launcher_updates


class DummyHub:
    def __init__(self, tmp: Path):
        self.ROOT = tmp
        self.HOME = tmp / 'ViceHub'
        self.DATA = self.HOME / 'data'
        self.HOME.mkdir(parents=True, exist_ok=True)
        (self.DATA / 'staging').mkdir(parents=True, exist_ok=True)
        self.LOCK = threading.RLock()
        self.state = {'profiles': [], 'events': []}
        self._persisted = 0

    def new_profile(self):
        return {
            'id': f'p{len(self.state["profiles"]) + 1}',
            'name': '',
            'exe': '',
            'saves': '',
            'mods': '',
            'lastLaunch': '',
        }

    def event(self, msg):
        self.state['events'].append({'message': msg, 'time': 'now'})

    def persist(self):
        self._persisted += 1


def _make_zip_bytes(files: dict) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
        for rel, content in files.items():
            zf.writestr(rel, content)
    return buf.getvalue()


class _FakeHTTPResponse:
    def __init__(self, data: bytes):
        self._buf = io.BytesIO(data)
        self.headers = {'Content-Length': str(len(data))}

    def read(self, n=-1):
        return self._buf.read(n)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class LauncherInstallerTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.hub = DummyHub(self.tmp)
        self.game_dir = self.tmp / 'GTA6' / 'GTA VI'
        self.game_dir.mkdir(parents=True)
        (self.game_dir / 'game_scarlett_master.exe').write_bytes(b'MZ')
        with launcher_installer._JOBS_LOCK:
            launcher_installer._JOBS.clear()

    def tearDown(self):
        self._tmp.cleanup()

    def test_catalog_deduplication(self):
        # Empty profiles -> nothing installed
        cat = launcher_installer.catalog_view(self.hub)
        self.assertTrue(all(not c['installed'] for c in cat))

        # Add VODKA by exe and LMB by variant display name
        self.hub.state['profiles'] = [
            {'id': '1', 'name': 'My Custom Vodka', 'exe': r'C:\Games\v\vodka-launcher.exe'},
            {'id': '2', 'name': 'Larp More Better · 0.7', 'exe': r'C:\Games\lmb\custom.exe'},
        ]
        cat_map = {c['id']: c for c in launcher_installer.catalog_view(self.hub)}
        self.assertTrue(cat_map['vodka']['installed'])
        self.assertTrue(cat_map['lmb']['installed'])
        self.assertFalse(cat_map['victory-suspect']['installed'])
        self.assertNotIn('americas', cat_map)

    def test_pick_install_assets_single_vs_split_and_excludes_dropin(self):
        # LMB GTAHub style: drop-in zip + 4 split parts -> must pick split parts, NOT drop-in
        assets_gtahub = [
            {'name': 'LarpMoreBetter-0.8.1-dropin-from-0.8.0.zip', 'url': 'https://example/dropin.zip', 'size': 31_000_000},
            {'name': 'LarpMoreBetter-0.8.1.zip.001', 'url': 'https://example/p1', 'size': 60_000_000},
            {'name': 'LarpMoreBetter-0.8.1.zip.002', 'url': 'https://example/p2', 'size': 60_000_000},
            {'name': 'LarpMoreBetter-0.8.1.zip.003', 'url': 'https://example/p3', 'size': 60_000_000},
            {'name': 'LarpMoreBetter-0.8.1.zip.004', 'url': 'https://example/p4', 'size': 47_000_000},
        ]
        mode, chosen = launcher_installer.pick_install_assets(assets_gtahub, 'lmb')
        self.assertEqual(mode, 'split_zip')
        self.assertEqual([a['name'] for a in chosen], [
            'LarpMoreBetter-0.8.1.zip.001',
            'LarpMoreBetter-0.8.1.zip.002',
            'LarpMoreBetter-0.8.1.zip.003',
            'LarpMoreBetter-0.8.1.zip.004',
        ])

        # GitHub full zip + source zip -> picks full win64 zip
        assets_gh = [
            {'name': 'source-code.zip', 'url': 'https://example/src.zip', 'size': 5_000_000},
            {'name': 'vodka-win64.zip', 'url': 'https://example/vodka.zip', 'size': 26_000_000},
        ]
        mode, chosen = launcher_installer.pick_install_assets(assets_gh, 'vodka')
        self.assertEqual(mode, 'single_zip')
        self.assertEqual(chosen[0]['name'], 'vodka-win64.zip')

    def test_game_dir_detection_and_set(self):
        # Keep the PC's real AppData configuration out of the sandbox test.
        with mock.patch.object(launcher_installer,'_vodka_config_path',return_value=self.tmp/'missing.json'):
            detected = launcher_installer.detect_game_dir(self.hub)
        self.assertEqual(Path(detected).resolve(), self.game_dir.resolve())

        with self.assertRaises(ValueError):
            launcher_installer.set_game_dir(self.hub, str(self.tmp))

        saved = launcher_installer.set_game_dir(self.hub, str(self.game_dir))
        self.assertEqual(Path(saved).resolve(), self.game_dir.resolve())

    def test_configure_vodka_and_lmb(self):
        vodka_dir = self.tmp / 'VODKA_test'
        vodka_dir.mkdir()
        (vodka_dir / 'vodka-launcher.exe').write_bytes(b'MZ')
        (vodka_dir / 'vodka.exe').write_bytes(b'MZ')
        cfg_file = self.tmp / 'appdata' / 'launcher-config.json'
        launcher_installer._configure_vodka(vodka_dir / 'vodka-launcher.exe', str(self.game_dir), config_path=cfg_file)
        cfg = json.loads(cfg_file.read_text(encoding='utf-8'))
        self.assertEqual(Path(cfg['paths']['gameDir']).resolve(), self.game_dir.resolve())
        self.assertEqual(Path(cfg['paths']['larpExe']).resolve(), (vodka_dir / 'vodka.exe').resolve())

        lmb_dir = self.tmp / 'LMB_test'
        lmb_dir.mkdir()
        (lmb_dir / 'larp-launcher.exe').write_bytes(b'MZ')
        toml_path = launcher_installer._configure_lmb(
            lmb_dir / 'larp-launcher.exe',
            str(self.game_dir),
            gpu_info={'name': 'NVIDIA GeForce RTX 5070 Ti', 'vendor': 'nvidia', 'vramGb': 15.62},
        )
        text = toml_path.read_text(encoding='utf-8')
        self.assertIn('[meta]', text)
        self.assertIn('profile = "high-end-pc"', text)
        self.assertIn('console = "series-x"', text)
        self.assertIn('setup_done = true', text)
        self.assertIn(str(self.game_dir), text)

        # Existing lmb.toml must keep its existing profile/console untouched
        toml_path.write_text('[meta]\nschema_version = 1\nprofile = "custom"\nconsole = "series-s"\n', encoding='utf-8')
        launcher_installer._configure_lmb(
            lmb_dir / 'larp-launcher.exe',
            str(self.game_dir),
            gpu_info={'name': 'NVIDIA GeForce RTX 5090', 'vendor': 'nvidia', 'vramGb': 31.5},
        )
        kept = toml_path.read_text(encoding='utf-8')
        self.assertIn('profile = "custom"', kept)
        self.assertIn('console = "series-s"', kept)
        self.assertIn('setup_done = true', kept)

    def test_hardware_preset_mapping_and_fresh_only_vodka(self):
        self.assertEqual(launcher_installer.recommended_lmb_preset({'vramGb': 15.62}), ('high-end-pc', 'series-x'))
        self.assertEqual(launcher_installer.recommended_lmb_preset({'vramGb': 11.8}), ('ps5-pro', 'series-x'))
        self.assertEqual(launcher_installer.recommended_lmb_preset({'vramGb': 9.8}), ('series-x', 'series-x'))
        self.assertEqual(launcher_installer.recommended_lmb_preset({'vramGb': 7.8}), ('low-spec-8gb', 'series-s'))

        nv_launch = launcher_installer.recommended_vodka_launch({'name': 'NVIDIA GeForce RTX 5070 Ti', 'vendor': 'nvidia', 'vramGb': 15.62})
        self.assertEqual((nv_launch['console'], nv_launch['rt'], nv_launch['dlssPreset']), ('series-x', 'hardware', 'K'))

        amd_low = launcher_installer.recommended_vodka_launch({'name': 'AMD Radeon RX 6600', 'vendor': 'amd', 'vramGb': 7.8})
        self.assertEqual((amd_low['console'], amd_low['rt']), ('series-s', 'software'))
        self.assertNotIn('dlssPreset', amd_low)

        # Existing VODKA config must NOT overwrite launch settings
        vodka_dir = self.tmp / 'VODKA_existing'
        vodka_dir.mkdir()
        (vodka_dir / 'vodka-launcher.exe').write_bytes(b'MZ')
        cfg_file = self.tmp / 'appdata' / 'existing-vodka.json'
        cfg_file.parent.mkdir(parents=True, exist_ok=True)
        cfg_file.write_text(json.dumps({'paths': {}, 'launch': {'console': 'series-s', 'rt': 'off'}}), encoding='utf-8')
        launcher_installer._configure_vodka(
            vodka_dir / 'vodka-launcher.exe',
            str(self.game_dir),
            config_path=cfg_file,
            gpu_info={'name': 'NVIDIA GeForce RTX 5090', 'vendor': 'nvidia', 'vramGb': 31.5},
        )
        cfg = json.loads(cfg_file.read_text(encoding='utf-8'))
        self.assertEqual(cfg['launch'], {'console': 'series-s', 'rt': 'off'})

    def test_end_to_end_vodka_single_zip_and_lmb_split_zip(self):
        vodka_zip = _make_zip_bytes({
            'vodka-win64/vodka-launcher.exe': b'MZvodka',
            'vodka-win64/vodka.exe': b'MZcore',
        })
        lmb_zip = _make_zip_bytes({
            'LarpMoreBetter/larp-launcher.exe': b'MZlmb',
            'LarpMoreBetter/larp.exe': b'MZgame',
        })
        mid = len(lmb_zip) // 2
        lmb_p1, lmb_p2 = lmb_zip[:mid], lmb_zip[mid:]

        url_map = {
            'https://example/vodka-win64.zip': vodka_zip,
            'https://example/lmb.zip.001': lmb_p1,
            'https://example/lmb.zip.002': lmb_p2,
        }

        def fake_fetch(repo_url, include_prerelease=False):
            if 'vodka' in repo_url:
                return [{
                    'tag': 'v0.9.0-rc.4',
                    'assets': [{'name': 'vodka-win64.zip', 'url': 'https://example/vodka-win64.zip', 'size': len(vodka_zip)}],
                }]
            return [{
                'tag': 'v0.8.1',
                'assets': [
                    {'name': 'LarpMoreBetter-0.8.1-dropin.zip', 'url': 'https://example/dropin.zip', 'size': 10},
                    {'name': 'LarpMoreBetter-0.8.1.zip.001', 'url': 'https://example/lmb.zip.001', 'size': len(lmb_p1)},
                    {'name': 'LarpMoreBetter-0.8.1.zip.002', 'url': 'https://example/lmb.zip.002', 'size': len(lmb_p2)},
                ],
            }]

        def fake_urlopen(req, timeout=45):
            return _FakeHTTPResponse(url_map[req.full_url])

        vodka_cfg = self.tmp / 'vodka_appdata' / 'launcher-config.json'

        with mock.patch.object(launcher_updates, 'fetch_releases', side_effect=fake_fetch), \
             mock.patch('urllib.request.urlopen', side_effect=fake_urlopen), \
             mock.patch.object(launcher_installer, '_vodka_config_path', return_value=vodka_cfg):
            # 1. Install VODKA
            job_v = launcher_installer.start_install_job(self.hub, 'vodka')
            for _ in range(100):
                st = launcher_installer.install_job_status(self.hub, job_v['id'])
                if st['status'] in ('done', 'error'):
                    break
                time.sleep(0.02)
            self.assertEqual(st['status'], 'done', st.get('error'))
            self.assertTrue(st['gameDirConfigured'])
            self.assertTrue(vodka_cfg.exists())

            # 2. Install LMB (split zip)
            job_l = launcher_installer.start_install_job(self.hub, 'lmb')
            for _ in range(100):
                st2 = launcher_installer.install_job_status(self.hub, job_l['id'])
                if st2['status'] in ('done', 'error'):
                    break
                time.sleep(0.02)
            self.assertEqual(st2['status'], 'done', st2.get('error'))
            self.assertTrue((Path(st2['installDir']) / 'lmb.toml').exists())
            self.assertTrue((Path(st2['installDir']) / '.vicehub-release.json').exists())

            # Both are now installed -> catalog_view marks both installed (no duplicate cards!)
            cat_map = {c['id']: c for c in launcher_installer.catalog_view(self.hub)}
            self.assertTrue(cat_map['vodka']['installed'])
            self.assertTrue(cat_map['lmb']['installed'])
            self.assertEqual(len(self.hub.state['profiles']), 2)


if __name__ == '__main__':
    unittest.main()
