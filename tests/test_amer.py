import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import mod_manager
import mod_profiles
import save_manager


class AmerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for d in ('bin', 'game files', 'mods'):
            (self.root / d).mkdir()
        self.game = self.root / 'game files'
        self.title = self.game / 'game_scarlett_master.exe'
        self.title.touch()
        self.exe = self.root / 'AmerLauncher.exe'
        self.exe.touch()
        self.profile = dict(id='am', exe=str(self.exe), mods=str(self.root / 'mods'))
        self.runner = self.root / 'bin/larp.exe'
        self.runner.touch()
        self.config = self.root / 'launcher-config.ini'

    def test_direct(self):
        self.assertIsNone(save_manager.direct_command(self.profile))
        self.assertTrue(save_manager.direct_command(self.profile, str(self.game)))
        (self.root / 'game-dir.txt').write_text(str(self.game), encoding='utf-8-sig')
        self.config.write_text('[launcher]\nconsole = series-s\nskip_intro = true\ndisabled_mods = disabled.dll')
        argv, cwd, env, log = save_manager.direct_command(self.profile)
        self.assertEqual(argv, [str(self.runner), 'run', str(self.title), '--console', 'series-s', '--execute', '--', '-skipToIIS'])
        self.assertEqual(cwd, self.root)
        self.assertEqual(env['LARP_MODS_DISABLED'], 'disabled.dll')
        self.assertEqual(env['LARP_DATA_DIR'], str(self.root / 'data'))
        self.config.write_text('gpu_mode = Legacy')
        self.assertIsNone(save_manager.direct_command(self.profile))

    def test_mods_and_vise_reach_the_ray_tracing_off_runner(self):
        legacy = self.root / 'bin/legacy'
        legacy.mkdir()
        (legacy / 'larp-legacy.exe').touch()
        (self.root / 'mods/ViceHook.dll').write_text('hook')
        for name in ('vise_core.dll', 'xinput1_4.dll', 'vise.ini'):
            (self.root / 'bin' / name).write_text(name)
        (self.root / 'bin/plugins').mkdir()
        (self.root / 'bin/plugins/vise-menu.asi').write_text('menu')
        mod_manager.share_amer_mods(self.profile)
        mod_manager.share_amer_mods(self.profile)
        self.assertEqual((self.root / 'bin/mods/ViceHook.dll').read_text(), 'hook')
        self.assertEqual((legacy / 'xinput1_4.dll').read_text(), 'xinput1_4.dll')
        self.assertEqual((legacy / 'plugins/vise-menu.asi').read_text(), 'menu')
        # VISE removed: only the copies and links go; the originals stay.
        (self.root / 'bin/vise_core.dll').unlink()
        mod_manager.share_amer_mods(self.profile)
        self.assertFalse((legacy / 'xinput1_4.dll').exists())
        self.assertFalse((legacy / 'plugins').exists())
        self.assertTrue((self.root / 'bin/plugins/vise-menu.asi').is_file())
        self.assertTrue((self.root / 'bin/xinput1_4.dll').is_file())

    def test_sharing_leaves_other_files_alone(self):
        legacy = self.root / 'bin/legacy'
        legacy.mkdir()
        (legacy / 'larp-legacy.exe').touch()
        (self.root / 'bin/mods').mkdir()
        (self.root / 'bin/mods/trainer.asi').write_text('theirs')
        (self.root / 'mods/trainer.asi').write_text('root')
        (self.root / 'mods/other.asi').write_text('other')
        mod_manager.share_amer_mods(self.profile)
        self.assertEqual((self.root / 'bin/mods/trainer.asi').read_text(), 'theirs')
        self.assertEqual((self.root / 'bin/mods/other.asi').read_text(), 'other')
        (self.root / 'mods/other.asi').unlink()
        mod_manager.share_amer_mods(self.profile)
        self.assertFalse((self.root / 'bin/mods/other.asi').exists())
        self.assertTrue((self.root / 'bin/mods/trainer.asi').is_file())

    @patch.object(mod_manager, 'listing', return_value=[])
    def test_mod_health(self, listing):
        self.runner.rename(self.root / 'bin/AmerAsli.exe')
        self.assertEqual(mod_manager.runner_bin_dir(self.profile), self.root / 'bin')
        self.config.write_text('disabled_mods = ViceHook.dll')
        (self.root / 'mods/ViceHook.dll').touch()
        hub = SimpleNamespace(state={'profiles':[self.profile]})
        self.assertIn('Disabled in AMER', str(mod_profiles.health(hub,'am')['rows']))
        self.config.write_text('')
        self.assertFalse(mod_profiles.health(hub,'am')['rows'])
        (self.root / 'mods/ViceHook.dll').unlink()
        (self.root / 'bin/vise_core.dll').touch()
        self.assertIn('xinput1_4.dll', str(mod_profiles.health(hub,'am')['rows']))
