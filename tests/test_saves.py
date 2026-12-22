import importlib.util, json, os, shutil, struct, sys, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('hub_saves', Path(__file__).resolve().parent.parent/'server.py')
hub = importlib.util.module_from_spec(spec); sys.modules['hub_saves'] = hub; spec.loader.exec_module(hub)
sm = hub.save_manager
HOME = ('0009000000000001', '00000000-0000-0000-0000-00007952987a')

def blob(mission, pct, slot=1):
    d = bytearray(0x400); d[:4] = b'ASAV'
    name = mission.encode('utf-16-le'); d[0x28:0x28+len(name)] = name
    struct.pack_into('<fI', d, 0x158, pct, slot); return bytes(d)

def make_slot(root, n, version, mission, pct, home=HOME):
    v = root.joinpath(*home, 'SARC%04d~%016x' % (n, 0xf3a9b4e1a0576c96 + n), 'v%d' % version)
    v.mkdir(parents=True, exist_ok=True)
    (v/'0').write_bytes(blob(mission, pct, n)); (v/'1').write_bytes(b'h'*296); (v/'manifest').write_bytes(b'm')
    return v

class SaveTests(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.root = Path(self.t.name)
        hub.DATA = self.root/'data'; hub.DATA.mkdir(); hub.CONFIG = hub.DATA/'state.json'
        hub.LIB = hub.DATA/'mods'; hub.LIB.mkdir()
        hub.state = dict(profiles=[], events=[], conflicts=[]); sm._cache.clear()
    def tearDown(self): self.t.cleanup()
    def profile(self, name, **extra):
        saves = self.root/name/'saves'; saves.mkdir(parents=True)
        p = dict(id=name, name=name, exe='', mods='', saves=str(saves), sync=False, baseline={}, **extra)
        hub.state['profiles'].append(p); return p, saves

    def test_lists_newest_version_with_mission_and_completion(self):
        p, saves = self.profile('a')
        make_slot(saves, 1, 2, 'Old mission', 10.5)
        make_slot(saves, 1, 3, 'Don Gone', 19.8)
        make_slot(saves, 15, 7, '(Autosave) Buck Me', 13.86)
        (saves.joinpath(*HOME, 'Player~333dc56ddffd8ea0', 'v1')).mkdir(parents=True)
        l = sm.listing(hub)['launchers'][0]
        self.assertEqual(len(l['slots']), 2)
        s1 = next(s for s in l['slots'] if s['number'] == 1)
        self.assertEqual((s1['mission'], s1['completion'], s1['version'], s1['autosave']), ('Don Gone', 19.8, 3, False))
        s15 = next(s for s in l['slots'] if s['number'] == 15)
        self.assertEqual((s15['mission'], s15['completion'], s15['autosave']), ('Buck Me', 13.86, True))

    def test_import_rename_delete_and_restore_replaces_container(self):
        a, sa = self.profile('a'); b, sb = self.profile('b')
        make_slot(sa, 1, 2, 'The End of the Road', 100.0)
        make_slot(sb, 1, 5, 'Buck Me', 13.86)
        key = sm.listing(hub)['launchers'][0]['slots'][0]['key']
        sm.action(hub, 'save-import', {'id': 'a', 'slot': key})
        meta = json.loads(next((hub.DATA/'saves').glob('*.json')).read_text(encoding='utf-8'))
        self.assertEqual(meta['name'], 'The End of the Road · 100%')
        self.assertEqual(meta['completion'], 100.0)
        self.assertEqual(sm.listing(hub)['vault'][meta['id']][0]['completion'], 100.0)
        sm.action(hub, 'save-rename', {'snapshot': meta['id'], 'name': 'Finished story'})
        self.assertEqual(json.loads((hub.DATA/'saves'/(meta['id']+'.json')).read_text(encoding='utf-8'))['name'], 'Finished story')
        with self.assertRaises(ValueError): sm.action(hub, 'save-rename', {'snapshot': meta['id'], 'name': '  '})
        with self.assertRaises(ValueError): sm.action(hub, 'save-rename', {'snapshot': '../x', 'name': 'x'})
        # Restore the 100% v2 slot over b's newer v5: the container must be replaced, not merged.
        hub.restore(b, meta['id'])
        slots = sm.listing(hub)['launchers'][1]['slots']
        self.assertEqual([(s['version'], s['completion']) for s in slots], [(2, 100.0)])
        # b's previous save was backed up into the vault first.
        names = [json.loads(p.read_text(encoding='utf-8'))['name'] for p in (hub.DATA/'saves').glob('*.json')]
        self.assertIn('Before restore · b', names)
        sm.action(hub, 'save-delete', {'snapshot': meta['id']})
        self.assertFalse((hub.DATA/'saves'/(meta['id']+'.zip')).exists())

    def test_delete_slot_keeps_hub_copy_and_rejects_bad_keys(self):
        a, sa = self.profile('a')
        make_slot(sa, 2, 1, 'Don Gone', 19.8)
        (sa/'outside.txt').write_text('keep')
        key = sm.listing(hub)['launchers'][0]['slots'][0]['key']
        for bad in ['..', '../a', HOME[0], key + '/..']:
            with self.assertRaises(ValueError): sm.action(hub, 'save-delete-slot', {'id': 'a', 'slot': bad})
        sm.action(hub, 'save-delete-slot', {'id': 'a', 'slot': key})
        self.assertEqual(sm.listing(hub)['launchers'][0]['slots'], [])
        self.assertTrue((sa/'outside.txt').exists())
        meta = json.loads(next((hub.DATA/'saves').glob('*.json')).read_text(encoding='utf-8'))
        self.assertTrue(meta['name'].startswith('Deleted from a'))

    def test_backup_zip_and_copy_folders_are_listed_and_importable(self):
        exports = self.root/'launcher'/'saves'; exports.mkdir(parents=True)
        cfg = self.root/'launcher'/'config.json'; cfg.write_text('{}')
        a, sa = self.profile('a', settingsFiles=[str(cfg)])
        with zipfile.ZipFile(exports/'saves.Current progress.zip', 'w') as z:
            base = 'saves/' + '/'.join(HOME) + '/SARC0001~abcdef/'
            z.writestr(base + 'v1/0', blob('Old', 1.0)); z.writestr(base + 'v1/manifest', 'm')
            z.writestr(base + 'v4/0', blob('Don Gone', 19.8)); z.writestr(base + 'v4/1', 'h'); z.writestr(base + 'v4/manifest', 'm')
        copy = exports/'copy-1-0'; make_slot(copy/'saves', 3, 9, 'Buck Me', 13.86); (copy/'name.txt').write_text('Mine')
        l = sm.listing(hub)['launchers'][0]
        self.assertEqual(sorted(b['label'] for b in l['backups']), ['Mine', 'saves.Current progress'])
        zb = next(b for b in l['backups'] if b['kind'] == 'zip')
        self.assertEqual((zb['slots'][0]['mission'], zb['slots'][0]['version']), ('Don Gone', 4))
        sm.action(hub, 'save-import', {'id': 'a', 'slot': zb['slots'][0]['key'], 'source': zb['source']})
        fb = next(b for b in l['backups'] if b['kind'] == 'folder')
        sm.action(hub, 'save-import', {'id': 'a', 'slot': fb['slots'][0]['key'], 'source': fb['source'], 'name': 'Friend save'})
        for z in (hub.DATA/'saves').glob('*.zip'):
            with zipfile.ZipFile(z) as zz:
                for n in zz.namelist(): self.assertTrue(n.startswith('/'.join(HOME) + '/SARC'), n)
        with self.assertRaises(ValueError):
            sm.action(hub, 'save-import', {'id': 'a', 'slot': zb['slots'][0]['key'], 'source': str(self.root)})

class SiblingBackupTests(unittest.TestCase):
    setUp = SaveTests.setUp; tearDown = SaveTests.tearDown; profile = SaveTests.profile
    def test_vodka_style_backups_beside_live_folder(self):
        a, sa = self.profile('a')
        make_slot(sa, 1, 2, 'The End of the Road', 100.0)
        bk = sa.parent/'saves-backup-v1-1797604822603068800'
        make_slot(bk/'saves', 2, 1, 'Behind on Payments', 31.68)
        (bk/'backup.json').write_text('{"reason":"Manual backup","slots":4}')
        l = sm.listing(hub)['launchers'][0]
        self.assertEqual(len(l['slots']), 1)
        b = l['backups'][0]
        self.assertEqual((b['label'], b['slots'][0]['mission'], b['slots'][0]['completion']), ('Manual backup', 'Behind on Payments', 31.68))
        sm.action(hub, 'save-import', {'id': 'a', 'slot': b['slots'][0]['key'], 'source': b['source']})
        meta = json.loads(next((hub.DATA/'saves').glob('*.json')).read_text(encoding='utf-8'))
        self.assertEqual(meta['name'], 'Behind on Payments · 31.68%')

class LaunchTests(unittest.TestCase):
    setUp = SaveTests.setUp; tearDown = SaveTests.tearDown; profile = SaveTests.profile
    def test_prepare_launch_loads_save_and_checks_launcher(self):
        a, sa = self.profile('a'); b, sb = self.profile('b')
        make_slot(sa, 1, 2, 'The End of the Road', 100.0); make_slot(sb, 1, 5, 'Buck Me', 13.86)
        sm.action(hub, 'save-import', {'id': 'a', 'slot': sm.listing(hub)['launchers'][0]['slots'][0]['key']})
        sid = next((hub.DATA/'saves').glob('*.zip')).stem
        with self.assertRaises(ValueError): sm.prepare_launch(hub, b, {'snapshot': sid})
        self.assertEqual(sm.listing(hub)['launchers'][1]['slots'][0]['completion'], 13.86)
        exe = self.root/'b'/'launcher.exe'; exe.write_text('x'); b['exe'] = str(exe)
        sm.prepare_launch(hub, b, {'snapshot': sid})
        self.assertEqual([(s['version'], s['completion']) for s in sm.listing(hub)['launchers'][1]['slots']], [(2, 100.0)])
        b['saves'] = ''
        with self.assertRaises(ValueError): sm.prepare_launch(hub, b, {'snapshot': sid})

class RecentTests(unittest.TestCase):
    setUp = SaveTests.setUp; tearDown = SaveTests.tearDown; profile = SaveTests.profile
    def launcher(self, name):
        p, saves = self.profile(name)
        exe = self.root/name/'launcher.exe'; exe.write_text('x'); p['exe'] = str(exe)
        return p, saves
    def test_recent_list_play_now_and_choose_launcher(self):
        a, sa = self.launcher('a'); b, sb = self.launcher('b')
        old = make_slot(sa, 2, 1, 'Behind on Payments', 31.68)
        for f in old.iterdir(): os.utime(f, (1.7e9, 1.7e9))
        make_slot(sb, 1, 3, 'Buck Me', 13.86)
        for n in range(3, 15):
            v = make_slot(sb, 100 + n, 1, 'Mission %d' % n, n)
            for f in v.iterdir(): os.utime(f, (1.71e9 + n, 1.71e9 + n))
        r = sm.listing(hub)['recent']
        self.assertEqual(len(r), 10)
        self.assertEqual(r[0]['mission'], 'Buck Me')
        self.assertNotIn('Behind on Payments', [i['mission'] for i in r])
        # Choose launcher: play a's chapter 2 save on b; b's slot is replaced, b's old saves captured.
        key = sm.listing(hub)['launchers'][0]['slots'][0]['key']
        sm.prepare_launch(hub, b, {'fromLauncher': 'a', 'slot': key})
        bslots = {s['number']: s for s in sm.listing(hub)['launchers'][1]['slots']}
        self.assertEqual((bslots[2]['mission'], bslots[2]['completion']), ('Behind on Payments', 31.68))
        self.assertTrue(any('Before playing' in json.loads(p.read_text(encoding='utf-8'))['name'] for p in (hub.DATA/'saves').glob('*.json')))
        top = sm.listing(hub)['recent'][0]
        self.assertEqual((top['mission'], top['launcher']), ('Behind on Payments', 'b'))
        # Play now in the same launcher copies nothing.
        before = sorted(p.name for p in (hub.DATA/'saves').glob('*.zip'))
        sm.prepare_launch(hub, a, {'fromLauncher': 'a', 'slot': key})
        self.assertEqual(before, sorted(p.name for p in (hub.DATA/'saves').glob('*.zip')))
        # Hub saves launched appear too.
        sm.action(hub, 'save-import', {'id': 'b', 'slot': sm.listing(hub)['launchers'][1]['slots'][-1]['key'], 'name': 'Hub copy'})
        sid = max(p.stem for p in (hub.DATA/'saves').glob('*.json') if json.loads(p.read_text(encoding='utf-8'))['name'] == 'Hub copy')
        sm.prepare_launch(hub, a, {'snapshot': sid})
        top = sm.listing(hub)['recent'][0]
        self.assertEqual((top['kind'], top['snapshot'], top['launcher']), ('hub', sid, 'a'))
        with self.assertRaises(ValueError): sm.prepare_launch(hub, b, {'fromLauncher': 'a', 'slot': '../x'})

class DirectPlayTests(unittest.TestCase):
    setUp = SaveTests.setUp; tearDown = SaveTests.tearDown
    def mk(self, rel, text='x'):
        f = self.root/rel; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(text); return f
    def test_commands_per_launcher(self):
        lmb7 = self.mk('lmb7/larp-launcher.exe'); self.mk('lmb7/lmb.toml')
        self.assertEqual(sm.direct_command({'exe': str(lmb7)})[0], [str(lmb7), '--play'])
        lmb6 = self.mk('lmb6/larp-launcher.exe'); ps = self.mk('lmb6/bin/launch.ps1')
        self.assertEqual(sm.direct_command({'exe': str(lmb6)})[0][-1], str(ps))
        vs = self.mk('vs/VIctory-Suspect-Launcher.exe')
        self.assertEqual(sm.direct_command({'exe': str(vs)})[0], [str(vs), '--play'])
        am = self.mk('am/AmericasLauncher.exe')
        self.assertIsNone(sm.direct_command({'exe': str(am)}))
        vl = self.mk('vodka/vodka-launcher.exe'); eng = self.mk('vodka/vodka.exe'); (self.root/'vodka/dlss').mkdir()
        title = self.mk('game/game_scarlett_master.exe')
        cfg = self.mk('app/launcher-config.json', json.dumps({'paths': {'gameDir': str(title.parent), 'larpExe': str(eng), 'dataDir': 'D', 'cacheDir': 'C', 'bindings': ''},
            'launch': {'console': 'series-x', 'resolution': '2560x1440', 'skipIntro': True, 'prepareMode': 'full', 'dlssPreset': 'K', 'rt': 'hardware',
                       'lazyPipelines': False, 'perfOverlay': True, 'dsHaptics': False}, 'theme': {'preset': 'ember'}}))
        self.assertIsNone(sm.direct_command({'exe': str(vl)}))
        profile = {'exe': str(vl), 'settingsFiles': [str(cfg)]}
        with patch.object(sm,'_vodka_flags',return_value=set()):
            self.assertNotIn('--prepare-mode',sm.direct_command(profile)[0])
        with patch.object(sm,'_vodka_flags',return_value={'--prepare-mode'}):
            argv, cwd, env, log = sm.direct_command(profile)
        self.assertEqual(argv, [str(eng), 'run', str(title), '--execute', '--console', 'series-x', '--prepare-mode', 'full', '--', '-skipToIIS'])
        self.assertEqual((env['LARP_DATA_DIR'], env['LARP_RESOLUTION'], env['LARP_DLSS_PRESET'], env['LARP_PERF_OVERLAY'], env['LARP_LAZY_PIPELINES']), ('D', '2560x1440', 'k', '1', '0'))
        self.assertEqual(env['LARP_DLSS_PATH'], str(self.root/'vodka/dlss'))
        self.assertNotIn('LARP_MNK_BINDINGS', env)

class AutoGrabTests(unittest.TestCase):
    setUp = SaveTests.setUp; tearDown = SaveTests.tearDown; profile = SaveTests.profile

    def _age(self, vdir, seconds=10):
        t = os.path.getmtime(vdir / '0') - seconds
        for f in vdir.iterdir():
            os.utime(f, (t, t))

    def test_auto_grab_dedup_update_dismiss_and_cross_launcher_restore(self):
        a, sa = self.profile('LauncherA')
        b, sb = self.profile('LauncherB')
        v_a1 = make_slot(sa, 1, 2, 'Don Gone', 19.8)
        self._age(v_a1)
        v_b2 = make_slot(sb, 2, 1, 'Buck Me', 13.86)
        self._age(v_b2)

        # Initial auto-grab pulls both launchers' saves into the hub vault.
        res = sm.auto_grab(hub)
        self.assertEqual((res['grabbed'], res['updated']), (2, 0))
        metas = [json.loads(p.read_text(encoding='utf-8')) for p in (hub.DATA/'saves').glob('*.json')]
        self.assertEqual(len(metas), 2)
        self.assertTrue(all(m.get('autoGrab') and m.get('fingerprint') for m in metas))

        # Running again is a no-op.
        res2 = sm.auto_grab(hub)
        self.assertEqual((res2['grabbed'], res2['updated']), (0, 0))

        # Restore LauncherA's grabbed save into LauncherB: LauncherB now has the same save content.
        # Auto-grab must NOT create a duplicate copy in the hub!
        a_meta = next(m for m in metas if m['profile'] == 'LauncherA')
        hub.restore(b, a_meta['id'])
        for f in sb.rglob('*'):
            if f.is_file():
                t = os.path.getmtime(f) - 10
                os.utime(f, (t, t))
        res3 = sm.auto_grab(hub)
        self.assertEqual((res3['grabbed'], res3['updated']), (0, 0))
        b_slots = {s['number']: s for s in sm.listing(hub)['launchers'][1]['slots']}
        self.assertEqual(b_slots[1]['mission'], 'Don Gone')

        # Progress LauncherA's Slot 1 to v3 -> updates the existing auto-grabbed vault entry in-place.
        v_a1_new = make_slot(sa, 1, 3, 'Behind on Payments', 31.68)
        self._age(v_a1_new)
        res4 = sm.auto_grab(hub)
        self.assertEqual((res4['grabbed'], res4['updated']), (0, 1))
        updated_meta = json.loads((hub.DATA/'saves'/(a_meta['id'] + '.json')).read_text(encoding='utf-8'))
        self.assertEqual(updated_meta['mission'], 'Behind on Payments')
        self.assertEqual(updated_meta['completion'], 31.68)

        # Deleting an auto-grabbed save dismisses its fingerprint so background auto-grab won't re-add it.
        sm.action(hub, 'save-delete', {'snapshot': a_meta['id']})
        sm.auto_grab(hub)
        missions_after_del = [json.loads(p.read_text(encoding='utf-8')).get('mission') for p in (hub.DATA/'saves').glob('*.json')]
        self.assertNotIn('Behind on Payments', missions_after_del)

        # Manual "Grab saves now" (includeDismissed=True) re-grabs the dismissed save.
        res6 = sm.action(hub, 'save-auto-grab', {'includeDismissed': True})
        self.assertEqual(res6['grabbed'], 1)
        missions_after_manual = [json.loads(p.read_text(encoding='utf-8')).get('mission') for p in (hub.DATA/'saves').glob('*.json')]
        self.assertIn('Behind on Payments', missions_after_manual)

        # Toggle off pauses automatic grabbing; toggle back on resumes it.
        res_off = sm.action(hub, 'save-auto-grab-toggle', {'enabled': False})
        self.assertFalse(res_off['enabled'])
        v_a3 = make_slot(sa, 3, 1, 'New Mission', 45.0)
        self._age(v_a3)
        self.assertEqual(sm.auto_grab(hub)['skipped'], 'disabled')
        res_on = sm.action(hub, 'save-auto-grab-toggle', {'enabled': True})
        self.assertEqual(res_on['grabbed'], 1)

if __name__ == '__main__': unittest.main()
