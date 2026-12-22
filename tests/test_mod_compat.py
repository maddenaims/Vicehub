"""Unit tests for ViceHook / VISE framework detection, mod classification, and install gating."""
import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import mod_manager
import server


def make_zip(files_dict):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for rel, data in files_dict.items():
            z.writestr(rel, data if isinstance(data, (bytes, bytearray)) else str(data).encode('utf-8'))
    return buf.getvalue()


class ModCompatTests(unittest.TestCase):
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

    def _make_profile(self, name, framework='none'):
        pdir = self.base / name
        mods = pdir / 'mods'
        mods.mkdir(parents=True, exist_ok=True)
        exe = pdir / f'{name.lower()}.exe'
        exe.write_bytes(b'MZ' + b'\x00' * 80)
        if framework in ('vicehook', 'conflict'):
            (mods / 'ViceHook.dll').write_bytes(b'MZvh')
        if framework in ('vise', 'conflict'):
            (pdir / 'vise_core.dll').write_bytes(b'MZvise')
            (pdir / 'xinput1_4.dll').write_bytes(b'MZxin')
            (pdir / 'vise.ini').write_text('[vise]\n', encoding='utf-8')
        prof = server.new_profile(name=name, exe=str(exe), mods=str(mods), saves='')
        server.state['profiles'].append(prof)
        return prof, pdir, mods

    def test_detect_framework_states(self):
        p_none, _, _ = self._make_profile('Clean', 'none')
        p_vh, _, mods_vh = self._make_profile('VH', 'vicehook')
        (mods_vh / 'ViceLuau.asi').write_bytes(b'MZluau')
        p_vise, _, _ = self._make_profile('VISE', 'vise')
        p_conf, _, _ = self._make_profile('Both', 'conflict')

        self.assertEqual(mod_manager.detect_framework(p_none)['framework'], 'none')
        fw_vh = mod_manager.detect_framework(p_vh)
        self.assertEqual(fw_vh['framework'], 'vicehook')
        self.assertTrue(fw_vh['hasViceLuau'])
        self.assertEqual(mod_manager.detect_framework(p_vise)['framework'], 'vise')
        fw_conf = mod_manager.detect_framework(p_conf)
        self.assertEqual(fw_conf['framework'], 'conflict')
        self.assertTrue(fw_conf['conflictFile'].lower().endswith('vicehook.dll'))

    def test_classify_loaders_and_mods(self):
        vh_loader = mod_manager.import_zip(server, make_zip({'ViceHook.dll': b'MZ', 'ViceMenu.asi': b'MZ'}), 'ViceHook 0.26')
        self.assertTrue(vh_loader['compatibility']['isLoader'])
        self.assertEqual(vh_loader['compatibility']['loaderFramework'], 'vicehook')

        vise_loader = mod_manager.import_zip(server, make_zip({'vise_core.dll': b'MZ', 'xinput1_4.dll': b'MZ'}), 'VISE 1.7')
        self.assertTrue(vise_loader['compatibility']['isLoader'])
        self.assertEqual(vise_loader['compatibility']['loaderFramework'], 'vise')

        vise_mod = mod_manager.import_zip(server, make_zip({'Cool.asi': b'MZ...vise_core.dll...'}), 'VISE C++ Mod')
        self.assertEqual(vise_mod['compatibility']['compat'], ['vise'])

        vh_lua = mod_manager.import_zip(server, make_zip({'scripts/myscript/main.lua': 'print("hi")'}), 'Lua 5.4 Mod')
        self.assertEqual(vh_lua['compatibility']['compat'], ['vicehook'])

        dual_asi = mod_manager.import_zip(server, make_zip({'Kerosene.asi': b'MZ...ViceHook.dll...', 'ViceHook.dll': b'MZold'}), 'Kerosene')
        self.assertEqual(dual_asi['compatibility']['compat'], ['vicehook', 'vise'])
        self.assertTrue(dual_asi['compatibility']['bundlesViceHook'])

        uni = mod_manager.import_zip(server, make_zip({'textures/road.dds': b'DDS '}), 'Road Textures')
        self.assertEqual(uni['compatibility']['compat'], ['any'])

    def test_blocking_incompatible_and_conflict(self):
        p_vh, _, _ = self._make_profile('VH', 'vicehook')
        p_vise, _, _ = self._make_profile('VISE', 'vise')
        p_conf, _, _ = self._make_profile('Conf', 'conflict')

        vise_mod = mod_manager.import_zip(server, make_zip({'ViseOnly.asi': b'MZ...vise_core.dll...'}), 'VISE Only')
        vh_mod = mod_manager.import_zip(server, make_zip({'scripts/hello/main.lua': 'return 1'}), 'VH Lua')
        vh_loader = mod_manager.import_zip(server, make_zip({'ViceHook.dll': b'MZ', 'ViceLua.asi': b'MZ'}), 'ViceHook')

        with self.assertRaisesRegex(ValueError, 'requires VISE'):
            mod_manager.plan(server, vise_mod['id'], p_vh['id'])
        with self.assertRaisesRegex(ValueError, 'requires ViceHook'):
            mod_manager.plan(server, vh_mod['id'], p_vise['id'])
        with self.assertRaisesRegex(ValueError, 'Switch framework first'):
            mod_manager.plan(server, vh_loader['id'], p_vise['id'])
        with self.assertRaisesRegex(ValueError, 'conflict'):
            mod_manager.plan(server, vh_mod['id'], p_conf['id'])

    def test_auto_strip_vicehook_and_vise_routing(self):
        p_vise, pdir_vise, mods_vise = self._make_profile('VISE', 'vise')
        p_vh, _, mods_vh = self._make_profile('VH', 'vicehook')

        dual = mod_manager.import_zip(server, make_zip({
            'MyMod.asi': b'MZ...ViceHook.dll...',
            'MyMod/config.ini': 'a=1',
            'helper.luau': 'print("ok")',
            'ViceHook.dll': b'MZbundled',
        }), 'Dual Mod')

        # On VISE: bundled ViceHook.dll is skipped, .asi + companion folder go to plugins/, .luau goes to scripts/
        _, _, _, entries, compat_info, skipped = mod_manager.plan_with_compat(server, dual['id'], p_vise['id'])
        self.assertEqual(len(skipped), 1)
        self.assertEqual(skipped[0]['relative'], 'ViceHook.dll')
        targets = {e['relative']: Path(e['target']) for e in entries}
        self.assertEqual(targets['MyMod.asi'], pdir_vise / 'plugins' / 'MyMod.asi')
        self.assertEqual(targets['MyMod/config.ini'], pdir_vise / 'plugins' / 'MyMod' / 'config.ini')
        self.assertEqual(targets['helper.luau'], pdir_vise / 'scripts' / 'helper.luau')

        # On ViceHook: bundled ViceHook.dll is skipped to protect existing ViceHook.dll
        _, _, _, vh_entries, _, vh_skipped = mod_manager.plan_with_compat(server, dual['id'], p_vh['id'])
        self.assertEqual(len(vh_skipped), 1)
        self.assertTrue(all(Path(e['target']).parent.resolve() in (mods_vh.resolve(), (mods_vh / 'MyMod').resolve()) for e in vh_entries))

    def test_fix_conflict_and_switch_framework(self):
        p_conf, pdir_conf, mods_conf = self._make_profile('Conf', 'conflict')
        fw = mod_manager.fix_framework_conflict(server, p_conf['id'])
        self.assertEqual(fw['framework'], 'vise')
        self.assertFalse((mods_conf / 'ViceHook.dll').exists())

        res = mod_manager.switch_framework(server, p_conf['id'], 'vicehook')
        self.assertEqual(res['framework']['framework'], 'vicehook')
        self.assertTrue((mods_conf / 'ViceHook.dll').is_file())
        self.assertFalse(res['missingLoader'])
        self.assertFalse((pdir_conf / 'vise_core.dll').exists())
        self.assertFalse((pdir_conf / 'xinput1_4.dll').exists())

    def test_manual_override_and_reset(self):
        uni = mod_manager.import_zip(server, make_zip({'readme.txt': 'hi'}), 'Manual Test')
        self.assertEqual(uni['compatibility']['compat'], ['any'])
        comp = mod_manager.set_compatibility(server, {'mod': uni['id'], 'compat': 'vise'})
        self.assertEqual(comp['compat'], ['vise'])
        self.assertTrue(comp['manualOverride'])
        comp2 = mod_manager.set_compatibility(server, {'mod': uni['id'], 'compat': 'auto'})
        self.assertEqual(comp2['compat'], ['any'])
        self.assertFalse(comp2['manualOverride'])

    def test_vise_bundle_wrapper_folder_stripped(self):
        p_none, pdir, _ = self._make_profile('CleanLMB', 'none')
        bin_dir = pdir / 'bin'
        bin_dir.mkdir(exist_ok=True)
        (bin_dir / 'larp.exe').write_bytes(b'MZ')
        vise_pkg = mod_manager.import_zip(server, make_zip({
            'VISE-Runner-Bundle-0.9.7-windows-x64/xinput1_4.dll': b'MZ',
            'VISE-Runner-Bundle-0.9.7-windows-x64/vise_core.dll': b'MZ',
            'VISE-Runner-Bundle-0.9.7-windows-x64/ViceHook.dll': b'MZ',
            'VISE-Runner-Bundle-0.9.7-windows-x64/vise.ini': '[vise]\ntick_hz=60\n',
            'VISE-Runner-Bundle-0.9.7-windows-x64/plugins/vise-menu.asi': b'MZ',
        }), 'VISE')
        _, _, _, entries, _, _ = mod_manager.plan_with_compat(server, vise_pkg['id'], p_none['id'], mode='root')
        targets = {e['relative']: Path(e['target']) for e in entries}
        self.assertEqual(targets['vise_core.dll'], bin_dir / 'vise_core.dll')
        self.assertEqual(targets['xinput1_4.dll'], bin_dir / 'xinput1_4.dll')
        self.assertEqual(targets['ViceHook.dll'], bin_dir / 'ViceHook.dll')
        self.assertEqual(targets['plugins/vise-menu.asi'], bin_dir / 'plugins' / 'vise-menu.asi')

        # After installing VISE into bin/, a dual mod with README.md + .asi + scripts/ must route cleanly
        mod_manager.install(server, {'mod': vise_pkg['id'], 'profile': p_none['id'], 'mode': 'root'})
        apple = mod_manager.import_zip(server, make_zip({
            'README.md': '# AppleMusicVI',
            'AppleMusicVI.asi': b'MZ...ViceHook.dll...',
            'AppleMusicVI/AppleRadio.dll': b'MZ',
            'scripts/spotify_phone/icon.png': b'PNG',
        }), 'AppleMusicVI')
        _, _, _, a_entries, _, _ = mod_manager.plan_with_compat(server, apple['id'], p_none['id'], mode='mods')
        a_targets = {e['relative']: Path(e['target']) for e in a_entries}
        self.assertEqual(a_targets['AppleMusicVI.asi'], bin_dir / 'plugins' / 'AppleMusicVI.asi')
        self.assertEqual(a_targets['AppleMusicVI/AppleRadio.dll'], bin_dir / 'plugins' / 'AppleMusicVI' / 'AppleRadio.dll')
        self.assertEqual(a_targets['scripts/spotify_phone/icon.png'], bin_dir / 'plugins' / 'scripts' / 'spotify_phone' / 'icon.png')
        self.assertNotIn('README.md', a_targets)  # Generic docs stay in the retained package.


if __name__ == '__main__':
    unittest.main()
