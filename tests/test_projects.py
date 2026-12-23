"""Tests for named project folders, FPS slicing, and multi-clip timeline editor (projects.py)."""
import importlib.util, json, shutil, subprocess, sys, tempfile, time, unittest
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
if 'hub' in sys.modules:
    hub = sys.modules['hub']
else:
    spec = importlib.util.spec_from_file_location('hub', HERE / 'server.py')
    hub = importlib.util.module_from_spec(spec)
    sys.modules['hub'] = hub
    spec.loader.exec_module(hub)

import clips
import projects

FFMPEG = shutil.which('ffmpeg')


def make_cfx_json(end_ts, segments):
    """Build a valid CapFrameX capture JSON from [(duration_sec, fps), ...]."""
    times = []
    for dur, fps in segments:
        ft = 1000.0 / fps
        n = int(round(dur * fps))
        times.extend([ft] * n)
    return {
        'Info': {
            'Id': 'orig-cap-id-1234',
            'ProcessName': 'GTA6.exe',
            'GameName': 'Grand Theft Auto VI',
            'CreationDate': datetime.fromtimestamp(end_ts, tz=timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ'),
            'ResolutionInfo': '2560x1440',
            'GPU': 'RTX 5090',
        },
        'Runs': [{'CaptureData': {'MsBetweenPresents': times}}],
    }


@unittest.skipUnless(FFMPEG, 'ffmpeg not installed')
class ProjectTimelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        hub.DATA = self.root / 'data'
        hub.DATA.mkdir()
        hub.CONFIG = hub.DATA / 'state.json'
        hub.state = dict(profiles=[], events=[], conflicts=[])
        self.rec = hub.recordings
        self.rec.OBS_DIR = self.root / 'obs'
        (self.rec.OBS_DIR / 'logs').mkdir(parents=True)
        self.rec.CFX_DIR = self.root / 'cfx'
        (self.rec.CFX_DIR / 'Logs').mkdir(parents=True)
        self.rec.CAPTURE_DIR = self.root / 'captures'
        self.rec.CAPTURE_DIR.mkdir()
        self.rec._exe_cache.clear()
        self.rec._obs_history.clear()
        self.library = self.root / 'library'
        hub.state['recordings'] = dict(root=str(self.library), autoFile=True, sound=True, indicator=True, overlay=True)
        hub.state['profiles'].append(dict(id='VODKA', name='VODKA', exe='', mods='', saves='', sync=False, baseline={}))
        clips.FFMPEG = FFMPEG
        clips.JOBS.clear()
        projects.EXPORT_JOBS.clear()

        folder = self.library / 'VODKA'
        folder.mkdir(parents=True)
        self.video = folder / 'benchmark.mp4'
        subprocess.run([
            FFMPEG, '-v', 'error', '-f', 'lavfi', '-i', 'testsrc=size=320x240:rate=30:duration=10',
            '-f', 'lavfi', '-i', 'sine=duration=10',
            '-c:v', 'libx264', '-g', '30', '-c:a', 'aac', '-shortest', str(self.video),
        ], check=True)

        # Pin recording start/stop to known epoch window [t0, t0 + 10]
        self.t0 = 1766200000.0
        idx = self.rec.load_index(hub)
        idx['records'][self.rec.norm(self.video)] = dict(
            path=str(self.video), launcher='VODKA', start=self.t0, stop=self.t0 + 10.0, source='manual'
        )
        self.rec.save_index(hub, idx)

        # CapFrameX capture: 60 FPS for seconds 0..5, 120 FPS for seconds 5..10
        cap_json = make_cfx_json(self.t0 + 10.0, [(5.0, 60.0), (5.0, 120.0)])
        (folder / 'benchmark.fps.json').write_text(json.dumps(cap_json), encoding='utf-8')

        # Base FPS samples: 50 FPS in first half, 90 FPS in second half
        base_sessions = [{
            'start': self.t0,
            'end': self.t0 + 10.0,
            'samples': [(self.t0 + i, 50.0 if i < 5 else 90.0) for i in range(10)],
            'presenter': False,
            'process': 'GTA6.exe',
            'launcher': 'VODKA',
        }]
        (hub.DATA / 'game-fps.json').write_text(json.dumps(base_sessions), encoding='utf-8')

    def tearDown(self):
        self.rec.OBS_DIR = self.rec.CFX_DIR = self.rec.CAPTURE_DIR = None
        clips.FFMPEG = None
        self.temp.cleanup()

    def wait_clip(self):
        for _ in range(300):
            jobs = clips.jobs()
            if jobs and all(j['state'] != 'running' for j in jobs):
                return jobs
            time.sleep(0.1)
        self.fail('clip job did not finish')

    def wait_export(self):
        for _ in range(400):
            jobs = projects.export_jobs()
            if jobs and all(j['state'] != 'running' for j in jobs):
                return jobs
            time.sleep(0.1)
        self.fail('export job did not finish')

    def test_clip_into_project_preserves_sliced_fps_and_timeline_export(self):
        recs = [r for g in self.rec.listing(hub)['groups'] for r in g['recordings']]
        rec = next(r for r in recs if r['name'] == 'benchmark.mp4')
        self.assertEqual(len(rec['captures']), 1)

        # Clip 1: first half (0..4s -> ~60 FPS, base ~50 FPS) into named project "Vice City Edit"
        self.rec.action(hub, 'rec-clip', dict(
            id=rec['id'], start=0.0, end=4.0, exact=True, name='intro',
            project='Vice City Edit', addToTimeline=True,
        ))
        j1 = self.wait_clip()[-1]
        self.assertEqual(j1['state'], 'done', j1['error'])
        self.assertEqual(j1['project'], 'Vice City Edit')

        # Clip 2: second half (6..9.5s -> ~120 FPS, base ~90 FPS) into same project
        clips.JOBS.clear()
        self.rec.action(hub, 'rec-clip', dict(
            id=rec['id'], start=6.0, end=9.5, exact=True, name='action',
            project='Vice City Edit', addToTimeline=True,
        ))
        j2 = self.wait_clip()[-1]
        self.assertEqual(j2['state'], 'done', j2['error'])

        # Project clips should NOT pollute raw launcher recordings listing
        raw_names = [r['name'] for g in self.rec.listing(hub)['groups'] for r in g['recordings']]
        self.assertNotIn('intro.mp4', raw_names)
        self.assertNotIn('action.mp4', raw_names)

        # Hydrate project and verify per-clip sliced FPS accuracy
        pl = projects.listing(hub)
        self.assertEqual(len(pl['projects']), 1)
        proj = pl['projects'][0]
        self.assertEqual(proj['name'], 'Vice City Edit')
        self.assertEqual(len(proj['clips']), 2)

        intro = next(c for c in proj['clips'] if c['name'] == 'intro')
        action = next(c for c in proj['clips'] if c['name'] == 'action')
        self.assertAlmostEqual(intro['fpsAvg'], 60.0, delta=2.0)
        self.assertAlmostEqual(action['fpsAvg'], 120.0, delta=2.0)
        self.assertAlmostEqual(intro['base']['avg'], 50.0, delta=2.0)
        self.assertAlmostEqual(action['base']['avg'], 90.0, delta=2.0)

        # Verify /media/<id> resolution works for project clips
        self.assertTrue(self.rec.path_for(hub, intro['id']).is_file())

        # Verify timeline has both clips in order with weighted FPS
        items = proj['timeline']['tracks'][0]['items']
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]['clipId'], intro['id'])
        self.assertEqual(items[1]['clipId'], action['id'])
        self.assertAlmostEqual(proj['timeline']['duration'], 7.5, delta=0.4)
        self.assertGreater(proj['timeline']['fpsAvg'], 80.0)
        self.assertLess(proj['timeline']['fpsAvg'], 95.0)

        # Reorder timeline clips (action first, then trimmed intro 0..2s)
        new_tl = {'tracks': [{'id': 'v1', 'type': 'video', 'name': 'Video 1', 'items': [
            {'id': 'it1', 'clipId': action['id'], 'in': 0.0, 'out': 3.5},
            {'id': 'it2', 'clipId': intro['id'], 'in': 0.5, 'out': 2.5},
        ]}]}
        captions = dict(font='Impact', size=9, x=35, y=75,
                        words=[[0,0.3,'before'],[0.4,1.2,'hello'],[2.0,2.7,'world']])
        new_tl['tracks'][0]['items'][1]['captions'] = captions
        projects.action(hub, 'proj-timeline-save', dict(project=proj['id'], timeline=new_tl))
        proj2 = projects.listing(hub)['projects'][0]
        self.assertAlmostEqual(proj2['timeline']['duration'], 5.5, delta=0.3)

        trimmed = proj2['timeline']['tracks'][0]['items'][1]
        self.assertEqual(trimmed['captions'], captions)
        sub = Path(self.rec.path_for(hub, intro['id'])).with_suffix('.ass')
        self.assertTrue(projects._cc_ass(trimmed, sub, 640, 360))
        text = sub.read_text(encoding='utf-8')
        self.assertNotIn('before', text)
        self.assertIn('0:00:00.00,0:00:00.70', text)
        self.assertIn('0:00:01.50,0:00:02.00', text)
        self.assertIn('pos(224.0,270.0)', text)

        # Export multi-clip timeline and verify merged video + merged .fps.json
        projects.action(hub, 'proj-export', dict(project=proj['id'], name='final cut'))
        ej = self.wait_export()[0]
        self.assertEqual(ej['state'], 'done', ej['error'])
        proj3 = projects.listing(hub)['projects'][0]
        self.assertEqual(len(proj3['exports']), 1)
        exp = proj3['exports'][0]
        self.assertAlmostEqual(clips.duration(FFMPEG, Path(exp['path'])), 5.5, delta=0.35)
        self.assertIsNotNone(exp['fpsAvg'])
        self.assertGreater(exp['fpsAvg'], 85.0)


        # Save two distinct editor sessions, then read both back from disk.
        projects.action(hub, 'proj-save-editor', dict(project=proj['id'], editor=dict(
            time=4.25, zoom=3, track='v1', item='it2', scroll=150, burn=True, exportName='My cut')))
        second = projects.action(hub, 'proj-create', dict(name='Second project'))
        projects.action(hub, 'proj-save-editor', dict(project=second, editor=dict(time=0, zoom=1)))
        reopened = {p['id']:p for p in projects.listing(hub)['projects']}
        view = reopened[proj['id']]['editor']
        self.assertEqual((view['time'],view['zoom'],view['item'],view['scroll']), (4.25,3,'it2',150))
        self.assertEqual(view['exportName'],'My cut')
        self.assertTrue(view['burn'])
        self.assertEqual(reopened[proj['id']]['timeline']['tracks'][0]['items'][1]['captions'],captions)
        self.assertEqual(reopened[second]['editor']['zoom'],1)
        self.assertFalse(reopened[second]['editor']['burn'])
        self.assertFalse(reopened[second]['timeline']['tracks'][0]['items'])


        projects.project_dir_for(hub, second).rename(self.root / 'other-project')

        # 5. Timeline v2: add A1 audio clip, apply crossfade transition, and export with burned-in FPS overlay
        wav = self.root / 'music.wav'
        subprocess.run([FFMPEG, '-hide_banner', '-y', '-f', 'lavfi', '-i', 'sine=frequency=440:duration=2', str(wav)], check=True, capture_output=True)
        projects.action(hub, 'proj-add-audio', dict(project=proj['id'], path=str(wav), addToTimeline=True, offset=0.5))
        proj4 = projects.listing(hub)['projects'][0]
        self.assertEqual(len(proj4['audioClips']), 1)
        a1 = next(t for t in proj4['timeline']['tracks'] if t['type'] == 'audio')
        self.assertEqual(len(a1['items']), 1)
        self.assertAlmostEqual(a1['items'][0]['offset'], 0.5, delta=0.05)

        v2_tl = {'tracks': [
            {'id': 'v1', 'type': 'video', 'name': 'Video 1', 'muted': False, 'volume': 0.8, 'items': [
                {'id': 'it1', 'clipId': action['id'], 'in': 0.0, 'out': 2.0, 'transition': 'none', 'transitionDuration': 0.0},
                {'id': 'it2', 'clipId': intro['id'], 'in': 0.0, 'out': 2.0, 'transition': 'fade', 'transitionDuration': 0.5},
            ]},
            a1,
        ]}
        projects.action(hub, 'proj-timeline-save', dict(project=proj['id'], timeline=v2_tl))
        proj5 = projects.listing(hub)['projects'][0]
        # 2.0 + 2.0 - 0.5 crossfade overlap = 3.5s
        self.assertAlmostEqual(proj5['timeline']['duration'], 3.5, delta=0.2)

        projects.action(hub, 'proj-export', dict(project=proj['id'], name='final v2 hud', burnFps=True, fpsPosition='top-right'))
        ej2 = [j for j in self.wait_export() if j['output'].startswith('final v2 hud')][0]
        self.assertEqual(ej2['state'], 'done', ej2['error'])
        proj6 = projects.listing(hub)['projects'][0]
        exp2 = next(e for e in proj6['exports'] if e['name'].startswith('final v2 hud'))
        self.assertAlmostEqual(clips.duration(FFMPEG, Path(exp2['path'])), 3.5, delta=0.35)
        self.assertIsNotNone(exp2['fpsAvg'])

    def test_custom_fps_overlay_position_and_scale(self):
        dest = self.root / 'custom_hud.ass'
        items = [({
            'duration': 2.0, 'offset': 0.0,
            'fpsSeries': [60.0, 62.0],
            'ftSeries': [16.7, 18.2, 20.0, 16.5],
            'baseFtSeries': [33.3, 33.4, 33.2, 33.3],
            'fgFtSeries': [16.7, 16.8, 16.6, 16.7],
        }, {'fpsAvg': 60.0, 'fpsP1': 55.0})]
        ok = projects._build_fps_overlay_ass(self.root, items, dest, position='custom', fps_x=0.25, fps_y=0.5, fps_scale=1.5)
        self.assertTrue(ok)
        txt = dest.read_text(encoding='utf-8')
        self.assertIn('Style: HUDNum,Segoe UI,84,', txt)
        self.assertIn('33.3 ms', txt)
        self.assertIn('[FG]', txt)
        self.assertIn(r'\1c&H00FFFFFF&\p1}', txt)
        self.assertIn(r'{\an8\pos(698,540)}', txt)

    def test_save_image_overlay_track_and_clip_effects(self):
        # 1. Create a project and import the test recording into it
        recs = [r for g in self.rec.listing(hub)['groups'] for r in g['recordings']]
        rec = next(r for r in recs if r['name'] == 'benchmark.mp4')
        projects.action(hub, 'proj-create', dict(name='Overlay & FX Test'))
        proj = next(p for p in projects.listing(hub)['projects'] if p['name'] == 'Overlay & FX Test')
        projects.action(hub, 'proj-add-recording', dict(project=proj['id'], recId=rec['id'], addToTimeline=True))
        proj = next(p for p in projects.listing(hub)['projects'] if p['id'] == proj['id'])
        self.assertEqual(len(proj['clips']), 1)
        clip = proj['clips'][0]

        # 2. Save a 1x1 PNG into Project Bin (media) and as a Thumbnail (with alsoAddToBin)
        import base64
        tiny_png = base64.b64decode(
            'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=='
        )
        data_url = 'data:image/png;base64,' + base64.b64encode(tiny_png).decode('ascii')
        projects.action(hub, 'proj-save-image', dict(
            project=proj['id'], name='logo_badge', dataUrl=data_url, target='media',
        ))
        proj_m = next(p for p in projects.listing(hub)['projects'] if p['id'] == proj['id'])
        self.assertEqual(len(proj_m['mediaClips']), 1)
        media_item = proj_m['mediaClips'][0]
        self.assertTrue(media_item['name'].startswith('logo_badge'))
        self.assertTrue(self.rec.path_for(hub, media_item['id']).is_file())

        projects.action(hub, 'proj-save-image', dict(
            project=proj['id'], name='thumb_01', dataUrl=data_url, target='thumbnail', alsoAddToBin=True,
        ))
        proj_t = next(p for p in projects.listing(hub)['projects'] if p['id'] == proj['id'])
        self.assertEqual(len(proj_t['thumbnails']), 1)
        self.assertEqual(len(proj_t['mediaClips']), 2)

        # 3. Save timeline with per-clip audio effects (volume, fadeIn, fadeOut) and OV1 overlay item
        v1_track = next(t for t in proj_t['timeline']['tracks'] if t['type'] == 'video')
        tl_save = {'tracks': [
            {
                'id': 'v1', 'type': 'video', 'name': 'Video 1', 'muted': False, 'volume': 1.0,
                'items': [{
                    'id': 'v_fx_1', 'clipId': clip['id'], 'in': 0.0, 'out': 3.0,
                    'transition': 'none', 'transitionDuration': 0.0,
                    'volume': 1.35, 'fadeIn': 0.5, 'fadeOut': 0.75,
                }],
            },
            {'id': 'a1', 'type': 'audio', 'name': 'Audio 1', 'muted': False, 'volume': 1.0, 'items': []},
            {
                'id': 'ov1', 'type': 'overlay', 'name': 'Overlays', 'muted': False,
                'items': [{
                    'id': 'ov_1', 'mediaId': media_item['id'],
                    'offset': 0.4, 'duration': 2.0,
                    'x': 0.5, 'y': 0.5, 'scale': 0.3, 'opacity': 0.9,
                    'animIn': 'slide-up', 'animOut': 'fade', 'animDuration': 0.35,
                    'hidden': False,
                }],
            },
        ]}
        projects.action(hub, 'proj-timeline-save', dict(project=proj['id'], timeline=tl_save))
        proj_saved = next(p for p in projects.listing(hub)['projects'] if p['id'] == proj['id'])
        v_it = next(t for t in proj_saved['timeline']['tracks'] if t['type'] == 'video')['items'][0]
        self.assertAlmostEqual(v_it['volume'], 1.35, delta=0.01)
        self.assertAlmostEqual(v_it['fadeIn'], 0.5, delta=0.01)
        self.assertAlmostEqual(v_it['fadeOut'], 0.75, delta=0.01)
        ov_it = next(t for t in proj_saved['timeline']['tracks'] if t['type'] == 'overlay')['items'][0]
        self.assertEqual(ov_it['mediaId'], media_item['id'])
        self.assertEqual(ov_it['animIn'], 'slide-up')
        self.assertEqual(ov_it['animOut'], 'fade')

        # 4. Verify _overlay_filter_chain builds valid ffmpeg expressions for fade/slide/pop
        parts, out_lbl = projects._overlay_filter_chain(1, 0, ov_it, 1920, 1080, '[vbase]')
        fc = ';'.join(parts)
        self.assertIn('[ovsrc0]', fc)
        self.assertIn('overlay=', fc)
        self.assertIn("enable='between(t,0.400,2.400)'", fc)
        self.assertEqual(out_lbl, '[vov0]')

        # 5. Export timeline with both clip audio FX and OV1 overlay burned in
        projects.action(hub, 'proj-export', dict(project=proj['id'], name='fx_and_overlay_cut'))
        ej = [j for j in self.wait_export() if j['output'].startswith('fx_and_overlay_cut')][0]
        self.assertEqual(ej['state'], 'done', ej['error'])
        proj_exp = next(p for p in projects.listing(hub)['projects'] if p['id'] == proj['id'])
        exp = next(e for e in proj_exp['exports'] if e['name'].startswith('fx_and_overlay_cut'))
        self.assertAlmostEqual(clips.duration(FFMPEG, Path(exp['path'])), 3.0, delta=0.35)

        # 6. Pinned overlay follows its V1 clip when a new clip is inserted before it; unpinned stays put
        tl_pin = {'tracks': [
            {'id': 'v1', 'type': 'video', 'name': 'Video 1', 'items': [
                {'id': 'v_host', 'clipId': clip['id'], 'in': 0.0, 'out': 3.0},
            ]},
            {'id': 'a1', 'type': 'audio', 'name': 'Audio 1', 'items': []},
            {'id': 'ov1', 'type': 'overlay', 'name': 'Media 1', 'items': [
                {'id': 'ov_pinned', 'mediaId': media_item['id'], 'offset': 0.8, 'duration': 1.5, 'pinClipId': 'v_host', 'pinOffset': 0.8},
                {'id': 'ov_free', 'mediaId': media_item['id'], 'offset': 0.5, 'duration': 1.5, 'pinClipId': None, 'pinOffset': None},
            ]},
        ]}
        projects.action(hub, 'proj-timeline-save', dict(project=proj['id'], timeline=tl_pin))
        # Insert a 2.5s clip BEFORE v_host
        tl_pin['tracks'][0]['items'].insert(0, {'id': 'v_intro', 'clipId': clip['id'], 'in': 0.0, 'out': 2.5})
        projects.action(hub, 'proj-timeline-save', dict(project=proj['id'], timeline=tl_pin))
        proj_shifted = next(p for p in projects.listing(hub)['projects'] if p['id'] == proj['id'])
        ov_map = {x['id']: x for x in next(t for t in proj_shifted['timeline']['tracks'] if t['type'] == 'overlay')['items']}
        # v_host now starts at 2.5s -> ov_pinned moves to 2.5 + 0.8 = 3.3s; ov_free stays at 0.5s
        self.assertAlmostEqual(ov_map['ov_pinned']['offset'], 3.3, delta=0.05)
        self.assertEqual(ov_map['ov_pinned']['pinClipId'], 'v_host')
        self.assertAlmostEqual(ov_map['ov_free']['offset'], 0.5, delta=0.05)

        # Removing v_host gracefully unpins ov_pinned
        tl_pin['tracks'][0]['items'] = [it for it in tl_pin['tracks'][0]['items'] if it['id'] != 'v_host']
        projects.action(hub, 'proj-timeline-save', dict(project=proj['id'], timeline=tl_pin))
        proj_unpinned = next(p for p in projects.listing(hub)['projects'] if p['id'] == proj['id'])
        ov_map2 = {x['id']: x for x in next(t for t in proj_unpinned['timeline']['tracks'] if t['type'] == 'overlay')['items']}
        self.assertIsNone(ov_map2['ov_pinned']['pinClipId'])


class CaptionGroups(unittest.TestCase):
    def test_word_entrance(self):
        for effect in ('fade','pop','zoom','flash','none'):
            cc = projects._captions(dict(mode='build',animation=effect,entranceMs=220,
                                         words=[[0,.3,'one'],[.4,.8,'two']]))
            self.assertEqual(cc['entranceMs'],220)
            cues = list(projects._cc_cues(cc,0,1,animate=True))
            self.assertEqual(cues[1][2], 'one '+projects._cc_entrance(cc,.4)+'two')
            self.assertEqual(r'\t(' in cues[1][2], effect!='none')
        self.assertNotIn('invalid',str(projects._captions(dict(animation='invalid'))))

    def test_group_modes(self):
        cc = projects._captions(dict(mode='build', words=[[1,1.3,'GTA'],[1.4,1.7,'six'],[2,2.4,'today']],
                                     ends={'1':1.9,'2':2.8},singleEnds={'0':1.35}))
        self.assertEqual(list(projects._cc_cues(cc,1,3)),[(1,1.4,'GTA'),(1.4,1.9,'GTA six'),(2,2.8,'today')])
        self.assertEqual(list(projects._cc_cues(cc,1.4,2.1)),[(1.4,1.9,'six'),(2,2.1,'today')])
        cc['mode']='whole'
        self.assertEqual(list(projects._cc_cues(cc,1,3)),[(1,1.9,'GTA six'),(2,2.8,'today')])
        cc['mode']='single'
        self.assertEqual(list(projects._cc_cues(cc,1,3)),[(1,1.35,'GTA'),(1.4,1.7,'six'),(2,2.4,'today')])


if __name__ == '__main__':
    unittest.main()
