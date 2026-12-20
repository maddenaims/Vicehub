"""Tests for trimming, clips and notes (clips.py). Needs ffmpeg on PATH; skipped otherwise."""
import importlib.util, shutil, subprocess, sys, tempfile, time, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
if 'hub' in sys.modules: hub = sys.modules['hub']
else:
    spec = importlib.util.spec_from_file_location('hub', HERE / 'server.py')
    hub = importlib.util.module_from_spec(spec); sys.modules['hub'] = hub; spec.loader.exec_module(hub)
import clips
FFMPEG = shutil.which('ffmpeg')


@unittest.skipUnless(FFMPEG, 'ffmpeg not installed')
class ClipTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.root = Path(self.temp.name)
        hub.DATA = self.root / 'data'; hub.DATA.mkdir(); hub.CONFIG = hub.DATA / 'state.json'
        hub.state = dict(profiles=[], events=[], conflicts=[])
        self.rec = hub.recordings
        self.rec.OBS_DIR = self.root / 'obs'; (self.rec.OBS_DIR / 'logs').mkdir(parents=True)
        self.rec.CFX_DIR = self.root / 'cfx'; (self.rec.CFX_DIR / 'Logs').mkdir(parents=True)
        self.rec.CAPTURE_DIR = self.root / 'captures'; self.rec.CAPTURE_DIR.mkdir()
        self.rec._exe_cache.clear(); self.rec._obs_history.clear()
        self.library = self.root / 'library'
        hub.state['recordings'] = dict(root=str(self.library), autoFile=True, sound=True, indicator=True, overlay=True)
        hub.state['profiles'].append(dict(id='VODKA', name='VODKA', exe='', mods='', saves='', sync=False, baseline={}))
        clips.FFMPEG = FFMPEG; clips.JOBS.clear()
        folder = self.library / 'VODKA'; folder.mkdir(parents=True)
        self.video = folder / 'run.mp4'
        subprocess.run([FFMPEG, '-v', 'error', '-f', 'lavfi', '-i', 'testsrc=size=320x240:rate=30:duration=10', '-f', 'lavfi', '-i', 'sine=duration=10',
                        '-c:v', 'libx264', '-g', '300', '-c:a', 'aac', '-shortest', str(self.video)], check=True)
        (folder / 'run.fps.json').write_text('{}')

    def tearDown(self):
        self.rec.OBS_DIR = self.rec.CFX_DIR = self.rec.CAPTURE_DIR = None; clips.FFMPEG = None
        self.temp.cleanup()

    def recs(self): return [r for g in self.rec.listing(hub)['groups'] for r in g['recordings']]
    def one(self, name): return next(r for r in self.recs() if r['name'] == name)
    def wait(self):
        for _ in range(300):
            jobs = clips.jobs()
            if jobs and all(j['state'] != 'running' for j in jobs): return jobs
            time.sleep(0.1)
        self.fail('job did not finish')

    def test_note_saved_kept_and_cleared(self):
        r = self.one('run.mp4')
        self.rec.action(hub, 'rec-note', dict(id=r['id'], note='  crash at 2:10\r\nreport it '))
        self.assertEqual(self.one('run.mp4')['note'], 'crash at 2:10\nreport it')
        self.rec.action(hub, 'rec-note', dict(id=r['id'], note=''))
        self.assertEqual(self.one('run.mp4')['note'], '')
        with self.assertRaises(ValueError): self.rec.action(hub, 'rec-note', dict(id=r['id'], note='x' * 4001))

    def test_exact_clip_is_new_file_beside_original(self):
        r = self.one('run.mp4')
        self.rec.action(hub, 'rec-clip', dict(id=r['id'], start=3, end=7, exact=True, name='best bit'))
        job = self.wait()[0]
        self.assertEqual(job['state'], 'done', job['error'])
        out = self.video.with_name('best bit.mp4')
        self.assertTrue(out.is_file()); self.assertTrue(self.video.is_file())
        self.assertAlmostEqual(clips.duration(FFMPEG, out), 4.0, delta=0.15)
        c = self.one('best bit.mp4')
        self.assertEqual(c['clip']['of'], 'run.mp4'); self.assertEqual(c['launcher'], 'VODKA')
        self.assertAlmostEqual(c['stop'] - c['start'], 4.0, places=1)
        self.assertFalse(list(out.parent.glob('*.vicehub-partial*')))
        self.assertTrue(any('Saved clip' in e['message'] for e in hub.state['events']))

    def test_trim_replaces_original_and_keeps_note(self):
        r = self.one('run.mp4')
        self.rec.action(hub, 'rec-note', dict(id=r['id'], note='keep me'))
        self.rec.action(hub, 'rec-trim', dict(id=r['id'], start=2, end=6, exact=True))
        job = self.wait()[0]
        self.assertEqual(job['state'], 'done', job['error'])
        self.assertAlmostEqual(clips.duration(FFMPEG, self.video), 4.0, delta=0.15)
        if clips.os.name != 'nt': self.assertTrue((self.video.parent / '.trash' / 'run.mp4').is_file())  # stands in for the Recycle Bin
        t = self.one('run.mp4')
        self.assertEqual(t['note'], 'keep me'); self.assertEqual(t['trims'], 1); self.assertEqual(t['id'], r['id'])
        self.assertAlmostEqual(t['stop'] - t['start'], 4.0, places=1)

    def test_fast_clip_and_validation(self):
        r = self.one('run.mp4')
        with self.assertRaises(ValueError): self.rec.action(hub, 'rec-clip', dict(id=r['id'], start=5, end=4))
        with self.assertRaises(ValueError): self.rec.action(hub, 'rec-trim', dict(id=r['id'], start=0, end=1e9))
        self.rec.action(hub, 'rec-clip', dict(id=r['id'], start=0, end=1e9, exact=False, name='a/b:c'))
        job = self.wait()[0]
        self.assertEqual(job['state'], 'done', job['error']); self.assertEqual(job['output'], 'abc.mp4')
        self.assertAlmostEqual(clips.duration(FFMPEG, self.video.with_name('abc.mp4')), 10.0, delta=0.2)

    def test_missing_ffmpeg_message_and_live_status(self):
        clips.FFMPEG = None
        hub.state['recordings']['ffmpegPath'] = ''
        with unittest.mock.patch.object(clips, 'ffmpeg_candidates', return_value=[]):
            with self.assertRaisesRegex(ValueError, 'winget install Gyan.FFmpeg'): clips.ffmpeg(hub)


import unittest.mock
if __name__ == '__main__': unittest.main()
