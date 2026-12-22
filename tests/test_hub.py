import importlib.util
import tempfile
import unittest
import sys
from unittest.mock import patch
from pathlib import Path

spec = importlib.util.spec_from_file_location('hub', Path(__file__).resolve().parent.parent/'server.py')
hub = importlib.util.module_from_spec(spec)
sys.modules['hub'] = hub
spec.loader.exec_module(hub)

class HubTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        hub.DATA = self.root/'data'; hub.DATA.mkdir()
        hub.CONFIG = hub.DATA/'state.json'
        hub.state = dict(profiles=[], events=[], lastLaunchedId='', lastLaunchedAt='')
        hub.mod_manager.site_browser.CACHE=self.root/'site-cache'

    def tearDown(self): self.temp.cleanup()

    def profile(self, name):
        mods = self.root/name/'mods'; mods.mkdir(parents=True)
        saves = self.root/name/'saves'; saves.mkdir()
        p = dict(id=name, name=name, exe=str(self.root/name/'launcher.exe'), mods=str(mods), saves=str(saves), lastLaunch=None)
        hub.state['profiles'].append(p)
        return p

    def test_session_check_and_import_saves_settings_and_mods(self):
        a = self.profile('a'); b = self.profile('b')
        # First launch has no previous launcher -> no prompt.
        self.assertFalse(hub.session_sync.check(hub, a['id'])['needsPrompt'])
        hub.session_sync.record_launch(hub, a)
        # Re-launching the same launcher -> no prompt.
        self.assertFalse(hub.session_sync.check(hub, a['id'])['needsPrompt'])

        # Populate changes in launcher A vs launcher B.
        (Path(a['saves'])/'slot.dat').write_text('new progress')
        (Path(b['saves'])/'slot.dat').write_text('old progress')
        cfg_a = self.root/'a'/'settings.json'; cfg_a.write_text('{"fps":120}')
        cfg_b = self.root/'b'/'settings.json'; cfg_b.write_text('{"fps":60}')
        a['settingsFiles'] = [str(cfg_a)]; b['settingsFiles'] = [str(cfg_b)]
        (Path(a['mods'])/'cool.asi').write_text('v2')
        (Path(a['mods'])/'newmod.dll').write_text('added')
        (Path(b['mods'])/'cool.asi').write_text('v1')
        (Path(b['mods'])/'only_b.asi').write_text('extra')

        info = hub.session_sync.check(hub, b['id'])
        self.assertTrue(info['needsPrompt'])
        self.assertEqual(info['fromProfile']['id'], a['id'])
        self.assertTrue(info['changes']['saves']['changed'])
        self.assertTrue(info['changes']['settings']['changed'])
        self.assertEqual(info['changes']['mods']['added'], 1)
        self.assertEqual(info['changes']['mods']['modified'], 1)
        self.assertEqual(info['changes']['mods']['removed'], 1)

        # Import saves, settings, and mods (keeping extra target mod by default).
        counts = hub.session_sync.import_session(
            hub, a['id'], b['id'],
            import_saves=True, import_settings=True, import_mods=True, remove_extra_mods=False,
        )
        self.assertEqual(counts['saves'], 1)
        self.assertEqual(counts['settings'], 1)
        self.assertEqual(counts['modsCopied'], 2)
        self.assertEqual(counts['modsRemoved'], 0)
        self.assertEqual((Path(b['saves'])/'slot.dat').read_text(), 'new progress')
        self.assertEqual(cfg_b.read_text(), '{"fps":120}')
        self.assertEqual((Path(b['mods'])/'cool.asi').read_text(), 'v2')
        self.assertEqual((Path(b['mods'])/'newmod.dll').read_text(), 'added')
        self.assertTrue((Path(b['mods'])/'only_b.asi').exists())
        # Safety snapshot + file backups created.
        self.assertEqual(len(list((hub.DATA/'saves').glob('*.zip'))), 1)
        self.assertTrue(list((hub.DATA/'backups').glob('*/origin.txt')))

        # Importing again with remove_extra_mods=True backs up and removes only_b.asi.
        counts2 = hub.session_sync.import_session(
            hub, a['id'], b['id'],
            import_mods=True, remove_extra_mods=True,
        )
        self.assertEqual(counts2['modsRemoved'], 1)
        self.assertFalse((Path(b['mods'])/'only_b.asi').exists())
        # Now both launchers match -> no prompt.
        self.assertFalse(hub.session_sync.check(hub, b['id'])['needsPrompt'])

    def test_recycle_failure_preserves_launcher_for_recovery(self):
        p = self.profile('LarpMoreBetter')
        folder = Path(p['exe']).parent
        (folder/'saves'/'slot').write_text('progress')
        recovered = []
        with patch.object(hub.session_sync, '_send_to_recycle_bin', side_effect=ValueError('The system call level is not correct')):
            hub.session_sync.delete_launcher_files(hub,p,recovery_paths=recovered)
        self.assertEqual(len(recovered),1)
        self.assertFalse(folder.exists())
        backup = Path(recovered[0])
        self.assertEqual(backup.parent,hub.DATA/'removed-launchers')
        self.assertEqual((backup/'saves'/'slot').read_text(),'progress')
        self.assertTrue((backup/'mods').is_dir())

    def test_reorder_and_safe_delete_launcher_files(self):
        a = self.profile('a'); b = self.profile('b'); c = self.profile('c')
        hub.session_sync.reorder_profiles(hub, [c['id'], a['id'], b['id']])
        self.assertEqual([p['id'] for p in hub.state['profiles']], [c['id'], a['id'], b['id']])

        # Dedicated launcher folder is deleted when requested (using rmtree in test mode).
        (Path(a['exe'])).write_text('exe')
        deleted = hub.session_sync.delete_launcher_files(hub, a, use_recycle_bin=False)
        self.assertEqual(len(deleted), 1)
        self.assertFalse((self.root/'a').exists())

        # Shared folder containing another launcher is protected from deletion.
        shared = self.root/'shared'; shared.mkdir()
        b['exe'] = str(shared/'b.exe'); c['exe'] = str(shared/'c.exe')
        Path(b['exe']).write_text('b'); Path(c['exe']).write_text('c')
        b['saves'] = ''; b['mods'] = ''
        with self.assertRaises(ValueError):
            hub.session_sync.delete_launcher_files(hub, b, use_recycle_bin=False)
        self.assertTrue(shared.exists())

    def test_snapshot_restore_and_automatic_snapshot(self):
        a = self.profile('a'); b = self.profile('b')
        (Path(a['saves'])/'slot.dat').write_text('progress')
        (Path(b['saves'])/'slot.dat').write_text('older')
        hub.snapshot(a, 'test save')
        sid = next((hub.DATA/'saves').glob('*.zip')).stem
        hub.restore(b, sid)
        self.assertEqual((Path(b['saves'])/'slot.dat').read_text(), 'progress')
        self.assertEqual(len(list((hub.DATA/'saves').glob('*.zip'))), 2)

    def test_zip_traversal_is_rejected(self):
        a = self.profile('a')
        vault = hub.DATA/'saves'; vault.mkdir()
        with hub.zipfile.ZipFile(vault/'abc.zip','w') as z: z.writestr('../escape.txt','bad')
        with self.assertRaises(ValueError): hub.restore(a,'abc')
        self.assertFalse((self.root/'a'/'escape.txt').exists())

    def test_preset_restore_and_stale_editor_rejection(self):
        sm=hub.settings_manager
        p=self.profile('a');config=self.root/'settings.json'
        config.write_text('{"quality":"high","untouched":true}\n')
        p['settingsFiles']=[str(config)]
        file=sm.catalog(hub)[0]['id']
        doc=sm.read(hub,file);preset=sm.capture(hub,'Quality',p['id'])
        sm.action(hub,'settings-save',dict(file=file,revision=doc['revision'],content='{"quality":"low","untouched":true}\n'))
        with self.assertRaises(ValueError):
            sm.action(hub,'settings-save',dict(file=file,revision=doc['revision'],content='{}'))
        sm.apply(hub,preset)
        self.assertEqual(hub.json.loads(config.read_text())['quality'],'high')
        self.assertEqual(len(sm.presets(hub)),2)

    def test_settings_syntax_error_does_not_write(self):
        p=self.profile('a');config=self.root/'settings.toml';config.write_text('fps = 60\n')
        p['settingsFiles']=[str(config)]
        sm=hub.settings_manager;doc=sm.read(hub,sm.catalog(hub)[0]['id'])
        with self.assertRaises(ValueError):sm.action(hub,'settings-save',dict(file=doc['id'],revision=doc['revision'],content='fps = invalid'))
        self.assertEqual(config.read_text(),'fps = 60\n')

    def mod_zip(self, entries):
        raw=hub.io.BytesIO()
        with hub.zipfile.ZipFile(raw,'w') as z:
            for rel,value in entries.items():z.writestr(rel,value)
        return raw.getvalue()

    def test_reopen_mod_folder_and_select_zip(self):
        mm=hub.mod_manager
        raw=self.mod_zip({'demo.asi':'plugin'})
        mod=mm.import_zip(hub,raw,'Demo')
        out=self.root/'Mods to share'
        with patch.object(mm.os,'startfile',create=True) as show, patch.object(mm.subprocess,'Popen') as select:
            mm.action(hub,'mod-share-folder',{})
            mm.action(hub,'mod-share-folder',{'mod':mod['id']})
            select.assert_called_once_with(['explorer','/select,',str(out/'Demo.zip')])
            mm.action(hub,'mod-share-folder',{})
            self.assertEqual(show.call_count,2)
            show.assert_called_with(str(out))
        self.assertEqual((out/'Demo.zip').read_bytes(),raw)

    def test_mod_install_remove_reinstall_and_delete(self):
        p=self.profile('a');mm=hub.mod_manager
        original=Path(p['mods'])/'mod.ini';original.write_text('original')
        data=mm.import_zip(hub,self.mod_zip({'mod.ini':'mod version','demo.asi':'plugin'}),'Demo')
        args=dict(mod=data['id'],profile=p['id'],mode='mods',prefix='')
        mm.install(hub,args)
        self.assertEqual(original.read_text(),'mod version')
        with self.assertRaises(ValueError):mm.delete(hub,data['id'])
        mm.remove(hub,args)
        self.assertEqual(original.read_text(),'original')
        self.assertFalse((Path(p['mods'])/'demo.asi').exists())
        self.assertEqual(len(mm.listing(hub)),1)
        self.assertIn('demo.asi',p['syncExcluded'])
        mm.install(hub,args);mm.remove(hub,args);mm.delete(hub,data['id'])
        self.assertEqual(mm.listing(hub),[])

    def test_mod_zip_rejects_traversal_and_overlap(self):
        p=self.profile('a');mm=hub.mod_manager
        with self.assertRaises(ValueError):mm.import_zip(hub,self.mod_zip({'../escape.dll':'bad'}),'Bad')
        one=mm.import_zip(hub,self.mod_zip({'demo.asi':'one'}),'One')
        two=mm.import_zip(hub,self.mod_zip({'demo.asi':'two'}),'Two')
        mm.install(hub,dict(mod=one['id'],profile=p['id']))
        with self.assertRaises(ValueError):mm.install(hub,dict(mod=two['id'],profile=p['id']))

    def test_edited_mod_is_preserved_on_remove(self):
        p=self.profile('a');mm=hub.mod_manager
        mod=mm.import_zip(hub,self.mod_zip({'demo.ini':'initial'}),'Demo')
        args=dict(mod=mod['id'],profile=p['id']);mm.install(hub,args)
        (Path(p['mods'])/'demo.ini').write_text('my edit')
        with self.assertRaises(ValueError):mm.remove(hub,args)
        self.assertEqual((Path(p['mods'])/'demo.ini').read_text(),'my edit')

    def test_browse_parses_source_links_and_falls_back(self):
        mm=hub.mod_manager
        html=b'<div class="jet-listing-grid__item"><a href="https://gta6-mods.fr/en/demo/"><h3>Demo mod</h3></a></div><a href="https://example.com/en/evil/">Other site</a>'
        with patch.object(mm,'fetch',return_value=html):
            result=mm.browse();self.assertEqual(result['items'][0]['name'],'Demo mod');self.assertEqual(result['items'][0]['url'],'https://gta6-mods.fr/en/demo/');self.assertEqual(len(result['items']),1)
        with patch.object(mm,'fetch',side_effect=OSError('offline')):
            result=mm.browse('Kerosene');self.assertEqual(len(result['items']),1);self.assertIn('unavailable',result['message'])

    def test_imported_save_zip_unwraps_saves_folder(self):
        hub.import_zip(self.mod_zip({'saves/user/slot.dat':'progress'}))
        archive=next((hub.DATA/'saves').glob('*.zip'))
        with hub.zipfile.ZipFile(archive) as z:self.assertEqual(z.namelist(),['user/slot.dat'])

    def test_mod_detail_keeps_sections_but_strips_executable_html(self):
        raw='''<h1>Demo</h1><button id="desc">Description</button><section role="tabpanel" aria-labelledby="desc"><p>Hello <strong>world</strong></p><script>alert(1)</script><a href="javascript:alert(1)">bad link</a><img src=x onerror=alert(1)></section><a href="?gta6_external_download=1">Download</a>'''
        data=hub.mod_manager.site_browser.detail(raw,'https://gta6-mods.fr/en/demo/')
        self.assertEqual(data['name'],'Demo');self.assertEqual(data['tabs'][0]['name'],'Description')
        markup=data['tabs'][0]['html'];self.assertIn('<strong>world</strong>',markup)
        self.assertNotIn('script',markup);self.assertNotIn('javascript:',markup);self.assertNotIn('onerror',markup)
        self.assertTrue(data['downloads'][0]['external'])

    def test_preset_preview_rename_delete_do_not_apply(self):
        sm=hub.settings_manager;p=self.profile('a');config=self.root/'settings.json';config.write_text('{"quality":"high"}')
        p['settingsFiles']=[str(config)];pid=sm.capture(hub,'Quality',p['id']);config.write_text('{"quality":"low"}')
        preview=sm.preview(hub,pid);self.assertEqual(preview['changed'],1);self.assertIn('high',preview['files'][0]['diff'])
        sm.action(hub,'preset-rename',dict(preset=pid,name='New name'));self.assertEqual(sm.presets(hub)[0]['name'],'New name')
        sm.action(hub,'preset-delete',dict(preset=pid));self.assertEqual(sm.presets(hub),[])
        self.assertEqual(config.read_text(),'{"quality":"low"}')

    def test_track_existing_mod_retains_package_and_leaves_loader(self):
        p=self.profile('a');root=Path(p['mods']);(root/'Demo.asi').write_text('plugin')
        (root/'ViceHook.dll').write_text('shared loader');(root/'Demo').mkdir();(root/'Demo/settings.ini').write_text('value=1')
        mm=hub.mod_manager;self.assertEqual(len(mm.discovered(hub)),1)
        mm.adopt(hub,dict(profile=p['id'],file='Demo.asi'))
        self.assertEqual((root/'Demo.asi').read_text(),'plugin');self.assertEqual(mm.discovered(hub),[])
        package=mm.listing(hub)[0];self.assertTrue(package['adopted'])
        mm.remove(hub,dict(mod=package['id'],profile=p['id']))
        self.assertFalse((root/'Demo.asi').exists());self.assertTrue((root/'ViceHook.dll').exists());self.assertEqual(len(mm.listing(hub)),1)

class RecordingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        hub.DATA = self.root/'data'; hub.DATA.mkdir()
        hub.CONFIG = hub.DATA/'state.json'
        hub.state = dict(profiles=[], events=[], conflicts=[])
        self.rec = hub.recordings
        self.rec.OBS_DIR = self.root/'obs'; (self.rec.OBS_DIR/'logs').mkdir(parents=True)
        self.rec.CFX_DIR = self.root/'cfx'; (self.rec.CFX_DIR/'Logs').mkdir(parents=True)
        self.rec.CAPTURE_DIR = self.root/'captures'; self.rec.CAPTURE_DIR.mkdir()
        self.rec._exe_cache.clear(); self.rec._obs_history.clear()
        self.library = self.root/'library'
        hub.state['recordings'] = dict(root=str(self.library), autoFile=True, sound=True, indicator=True, overlay=True)

    def tearDown(self):
        self.rec.OBS_DIR = self.rec.CFX_DIR = self.rec.CAPTURE_DIR = None
        self.temp.cleanup()

    def launcher(self, name, game):
        folder = self.root/name; folder.mkdir()
        (folder/'launcher.exe').write_text('x'); (folder/game).write_text('x')
        p = dict(id=name, name=name, exe=str(folder/'launcher.exe'), mods='', saves='', sync=False, baseline={})
        hub.state['profiles'].append(p); self.rec._exe_cache.clear()
        return p

    def capture(self, name, process, end_utc, seconds, ms=10.0):
        frames = int(seconds*1000/ms)
        data = {'Info': {'Id': name, 'ProcessName': process, 'GameName': 'Game', 'CreationDate': end_utc},
                'Runs': [{'CaptureData': {'MsBetweenPresents': [ms]*frames}}]}
        path = self.rec.CAPTURE_DIR/(name+'.json'); path.write_text(hub.json.dumps(data))
        return path

    def obs_log(self, video, day='2026-12-18', start='14:09:38.876', stop='14:21:18.961'):
        (self.rec.OBS_DIR/'logs'/(day+' 14-05-10.txt')).write_text(
            f"{start}: Starting recording due to hotkey\n{start}: ==== Recording Start ===============================================\n"
            f"{start}: [mp4 output: 'adv_file_output'] Writing Hybrid MP4/MOV file '{video}'...\n"
            f"{stop}: ==== Recording Stop ================================================\n", encoding='utf-8')

    @staticmethod
    def utc(local):
        from datetime import datetime, timezone
        return datetime.fromtimestamp(local, timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.0000000Z')

    def test_obs_parser_reads_recordings_across_midnight(self):
        parser = self.rec.ObsParser(self.rec.datetime(2026, 12, 18))
        events = [parser.feed(l) for l in ["23:59:58.000: ==== Recording Start ====", "23:59:58.100: [mp4 output: 'adv_file_output'] Writing Hybrid MP4/MOV file 'D:/clips/a.mp4'...", "00:00:05.000: ==== Recording Stop ===="]]
        self.assertEqual(events[1][2], str(Path('D:/clips/a.mp4')))
        self.assertAlmostEqual(events[2][2]['stop'] - events[2][2]['start'], 7.0, places=2)

    def test_cfx_log_events(self):
        start = self.rec.cfx_event('{"@t":"2026-12-19T19:35:48.0228633Z","@mt":"Capture start requested for {process} (PID {pid}).","process":"larp","pid":32568}')
        self.assertEqual(start[0], 'cfx-start'); self.assertEqual(start[2]['pid'], 32568)
        written = self.rec.cfx_event('\ufeff{"@t":"2026-12-19T06:50:33.2Z","@mt":"{FilePath} successfully written","FilePath":"C:\\\\x.json"}')
        self.assertEqual(written[0], 'cfx-written')
        self.assertEqual(self.rec.cfx_event('{"@t":"2026-12-19T07:27:40.9Z","@mt":"Hotkey {combination} triggered ({hotkeyAction}); x","combination":"F8","hotkeyAction":"Capture"}')[0], 'cfx-hotkey')
        self.assertIsNone(self.rec.cfx_event('not json'))

    def test_capture_stats(self):
        path = self.capture('c1', 'larp.exe', '2026-12-19T06:50:33.2585653Z', 10, ms=10.0)
        s = self.rec.capture_stats(path)
        self.assertEqual(s['frames'], 1000); self.assertAlmostEqual(s['avg'], 100.0); self.assertAlmostEqual(s['p1'], 100.0)
        self.assertAlmostEqual(s['end'] - s['start'], 10.0, places=3); self.assertTrue(s['series'])

    def test_listing_groups_recording_with_capture_by_launcher(self):
        vodka = self.launcher('VODKA', 'vodka.exe'); self.launcher('Victory', 'victory-suspect.exe')
        videos = self.root/'videos'; videos.mkdir(); video = videos/'2026-12-18 14-09-38.mp4'; video.write_bytes(b'0'*10)
        self.obs_log(str(video))
        start = self.rec.ObsParser(self.rec.datetime(2026, 12, 18)).feed('14:09:38.876: ==== Recording Start')[1]
        self.capture('during', 'vodka.exe', self.utc(start + 300), 120)
        self.capture('later', 'vodka.exe', self.utc(start + 5000), 60)
        data = self.rec.listing(hub)
        group = next(g for g in data['groups'] if g['id'] == 'VODKA')
        self.assertEqual(len(group['recordings']), 1)
        self.assertEqual([c['id'] for c in group['recordings'][0]['captures']], ['during'])
        self.assertEqual([c['id'] for c in group['captures']], ['later'])
        self.assertFalse(group['recordings'][0]['inLibrary'])

    def test_ambiguous_process_uses_launch_history_or_needs_launcher(self):
        self.launcher('LMB 0.7', 'larp.exe'); self.launcher('LMB 0.6', 'larp.exe')
        self.assertEqual(self.rec.launcher_for_process(hub, 'larp.exe', 1e10), ('', ''))
        hub.state['events'].append({'time': '2026-12-18 10:00:00', 'message': 'Opened LMB 0.6'})
        when = hub.time.mktime(hub.time.strptime('2026-12-18 11:00:00', '%Y-%m-%d %H:%M:%S'))
        self.assertEqual(self.rec.launcher_for_process(hub, 'larp.exe', when)[0], 'LMB 0.6')

    def test_assign_moves_library_file_and_sidecar(self):
        self.launcher('VODKA', 'vodka.exe')
        unsorted = self.library/'Unsorted'; unsorted.mkdir(parents=True)
        video = unsorted/'clip.mp4'; video.write_bytes(b'v'); (unsorted/'clip.fps.json').write_text('{}')
        data = self.rec.listing(hub)
        rec = next(r for g in data['groups'] for r in g['recordings'])
        self.assertEqual(rec['launcher'], '')
        self.rec.action(hub, 'rec-assign', dict(id=rec['id'], launcher='VODKA'))
        self.assertTrue((self.library/'VODKA'/'clip.mp4').exists()); self.assertTrue((self.library/'VODKA'/'clip.fps.json').exists())
        self.assertFalse(video.exists())
        data = self.rec.listing(hub)
        self.assertEqual(next(g for g in data['groups'] if g['id'] == 'VODKA')['recordings'][0]['launcherSource'], 'library folder')

    def test_move_external_recording_into_library_keeps_original_capture(self):
        self.launcher('VODKA', 'vodka.exe')
        videos = self.root/'videos'; videos.mkdir(); video = videos/'2026-12-18 14-09-38.mp4'; video.write_bytes(b'v')
        self.obs_log(str(video))
        start = self.rec.ObsParser(self.rec.datetime(2026, 12, 18)).feed('14:09:38.876: ==== Recording Start')[1]
        cap = self.capture('during', 'vodka.exe', self.utc(start + 300), 120)
        rec = next(r for g in self.rec.listing(hub)['groups'] for r in g['recordings'])
        self.rec.action(hub, 'rec-move', dict(id=rec['id'], launcher=rec['launcher']))
        dest = self.library/'VODKA'/video.name
        self.assertTrue(dest.exists()); self.assertFalse(video.exists()); self.assertTrue(cap.exists())
        self.assertTrue((self.library/'VODKA'/(video.stem+'.fps.json')).exists())
        moved = next(r for g in self.rec.listing(hub)['groups'] for r in g['recordings'])
        self.assertEqual(len(moved['captures']), 1); self.assertTrue(moved['inLibrary'])
        self.assertAlmostEqual(moved['start'], start, places=0)

    def test_settings_reject_bad_root(self):
        with self.assertRaises(ValueError): self.rec.action(hub, 'rec-settings', dict(root='relative/path'))
        self.rec.action(hub, 'rec-settings', dict(root=str(self.root/'new lib'), sound=False))
        self.assertTrue((self.root/'new lib').is_dir()); self.assertFalse(hub.state['recordings']['sound'])

    def test_monitor_notices(self):
        m = self.rec.Monitor(hub)
        m.obs['running'] = m.cfx['running'] = True
        m.launcher_now = lambda pid=None: ''
        m.on_cfx(('cfx-hotkey', 1, {}), True); m.on_cfx(('cfx-start', 1, {'process': 'larp', 'pid': 1}), True)
        m.on_obs(('start', 1, None), True); m.flush_notice(force=True)
        self.assertEqual(m.notice['tone'], 'rec'); self.assertTrue(all(l['ok'] for l in m.notice['lines']))
        m.on_cfx(('cfx-hotkey', 2, {}), True)
        m.on_obs(('stop', 2, {'start': 1, 'stop': 2, 'path': None}), True); m.flush_notice(force=True)
        self.assertEqual(m.notice['tone'], 'stop'); self.assertEqual(m.notice['seq'], 2)
        m.cfx['running'] = False
        m.on_obs(('start', 3, None), True); m.flush_notice(force=True)
        self.assertEqual(m.notice['tone'], 'warn'); self.assertIn('CapFrameX is not open', m.notice['lines'][1]['text'])
        m.obs['recording'] = False; m.cfx['running'] = True
        m.on_cfx(('cfx-hotkey', 4, {}), True); m.flush_notice(force=True)
        self.assertEqual(m.notice['tone'], 'warn'); self.assertIn('did not start', m.notice['lines'][1]['text'])

    def test_monitor_tails_logs_and_files_recording(self):
        self.launcher('VODKA', 'vodka.exe')
        videos = self.root/'videos'; videos.mkdir(); video = videos/'clip.mp4'; video.write_bytes(b'v')
        log = self.rec.OBS_DIR/'logs'/'2026-12-18 14-05-10.txt'; log.write_text('14:05:10.000: OBS started\n')
        m = self.rec.Monitor(hub); m.obs['running'] = m.cfx['running'] = True
        m.launcher_now = lambda pid=None: 'VODKA'
        m.poll_obs(live=False)
        with log.open('a') as f:
            f.write("14:09:38.876: ==== Recording Start ====\n14:09:38.900: [mp4 output: 'adv_file_output'] Writing Hybrid MP4/MOV file '%s'...\n" % video)
        m.poll_obs(); self.assertTrue(m.obs['recording']); self.assertEqual(m.obs['file'], str(video))
        with patch.object(self.rec.Monitor, 'file_recording') as filing:
            with log.open('a') as f: f.write('14:10:00.000: ==== Recording Stop ====\n')
            m.poll_obs(); hub.time.sleep(0.1)
            self.assertFalse(m.obs['recording']); filing.assert_called_once()
            rec, launcher = filing.call_args[0]
        self.assertEqual(launcher, 'VODKA')
        m.file_recording(rec, launcher, wait=0)
        self.assertTrue((self.library/'VODKA'/'clip.mp4').exists()); self.assertFalse(video.exists())
        index = self.rec.load_index(hub)
        self.assertEqual(next(iter(index['records'].values()))['source'], 'detected live')
        self.assertTrue(any('Recording saved' in e['message'] for e in hub.state['events']))

    def test_ensure_apps_opens_only_missing_apps(self):
        obs = self.root/'obs64.exe'; obs.write_text('x'); cfx = self.root/'CapFrameX.exe'; cfx.write_text('x')
        hub.state['recordings'].update(obsPath=str(obs), cfxPath=str(cfx))
        with patch.object(self.rec.os, 'startfile', create=True) as start:
            msgs = self.rec.ensure_apps(hub, [(1, 'obs64.exe'), (2, 'explorer.exe')])
        self.assertEqual(start.call_count, 1); self.assertEqual(start.call_args[0][0], str(cfx))
        self.assertEqual(msgs, ['Opened CapFrameX for recording'])
        with patch.object(self.rec.os, 'startfile', create=True) as start:
            self.assertEqual(self.rec.ensure_apps(hub, []), []); start.assert_not_called()
        hub.state['recordings'].update(obsPath='', cfxPath='')
        with patch.object(self.rec, 'app_candidates', lambda kind, learned: []), patch.object(self.rec.os, 'startfile', create=True) as start:
            msgs = self.rec.ensure_apps(hub, [(2, 'explorer.exe')])
        start.assert_not_called(); self.assertEqual(len(msgs), 2); self.assertIn('open it once', msgs[0])

    def test_base_fps_sampling_and_frame_gen_warning(self):
        self.launcher('LMB', 'larp.exe')
        self.assertEqual(self.rec.title_fps(['Americas | larp 61 fps 16.4 ms/frame 8 draws/frame']), 61.0)
        self.assertIsNone(self.rec.title_fps(['Settings']))
        m = self.rec.Monitor(hub); m.presenter = True
        m.game = {'launcher': 'LMB', 'process': 'larp.exe', 'pid': 5}
        m.cfx.update(capturing=True, process='larp', running=True, launcher='LMB'); m.obs['running'] = True
        m.on_cfx(('cfx-start', 1, {'process': 'larp', 'pid': 5}), False)
        m.open_notice('cfx-start'); m.flush_notice(force=True)
        self.assertIn('Frame gen is on', m.notice['lines'][-1]['text'])
        t0 = hub.time.time()
        for fps in (30, 32, 28): m.sample(['Americas | larp %d fps 33 ms/frame' % fps])
        m.cfx['capturing'] = False; m.sample([])
        sessions = hub.json.loads((hub.DATA/'game-fps.json').read_text())
        self.assertEqual(len(sessions), 1); self.assertTrue(sessions[0]['presenter']); self.assertEqual(sessions[0]['launcher'], 'LMB')
        self.capture('fg', 'larp.exe', self.utc(hub.time.time() + 1), 3)
        cap = next(c for g in self.rec.listing(hub)['groups'] for c in g['captures'])
        self.assertEqual(cap['base']['avg'], 30.0); self.assertIn('FrameWarpPresenter', cap['warning']); self.assertEqual(cap['launcher'], 'LMB')

    def test_frame_gen_pairs_give_base_and_output(self):
        path = self.rec.CAPTURE_DIR/'pairs.json'
        path.write_text(hub.json.dumps({'Info': {'Id': 'p', 'ProcessName': 'larp.exe', 'CreationDate': '2026-12-19T06:50:33.2Z'},
                                        'Runs': [{'CaptureData': {'MsBetweenPresents': [32.7, 0.6]*300}}]}))
        st = self.rec.capture_stats(path)
        self.assertTrue(st['frameGen']); self.assertAlmostEqual(st['avg'], 60.0, places=0); self.assertAlmostEqual(st['baseFromPairs'], 30.0, places=0)
        path.write_text(hub.json.dumps({'Info': {'Id': 'lost', 'ProcessName': 'larp.exe', 'CreationDate': '2026-12-19T06:50:33.2Z'},
                                        'Runs': [{'CaptureData': {'MsBetweenPresents': [32.7, 0.6]*20 + [90.0]*900}}]}))
        st = self.rec.capture_stats(path)
        self.assertFalse(st['frameGen']); self.assertTrue(st['frameGenLost'])
        cap = next(c for g in self.rec.listing(hub)['groups'] for c in g['captures'] if c['id'] == 'lost')
        self.assertIn('incomplete', cap['warning'])

    def test_hub_drives_capframex_on_frame_gen_process(self):
        self.launcher('LMB', 'larp.exe')
        (self.rec.CFX_DIR/'Configuration').mkdir()
        cfg = self.rec.CFX_DIR/'Configuration'/'AppSettings.json'
        cfg.write_text('{"CaptureHotKey": "F8", "WebservicePort": "1337"}', encoding='utf-8')
        self.assertFalse(self.rec.fix_cfx_hotkey(True))
        self.assertTrue(self.rec.fix_cfx_hotkey(False))
        self.assertEqual(hub.json.loads(cfg.read_text())['CaptureHotKey'], 'Control+Shift+F8')
        self.assertTrue((cfg.parent/'AppSettings.before-vicehub.json').exists())
        procs = [(5, 'larp.exe'), (6, 'FrameWarpPresenter.exe')]
        with patch.object(self.rec, 'process_path', lambda pid: ''):
            self.assertEqual(self.rec.capture_targets(hub, procs), ['FrameWarpPresenter', 'larp'])
        calls = []
        def api(method, path, body=None, timeout=4):
            calls.append((method, body and body['ProcessName']))
            if body and body['ProcessName'] == 'FrameWarpPresenter': raise ValueError('Process not found')
        m = self.rec.Monitor(hub); m.obs['running'] = m.cfx['running'] = True; m.launcher_now = lambda pid=None: 'LMB'
        with patch.object(self.rec, 'cfx_api', api), patch.object(self.rec, 'processes', lambda: procs), patch.object(self.rec, 'process_path', lambda pid: ''):
            m.start_hub_capture()
            self.assertEqual(calls, [('POST', 'FrameWarpPresenter'), ('POST', 'larp')]); self.assertTrue(m.hub_capture)
            m.cfx['capturing'] = True
            m.file_recording = lambda *a, **k: None
            m.on_obs(('stop', 2, {'start': 1, 'stop': 2, 'path': None}), True); hub.time.sleep(0.2)
            self.assertEqual(calls[-1], ('DELETE', None)); self.assertFalse(m.cfx['capturing'])
            m.flush_notice(force=True); self.assertEqual(m.notice['tone'], 'stop')

if __name__ == '__main__': unittest.main()
