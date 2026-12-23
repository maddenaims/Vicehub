"""The My mods screen: per-launcher mod switches and trainer tick boxes."""
import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import mod_manager
import mod_profiles
import mod_switches
import server


def make_zip(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        for rel, data in files.items():
            z.writestr(rel, data)
    return buf.getvalue()


KEROSENE = make_zip({'mods/Kerosene.asi': b'MZ kerosene', 'mods/Kerosene/items.txt': b'x',
                     'licenses/Kerosene-LICENSE.txt': b'MIT'})


class SwitchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.orig = server.DATA, server.state
        server.DATA = self.base / 'hub_data'
        server.ensure_hub_folders()
        server.state = server.initial()
        server.state['profiles'] = []
        patcher = patch.object(server.save_manager, 'running_game', return_value={'running': False})
        self.running = patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        server.DATA, server.state = self.orig
        self.tmp.cleanup()

    def launcher(self, name, framework=''):
        root = self.base / name
        mods = root / 'mods'
        mods.mkdir(parents=True)
        exe = root / f'{name}.exe'
        exe.write_bytes(b'MZ')
        if framework == 'vicehook':
            (mods / 'ViceHook.dll').write_bytes(b'MZvh')
        prof = server.new_profile(name=name, exe=str(exe), mods=str(mods), saves='')
        server.state['profiles'].append(prof)
        return prof, root, mods

    def package(self, name, files):
        return mod_manager.import_zip(server, make_zip(files), name)['id']

    def vise(self):
        return self.package('VISE', {
            'vise_core.dll': b'MZ core', 'xinput1_4.dll': b'MZ proxy', 'ViceHook.dll': b'MZ bridge',
            'vise.ini': '[vise]\n', 'plugins/vise-menu.asi': b'MZ menu', 'optional/kerosene.zip': KEROSENE})

    def toggle(self, prof, mid, on, **extra):
        return mod_switches.set_mod(server, dict(profile=prof['id'], mod=mid, on=on, **extra))

    def tick(self, prof, trainer, on, **extra):
        return mod_switches.set_trainer(server, dict(profile=prof['id'], trainer=trainer, on=on, **extra))

    def cell(self, kind, ident, prof):
        row = next(x for x in mod_switches.view(server)[kind] if x['id'] == ident)
        return row['cells'][prof['id']]

    def framework(self, prof):
        return mod_manager.detect_framework(prof)['framework']

    def test_switch_is_per_launcher(self):
        a, _, amods = self.launcher('A', 'vicehook')
        b, _, bmods = self.launcher('B', 'vicehook')
        mid = self.package('Demo', {'Demo.asi': b'MZ ViceHook.dll', 'Demo/config.ini': 'speed=1\n'})
        self.toggle(a, mid, True)
        self.assertTrue((amods / 'Demo.asi').is_file())
        self.assertFalse((bmods / 'Demo.asi').exists())
        self.assertTrue(self.cell('mods', mid, a)['on'])
        self.assertFalse(self.cell('mods', mid, b)['on'])
        (amods / 'Demo' / 'config.ini').write_text('speed=9\n')
        self.toggle(a, mid, False)
        self.assertFalse((amods / 'Demo.asi').exists())
        self.assertEqual((amods / 'ViceHook.dll').read_bytes(), b'MZvh')
        self.toggle(a, mid, True)
        self.assertEqual((amods / 'Demo' / 'config.ini').read_text(), 'speed=9\n', 'settings survive off and on')

    def test_first_mod_sets_up_vise_and_turning_it_off_keeps_vise(self):
        a, root, _ = self.launcher('A')
        self.vise()
        mid = self.package('Script', {'scripts/hello.luau': 'print(1)'})
        result = self.toggle(a, mid, True)
        self.assertIn('Also set up: VISE', result['message'])
        self.assertEqual(self.framework(a), 'vise')
        self.toggle(a, mid, False)
        self.assertFalse((root / 'scripts' / 'hello.luau').exists())
        self.assertEqual(self.framework(a), 'vise')

    def test_vise_menu_tick_and_untick(self):
        a, root, _ = self.launcher('A')
        self.vise()
        self.tick(a, 'visemenu', True)
        menu = root / 'plugins' / 'vise-menu.asi'
        self.assertTrue(menu.is_file())
        self.assertTrue(self.cell('trainers', 'visemenu', a)['on'])
        self.tick(a, 'visemenu', False)
        self.assertFalse(menu.exists())
        self.assertTrue((root / 'plugins' / '.disabled' / 'vise-menu.asi').is_file())
        self.assertFalse(self.cell('trainers', 'visemenu', a)['on'])
        health = mod_profiles.health(server, a['id'], quick=True)
        self.assertEqual([r for r in health['rows'] if r['issues']], [], 'no nagging before Play')
        mid = self.package('Script', {'scripts/hello.luau': 'print(1)'})
        self.toggle(a, mid, True)
        self.assertFalse(menu.exists(), 'turning on a mod does not bring the trainer back')
        self.tick(a, 'visemenu', True)
        self.assertEqual(menu.read_bytes(), b'MZ menu')

    def test_vise_menu_uses_f8_but_keeps_a_chosen_key(self):
        a, root, _ = self.launcher('A')
        self.vise()
        self.assertIn('F8', self.tick(a, 'visemenu', True)['message'])
        settings = root / 'plugins' / 'vise-menu-settings.json'
        settings.write_text('{"ui": {"toggle_vk": 36}, "tuning": {"godmode": true}}')
        self.assertIn('Home', self.tick(a, 'visemenu', True)['message'])
        settings.write_text('{"ui": {"toggle_vk": 45}, "tuning": {"godmode": true}}')
        self.assertIn('F8', self.tick(a, 'visemenu', True)['message'])
        self.assertIn('godmode', settings.read_text())

    def test_kerosene_tick_unpacks_from_vise(self):
        a, root, _ = self.launcher('A')
        self.vise()
        self.tick(a, 'kerosene', True)
        self.assertEqual((root / 'plugins' / 'Kerosene.asi').read_bytes(), b'MZ kerosene')
        self.assertTrue((root / 'plugins' / 'Kerosene' / 'items.txt').is_file())
        settings = (root / 'plugins' / 'Kerosene' / 'settings.ini').read_text()
        self.assertIn('update_check=0', settings)
        self.assertIn('clean_key=none', settings)
        self.assertEqual((root / 'ViceHook.ini').read_bytes(), b'[keys]\r\nreload_key=145\r\n')
        self.tick(a, 'kerosene', False)
        self.assertFalse((root / 'plugins' / 'Kerosene.asi').exists())
        self.tick(a, 'kerosene', True)
        self.assertTrue((root / 'plugins' / 'Kerosene.asi').is_file())

    def test_trainer_on_vicehook_launcher_moves_it_to_vise_and_keeps_mods(self):
        a, root, mods = self.launcher('A', 'vicehook')
        self.vise()
        mid = self.package('Demo', {'Demo.asi': b'MZ ViceHook.dll'})
        self.toggle(a, mid, True)
        self.tick(a, 'visemenu', True)
        self.assertEqual(self.framework(a), 'vise')
        self.assertTrue((root / 'plugins' / 'Demo.asi').is_file())
        self.assertTrue(self.cell('mods', mid, a)['on'])

    def test_clash_asks_first_and_changes_nothing(self):
        a, root, mods = self.launcher('A', 'vicehook')
        self.vise()
        only_vh = self.package('Lua', {'thing.lua': 'x=1'})
        only_vise = self.package('New', {'scripts/n.luau': 'ScriptHook-VI'})
        pkg_root, data = mod_manager.package(server, only_vise)
        data['compatibility'] = dict(data['compatibility'], compat=['vise'])
        mod_manager.save(pkg_root, data)
        pkg_root, data = mod_manager.package(server, only_vh)
        data['compatibility'] = dict(data['compatibility'], compat=['vicehook'])
        mod_manager.save(pkg_root, data)
        with patch.object(mod_profiles, '_requirements', side_effect=lambda *a: []), \
             patch.object(mod_manager, 'check_dependencies', return_value=dict(ok=True, missing=[])):
            self.toggle(a, only_vh, True)
            result = self.toggle(a, only_vise, True)
            self.assertEqual(result['choice']['turnsOff'], ['Lua'])
            self.assertEqual(self.framework(a), 'vicehook')
            self.assertTrue((mods / 'thing.lua').is_file())
            result = self.toggle(a, only_vise, True, confirm=True)
        self.assertEqual(self.framework(a), 'vise')
        self.assertFalse((mods / 'thing.lua').exists())
        self.assertTrue((root / 'scripts' / 'n.luau').is_file())
        self.assertIn('Turned off: Lua', result['message'])

    def test_two_mods_with_the_same_file(self):
        a, _, mods = self.launcher('A', 'vicehook')
        one = self.package('One', {'Same.asi': b'MZ one ViceHook.dll'})
        two = self.package('Two', {'Same.asi': b'MZ two ViceHook.dll'})
        self.toggle(a, one, True)
        self.assertEqual(self.toggle(a, two, True)['choice']['turnsOff'], ['One'])
        self.toggle(a, two, True, confirm=True)
        self.assertIn(b'two', (mods / 'Same.asi').read_bytes())
        self.assertFalse(self.cell('mods', one, a)['on'])

    def test_game_running_blocks_changes(self):
        a, _, mods = self.launcher('A', 'vicehook')
        mid = self.package('Demo', {'Demo.asi': b'MZ ViceHook.dll'})
        self.running.return_value = {'running': True}
        with self.assertRaisesRegex(ValueError, 'Close the game'):
            self.toggle(a, mid, True)
        self.assertFalse((mods / 'Demo.asi').exists())

    def test_failed_trainer_leaves_launcher_as_it_was(self):
        a, root, mods = self.launcher('A', 'vicehook')
        self.package('VISE', {'vise_core.dll': b'MZ core', 'xinput1_4.dll': b'MZ proxy'})
        with self.assertRaisesRegex(ValueError, 'Kerosene'):
            self.tick(a, 'kerosene', True)
        self.assertEqual(self.framework(a), 'vicehook')
        self.assertFalse((root / 'vise_core.dll').exists())

    def test_screen_lists_only_real_mods(self):
        self.launcher('A')
        self.vise()
        self.package('Kerosene', {'mods/Kerosene.asi': b'MZ', 'mods/ViceHook.dll': b'MZ'})
        mid = self.package('Demo', {'Demo.asi': b'MZ'})
        self.assertEqual([m['id'] for m in mod_switches.view(server)['mods']], [mid])


    def test_switching_loader_always_asks_and_names_the_trainers(self):
        a, root, _ = self.launcher('A')
        self.vise()
        self.tick(a, 'visemenu', True)
        mid = self.package('Lua', {'thing.lua': 'x=1'})
        choice = self.toggle(a, mid, True)['choice']
        self.assertEqual(choice['turnsOff'], ['VISE Menu (trainer)'])
        self.assertEqual(self.framework(a), 'vise')
        self.assertTrue((root / 'plugins' / 'vise-menu.asi').is_file())


if __name__ == '__main__':
    unittest.main()
