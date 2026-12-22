"""Unit tests for mod loadouts, file-level conflict inspection/resolution, and inline mod config editor."""
import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import mod_manager
import mod_profiles
import server


def make_zip(files_dict):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for rel, data in files_dict.items():
            z.writestr(rel, data if isinstance(data, (bytes, bytearray)) else str(data).encode('utf-8'))
    return buf.getvalue()


class ModProfilesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.orig_data = server.DATA
        self.orig_state = server.state
        server.DATA = self.base / 'hub_data'
        server.ensure_hub_folders()
        server.state = server.initial()

    def tearDown(self):
        server.DATA = self.orig_data
        server.state = self.orig_state
        self.tmp.cleanup()

    def _make_profile(self, name='LMB', framework='vicehook'):
        pdir = self.base / name
        mods = pdir / 'mods'
        mods.mkdir(parents=True, exist_ok=True)
        exe = pdir / f'{name.lower()}.exe'
        exe.write_bytes(b'MZ' + b'\x00' * 80)
        if framework == 'vicehook':
            (mods / 'ViceHook.dll').write_bytes(b'MZvh')
        prof = server.new_profile(name=name, exe=str(exe), mods=str(mods), saves='')
        server.state['profiles'].append(prof)
        return prof, pdir, mods

    def test_master_delete_download_and_merged_link(self):
        url = 'https://gta6-mods.fr/en/demo/'
        mod_profiles.master_list_add(server, dict(url=url, name='Demo'))
        pkg = mod_manager.import_zip(server, make_zip({'Demo.asi': b'MZ'}), 'Demo', url)
        mid = pkg['id']
        mod_profiles.master_list_add(server, dict(mod=mid))
        root = mod_manager.library(server)/mid
        self.assertTrue((root/'archive.zip').exists())
        self.assertFalse(mod_profiles.master_list_remove(server, dict(id='stale', url=url))['removed'])
        self.assertTrue(mod_profiles.master_list_remove(server, dict(mod=mid))['deleted'])
        self.assertFalse(root.exists())
        self.assertEqual(mod_profiles.master_list_view(server), [])

    def test_master_protect_installed_and_loadout(self):
        prof, _, mods = self._make_profile()
        pkg = mod_manager.import_zip(server, make_zip({'Demo.asi': b'MZ...ViceHook.dll...'}), 'Demo')
        args = dict(mod=pkg['id'])
        mod_profiles.master_list_add(server, args)
        mod_manager.install(server, dict(args, profile=prof['id']))
        with self.assertRaisesRegex(ValueError, 'launchers'):
            mod_profiles.master_list_remove(server, args)
        mod_profiles.capture_loadout(server, dict(profile=prof['id'], name='Saved'))
        with self.assertRaisesRegex(ValueError, 'loadouts'):
            mod_profiles.master_list_remove(server, args)
        self.assertTrue((mods/'Demo.asi').exists())
        self.assertTrue(mod_profiles.master_list_view(server)[0]['staged'])

    def test_loadout_capture_switch_and_config_preservation(self):
        prof, _, mods = self._make_profile('LMB')
        m1 = mod_manager.import_zip(server, make_zip({
            'ModA.asi': b'MZ...ViceHook.dll...',
            'ModA/config.ini': '[main]\nspeed=1\n',
        }), 'Mod A')
        m2 = mod_manager.import_zip(server, make_zip({
            'ModB.asi': b'MZ...ViceHook.dll...',
        }), 'Mod B')

        # Save an empty "Clean / FasterMP" loadout first
        clean = mod_profiles.capture_loadout(server, {'profile': prof['id'], 'name': 'Clean / FasterMP', 'empty': True})
        self.assertEqual(len(clean['mods']), 0)

        # Install Mod A and tweak its config
        mod_manager.install(server, {'mod': m1['id'], 'profile': prof['id']})
        cfg_path = mods / 'ModA' / 'config.ini'
        cfg_path.write_text('[main]\nspeed=99\n', encoding='utf-8')

        # Capture "Mod A Only" loadout
        loadout_a = mod_profiles.capture_loadout(server, {'profile': prof['id'], 'name': 'Mod A Only'})
        self.assertEqual(len(loadout_a['mods']), 1)

        # Switch to Clean loadout -> should remove Mod A without failing on local config edits!
        res_clean = mod_profiles.apply_loadout(server, {'loadout': clean['id']})
        self.assertEqual(res_clean['removed'], ['Mod A'])
        self.assertFalse((mods / 'ModA.asi').exists())

        # Install Mod B and switch back to Mod A Only -> removes Mod B, restores Mod A + stashed config!
        mod_manager.install(server, {'mod': m2['id'], 'profile': prof['id']})
        prev = mod_profiles.preview_loadout(server, loadout_a['id'])
        self.assertEqual(len(prev['toInstall']), 1)
        self.assertEqual(len(prev['toRemove']), 1)

        res_a = mod_profiles.apply_loadout(server, {'loadout': loadout_a['id']})
        self.assertEqual(res_a['installed'], ['Mod A'])
        self.assertEqual(res_a['removed'], ['Mod B'])
        self.assertTrue((mods / 'ModA.asi').exists())
        self.assertIn('speed=99', cfg_path.read_text(encoding='utf-8'))

        listing = mod_profiles.loadouts_listing(server, prof['id'])
        active = [x for x in listing if x['active']]
        self.assertEqual(len(active), 1)
        self.assertEqual(active[0]['id'], loadout_a['id'])

    def test_file_conflict_scan_override_and_resolution(self):
        prof, _, mods = self._make_profile('LMB')
        m1 = mod_manager.import_zip(server, make_zip({
            'shared.ini': '[hud]\ncolor=red\n',
            'only1.txt': '1',
        }), 'HUD Red')
        m2 = mod_manager.import_zip(server, make_zip({
            'shared.ini': '[hud]\ncolor=blue\n',
            'only2.txt': '2',
        }), 'HUD Blue')

        # Potential conflict detected before either is installed
        conflicts = mod_profiles.scan_conflicts(server, prof['id'])
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(conflicts[0]['severity'], 'potential')

        # Install HUD Red
        mod_manager.install(server, {'mod': m1['id'], 'profile': prof['id']})

        # Default install of HUD Blue without allowOverrides should still raise
        with self.assertRaisesRegex(ValueError, 'already owns'):
            mod_manager.install(server, {'mod': m2['id'], 'profile': prof['id']})

        # Install HUD Blue WITH allowOverrides=True
        mod_manager.install(server, {'mod': m2['id'], 'profile': prof['id'], 'allowOverrides': True})
        self.assertIn('color=blue', (mods / 'shared.ini').read_text(encoding='utf-8'))

        # Conflict is now active with HUD Blue as owner
        conflicts = mod_profiles.scan_conflicts(server, prof['id'])
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(conflicts[0]['severity'], 'active')
        self.assertEqual(conflicts[0]['owner']['mod'], m2['id'])

        # Resolve conflict in favor of HUD Red
        mod_profiles.resolve_conflict(server, {
            'profile': prof['id'],
            'target': conflicts[0]['target'],
            'winner': m1['id'],
        })
        self.assertIn('color=red', (mods / 'shared.ini').read_text(encoding='utf-8'))
        conflicts2 = mod_profiles.scan_conflicts(server, prof['id'])
        self.assertEqual(conflicts2[0]['owner']['mod'], m1['id'])

        # Removing losing mod (HUD Blue) should NOT touch HUD Red's shared.ini!
        mod_manager.remove(server, {'mod': m2['id'], 'profile': prof['id']})
        self.assertTrue((mods / 'shared.ini').exists())
        self.assertIn('color=red', (mods / 'shared.ini').read_text(encoding='utf-8'))

    def test_inline_mod_config_list_read_save_and_reset(self):
        prof, _, mods = self._make_profile('LMB')
        m1 = mod_manager.import_zip(server, make_zip({
            'Radio.asi': b'MZ...ViceHook.dll...',
            'Radio/settings.json': '{"volume": 50}',
            'README.txt': 'ignored readme',
        }), 'Radio Mod')
        mod_manager.install(server, {'mod': m1['id'], 'profile': prof['id']})
        # Also simulate a runtime-generated config file
        (mods / 'Radio.ini').write_text('[audio]\nmute=0\n', encoding='utf-8')

        configs = mod_profiles.list_mod_configs(server, m1['id'])
        rels = {c['relative'] for c in configs}
        self.assertIn('Radio/settings.json', rels)
        self.assertIn('Radio.ini', rels)
        self.assertNotIn('README.txt', rels)

        cur = mod_profiles.read_mod_config(server, m1['id'], prof['id'], 'Radio/settings.json')
        self.assertEqual(cur['content'], '{"volume": 50}')
        self.assertTrue(cur['canReset'])

        # Invalid JSON should fail validation
        with self.assertRaises(Exception):
            mod_profiles.save_mod_config(server, {
                'mod': m1['id'], 'profile': prof['id'], 'relative': 'Radio/settings.json',
                'content': '{broken json', 'revision': cur['revision'],
            })

        # Valid JSON save succeeds and updates tracked hash so removal still works cleanly
        saved = mod_profiles.save_mod_config(server, {
            'mod': m1['id'], 'profile': prof['id'], 'relative': 'Radio/settings.json',
            'content': '{"volume": 85}', 'revision': cur['revision'],
        })
        self.assertTrue(saved['modified'])
        self.assertEqual((mods / 'Radio' / 'settings.json').read_text(encoding='utf-8'), '{"volume": 85}')

        # Reset restores original package default
        reset = mod_profiles.reset_mod_config(server, {
            'mod': m1['id'], 'profile': prof['id'], 'relative': 'Radio/settings.json',
        })
        self.assertFalse(reset['modified'])
        self.assertEqual((mods / 'Radio' / 'settings.json').read_text(encoding='utf-8'), '{"volume": 50}')

        # Clean removal still succeeds without hash mismatch error
        mod_manager.remove(server, {'mod': m1['id'], 'profile': prof['id']})
        self.assertFalse((mods / 'Radio.asi').exists())


if __name__ == '__main__':
    unittest.main()
