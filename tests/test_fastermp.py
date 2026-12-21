import io
import json
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

import fastermp  # noqa: E402


class DummyHub:
    def __init__(self, root: Path):
        self.DATA = root / 'data'
        for sub in ('mods', 'saves', 'packages', 'backups', 'presets', 'staging'):
            (self.DATA / sub).mkdir(parents=True, exist_ok=True)
        self.state = {'profiles': [], 'events': [], 'conflicts': []}
        self.persisted = 0

    def directory(self, value, create=False):
        p = Path(value)
        if create:
            p.mkdir(parents=True, exist_ok=True)
        return p

    def backup_copy(self, src, target):
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(Path(src).read_bytes())

    def event(self, msg):
        self.state['events'].insert(0, {'time': 'now', 'message': msg})

    def persist(self):
        self.persisted += 1

    def pull(self, profile):
        pass


class FasterMPTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.localapp = self.root / 'localapp'
        self.localapp.mkdir()
        self.env_patch = mock.patch.dict(os.environ, {'LOCALAPPDATA': str(self.localapp)})
        self.env_patch.start()
        self.hub = DummyHub(self.root)

    def tearDown(self):
        self.env_patch.stop()
        self.tmp.cleanup()

    def test_launch_join_format_and_fallback(self):
        fp = 'ab' * 32
        armed = fastermp.write_launch_join('play.example.com:30120', fp.upper(), 'free')
        self.assertTrue(armed)
        txt = (fastermp.sixm_data_dir() / 'launch-join.txt').read_text(encoding='utf-8')
        self.assertEqual(txt, f'play.example.com:30120 {fp} free\n')

        armed2 = fastermp.write_launch_join('sixm-abcd-efgh-ijkl', '', 'story')
        self.assertFalse(armed2)
        self.assertFalse((fastermp.sixm_data_dir() / 'launch-join.txt').exists())
        last = (fastermp.sixm_data_dir() / 'last-server.txt').read_text(encoding='utf-8')
        self.assertEqual(last.strip(), 'sixm-abcd-efgh-ijkl')

    def test_favorites_and_history_sync_schema(self):
        r1 = fastermp.toggle_favorite('srv-key-1')
        self.assertTrue(r1['starred'])
        self.assertEqual(fastermp.read_favourites(), ['srv-key-1'])
        raw = json.loads((fastermp.sixm_data_dir() / 'favourites.json').read_text(encoding='utf-8'))
        self.assertEqual(raw, {'servers': ['srv-key-1']})

        r2 = fastermp.toggle_favorite('srv-key-1')
        self.assertFalse(r2['starred'])
        self.assertEqual(fastermp.read_favourites(), [])

        fastermp.record_history('KiwiRP', '1.2.3.4:30120', 'cd' * 32, 'k1')
        fastermp.record_history('KiwiRP Updated', '1.2.3.4:30120', 'cd' * 32, 'k1')
        hist = fastermp.read_history()
        self.assertEqual(len(hist), 1)
        self.assertEqual(hist[0]['name'], 'KiwiRP Updated')
        fastermp.clear_history()
        self.assertEqual(fastermp.read_history(), [])

    def test_client_settings_roundtrip(self):
        saved = fastermp.save_client_settings(self.hub, {
            'playerName': 'MaddenV',
            'uiScale': 125,
            'freeRoamSave': 'own',
            'autoJoin': False,
            'voiceEnabled': False,
            'discordPresence': False,
            'discordShowServer': True,
            'serverPings': True,
            'chatFilter': True,
            'chatIds': True,
            'nameplates': False,
            'classicBrowser': True,
        })
        self.assertEqual(saved['playerName'], 'MaddenV')
        self.assertEqual(saved['uiScale'], 125)
        self.assertEqual(saved['freeRoamSave'], 'own')
        self.assertFalse(saved['autoJoin'])
        self.assertFalse(saved['voiceEnabled'])
        self.assertFalse(saved['discordPresence'])
        self.assertTrue(saved['discordShowServer'])
        self.assertTrue(saved['serverPings'])
        self.assertTrue(saved['chatFilter'])
        self.assertTrue(saved['chatIds'])
        self.assertFalse(saved['nameplates'])
        self.assertTrue(saved['classicBrowser'])
        # Verify real files exist in sixm data dir
        d = fastermp.sixm_data_dir()
        self.assertEqual((d / 'name.txt').read_text(encoding='utf-8'), 'MaddenV')
        self.assertTrue((d / 'no-autojoin.txt').is_file())
        self.assertTrue((d / 'chat-filter.txt').is_file())

    def test_character_notes_crud_and_pinning(self):
        res1 = fastermp.save_note(self.hub, {
            'name': 'Marco Vance',
            'serverName': 'KiwiRP',
            'serverJoin': '1.2.3.4:30120',
            'role': 'LSPD',
            'phone': '555-0194',
            'tags': 'cop, main',
            'body': 'Partner: Lucia',
        })
        nid1 = res1['note']['id']
        res2 = fastermp.save_note(self.hub, {
            'name': 'Elena Cruz',
            'serverName': 'Ultimate RP',
            'pinned': True,
        })
        notes = fastermp.list_notes(self.hub)
        self.assertEqual([n['name'] for n in notes], ['Elena Cruz', 'Marco Vance'])
        fastermp.toggle_pin_note(self.hub, nid1)
        self.assertTrue(any(n['id'] == nid1 and n['pinned'] for n in fastermp.list_notes(self.hub)))
        fastermp.delete_note(self.hub, nid1)
        self.assertEqual(len(fastermp.list_notes(self.hub)), 1)

    def test_strays_and_boot_server(self):
        runner_dir = self.root / 'runner'
        mods_dir = runner_dir / 'active_mods'
        stray_dir = runner_dir / 'mods'
        mods_dir.mkdir(parents=True)
        stray_dir.mkdir(parents=True)
        exe = runner_dir / 'larp.exe'
        exe.write_bytes(b'MZfake')
        (stray_dir / 'sixm.dll').write_bytes(b'MZclient')
        (stray_dir / 'sixm_host.dll').write_bytes(b'MZhost')

        prof = {'id': 'p1', 'name': 'LarpMoreBetter', 'exe': str(exe), 'mods': str(mods_dir), 'sync': False}
        self.hub.state['profiles'].append(prof)

        st = fastermp.inspect_profile(prof)
        self.assertEqual(st['installed'], 'no')
        self.assertEqual(len(st['strays']), 2)

        mv = fastermp.move_strays(self.hub, 'p1')
        self.assertEqual(sorted(mv['moved']), ['sixm.dll', 'sixm_host.dll'])
        self.assertEqual(fastermp.inspect_profile(prof)['installed'], 'yes')

        with mock.patch.object(fastermp, 'running_game_process', return_value=None), \
             mock.patch('subprocess.Popen') as popen:
            res = fastermp.boot_server(self.hub, {
                'profileId': 'p1',
                'join': '10.0.0.1:30120',
                'fingerprint': 'ef' * 32,
                'name': 'Test RP',
                'mode': 'free',
            })
            self.assertTrue(res['ok'])
            self.assertTrue(res['directJoinArmed'])
            popen.assert_called_once()
            passed_env = popen.call_args.kwargs['env']
            self.assertEqual(passed_env['SIXM_LAUNCH_JOIN'], '1')
            self.assertEqual(passed_env['LARP_MODS_DIR'], str(mods_dir))

    def test_install_and_uninstall_from_zip(self):
        runner_dir = self.root / 'runner2'
        mods_dir = runner_dir / 'mods'
        mods_dir.mkdir(parents=True)
        exe = runner_dir / 'larp.exe'
        exe.write_bytes(b'MZfake')
        prof = {'id': 'p2', 'name': 'VODKA', 'exe': str(exe), 'mods': str(mods_dir), 'sync': False}
        self.hub.state['profiles'].append(prof)

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as zf:
            zf.writestr('sixm.dll', b'MZclientdll')
            zf.writestr('sixm_host.dll', b'MZhostdll')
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

        fake_rel = {
            'tag': 'p11.202',
            'build': 197,
            'modAsset': {'name': 'sixm-mod-p11.zip', 'url': 'https://example.invalid/mod.zip', 'size': len(zip_bytes), 'digest': ''},
        }
        with mock.patch.object(fastermp, 'running_game_process', return_value=None), \
             mock.patch.object(fastermp, 'latest_release', return_value=fake_rel), \
             mock.patch('urllib.request.urlopen', return_value=FakeResp(zip_bytes)):
            res = fastermp.install_to_profile(self.hub, 'p2')
            self.assertTrue(res['ok'])
            self.assertEqual(res['tag'], 'p11.202')
            self.assertEqual(fastermp.inspect_profile(prof)['installed'], 'yes')

            un = fastermp.uninstall_from_profile(self.hub, 'p2')
            self.assertEqual(sorted(un['removed']), ['sixm.dll', 'sixm_host.dll'])
            self.assertEqual(fastermp.inspect_profile(prof)['installed'], 'no')

    def test_host_log_diagnostics(self):
        logs = fastermp.sixm_logs_dir()
        logs.mkdir(parents=True, exist_ok=True)
        (logs / 'sixm-host.log').write_text(
            'host: DLL loaded\nerror: neither by LARP_GAME_EXE nor the command line\n',
            encoding='utf-8',
        )
        diag = fastermp.host_log_diagnostics()
        self.assertIn('LARP_GAME_EXE', diag['problem'])
        self.assertIn('host: DLL loaded', diag['tail'])

    def test_install_job_progress_and_completion(self):
        import time as _time
        runner_dir = self.root / 'runner_job'
        mods_dir = runner_dir / 'mods'
        mods_dir.mkdir(parents=True)
        exe = runner_dir / 'larp.exe'
        exe.write_bytes(b'MZfake')
        prof = {'id': 'pjob', 'name': 'VODKA', 'exe': str(exe), 'mods': str(mods_dir), 'sync': False}
        self.hub.state['profiles'].append(prof)

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as zf:
            zf.writestr('sixm.dll', b'MZclientdll')
            zf.writestr('sixm_host.dll', b'MZhostdll')
        zip_bytes = buf.getvalue()

        class FakeResp:
            headers = {'Content-Length': str(len(zip_bytes))}
            def __init__(self, data):
                self._bio = io.BytesIO(data)
            def read(self, n=-1):
                return self._bio.read(n)
            def __enter__(self):
                return self
            def __exit__(self, *a):
                return False

        fake_rel = {
            'tag': 'p11.300',
            'build': 300,
            'modAsset': {'name': 'sixm-mod-p11.zip', 'url': 'https://example.invalid/mod.zip', 'size': len(zip_bytes), 'digest': ''},
        }
        with mock.patch.object(fastermp, 'running_game_process', return_value=None), \
             mock.patch.object(fastermp, 'latest_release', return_value=fake_rel), \
             mock.patch('urllib.request.urlopen', return_value=FakeResp(zip_bytes)):
            started = fastermp.start_install_job(self.hub, 'pjob')
            jid = started['jobId']
            status = None
            for _ in range(100):
                status = fastermp.install_job_status(self.hub, jid)
                if status['status'] != 'running':
                    break
                _time.sleep(0.02)
            self.assertEqual(status['status'], 'done')
            self.assertEqual(status['percent'], 100)
            self.assertIn('overview', status)
            self.assertEqual(status['overview']['profiles'][0]['installed'], 'yes')

    def test_auto_create_mods_folder_and_dependencies(self):
        runner_dir = self.root / 'runner_fresh'
        runner_dir.mkdir(parents=True)
        exe = runner_dir / 'larp.exe'
        exe.write_bytes(b'MZfake')
        # Profile has NO mods folder configured yet
        prof = {'id': 'pfresh', 'name': 'FreshRunner', 'exe': str(exe), 'mods': '', 'sync': False}
        self.hub.state['profiles'].append(prof)

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as zf:
            zf.writestr('sixm-mod/sixm.dll', b'MZclientdll')
            zf.writestr('sixm-mod/sixm_host.dll', b'MZhostdll')
            zf.writestr('sixm-mod/extra_dep.dll', b'MZdepdll')
            zf.writestr('sixm-mod/config.json', b'{"ok":true}')
            zf.writestr('sixm-mod/README.md', b'ignored doc')
        zip_bytes = buf.getvalue()

        class FakeResp:
            headers = {'Content-Length': str(len(zip_bytes))}
            def __init__(self, data):
                self._bio = io.BytesIO(data)
            def read(self, n=-1):
                return self._bio.read(n)
            def __enter__(self):
                return self
            def __exit__(self, *a):
                return False

        fake_rel = {
            'tag': 'p11.301',
            'build': 301,
            'modAsset': {'name': 'sixm-mod-p11.zip', 'url': 'https://example.invalid/mod.zip', 'size': len(zip_bytes), 'digest': ''},
        }
        with mock.patch.object(fastermp, 'running_game_process', return_value=None), \
             mock.patch.object(fastermp, '_missing_vc_redist_dlls', return_value=[]), \
             mock.patch.object(fastermp, 'latest_release', return_value=fake_rel), \
             mock.patch('urllib.request.urlopen', return_value=FakeResp(zip_bytes)):
            res = fastermp.install_to_profile(self.hub, 'pfresh')
            self.assertTrue(res['ok'])
            self.assertTrue(res['createdModsDir'])
            expected_mods = runner_dir / 'mods'
            self.assertEqual(Path(prof['mods']), expected_mods)
            self.assertTrue((expected_mods / 'sixm.dll').is_file())
            self.assertTrue((expected_mods / 'sixm_host.dll').is_file())
            self.assertTrue((expected_mods / 'extra_dep.dll').is_file())
            self.assertTrue((expected_mods / 'config.json').is_file())
            self.assertFalse((expected_mods / 'README.md').exists())
            self.assertTrue(fastermp.sixm_data_dir().is_dir())
            self.assertTrue(fastermp.sixm_logs_dir().is_dir())


if __name__ == '__main__':
    unittest.main()
