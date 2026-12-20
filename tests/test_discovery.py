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

    def test_scan_and_add_portable_launchers(self):
        a = self.mk('games/a/larp-launcher.exe'); self.mk('games/a/lmb.toml'); self.mk('games/b/larp-launcher.exe'); self.mk('games/other/setup.exe')
        (self.root/'games/a/mods').mkdir(); (self.root/'games/a/data/7952987A/saves').mkdir(parents=True)
        found = d.scan([self.root/'games'])
        self.assertEqual(len(found), 2)
        self.assertEqual((hub.add_found(found), hub.add_found(found)), (2, 0))
        p = next(p for p in hub.state['profiles'] if Path(p['exe']) == a)
        self.assertEqual(p['saves'], str(a.parent/'data/7952987A/saves')); self.assertEqual(p['mods'], str(a.parent/'mods'))
        self.assertEqual([Path(f).name for f in p['settingsFiles']], ['lmb.toml']); self.assertFalse(p['sync'])
        self.assertEqual(len({p['name'] for p in hub.state['profiles']}), 2)

    def test_vodka_uses_its_configured_data_folder(self):
        exe = self.mk('v/vodka-launcher.exe'); saves = self.root/'elsewhere/7952987A/saves'; saves.mkdir(parents=True)
        self.mk('roaming/app.skuza.vodka/launcher-config.json', json.dumps({'paths': {'dataDir': str(self.root/'elsewhere')}}))
        self.assertEqual(d.locate(exe)['saves'], str(saves))

    def test_unset_launchers_do_not_guess(self):
        found = d.locate(self.mk('am/AmericasLauncher.exe')); self.assertEqual((found['saves'], found['mods']), ('', ''))
        self.assertEqual(d.locate(self.mk('v/vodka-launcher.exe'))['saves'], '')

    def test_complete_keeps_chosen_paths(self):
        exe = self.mk('x/custom.exe'); (self.root/'x/saves').mkdir(); ini = self.mk('x/game.ini')
        p = hub.new_profile(exe=str(exe), saves='C:\\chosen'); d.complete(p)
        self.assertEqual(p['saves'], 'C:\\chosen'); self.assertEqual(p['settingsFiles'], [str(ini)])

    def test_remove_profile_keeps_files(self):
        exe = self.mk('x/custom.exe'); p = hub.new_profile(name='X', exe=str(exe)); hub.state['profiles'].append(p)
        hub.remove_profile(p)
        self.assertEqual(hub.state['profiles'], []); self.assertTrue(exe.exists())

    def test_risky_recording_options_start_off(self):
        s = hub.recordings.settings(hub)
        self.assertFalse(s['autoFile'] or s['autoStart'] or s['cfxControl'])


if __name__ == '__main__': unittest.main()
