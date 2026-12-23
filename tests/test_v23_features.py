"""Unit tests for v2.3.0 features: Diagnostics/Safe Mode/Doctor, Playtime/Benchmarks, Save Vault Depth, and Hub Backups."""
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import backup_manager
import diagnostics
import playtime
import save_manager
import server


class V23FeatureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.orig_data = server.DATA
        self.orig_config = server.CONFIG
        self.orig_state = server.state
        server.DATA = self.base / 'hub_data'
        server.CONFIG = server.DATA / 'workspace-v2.json'
        server.ensure_hub_folders()
        server.state = server.initial()

    def tearDown(self):
        server.DATA = self.orig_data
        server.CONFIG = self.orig_config
        server.state = self.orig_state
        self.tmp.cleanup()

    def _make_profile(self, name='LMB'):
        pdir = self.base / name
        mods = pdir / 'mods'
        saves = pdir / 'saves'
        mods.mkdir(parents=True, exist_ok=True)
        saves.mkdir(parents=True, exist_ok=True)
        exe = pdir / f'{name.lower()}.exe'
        exe.write_bytes(b'MZ' + b'\x00' * 80)
        (mods / 'ViceHook.dll').write_bytes(b'MZvh')
        (mods / 'Kerosene.asi').write_bytes(b'MZker')
        cfg = pdir / 'lmb.toml'
        cfg.write_text('fps_limit = 60\n', encoding='utf-8')
        prof = server.new_profile(name=name, exe=str(exe), mods=str(mods), saves=str(saves))
        prof['settingsFiles'] = [str(cfg)]
        server.state['profiles'].append(prof)
        return prof, pdir, mods, saves

    def test_safe_mode_enter_and_restore(self):
        prof, pdir, mods, _ = self._make_profile('LMB')
        (mods / 'scripts').mkdir()
        (mods / 'scripts' / 'test.luau').write_text('print(1)', encoding='utf-8')

        res = diagnostics.enter_safe_mode(server, prof['id'])
        self.assertEqual(res['count'], 3)
        self.assertFalse((mods / 'ViceHook.dll').exists())
        self.assertFalse((mods / 'Kerosene.asi').exists())
        self.assertFalse((mods / 'scripts' / 'test.luau').exists())
        self.assertEqual(len(diagnostics.safe_mode_status(server)), 1)

        rest = diagnostics.restore_safe_mode(server, prof['id'])
        self.assertEqual(rest['count'], 3)
        self.assertTrue((mods / 'ViceHook.dll').exists())
        self.assertTrue((mods / 'Kerosene.asi').exists())
        self.assertTrue((mods / 'scripts' / 'test.luau').exists())
        self.assertEqual(len(diagnostics.safe_mode_status(server)), 0)

    def test_safe_mode_clears_a_runner_in_bin(self):
        prof, pdir, _, _ = self._make_profile('LMB bin')
        runner = pdir / 'bin'
        (runner / 'plugins').mkdir(parents=True)
        files = [runner / 'vise_core.dll', runner / 'xinput1_4.dll', runner / 'plugins' / 'vise-menu.asi']
        for f in [runner / 'larp.exe', *files]:
            f.write_bytes(b'x')

        diagnostics.enter_safe_mode(server, prof['id'])
        self.assertEqual([f for f in files if f.exists()], [])

        diagnostics.restore_safe_mode(server, prof['id'])
        self.assertTrue(all(f.is_file() for f in files))

    def test_crash_inspect_and_doctor(self):
        prof, pdir, mods, _ = self._make_profile('LMB')
        (pdir / 'larp.log').write_text('Starting...\nFATAL: Access violation at 0x0000\n', encoding='utf-8')
        (pdir / 'lmb.toml').write_text('bad = [unclosed\n', encoding='utf-8')

        with mock.patch.object(diagnostics, '_windows_crash_events', return_value=[]):
            rep = diagnostics.inspect_crash(server, prof['id'], duration_sec=4.2, quick_exit=True, save_report=True)
        self.assertTrue(rep['available'])
        self.assertTrue(rep['unseen'])
        self.assertTrue(any('Access violation' in h for h in rep['highlights']))
        self.assertIn('Vicehub Diagnostic Report', rep['reportText'])

        diagnostics.dismiss_crash(server)
        self.assertFalse(diagnostics.last_crash_summary(server)['unseen'])

        doc = diagnostics.run_doctor(server)
        self.assertGreaterEqual(doc['errors'], 1)
        self.assertTrue(any(c['id'] == f'cfg-{prof["id"]}' and c['status'] == 'error' for c in doc['checks']))

    def test_playtime_sessions_and_benchmark_compare(self):
        prof, _, _, _ = self._make_profile('LMB')
        playtime.start_session(server, prof, safe_mode=True)
        time.sleep(0.05)
        rec = playtime.end_session(server, prof['id'])
        self.assertIsNotNone(rec)
        self.assertTrue(rec['safeMode'])

        summ = playtime.summary(server)
        self.assertEqual(summ['totals'][prof['id']]['sessions'], 1)
        self.assertEqual(len(summ['recent']), 1)

        fake_caps = [
            {'id': 'run1', 'process': 'larp.exe', 'game': 'GTA6', 'start': 1000, 'end': 1060, 'duration': 60.0, 'frames': 3600, 'avg': 60.0, 'p1': 45.0, 'p01': 35.0, 'min': 30.0, 'max': 80.0, 'series': [60.0], 'path': 'r1.json'},
            {'id': 'run2', 'process': 'vodka.exe', 'game': 'GTA6', 'start': 2000, 'end': 2060, 'duration': 60.0, 'frames': 4500, 'avg': 75.0, 'p1': 54.0, 'p01': 42.0, 'min': 40.0, 'max': 95.0, 'series': [75.0], 'path': 'r2.json'},
        ]
        with mock.patch.object(playtime.recordings, 'all_captures', return_value=fake_caps):
            cmp = playtime.compare_benchmarks(server, ['run1', 'run2'])
        self.assertEqual(len(cmp['runs']), 2)
        self.assertEqual(cmp['runs'][1]['deltas']['avg'], 15.0)
        self.assertEqual(cmp['runs'][1]['deltas']['avgPct'], 25.0)

    def test_save_vault_rolling_history_and_meta(self):
        from tests.test_saves import make_slot
        prof, _, _, saves = self._make_profile('LMB')
        v1_dir = make_slot(saves, 1, 1, 'Don Gone', 19.8)

        r1 = save_manager.auto_grab(server, force=True)
        self.assertEqual(r1['grabbed'], 1)
        vault_jsons = list((server.DATA / 'saves').glob('*.json'))
        self.assertEqual(len(vault_jsons), 1)
        sid = vault_jsons[0].stem

        # Update metadata (notes, tags, pinned)
        meta = save_manager.update_meta(server, {'save': sid, 'notes': 'Before heist', 'tags': ['Clean', 'Story'], 'pinned': True})
        self.assertTrue(meta['pinned'])
        self.assertEqual(meta['tags'], ['Clean', 'Story'])
        self.assertEqual(meta['notes'], 'Before heist')

        # Modify slot on disk (new version v2) and auto-grab again -> archives v1 into rolling history!
        make_slot(saves, 1, 2, 'Buck Me', 24.5)
        r2 = save_manager.auto_grab(server, force=True)
        self.assertEqual(r2['updated'], 1)
        updated_meta = json.loads(vault_jsons[0].read_text(encoding='utf-8'))
        self.assertTrue(updated_meta['pinned'])
        self.assertEqual(updated_meta['notes'], 'Before heist')
        self.assertEqual(len(updated_meta.get('history') or []), 1)

        # Roll back to revision 0
        rev_id = updated_meta['history'][0]['id']
        rolled = save_manager.restore_revision(server, {'save': sid, 'revision': rev_id})
        self.assertEqual(rolled['fingerprint'], meta['fingerprint'])

    def test_hub_backup_create_and_restore(self):
        prof, _, _, _ = self._make_profile('LMB')
        server.persist()
        res = backup_manager.create_backup(server, {'sections': ['config'], 'label': 'test'})
        self.assertTrue(Path(res['path']).is_file())
        self.assertGreaterEqual(res['fileCount'], 1)

        # Wipe profiles in state, then restore backup
        server.state['profiles'] = []
        server.persist()
        rest = backup_manager.restore_backup(server, {'name': res['name'], 'skipSafetyBackup': True})
        self.assertGreaterEqual(rest['restoredFiles'], 1)
        self.assertEqual(len(server.state['profiles']), 1)

        backup_manager.delete_backup(server, {'name': res['name']})
        self.assertFalse(Path(res['path']).is_file())


if __name__ == '__main__':
    unittest.main()
