import base64, hashlib, json, os, socket, struct, sys, tempfile, threading, unittest, zipfile
from pathlib import Path
from types import SimpleNamespace

if Path(__file__).parent.name == 'tests':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import recorder


class FakeObs:
    """Just enough obs-websocket v5 server (with password auth) to drive the recorder."""
    def __init__(self, password='pw'):
        self.password = password; self.srv = socket.socket(); self.srv.bind(('127.0.0.1', 0)); self.srv.listen(1)
        self.port = self.srv.getsockname()[1]; self.log = []; self.state = {'rec': False, 'rb': False}
        self.inputs = set(); self.fail = {}
        threading.Thread(target=self.serve, daemon=True).start()

    def send(self, c, obj):
        data = json.dumps(obj).encode(); n = len(data)
        head = bytes([0x81]) + (bytes([n]) if n < 126 else bytes([126]) + struct.pack('>H', n))
        c.sendall(head + data)

    def recv(self, c, buf):
        def read(n):
            while len(buf) < n:
                chunk = c.recv(65536)
                if not chunk: raise EOFError
                buf.extend(chunk)
            out = bytes(buf[:n]); del buf[:n]; return out
        b1, b2 = read(2); n = b2 & 0x7F
        if n == 126: n = struct.unpack('>H', read(2))[0]
        mask = read(4); data = bytes(b ^ mask[i % 4] for i, b in enumerate(read(n)))
        return json.loads(data)

    def serve(self):
        c, _ = self.srv.accept(); buf = bytearray(); head = b''
        while b'\r\n\r\n' not in head: head += c.recv(4096)
        key = [l.split(':', 1)[1].strip() for l in head.decode().split('\r\n') if l.lower().startswith('sec-websocket-key')][0]
        accept = base64.b64encode(hashlib.sha1((key + recorder.WS_GUID).encode()).digest()).decode()
        c.sendall(('HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: %s\r\n\r\n' % accept).encode())
        salt, challenge = 'saltsalt', 'challenge'
        self.send(c, {'op': 0, 'd': {'obsWebSocketVersion': '5.5.0', 'rpcVersion': 1, 'authentication': {'salt': salt, 'challenge': challenge}}})
        ident = self.recv(c, buf)
        secret = base64.b64encode(hashlib.sha256((self.password + salt).encode()).digest()).decode()
        want = base64.b64encode(hashlib.sha256((secret + challenge).encode()).digest()).decode()
        if ident['d'].get('authentication') != want: c.close(); return
        self.send(c, {'op': 2, 'd': {'negotiatedRpcVersion': 1}})
        try:
            while True:
                m = self.recv(c, buf)['d']; kind, data = m['requestType'], m['requestData']; self.log.append((kind, data))
                result, code, resp = True, 100, {}
                if kind in self.fail: result, code = False, self.fail[kind]
                elif kind == 'GetRecordStatus': resp = {'outputActive': self.state['rec']}
                elif kind == 'StartRecord': self.state['rec'] = True
                elif kind == 'StopRecord': self.state['rec'] = False
                elif kind == 'GetReplayBufferStatus': resp = {'outputActive': self.state['rb']}
                elif kind == 'StartReplayBuffer': self.state['rb'] = True
                elif kind == 'GetVideoSettings': resp = {'baseWidth': 2560, 'baseHeight': 1440}
                elif kind == 'GetSceneList': resp = {'scenes': []}
                elif kind == 'GetInputList': resp = {'inputs': [{'inputName': n} for n in self.inputs]}
                elif kind == 'CreateInput': self.inputs.add(data['inputName']); resp = {'sceneItemId': 1}
                elif kind == 'GetSceneItemId': resp = {'sceneItemId': 7}
                elif kind == 'GetInputPropertiesListPropertyItems' and data['propertyName'] == 'monitor_id':
                    resp = {'propertyItems': [{'itemName': 'Pick one', 'itemValue': 'DUMMY'},
                                              {'itemName': 'Left: 2560x1440 @ -2560,232', 'itemValue': 'mon-left'},
                                              {'itemName': 'Main: 2560x1440 @ 0,0 (Primary Monitor)', 'itemValue': 'mon-main'}]}
                elif kind == 'GetInputPropertiesListPropertyItems':
                    resp = {'propertyItems': [{'itemName': '[larp.exe]: Game', 'itemValue': 'Game:UnityWndClass:larp.exe'}]}
                elif kind == 'GetLastReplayBufferReplay': resp = {'savedReplayPath': self.saved}
                self.send(c, {'op': 7, 'd': {'requestType': kind, 'requestId': m['requestId'], 'requestStatus': {'result': result, 'code': code, 'comment': 'nope'}, 'responseData': resp}})
        except (EOFError, OSError): pass


class Tests(unittest.TestCase):
    def test_hotkeys(self):
        self.assertEqual(recorder.parse_hotkey('F8'), (0, 0x77))
        self.assertEqual(recorder.parse_hotkey('ctrl+shift+f9'), (6, 0x78))
        self.assertEqual(recorder.parse_hotkey('A')[1], ord('A'))
        self.assertEqual(recorder.clean_hotkey('shift + ctrl + f10'), 'Ctrl+Shift+F10')
        for bad in ('', 'Ctrl', 'F8+F9', 'F99', 'banana'):
            with self.assertRaises(ValueError): recorder.parse_hotkey(bad)

    def test_asset_and_window(self):
        rel = {'assets': [{'name': 'OBS-Studio-32.0.0-Windows-x64-PDBs.zip'}, {'name': 'OBS-Studio-32.0.0-Windows-x64.zip', 'size': 1}, {'name': 'OBS-Studio-32.0.0-macOS-Apple.dmg'}]}
        self.assertEqual(recorder.pick_asset(rel)['name'], 'OBS-Studio-32.0.0-Windows-x64.zip')
        with self.assertRaises(ValueError): recorder.pick_asset({'assets': [{'name': 'x.dmg'}]})
        items = [{'itemValue': 'Other:Cls:other.exe'}, {'itemValue': 'Game:UnityWndClass:larp.exe'}]
        self.assertEqual(recorder.window_value(items, 'LARP.exe'), 'Game:UnityWndClass:larp.exe')
        self.assertEqual(recorder.window_value(items, 'vodka.exe'), '::vodka.exe')

    def test_safe_extract(self):
        with tempfile.TemporaryDirectory() as t:
            ok = Path(t) / 'ok.zip'
            with zipfile.ZipFile(ok, 'w') as z: z.writestr('bin/64bit/obs64.exe', 'x'); z.writestr('data/a.txt', 'y')
            with zipfile.ZipFile(ok) as z: recorder.safe_extract(z, Path(t) / 'out')
            self.assertTrue((Path(t) / 'out' / 'bin' / '64bit' / 'obs64.exe').is_file())
            wrapped = Path(t) / 'w.zip'
            with zipfile.ZipFile(wrapped, 'w') as z: z.writestr('OBS/bin/64bit/obs64.exe', 'x')
            with zipfile.ZipFile(wrapped) as z: recorder.safe_extract(z, Path(t) / 'out2')
            self.assertTrue((Path(t) / 'out2' / 'bin' / '64bit' / 'obs64.exe').is_file())
            bad = Path(t) / 'bad.zip'
            with zipfile.ZipFile(bad, 'w') as z: z.writestr('a.txt', 'x'); z.writestr('../evil.txt', 'x')
            with zipfile.ZipFile(bad) as z, self.assertRaises(ValueError): recorder.safe_extract(z, Path(t) / 'out3')
            self.assertFalse((Path(t) / 'evil.txt').exists())

    def test_output_size(self):
        self.assertEqual(recorder.output_size({'resolution': '1080p'}, (2560, 1440)), (1920, 1080))
        self.assertEqual(recorder.output_size({'resolution': 'native'}, (2560, 1440)), (2560, 1440))
        self.assertEqual(recorder.output_size({'resolution': '1080p'}, (1366, 768)), (1366, 768))
        self.assertEqual(recorder.output_size({'resolution': '1080p'}, (3440, 1440)), (2580, 1080))

    def test_config_files(self):
        with tempfile.TemporaryDirectory() as t:
            h = SimpleNamespace(DATA=Path(t), state={'recordings': {'root': str(Path(t) / 'lib')}}, LOCK=threading.RLock(), event=lambda m: None, persist=lambda: None)
            s = recorder.settings(h); s['encoder'] = 'x264'
            recorder.write_config(h)
            ini = (recorder.config_dir(h) / 'basic/profiles/Vicehub/basic.ini').read_text()
            self.assertIn('RecRB=true', ini); self.assertIn('RecRBTime=30', ini); self.assertIn('RecQuality=Stream', ini); self.assertIn('StreamEncoder=x264', ini); self.assertIn('IgnoreRecommended=true', ini); self.assertIn('FilePath=' + str(Path(t) / 'lib'), ini)
            ws = json.loads((recorder.config_dir(h) / 'plugin_config/obs-websocket/config.json').read_text())
            self.assertTrue(ws['server_enabled'] and ws['auth_required'] and ws['server_password'] == s['wsPassword'])
            self.assertIn('Profile=Vicehub', (recorder.config_dir(h) / 'global.ini').read_text())
            self.assertTrue(recorder.inside_recorder(h, recorder.obs_exe(h)))
            self.assertFalse(recorder.inside_recorder(h, Path(t) / 'elsewhere' / 'obs64.exe'))

    def make(self, fake, tmp):
        h = SimpleNamespace(DATA=Path(tmp), state={'recordings': {'root': str(Path(tmp) / 'lib')}}, LOCK=threading.RLock(), event=lambda m: None, persist=lambda: None)
        s = recorder.settings(h); s.update(enabled=True, wsPort=fake.port, wsPassword='pw', captureMode='auto')
        exe = recorder.obs_exe(h); exe.parent.mkdir(parents=True, exist_ok=True); exe.write_text('x')
        r = recorder.Recorder(); r.h = h
        r.running = lambda: True
        r.game = lambda: ({'process': 'larp.exe', 'launcher': '', 'pid': 1}, False)
        r.push_notice = lambda *a: None
        return h, r

    def test_ws_auth_and_drive(self):
        with tempfile.TemporaryDirectory() as t:
            fake = FakeObs(); h, r = self.make(fake, t)
            r.tick()
            self.assertTrue(r.ready, r.last_error)
            self.assertEqual(r.target, 'Game:larp.exe')
            kinds = [k for k, _ in fake.log]
            self.assertIn('CreateScene', kinds); self.assertEqual(kinds.count('CreateInput'), 4)
            sets = [d for k, d in fake.log if k == 'SetInputSettings' and d['inputName'] == 'Game']
            self.assertEqual(sets[-1]['inputSettings']['window'], 'Game:UnityWndClass:larp.exe')
            self.assertEqual(r.toggle(), 'Recording started'); self.assertTrue(fake.state['rec'])
            self.assertEqual(r.toggle(), 'Recording stopped'); self.assertFalse(fake.state['rec'])
            self.assertEqual(r.save_replay(), 'Replay buffer started')  # buffer was not running yet

    def test_replay_save(self):
        with tempfile.TemporaryDirectory() as t:
            fake = FakeObs(); fake.state['rb'] = True; fake.saved = str(Path(t) / 'Replay 1.mkv'); Path(fake.saved).write_text('v')
            h, r = self.make(fake, t)
            filed = []
            r.file_clip = lambda *a: filed.append(a)
            r.tick()
            self.assertIn('Saved the last 30 seconds', r.save_replay())
            self.assertEqual(Path(r.last_replay['path']).name, 'Replay 1.mkv')

    def test_bad_password(self):
        with tempfile.TemporaryDirectory() as t:
            fake = FakeObs(password='other'); h, r = self.make(fake, t)
            r.tick()
            self.assertFalse(r.ready)

    def test_default_keys_and_migration(self):
        self.assertEqual(recorder.parse_hotkey('='), (0, 0xBB)); self.assertEqual(recorder.parse_hotkey('-'), (0, 0xBD))
        self.assertEqual((recorder.clean_hotkey('='), recorder.clean_hotkey('-')), ('=', '-'))
        h = SimpleNamespace(state={})
        self.assertEqual((recorder.settings(h)['toggleKey'], recorder.settings(h)['replayKey']), ('=', '-'))
        old = SimpleNamespace(state={'recorder': {'toggleKey': 'F10', 'replayKey': 'F11'}})
        self.assertEqual(recorder.settings(old)['toggleKey'], '=')

    def test_refused_optional_step_does_not_block(self):
        with tempfile.TemporaryDirectory() as t:
            fake = FakeObs(); fake.fail = {'SetSceneItemTransform': 300}; h, r = self.make(fake, t)
            r.tick()
            self.assertTrue(r.ready, r.last_error)
            self.assertIn('SetSceneItemTransform', r.last_error)
            self.assertEqual(r.toggle(), 'Recording started')

    def test_replay_off(self):
        with tempfile.TemporaryDirectory() as t:
            fake = FakeObs(); fake.fail = {'GetReplayBufferStatus': 604}; h, r = self.make(fake, t)
            recorder.settings(h).update(replayEnabled=False, encoder='x264')
            r.tick()
            self.assertTrue(r.ready, r.last_error); self.assertFalse(r.replay)
            self.assertNotIn('GetReplayBufferStatus', [k for k, _ in fake.log])
            with self.assertRaises(ValueError): r.save_replay()
            recorder.write_config(h)
            self.assertIn('RecRB=false', (recorder.config_dir(h) / 'basic/profiles/Vicehub/basic.ini').read_text())

    def test_frame_gen_targets_presenter(self):
        with tempfile.TemporaryDirectory() as t:
            fake = FakeObs(); h, r = self.make(fake, t)
            r.game = lambda: ({'process': 'larp.exe', 'launcher': '', 'pid': 1}, True)
            r.tick()
            self.assertEqual(r.target, 'Display:')
            on = [d for k, d in fake.log if k == 'SetInputSettings' and d['inputName'] == 'Display' and 'monitor_id' in d['inputSettings']]
            self.assertEqual(on[-1]['inputSettings']['monitor_id'], 'mon-main')

    def test_screen_backup_under_game_capture(self):
        with tempfile.TemporaryDirectory() as t:
            fake = FakeObs(); h, r = self.make(fake, t)
            r.tick()
            order = [d['sceneItemIndex'] for k, d in fake.log if k == 'SetSceneItemIndex']
            self.assertEqual(order, [0, 1, 2])
            enabled = [d['sceneItemEnabled'] for k, d in fake.log if k == 'SetSceneItemEnabled'][-3:]
            self.assertEqual(enabled, [True, False, True])  # Game on, Window off, screen on
            before = len(fake.log); r.tick()
            self.assertNotIn('SetInputSettings', [k for k, _ in fake.log[before:]])  # nothing changes while the target is the same

    def test_pick_monitor(self):
        items = [{'itemName': 'x', 'itemValue': 'DUMMY'}, {'itemName': 'L: 10x10 @ -2560,232', 'itemValue': 'l'},
                 {'itemName': 'M: 10x10 @ 0,0 (Primary Monitor)', 'itemValue': 'm'}]
        self.assertEqual(recorder.pick_monitor(items, (-2560, 232)), 'l')
        self.assertEqual(recorder.pick_monitor(items), 'm')
        self.assertEqual(recorder.pick_monitor([]), '')

    def test_not_ready_raises(self):
        with tempfile.TemporaryDirectory() as t:
            fake = FakeObs(); h, r = self.make(fake, t)
            with self.assertRaises(ValueError): r.call(lambda ws: None, wait=0)


class DeleteTests(unittest.TestCase):
    def test_delete_moves_video_and_fps_data_away(self):
        import recordings
        with tempfile.TemporaryDirectory() as t:
            lib = Path(t) / 'lib'; lib.mkdir()
            video = lib / 'a.mkv'; video.write_text('v'); fps = lib / 'a.fps.json'; fps.write_text('{}')
            h = SimpleNamespace(DATA=Path(t), state={}, LOCK=threading.RLock(), event=lambda m: None, persist=lambda: None)
            recordings._last_paths['abc'] = str(video)
            index = recordings.load_index(h); index['records'][recordings.norm(video)] = {'path': str(video)}; recordings.save_index(h, index)
            recordings.action(h, 'rec-delete', {'id': 'abc'})
            self.assertFalse(video.exists()); self.assertFalse(fps.exists())
            self.assertEqual(recordings.load_index(h)['records'], {})
            self.assertNotIn('abc', recordings._last_paths)


if __name__ == '__main__':
    unittest.main()
