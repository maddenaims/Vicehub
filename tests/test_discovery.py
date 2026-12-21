import importlib.util, json, os, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('hub_discovery', Path(__file__).resolve().parent.parent/'server.py')
hub = importlib.util.module_from_spec(spec); sys.modules['hub_discovery'] = hub; spec.loader.exec_module(hub)
d = hub.discovery


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        hub.DATA = self.root/'hub/data'; hub.DATA.mkdir(parents=True); hub.CONFIG = hub.DATA/'workspace-v2.json'
        hub.state = hub.initial()
        env = patch.dict(os.environ, APPDATA=str(self.root/'roaming'), LOCALAPPDATA=str(self.root/'local')); env.start(); self.addCleanup(env.stop)

    def mk(self, rel, text=''):
        p = self.root/rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text, encoding='utf-8'); return p

    def test_first_run_has_no_launchers(self):
        self.assertEqual(hub.initial()['profiles'], [])

    def test_ensure_hub_folders_creates_mods_and_saves(self):
        hub.DATA = self.root/'fresh_hub/data'
        hub.ensure_hub_folders()
        for sub in ('mods', 'saves', 'packages', 'backups', 'presets', 'staging'):
            self.assertTrue((hub.DATA/sub).is_dir(), f'Expected hub folder {sub}')

    def test_scan_and_add_portable_launchers(self):
        a = self.mk('games/a/larp-launcher.exe'); self.mk('games/a/lmb.toml'); self.mk('games/b/larp-launcher.exe'); self.mk('games/other/setup.exe')
        (self.root/'games/a/mods').mkdir(); (self.root/'games/a/data/7952987A/saves').mkdir(parents=True)
        found = d.scan([self.root/'games'])
        self.assertEqual(len(found), 2)
        self.assertEqual((hub.add_found(found), hub.add_found(found)), (2, 0))
        p = next(p for p in hub.state['profiles'] if Path(p['exe']) == a)
        self.assertEqual(p['saves'], str(a.parent/'data/7952987A/saves')); self.assertEqual(p['mods'], str(a.parent/'mods'))
        self.assertEqual([Path(f).name for f in p['settingsFiles']], ['lmb.toml']); self.assertFalse(p.get('sync'))
        self.assertEqual(len({p['name'] for p in hub.state['profiles']}), 2)
        # Launcher b had no mods/saves folders yet — add_found should create them automatically.
        pb = next(p for p in hub.state['profiles'] if Path(p['exe']) != a)
        self.assertTrue(Path(pb['mods']).is_dir())
        self.assertTrue(Path(pb['saves']).is_dir())

    def test_vodka_uses_its_configured_data_folder(self):
        exe = self.mk('v/vodka-launcher.exe'); saves = self.root/'elsewhere/7952987A/saves'; saves.mkdir(parents=True)
        self.mk('roaming/app.skuza.vodka/launcher-config.json', json.dumps({'paths': {'dataDir': str(self.root/'elsewhere')}}))
        self.assertEqual(d.locate(exe)['saves'], str(saves))

    def test_unset_launchers_do_not_guess_when_readonly(self):
        found = d.locate(self.mk('am/AmericasLauncher.exe')); self.assertEqual((found['saves'], found['mods']), ('', ''))
        self.assertEqual(d.locate(self.mk('v/vodka-launcher.exe'))['saves'], '')

    def test_complete_creates_missing_mod_and_save_folders(self):
        v_exe = self.mk('fresh_vodka/vodka-launcher.exe')
        vp = hub.new_profile(name='VODKA', exe=str(v_exe))
        d.complete(vp, create_missing=True)
        self.assertTrue(Path(vp['mods']).is_dir())
        self.assertTrue(Path(vp['saves']).is_dir())
        self.assertEqual(Path(vp['mods']), v_exe.parent/'mods')

        vs_exe = self.mk('fresh_vs/victory-suspect-launcher.exe')
        vsp = hub.new_profile(name='Victory Suspect', exe=str(vs_exe))
        d.complete(vsp, create_missing=True)
        self.assertTrue(Path(vsp['mods']).is_dir())
        self.assertTrue(Path(vsp['saves']).is_dir())

        # Americas is a runner manager and should stay unset.
        am_exe = self.mk('fresh_am/AmericasLauncher.exe')
        amp = hub.new_profile(name='Americas', exe=str(am_exe))
        d.complete(amp, create_missing=True)
        self.assertEqual((amp['saves'], amp['mods']), ('', ''))

    def test_complete_keeps_chosen_paths(self):
        exe = self.mk('x/custom.exe'); (self.root/'x/saves').mkdir(); ini = self.mk('x/game.ini')
        p = hub.new_profile(exe=str(exe), saves='C:\\chosen'); d.complete(p)
        self.assertEqual(p['saves'], 'C:\\chosen'); self.assertEqual(p['settingsFiles'], [str(ini)])

    def test_directory_can_create_new_folder(self):
        target = self.root/'custom_setup/mods'
        self.assertFalse(target.exists())
        created = hub.directory(str(target), create=True)
        self.assertEqual(created, target.resolve())
        self.assertTrue(target.is_dir())

    def test_from_shortcuts_finds_launcher_in_lnk(self):
        exe = self.mk('deep/hidden/folder/vodka-launcher.exe')
        sc_dir = self.root/'shortcuts'; sc_dir.mkdir()
        (sc_dir/'VODKA.lnk').write_bytes(b'\x4c\x00\x00\x00' + str(exe).encode('utf-16-le') + b'\x00\x00')
        found = d.from_shortcuts([sc_dir])
        self.assertEqual([p.resolve() for p in found], [exe.resolve()])

    def test_auto_discover_runs_once_on_empty_profiles(self):
        exe = self.mk('auto/vodka-launcher.exe')
        with patch.object(d, 'discover', return_value=[exe]) as mock_disc:
            self.assertEqual(hub.auto_discover(), 1)
            self.assertEqual(len(hub.state['profiles']), 1)
            self.assertTrue(hub.state.get('autoDiscovered'))
            # Removing the launcher should not trigger auto_discover again.
            hub.remove_profile(hub.state['profiles'][0])
            self.assertEqual(hub.auto_discover(), 0)
            mock_disc.assert_called_once()

    def test_remove_profile_keeps_files(self):
        exe = self.mk('x/custom.exe'); p = hub.new_profile(name='X', exe=str(exe)); hub.state['profiles'].append(p)
        hub.remove_profile(p)
        self.assertEqual(hub.state['profiles'], []); self.assertTrue(exe.exists())

    def test_risky_recording_options_start_off(self):
        s = hub.recordings.settings(hub)
        self.assertFalse(s['autoFile'] or s['autoStart'] or s['cfxControl'])


if __name__ == '__main__': unittest.main()
