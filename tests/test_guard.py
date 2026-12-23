import importlib.util, json, sys, threading, time, unittest, urllib.request, urllib.error
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import guard

spec = importlib.util.spec_from_file_location('hub_guard_test', ROOT / 'server.py')
hub = importlib.util.module_from_spec(spec)
sys.modules['hub_guard_test'] = hub
spec.loader.exec_module(hub)


class GuardUnitTests(unittest.TestCase):
    def tearDown(self):
        guard._active.clear(); guard._recent.clear()

    def test_identical_request_is_refused_while_running(self):
        t = guard.acquire('mod-install', {'profile': 'a', 'mod': 'm'})
        with self.assertRaises(guard.Busy): guard.acquire('mod-install', {'mod': 'm', 'profile': 'a'})
        guard.release(t)
        guard.release(guard.acquire('mod-install', {'profile': 'a', 'mod': 'm'}))

    def test_clashing_changes_to_one_launcher_are_refused_but_other_launchers_are_fine(self):
        t = guard.acquire('mod-install', {'profile': 'a', 'mod': 'm'})
        with self.assertRaises(guard.Busy): guard.acquire('launch', {'id': 'a'})
        with self.assertRaises(guard.Busy): guard.acquire('mod-remove', {'profile': 'a', 'mod': 'other'})
        guard.release(guard.acquire('mod-install', {'profile': 'b', 'mod': 'm'}))
        guard.release(t)

    def test_only_one_game_start_at_a_time(self):
        t = guard.acquire('launch', {'id': 'a'})
        with self.assertRaises(guard.Busy): guard.acquire('launch', {'id': 'b'})
        with self.assertRaises(guard.Busy): guard.acquire('stop-game', {})
        guard.release(t)

    def test_launcher_ignores_a_second_start_right_after_a_good_one(self):
        guard.release(guard.acquire('launch', {'id': 'a'}), ok=True)
        with self.assertRaises(guard.Busy): guard.acquire('launch', {'id': 'a'})
        guard.release(guard.acquire('launch', {'id': 'b'}), ok=True)
        with patch.object(guard, 'LAUNCH_COOLDOWN', 0): guard.release(guard.acquire('launch', {'id': 'a'}))

    def test_failed_launch_can_be_retried_at_once(self):
        guard.release(guard.acquire('launch', {'id': 'a'}), ok=False)
        guard.release(guard.acquire('launch', {'id': 'a'}))

    def test_keys_are_returned_after_release(self):
        guard.release(guard.acquire('snapshot', {'id': 'a'}))
        self.assertEqual(guard.active(), {})

    def test_non_dict_args_do_not_crash(self):
        guard.release(guard.acquire('anything', [1, 2]))


class GuardHttpTests(unittest.TestCase):
    """A real server: two spam clicks at once, only one runs; the other gets a 409 with a plain message."""
    def setUp(self):
        guard._active.clear(); guard._recent.clear()
        self.started = threading.Event(); self.release = threading.Event(); self.calls = []
        def slow(handler, action, args):
            self.calls.append(action); self.started.set(); self.release.wait(5)
            handler.respond({'ok': True})
        patcher = patch.object(hub.Handler, '_dispatch', slow); patcher.start(); self.addCleanup(patcher.stop)
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), hub.Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close); self.addCleanup(self.server.shutdown)

    def post(self, action, args):
        req = urllib.request.Request(f'http://127.0.0.1:{self.server.server_port}/api/{action}', data=json.dumps(args).encode(),
                                     headers={'Content-Type': 'application/json', 'X-Hub-Token': hub.TOKEN}, method='POST')
        try:
            with urllib.request.urlopen(req, timeout=10) as r: return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e: return e.code, json.loads(e.read())

    def test_double_click_runs_once(self):
        results = []
        first = threading.Thread(target=lambda: results.append(self.post('launch', {'id': 'a'}))); first.start()
        self.assertTrue(self.started.wait(5))
        status, body = self.post('launch', {'id': 'a'})
        self.assertEqual(status, 409); self.assertTrue(body['busy']); self.assertIn('already', body['error'])
        self.release.set(); first.join(5)
        self.assertEqual(results[0][0], 200); self.assertEqual(self.calls, ['launch'])

    def test_different_launcher_cannot_start_a_second_game_meanwhile(self):
        first = threading.Thread(target=lambda: self.post('launch', {'id': 'a'})); first.start()
        self.assertTrue(self.started.wait(5))
        status, body = self.post('launch', {'id': 'b'})
        self.assertEqual(status, 409); self.assertIn('starting the game', body['error'])
        self.release.set(); first.join(5)


if __name__ == '__main__':
    unittest.main()
