"""Repairing installs made by Vicehub 2.9.0 and earlier."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))

import mod_manager
import repair
import server
from test_mod_switches import SwitchTests as _Base


class RepairTests(_Base):
    def old_install(self, prof, mid):
        """Copy a mod the way 2.9.0 did: its folder rules, and no special places."""
        with patch.object(mod_manager, 'automatic_prefix', repair._old_prefix), \
                patch.object(mod_manager, 'special_routes', lambda *a: {}), \
                patch.object(mod_manager, 'own_installer', lambda files: ''), \
                patch.object(mod_manager, 'has_vise_package', lambda files: False):
            mod_manager.install(server, dict(mod=mid, profile=prof['id'], mode='mods', prefix=''))

    def setup_vise(self):
        prof, root, mods = self.launcher('A')
        self.vise()
        self.toggle(prof, self.package('Seed', {'scripts/seed.luau': 'x'}), True)
        return prof, root, mods

    def installs(self, mid):
        return mod_manager.package(server, mid)[1]['installations']

    def placed(self, mid):
        return [Path(r['target']) for r in self.installs(mid)[0]['files']]

    def test_wrapped_zip_is_unwrapped_once_and_a_dry_run_writes_nothing(self):
        prof, root, mods = self.setup_vise()
        mid = self.package('Wrapped', {'Pack-1.0/scripts/a.luau': 'print(1)', 'Pack-1.0/README.txt': 'hi'})
        self.old_install(prof, mid)
        old = next(x for x in self.placed(mid) if x.name == 'a.luau')
        self.assertIn('Pack-1.0', old.parts)
        dry = repair.run(server, apply=False)
        self.assertEqual(len(dry['fixed']), 1)
        self.assertTrue(old.is_file())
        self.assertFalse((server.DATA / 'repair-backups').exists())
        self.assertFalse((server.DATA / 'mod-repair.json').exists())
        result = repair.run(server)
        self.assertEqual((len(result['fixed']), result['attention']), (1, []))
        self.assertTrue((mod_manager.runner_bin_dir(prof) / 'scripts' / 'a.luau').is_file())
        self.assertFalse((mod_manager.runner_bin_dir(prof) / 'scripts' / 'Pack-1.0').exists())
        self.assertTrue(self.installs(mid), 'stays on')
        self.assertTrue(list((server.DATA / 'repair-backups').glob('*/done.json')))
        self.assertEqual(repair.summary(server)['fixed'], result['fixed'])
        repair.dismiss(server)
        self.assertIsNone(repair.summary(server))
        self.assertEqual(repair.run(server, apply=False)['fixed'], [], 'nothing left to fix')

    def test_edited_file_leaves_the_mod_alone(self):
        prof, _, mods = self.setup_vise()
        mid = self.package('Wrapped', {'Pack/scripts/a.luau': 'print(1)'})
        self.old_install(prof, mid)
        old = self.placed(mid)[0]
        old.write_text('mine')
        result = repair.run(server)
        self.assertEqual(result['fixed'], [])
        self.assertIn('scripts/a.luau', result['attention'][0])
        self.assertEqual(old.read_text(), 'mine')

    def test_vise_package_and_both_halves_are_rebuilt(self):
        prof, root, mods = self.setup_vise()
        pkg = self.package('Phone', {'shrike/vise.mod.json': '{"id": "shrike"}', 'shrike/main.luau': 'x'})
        both = self.package('Both', {'bin/plugins/a.asi': 'MZ', 'mods/b.luau': 'y'})
        self.old_install(prof, pkg)
        self.old_install(prof, both)
        self.assertFalse((mods / 'b.luau').exists())
        result = repair.run(server)
        self.assertEqual((len(result['fixed']), result['attention']), (2, []))
        self.assertTrue((mod_manager.runner_bin_dir(prof) / 'packages' / 'shrike' / 'main.luau').is_file())
        self.assertTrue((mods / 'b.luau').is_file())
        self.assertTrue((mod_manager.runner_bin_dir(prof) / 'plugins' / 'a.asi').is_file())

    def test_installer_only_mod_shows_off_and_keeps_user_files(self):
        prof, _, mods = self.setup_vise()
        mid = self.package('Car', {'Car/1-Install.cmd': '@echo off', 'Car/model.bin': 'm', 'Car/note.cfg': 'n'})
        self.old_install(prof, mid)
        copied = [Path(r['target']) for r in self.installs(mid)[0]['files']]
        edited = next(p for p in copied if p.name == 'note.cfg')
        edited.write_text('mine')
        with patch.object(mod_manager.subprocess, 'Popen') as popen:
            result = repair.run(server)
        popen.assert_not_called()
        self.assertIn('Run its installer', result['fixed'][0])
        self.assertEqual(self.installs(mid), [])
        self.assertEqual(edited.read_text(), 'mine')
        self.assertFalse(any(p.exists() for p in copied if p != edited))

    def test_waits_while_a_game_is_open(self):
        prof, _, mods = self.setup_vise()
        mid = self.package('Wrapped', {'Pack/scripts/a.luau': 'print(1)'})
        self.old_install(prof, mid)
        old = self.placed(mid)[0]
        self.running.return_value = {'running': True}
        result = repair.run(server)
        self.assertFalse(result['done'])
        self.assertTrue(old.is_file())
        self.running.return_value = {'running': False}
        self.assertEqual(len(repair.run(server)['fixed']), 1)

    def test_interrupted_repair_is_rolled_back_and_redone(self):
        prof, root, mods = self.setup_vise()
        mid = self.package('Wrapped', {'Pack/scripts/a.luau': 'print(1)'})
        self.old_install(prof, mid)

        class Killed(BaseException):
            pass

        def die(h, args):
            raise Killed()

        # As if the app was closed after the old files were removed: nothing undoes it in the same run.
        with patch.object(mod_manager, 'install', die), \
                patch.object(mod_manager, 'reversible_switch', lambda h: __import__('contextlib').nullcontext()):
            with self.assertRaises(Killed):
                repair.run(server)
        self.assertEqual(self.installs(mid), [])
        result = repair.run(server)
        self.assertEqual(len(result['fixed']), 1)
        self.assertTrue((mod_manager.runner_bin_dir(prof) / 'scripts' / 'a.luau').is_file())
        self.assertTrue(self.installs(mid))

    def test_failure_does_not_raise_and_restores(self):
        prof, _, mods = self.setup_vise()
        mid = self.package('Wrapped', {'Pack/scripts/a.luau': 'print(1)'})
        self.old_install(prof, mid)
        old = self.placed(mid)[0]
        with patch.object(mod_manager, 'install', side_effect=OSError('disk full')):
            result = repair.run(server)
        self.assertIn('disk full', result['attention'][0])
        self.assertTrue(old.is_file())
        self.assertTrue(self.installs(mid))

    def test_edited_mod_can_be_switched_off_and_on(self):
        prof, root, _ = self.setup_vise()
        mid = self.package('Slide', {'scripts/slide.luau': 'original'})
        self.toggle(prof, mid, True)
        script = mod_manager.runner_bin_dir(prof) / 'scripts' / 'slide.luau'
        script.write_text('my version')
        self.toggle(prof, mid, False)
        self.assertFalse(script.exists())
        self.toggle(prof, mid, True)
        self.assertEqual(script.read_text(), 'my version')


# The inherited switch tests already run in their own module.
for _name in [n for n in dir(_Base) if n.startswith('test_')]:
    setattr(RepairTests, _name, None)
del _Base

if __name__ == '__main__':
    unittest.main()
