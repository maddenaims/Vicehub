"""One-tap installs: folder layouts found in real mod ZIPs, mods with their own installer, site links."""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import mod_manager
import mod_profiles
import mod_switches
import server
from test_mod_switches import SwitchTests as Harness


class LayoutTests(unittest.TestCase):
    def test_wrappers_are_removed(self):
        for files, prefix in [
            (['Mod/scripts/a.luau', 'Mod/README.txt'], 'Mod'),
            (['Mod/plugins/a.asi'], 'Mod'),
            (['Mod/a.luau'], 'Mod'),
            (['Mod/a.asi', 'README.txt', 'shot.png'], 'Mod'),
            (['Mod-1.0/Mod/a.asi', 'Mod-1.0/Mod/a.ini'], 'Mod-1.0/Mod'),
            (['Gore+Brutal/GoreVI.asi', 'Gore+Brutal/GoreVI.ini'], 'Gore+Brutal'),
            (['VH-1.7/Install.bat', 'VH-1.7/bin/plugins/d.asi', 'VH-1.7/bin/scripts/d.luau'], 'VH-1.7/bin'),
        ]:
            self.assertEqual(mod_manager.automatic_prefix(files), prefix, files)

    def test_folders_that_belong_to_the_mod_stay(self):
        for files in [
            ['scripts/slide.luau', 'scripts/slide/README.txt', 'notes.md'],
            ['scripts/agiis.luau', 'plugins/Compat.asi', 'README.txt'],
            ['Homestead/homestead.dll', 'Homestead/lots.tsv'],
            ['AppleMusicVI.asi', 'AppleMusicVI/AppleRadio.dll', 'scripts/spotify_phone/icon.png'],
            ['instant-aim.asi', 'instant-aim.ini', 'instant_aim.luau', 'README.txt'],
            ['Pack/textures/a.ytd'],
        ]:
            self.assertEqual(mod_manager.automatic_prefix(files), '', files)


class OwnInstallerTests(unittest.TestCase):
    def test_installer_only_mods_are_recognised(self):
        car = ['C43-SchafterS-Mod/1-Install.cmd', 'C43-SchafterS-Mod/2-Uninstall.cmd', 'C43-SchafterS-Mod/c43-mod.dat',
               'C43-SchafterS-Mod/C43Mod.ps1', 'C43-SchafterS-Mod/loader/build.cmd', 'C43-SchafterS-Mod/loader/V.dll']
        self.assertEqual(mod_manager.own_installer(car), 'C43-SchafterS-Mod/1-Install.cmd')
        dlss = ['payload/dxgi.dll', 'payload/ReShade.ini', 'Install.bat', 'Uninstall.bat', 'find-vodka.ps1']
        self.assertEqual(mod_manager.own_installer(dlss), 'Install.bat')

    def test_ordinary_mods_are_not(self):
        for files in [
            ['VH/Install.bat', 'VH/bin/plugins/d.asi'],
            ['install.bat', 'mods/Kerosene.asi'],
            ['Install.bat', 'mods/levels.rpf'],
            ['Share-Settings(OPTIONAL).bat', 'data/a.txt'],
            ['Uninstall.bat', 'a.ytd'],
            ['Homestead/homestead.dll'],
        ]:
            self.assertEqual(mod_manager.own_installer(files), '', files)


class SwitchFlowTests(Harness):
    def car(self):
        return self.package('Car', {'Car/1-Install.cmd': '@echo off', 'Car/car.dat': b'x'})

    def test_switch_refuses_and_nothing_is_copied(self):
        prof, root, mods = self.launcher('Larp', 'vicehook')
        mid = self.car()
        with self.assertRaisesRegex(ValueError, 'its own installer'):
            self.toggle(prof, mid, True)
        with self.assertRaisesRegex(ValueError, 'its own installer'):
            mod_manager.install(server, dict(mod=mid, profile=prof['id'], mode='mods'))
        self.assertFalse((mods / 'Car').exists())
        self.assertEqual(self.cell('mods', mid, prof), {'on': False, 'note': '', 'locked': True})

    def test_copies_from_an_earlier_version_can_be_turned_off(self):
        prof, root, mods = self.launcher('Larp', 'vicehook')
        mid = self.car()
        with patch.object(mod_manager, 'own_installer', return_value=''):
            mod_manager.install(server, dict(mod=mid, profile=prof['id'], mode='mods'))
        self.assertEqual(self.cell('mods', mid, prof)['note'], 'Copied only, not installed')
        self.toggle(prof, mid, False)
        self.assertFalse((mods / 'Car' / '1-Install.cmd').exists())

    def test_running_the_installer_asks_first(self):
        mid = self.car()
        with patch.object(mod_manager, 'run_own_installer', return_value='Car') as run:
            choice = mod_switches.action(server, 'mod-own-installer', dict(mod=mid))
            self.assertIn('1-Install.cmd', choice['choice']['text'])
            run.assert_not_called()
            mod_switches.action(server, 'mod-own-installer', dict(mod=mid, confirm=True))
            run.assert_called_once()

    @unittest.skipUnless(os.name == 'nt', 'installers only run on Windows')
    def test_installer_runs_in_a_copy_that_keeps_its_backup(self):
        mid = self.car()
        with patch.object(mod_manager.subprocess, 'Popen') as start:
            mod_manager.run_own_installer(server, mid)
            folder = Path(start.call_args.kwargs['cwd'])
            (folder / 'car-backup.dat').write_bytes(b'original')
            (folder / '1-Install.cmd').write_text('edited')
            mod_manager.run_own_installer(server, mid)
        library = mod_manager.package(server, mid)[0]
        self.assertEqual(folder, server.DATA / 'mod-installers' / mid / 'Car')
        self.assertEqual((folder / '1-Install.cmd').read_text(), 'edited')
        shutil.rmtree(library)
        self.assertEqual((folder / 'car-backup.dat').read_bytes(), b'original')

    def test_uninstaller_is_found_beside_the_installer(self):
        self.assertEqual(mod_manager.own_uninstaller(['C/1-Install.cmd', 'C/2-Uninstall.cmd', 'C/3-Check.cmd']),
                         'C/2-Uninstall.cmd')
        self.assertEqual(mod_manager.own_uninstaller(['Install.bat', 'Uninstall.bat', 'payload/a.dll']), 'Uninstall.bat')
        self.assertEqual(mod_manager.own_uninstaller(['Car/1-Install.cmd', 'Car/car.dat']), '')

    @unittest.skipUnless(os.name == 'nt', 'installers only run on Windows')
    def test_uninstaller_asks_then_runs_in_the_same_copy(self):
        mid = self.package('Car', {'Car/1-Install.cmd': '@echo off', 'Car/2-Uninstall.cmd': '@echo off'})
        with patch.object(mod_manager.subprocess, 'Popen') as start:
            choice = mod_switches.action(server, 'mod-own-installer', dict(mod=mid, uninstall=True))
            self.assertEqual(choice['choice']['button'], 'Run its uninstaller')
            start.assert_not_called()
            mod_switches.action(server, 'mod-own-installer', dict(mod=mid, confirm=True))
            installed = start.call_args.kwargs['cwd']
            self.assertTrue(mod_manager.package(server, mid)[1]['installerRan'])
            mod_switches.action(server, 'mod-own-installer', dict(mod=mid, uninstall=True, confirm=True))
        self.assertEqual(start.call_args.kwargs['cwd'], installed)
        self.assertIn('2-Uninstall.cmd', start.call_args.args[0][-1])
        mod_manager.delete(server, mid)
        self.assertTrue((Path(installed) / '2-Uninstall.cmd').is_file())

    def test_wrapped_script_mod_lands_where_vise_loads_it(self):
        prof, root, mods = self.launcher('Larp')
        self.vise()
        mid = self.package('Wrapped', {'Wrapped-1.0/scripts/w.luau': b'-- ok', 'Wrapped-1.0/README.txt': b'x'})
        self.toggle(prof, mid, True)
        self.assertTrue((mod_manager.runner_bin_dir(prof) / "scripts" / "w.luau").is_file(), sorted(str(p.relative_to(root)) for p in root.rglob("*.luau")))


class FolderedModTests(Harness):
    def larp(self, bin_folder=True):
        prof, root, mods = self.launcher('Larp')
        if bin_folder:
            (root / 'bin').mkdir()
            (root / 'bin' / 'larp.exe').write_bytes(b'MZ')
        self.vise()
        return prof, mod_manager.runner_bin_dir(prof), mods

    def test_vise_package_keeps_its_folder_and_leaves_nothing_behind(self):
        files = {'packages/shrike/vise.mod.json': '{"id": "shrike"}',
                 'packages/shrike/scripts/main.luau': 'return 1',
                 'packages/shrike/assets/ring.opus': 'x'}
        prof, runner, mods = self.larp()
        pid = self.package('Shrike', files)
        self.toggle(prof, pid, True)
        folder = runner / 'packages' / 'shrike'
        for rel in files:
            self.assertTrue((folder / rel.split('/', 2)[2]).is_file(), rel)
        self.toggle(prof, pid, False)
        self.assertFalse(folder.exists())

    def test_launcher_folder_layout_installs_both_halves(self):
        prof, runner, mods = self.larp()
        pid = self.package('Faster', {'bin/plugins/f.asi': 'x', 'mods/xinput1_1.dll': 'x',
                                  'plugins/f.asi': 'other launcher', 'README.txt': 'x'})
        self.toggle(prof, pid, True)
        self.assertEqual((runner / 'plugins' / 'f.asi').read_text(), 'x')
        self.assertTrue((mods / 'xinput1_1.dll').is_file())
        self.assertFalse((runner / 'plugins' / 'plugins').exists())

    def test_launcher_folder_layout_on_a_launcher_without_bin(self):
        prof, runner, mods = self.larp(bin_folder=False)
        pid = self.package('Faster', {'bin/plugins/f.asi': 'larp', 'mods/early.dll': 'x', 'plugins/f.asi': 'vodka'})
        self.toggle(prof, pid, True)
        self.assertEqual((runner / 'plugins' / 'f.asi').read_text(), 'vodka')
        self.assertFalse((runner / 'bin').exists())


class SiteLinkTests(unittest.TestCase):
    def test_link_with_fragment_uses_the_site_window(self):
        url = 'https://gta6-mods.fr/en/x/telechargement/12042/#actuelle'
        with tempfile.TemporaryDirectory() as tmp, patch.object(mod_manager, 'url_ok'), \
                patch.object(mod_manager, 'site_download', return_value='done') as site:
            self.assertEqual(mod_manager.download(url, Path(tmp)), 'done')
            site.assert_called_once()


del Harness  # only its helpers are wanted here, not its tests a second time

if __name__ == '__main__':
    unittest.main()
