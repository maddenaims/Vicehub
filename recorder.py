"""Vicehub Recorder: a private copy of OBS that Vicehub downloads, configures and runs in the
background, so people can record with one key and save replay clips without ever opening OBS.

- The OBS copy lives in data/recorder/obs (portable mode), separate from any OBS the user installed.
- Vicehub controls it through OBS's built-in remote-control socket (obs-websocket v5) on 127.0.0.1.
- Hotkeys are Vicehub's own (Windows RegisterHotKey), so they never fight a normal OBS install.
- Recordings go to the Recordings library; the existing Recordings monitor reads the private OBS
  logs, so the F8 overlay, filing by launcher and FPS pairing keep working.
"""
import base64, hashlib, json, math, os, re, secrets, socket, struct, subprocess, threading, time, uuid, zipfile
import configparser
import urllib.request
from pathlib import Path

RELEASE_API = 'https://api.github.com/repos/obsproject/obs-studio/releases/latest'
WS_GUID = '258EAFA5-E914-47DA-95CA-C5AB0DC85B11'
PROFILE = 'Vicehub'
SCENE = 'Vicehub'
KEY_NAMES = {'ESC': 0x1B, 'ESCAPE': 0x1B, 'SPACE': 0x20, 'PAGEUP': 0x21, 'PAGEDOWN': 0x22, 'END': 0x23, 'HOME': 0x24, 'LEFT': 0x25,
             'UP': 0x26, 'RIGHT': 0x27, 'DOWN': 0x28, 'INSERT': 0x2D, 'DELETE': 0x2E, 'PAUSE': 0x13, 'PRINTSCREEN': 0x2C,
             'SCROLLLOCK': 0x91, 'TAB': 0x09, 'BACKSPACE': 0x08, 'ENTER': 0x0D, '`': 0xC0, '-': 0xBD, '=': 0xBB, '[': 0xDB, ']': 0xDD,
             ';': 0xBA, "'": 0xDE, ',': 0xBC, '.': 0xBE, '/': 0xBF, '\\': 0xDC}
MODS = {'CTRL': 0x2, 'CONTROL': 0x2, 'ALT': 0x1, 'SHIFT': 0x4, 'WIN': 0x8}

DEFAULTS = {
    'enabled': False, 'introSeen': False, 'installed': '', 'version': '',
    'toggleKey': '=', 'replayKey': '-', 'hotkeysAlways': False, 'keysMigrated': False, 'replaySeconds': 30,
    'replayEnabled': True,
    'audioSource': 'desktop',     # desktop = everything you hear, game = only the game's own sound
    'captureMode': 'auto',        # auto = game window (or the frame-gen window), window, display
    'micOn': False, 'fps': 60, 'quality': 'high', 'resolution': '1080p', 'encoder': 'auto',
    'autoLaunch': True, 'closeWithGame': True,
    'wsPort': 0, 'wsPassword': '',
}
QUALITY_BITRATE = {'standard': 8000, 'high': 14000, 'ultra': 25000}


# ---------------------------------------------------------------- paths and settings
def root(h): return Path(h.DATA) / 'recorder'
def obs_root(h): return root(h) / 'obs'
def obs_exe(h): return obs_root(h) / 'bin' / '64bit' / 'obs64.exe'
def config_dir(h): return obs_root(h) / 'config' / 'obs-studio'
def is_installed(h): return obs_exe(h).is_file()

def settings(h):
    s = h.state.setdefault('recorder', {})
    for k, v in DEFAULTS.items(): s.setdefault(k, v)
    if not s['keysMigrated']:  # early test builds used F8/F9 and F10/F11; the starting keys are now = and -
        s['keysMigrated'] = True
        if (s['toggleKey'], s['replayKey']) in (('F8', 'F9'), ('F10', 'F11')): s['toggleKey'], s['replayKey'] = '=', '-'
    return s

def active_obs_dir(h):
    """The private OBS config folder when the recorder is switched on, else None (used by the log monitor)."""
    try:
        s = settings(h)
        return config_dir(h) if s['enabled'] and is_installed(h) else None
    except Exception: return None

def is_on(h):
    s = settings(h)
    return bool(s['enabled'] and is_installed(h))

def inside_recorder(h, path):
    try:
        p = os.path.normcase(os.path.normpath(str(path))); r = os.path.normcase(os.path.normpath(str(root(h))))
        return bool(path) and (p == r or p.startswith(r + os.sep))
    except Exception: return False


# ---------------------------------------------------------------- hotkey strings
def parse_hotkey(text):
    """'Ctrl+Shift+F9' -> (modifiers, virtual key). Raises ValueError for anything unusable."""
    parts = [p.strip().upper() for p in str(text or '').replace(' ', '').split('+') if p.strip()]
    if not parts: raise ValueError('Choose a key.')
    mods, key = 0, None
    for p in parts:
        if p in MODS: mods |= MODS[p]
        elif key is None: key = p
        else: raise ValueError('Use one key plus optional Ctrl, Alt or Shift.')
    if key is None: raise ValueError('Choose a key as well as Ctrl, Alt or Shift.')
    if re.fullmatch(r'F([1-9]|1\d|2[0-4])', key): vk = 0x6F + int(key[1:])
    elif re.fullmatch(r'[A-Z0-9]', key): vk = ord(key)
    elif key in KEY_NAMES: vk = KEY_NAMES[key]
    else: raise ValueError('Unknown key: ' + key)
    return mods, vk

def clean_hotkey(text):
    mods, _ = parse_hotkey(text)
    parts = [p.strip() for p in str(text).replace(' ', '').split('+') if p.strip()]
    names = [n for n in ('Ctrl', 'Alt', 'Shift', 'Win') if MODS[n.upper()] & mods]
    key = next(p for p in parts if p.upper() not in MODS)
    return '+'.join(names + [key.upper() if len(key) > 1 or key.isalnum() else key])


class Hotkeys:
    """Global hotkeys through RegisterHotKey on a private message-loop thread (Windows only)."""
    def __init__(self, handler):
        self.handler = handler; self.thread = None; self.tid = None; self.errors = {}

    def start(self, bindings):
        self.stop(); self.errors = {}
        if os.name != 'nt': return
        ready = threading.Event()
        self.thread = threading.Thread(target=self._run, args=(dict(bindings), ready), daemon=True); self.thread.start()
        ready.wait(2)

    def stop(self):
        if os.name == 'nt' and self.thread and self.thread.is_alive() and self.tid:
            import ctypes
            ctypes.windll.user32.PostThreadMessageW(self.tid, 0x12, 0, 0)  # WM_QUIT
            self.thread.join(2)
        self.thread = None; self.tid = None

    def _run(self, bindings, ready):
        import ctypes
        from ctypes import wintypes
        u, k = ctypes.windll.user32, ctypes.windll.kernel32
        self.tid = k.GetCurrentThreadId()
        ids = {}
        for n, (name, text) in enumerate(bindings.items(), 1):
            try:
                mods, vk = parse_hotkey(text)
                if not u.RegisterHotKey(None, n, mods | 0x4000, vk):
                    self.errors[name] = 'Another program is already using ' + text
                else: ids[n] = name
            except ValueError as e: self.errors[name] = str(e)
        ready.set()
        msg = wintypes.MSG()
        while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == 0x312 and msg.wParam in ids:  # WM_HOTKEY
                threading.Thread(target=self.handler, args=(ids[msg.wParam],), daemon=True).start()
        for n in ids: u.UnregisterHotKey(None, n)


# ---------------------------------------------------------------- minimal obs-websocket v5 client
class ObsError(Exception):
    def __init__(self, message, code=0): super().__init__(message); self.code = code

class ObsWs:
    def __init__(self, port, password, timeout=5, events=None):
        self.port, self.password, self.timeout, self.events = int(port), password or '', timeout, events
        self.sock = None; self.buf = b''

    def connect(self):
        self.close()
        s = socket.create_connection(('127.0.0.1', self.port), timeout=self.timeout); s.settimeout(self.timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        s.sendall(('GET / HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: %s\r\n'
                   'Sec-WebSocket-Version: 13\r\nSec-WebSocket-Protocol: obswebsocket.json\r\n\r\n' % (self.port, key)).encode())
        self.sock = s; self.buf = b''
        head = b''
        while b'\r\n\r\n' not in head:
            chunk = s.recv(4096)
            if not chunk: raise ObsError('The recorder closed the connection.')
            head += chunk
        head, _, self.buf = head.partition(b'\r\n\r\n')
        lines = head.decode('latin-1').split('\r\n')
        if ' 101 ' not in lines[0]: raise ObsError('The recorder refused the connection: ' + lines[0])
        accept = next((l.split(':', 1)[1].strip() for l in lines if l.lower().startswith('sec-websocket-accept')), '')
        want = base64.b64encode(hashlib.sha1((key + WS_GUID).encode()).digest()).decode()
        if accept != want: raise ObsError('The recorder answered with a bad handshake.')
        hello = self._recv_json()
        if hello.get('op') != 0: raise ObsError('Unexpected greeting from the recorder.')
        ident = {'rpcVersion': 1}
        if self.events is not None: ident['eventSubscriptions'] = self.events
        auth = (hello.get('d') or {}).get('authentication')
        if auth:
            secret = base64.b64encode(hashlib.sha256((self.password + auth['salt']).encode()).digest()).decode()
            ident['authentication'] = base64.b64encode(hashlib.sha256((secret + auth['challenge']).encode()).digest()).decode()
        self._send_json({'op': 1, 'd': ident})
        reply = self._recv_json()
        if reply.get('op') != 2: raise ObsError('The recorder did not accept the connection.')

    def close(self):
        if self.sock:
            try: self.sock.close()
            except OSError: pass
        self.sock = None; self.buf = b''

    @property
    def connected(self): return self.sock is not None

    def request(self, kind, data=None):
        rid = uuid.uuid4().hex
        self._send_json({'op': 6, 'd': {'requestType': kind, 'requestId': rid, 'requestData': data or {}}})
        while True:
            m = self._recv_json()
            if m.get('op') == 7 and (m.get('d') or {}).get('requestId') == rid:
                d = m['d']; st = d.get('requestStatus') or {}
                if not st.get('result'): raise ObsError(kind + ': ' + (st.get('comment') or 'failed'), st.get('code', 0))
                return d.get('responseData') or {}

    def _send_json(self, obj):
        payload = json.dumps(obj).encode()
        mask = os.urandom(4); n = len(payload)
        head = bytes([0x81]) + (bytes([0x80 | n]) if n < 126 else bytes([0x80 | 126]) + struct.pack('>H', n) if n < 65536 else bytes([0x80 | 127]) + struct.pack('>Q', n))
        self.sock.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(payload)))

    def _read(self, n):
        while len(self.buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk: raise ObsError('The recorder closed the connection.')
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def _recv_json(self):
        message = b''
        while True:
            b1, b2 = self._read(2)
            op, fin, n = b1 & 0x0F, b1 & 0x80, b2 & 0x7F
            if n == 126: n = struct.unpack('>H', self._read(2))[0]
            elif n == 127: n = struct.unpack('>Q', self._read(8))[0]
            mask = self._read(4) if b2 & 0x80 else None
            data = self._read(n)
            if mask: data = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
            if op == 8: self.close(); raise ObsError('The recorder closed the connection.')
            if op == 9:  # ping: answer with a masked pong
                m = os.urandom(4); self.sock.sendall(bytes([0x8A, 0x80 | len(data)]) + m + bytes(b ^ m[i % 4] for i, b in enumerate(data))); continue
            if op == 10: continue
            message += data
            if fin: return json.loads(message.decode('utf-8'))


METER_EVENTS = 1 << 16  # obs-websocket's InputVolumeMeters, sent about 20 times a second

def meter_fraction(mul):
    """A linear audio peak as a 0..1 bar position on a -60 dB to 0 dB scale."""
    if mul <= 0: return 0.0
    return round(max(0.0, min(1.0, (20 * math.log10(mul) + 60) / 60)), 3)

class Meters:
    """Listens for OBS's volume levels on its own connection, only while a recording is running."""
    def __init__(self):
        self.lock = threading.Lock(); self.thread = None; self.levels = {}; self.at = 0.0

    def ensure(self, port, password, wanted):
        with self.lock:
            if self.thread and self.thread.is_alive(): return
            self.thread = threading.Thread(target=self.run, args=(port, password, wanted), daemon=True); self.thread.start()

    def run(self, port, password, wanted):
        ws = ObsWs(port, password, events=METER_EVENTS)
        try:
            ws.connect()
            while wanted():
                m = ws._recv_json(); d = m.get('d') or {}
                if m.get('op') != 5 or d.get('eventType') != 'InputVolumeMeters': continue
                levels = {}
                for item in (d.get('eventData') or {}).get('inputs', []):
                    peaks = [c[1] for c in item.get('inputLevelsMul') or [] if len(c) > 1]
                    levels[item.get('inputName')] = max(peaks, default=0.0)
                self.levels, self.at = levels, time.time()
        except (OSError, ValueError, ObsError): pass
        finally:
            ws.close(); self.levels = {}

    def read(self, name):
        return meter_fraction(self.levels.get(name, 0.0)) if time.time() - self.at < 1 else 0.0

# ---------------------------------------------------------------- install
JOB = {'state': 'idle', 'progress': 0.0, 'message': '', 'error': ''}
_cancel = threading.Event()
_job_lock = threading.Lock()

def job(): return dict(JOB)

def pick_asset(release):
    names = [(a.get('name', ''), a) for a in release.get('assets', [])]
    for pattern in (r'^OBS-Studio-[\d.]+-Windows-x64\.zip$', r'^OBS-Studio-[\d.]+-Windows\.zip$'):
        for name, a in names:
            if re.match(pattern, name, re.I): return a
    raise ValueError('The OBS download for Windows was not found in the latest release.')

def http_json(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Vicehub', 'Accept': 'application/vnd.github+json'})
    with urllib.request.urlopen(req, timeout=30) as r: return json.loads(r.read().decode('utf-8'))

def safe_extract(archive, dest):
    dest = Path(dest).resolve(); names = archive.namelist()
    top = {n.split('/')[0] for n in names if n.strip('/')}
    strip = ''
    if len(top) == 1 and not any(n == next(iter(top)) for n in names if not n.endswith('/')):
        strip = next(iter(top)) + '/'
    total = max(1, len(names))
    for i, info in enumerate(archive.infolist()):
        name = info.filename[len(strip):] if strip and info.filename.startswith(strip) else info.filename
        if not name or name.endswith('/'): continue
        target = (dest / name).resolve()
        if dest != target and dest not in target.parents: raise ValueError('The download contains an unsafe path.')
        target.parent.mkdir(parents=True, exist_ok=True)
        with archive.open(info) as src, open(target, 'wb') as out:
            while True:
                chunk = src.read(1 << 20)
                if not chunk: break
                out.write(chunk)
        if i % 40 == 0:
            if _cancel.is_set(): raise ValueError('Cancelled.')
            JOB.update(progress=0.55 + 0.4 * i / total)

def start_install(h):
    with _job_lock:
        if JOB['state'] in ('downloading', 'extracting', 'configuring'): return
        if os.name != 'nt': raise ValueError('The recorder is only available on Windows.')
        _cancel.clear(); JOB.update(state='downloading', progress=0.0, message='Looking up the latest OBS…', error='')
    threading.Thread(target=_install, args=(h,), daemon=True).start()

def cancel_install(): _cancel.set()

def _install(h):
    import shutil
    try:
        release = http_json(RELEASE_API); asset = pick_asset(release)
        base = root(h); base.mkdir(parents=True, exist_ok=True)
        part = base / 'obs-download.zip.part'
        JOB.update(message='Downloading OBS %s…' % release.get('tag_name', ''))
        req = urllib.request.Request(asset['browser_download_url'], headers={'User-Agent': 'Vicehub'})
        sha = hashlib.sha256(); size = int(asset.get('size') or 0); got = 0
        with urllib.request.urlopen(req, timeout=60) as r, open(part, 'wb') as out:
            size = size or int(r.headers.get('Content-Length') or 0)
            while True:
                if _cancel.is_set(): raise ValueError('Cancelled.')
                chunk = r.read(1 << 20)
                if not chunk: break
                out.write(chunk); sha.update(chunk); got += len(chunk)
                JOB.update(progress=0.5 * got / size if size else 0.25)
        digest = str(asset.get('digest') or '')
        if digest.startswith('sha256:') and digest[7:].lower() != sha.hexdigest():
            raise ValueError('The download did not match its checksum, so it was discarded.')
        if size and got != size: raise ValueError('The download was incomplete. Try again.')
        JOB.update(state='extracting', message='Unpacking…', progress=0.55)
        fresh = base / 'obs.new'
        if fresh.exists(): shutil.rmtree(fresh)
        with zipfile.ZipFile(part) as z: safe_extract(z, fresh)
        if not (fresh / 'bin' / '64bit' / 'obs64.exe').is_file(): raise ValueError('The download did not contain OBS.')
        (fresh / 'portable_mode.txt').write_text('Vicehub keeps this copy of OBS separate from any other OBS.\n', encoding='utf-8')
        cfg = obs_root(h) / 'config'
        old = base / 'obs.old'
        if old.exists(): shutil.rmtree(old, ignore_errors=True)
        if obs_root(h).exists(): obs_root(h).rename(old)
        fresh.rename(obs_root(h))
        if (old / 'config').exists() and not cfg.exists(): (old / 'config').rename(cfg)
        shutil.rmtree(old, ignore_errors=True)
        part.unlink(missing_ok=True)
        JOB.update(state='configuring', message='Setting up…', progress=0.97)
        with h.LOCK:
            s = settings(h); s['installed'] = time.strftime('%Y-%m-%d'); s['version'] = str(release.get('tag_name', '')); s['enabled'] = True
            h.event('Recorder installed (OBS ' + s['version'] + ')'); h.persist()
        write_config(h)
        JOB.update(state='done', progress=1.0, message='Recorder ready.')
        RECORDER.apply_hotkeys()
    except Exception as e:
        try: (root(h) / 'obs-download.zip.part').unlink(missing_ok=True)
        except OSError: pass
        JOB.update(state='error', error=str(e) if str(e) != 'Cancelled.' else '', message='Cancelled.' if str(e) == 'Cancelled.' else 'Could not set up the recorder.')


# ---------------------------------------------------------------- OBS configuration files
def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0)); return s.getsockname()[1]

def screen_size():
    if os.name != 'nt': return 1920, 1080
    try:
        import ctypes
        u = ctypes.windll.user32
        try: ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception: pass
        w, hh = int(u.GetSystemMetrics(0)), int(u.GetSystemMetrics(1))
        return (w, hh) if w >= 640 and hh >= 480 else (1920, 1080)
    except Exception: return 1920, 1080

def detect_encoder():
    """Hardware encoder name OBS's simple output understands, from the installed graphics card."""
    if os.name != 'nt': return 'x264'
    try:
        out = subprocess.run(['powershell', '-NoProfile', '-Command', '(Get-CimInstance Win32_VideoController).Name'],
                             capture_output=True, text=True, timeout=15, creationflags=0x08000000).stdout.lower()
    except Exception: return 'x264'
    if 'nvidia' in out or 'geforce' in out or 'rtx' in out: return 'nvenc'
    if 'radeon' in out or 'amd' in out: return 'amd'
    if 'intel' in out and ('arc' in out or 'iris' in out or 'uhd' in out): return 'qsv'
    return 'x264'

def output_size(s, base):
    bw, bh = base
    if s.get('resolution') == 'native' or bh <= 1080: return bw, bh
    return (1920, 1080) if bw * 9 == bh * 16 else (int(bw * 1080 / bh) // 2 * 2, 1080)

def profile_ini(h, s, library):
    base = screen_size(); out = output_size(s, base)
    enc = s['encoder'] if s['encoder'] != 'auto' else detect_encoder()
    lines = ['[General]', 'Name=' + PROFILE, '',
             '[Video]', 'BaseCX=%d' % base[0], 'BaseCY=%d' % base[1], 'OutputCX=%d' % out[0], 'OutputCY=%d' % out[1],
             'FPSType=0', 'FPSCommon=%d' % (30 if int(s['fps']) == 30 else 60), 'ScaleType=bicubic', '',
             '[Output]', 'Mode=Simple', '',
             '[SimpleOutput]', 'FilePath=' + str(library), 'RecFormat2=mkv', 'RecQuality=Stream', 'StreamEncoder=' + enc, 'RecEncoder=' + enc,
             'VBitrate=%d' % QUALITY_BITRATE.get(s['quality'], 14000), 'ABitrate=160', 'UseAdvanced=false',
             'RecRB=' + ('true' if s['replayEnabled'] else 'false'), 'RecRBTime=%d' % max(5, min(1200, int(s['replaySeconds']))), 'RecRBSize=4096', 'RecRBPrefix=Replay',
             'FilenameFormatting=%CCYY-%MM-%DD %hh-%mm-%ss', '',
             '[Stream1]', 'IgnoreRecommended=true', '',
             '[Audio]', 'SampleRate=48000', 'ChannelSetup=Stereo', '']
    return '\n'.join(lines)

def write_ini_values(path, updates):
    cp = configparser.ConfigParser(interpolation=None); cp.optionxform = str
    if path.exists():
        try: cp.read(path, encoding='utf-8-sig')
        except configparser.Error: cp = configparser.ConfigParser(interpolation=None); cp.optionxform = str
    for section, values in updates.items():
        if not cp.has_section(section): cp.add_section(section)
        for k, v in values.items(): cp.set(section, k, str(v))
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f: cp.write(f, space_around_delimiters=False)

def write_config(h):
    """(Re)write the private OBS settings. Only safe while that OBS is closed (OBS rewrites them on exit)."""
    import recordings
    with h.LOCK:
        s = settings(h)
        if not s['wsPort']: s['wsPort'] = free_port()
        if not s['wsPassword']: s['wsPassword'] = secrets.token_urlsafe(18)
        library = Path(recordings.settings(h)['root']); h.persist()
        s = dict(s)
    library.mkdir(parents=True, exist_ok=True)
    cfg = config_dir(h)
    prof = cfg / 'basic' / 'profiles' / PROFILE
    prof.mkdir(parents=True, exist_ok=True)
    (prof / 'basic.ini').write_text(profile_ini(h, s, library), encoding='utf-8')
    settings_ini = {
        'General': {'FirstRun': 'true', 'EnableAutoUpdates': 'false', 'ConfirmOnExit': 'false', 'CheckForUpdates': 'false'},
        'Basic': {'Profile': PROFILE, 'ProfileDir': PROFILE},
        'BasicWindow': {'SysTrayEnabled': 'true', 'SysTrayWhenStarted': 'true', 'SysTrayMinimizeToTray': 'true',
                        'ShowSystemTrayNotifications': 'false', 'WarnBeforeStartingStream': 'false', 'WarnBeforeStoppingStream': 'false',
                        'WarnBeforeStoppingRecord': 'false'}}
    # OBS 31+ keeps the per-user choices (current profile, tray) in user.ini; older versions use global.ini. Write both.
    write_ini_values(cfg / 'global.ini', settings_ini)
    write_ini_values(cfg / 'user.ini', settings_ini)
    ws = cfg / 'plugin_config' / 'obs-websocket' / 'config.json'
    ws.parent.mkdir(parents=True, exist_ok=True)
    ws.write_text(json.dumps({'alerts_enabled': False, 'auth_required': True, 'first_load': False, 'server_enabled': True,
                              'server_password': s['wsPassword'], 'server_port': int(s['wsPort'])}, indent=2), encoding='utf-8')


# ---------------------------------------------------------------- controller
def window_value(items, exe):
    """The OBS window-list value (title:class:exe) of the window that belongs to `exe`, or a match-by-exe fallback."""
    want = ':' + exe.lower()
    for it in items:
        v = str(it.get('itemValue') or '')
        if v.lower().endswith(want): return v
    return '::' + exe

def pick_monitor(items, origin=None):
    """The OBS screen-list value for the screen at `origin` (x, y), else the primary screen, else the first real one."""
    real = [i for i in items if str(i.get('itemValue') or '') not in ('', 'DUMMY')]
    if origin:
        tag = '@ %d,%d' % origin
        for i in real:
            name = str(i.get('itemName') or '')
            if name.endswith(tag) or tag + ' ' in name: return i['itemValue']
    for i in real:
        if 'primary' in str(i.get('itemName') or '').lower(): return i['itemValue']
    return real[0]['itemValue'] if real else ''

def window_screen_origin(pid):
    """Top-left corner of the screen showing the biggest window of process `pid` (Windows only)."""
    if os.name != 'nt' or not pid: return None
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.WinDLL('user32')
        proc_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        u.EnumWindows.argtypes = [proc_type, wintypes.LPARAM]
        u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        u.IsWindowVisible.argtypes = [wintypes.HWND]
        u.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        u.MonitorFromWindow.restype = wintypes.HANDLE; u.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
        class Info(ctypes.Structure):
            _fields_ = [('cbSize', wintypes.DWORD), ('rcMonitor', wintypes.RECT), ('rcWork', wintypes.RECT), ('dwFlags', wintypes.DWORD)]
        u.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(Info)]
        best = [0, None]
        def visit(hwnd, _):
            owner = wintypes.DWORD(); u.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            if owner.value == int(pid) and u.IsWindowVisible(hwnd):
                r = wintypes.RECT(); u.GetWindowRect(hwnd, ctypes.byref(r))
                area = (r.right - r.left) * (r.bottom - r.top)
                if area > best[0]: best[0], best[1] = area, hwnd
            return True
        u.EnumWindows(proc_type(visit), 0)
        if not best[1]: return None
        info = Info(); info.cbSize = ctypes.sizeof(Info)
        if not u.GetMonitorInfoW(u.MonitorFromWindow(best[1], 2), ctypes.byref(info)): return None
        return int(info.rcMonitor.left), int(info.rcMonitor.top)
    except Exception: return None

class Recorder:
    def __init__(self):
        self.h = None; self.lock = threading.RLock(); self.ws = None; self.proc = None
        self.hotkeys = Hotkeys(self.on_hotkey); self.worker = None
        self.ready = False; self.recording = False; self.replay = False; self.target = ''
        self.target_kind = ''; self.last_error = ''; self.notice = None; self.seq = 0
        self.last_replay = None; self.game_gone_since = None; self.launched_at = 0.0; self.connect_after = 0.0
        self.restart_needed = False; self.base = (1920, 1080); self.stop = False; self.warnings = []; self.meters = Meters(); self.audio_names = {}; self.audio_value = None; self.target_key = None; self.keys_on = None; self.key_lock = threading.Lock()

    # -- lifecycle
    def start(self, h):
        self.h = h
        if self.worker and self.worker.is_alive(): return
        self.worker = threading.Thread(target=self.run, daemon=True); self.worker.start()
        self.apply_hotkeys()

    def on(self): return bool(self.h) and is_on(self.h)

    def apply_hotkeys(self, active=None):
        """Register the keys. Plain keys like = and - would stop working in other apps, so unless the user asks for
        always-on keys they are only registered while a game or the recorder is running."""
        if not self.h: return
        s = settings(self.h)
        if active is None: active = self.keys_wanted()
        with self.key_lock:
            self.keys_on = bool(active)
            keys = {'record': s['toggleKey']}
            if s['replayEnabled']: keys['replay'] = s['replayKey']  # replay off frees its key
            self.hotkeys.start(keys if active else {})

    def keys_wanted(self):
        if not self.on(): return False
        if settings(self.h)['hotkeysAlways'] or self.recording: return True
        game, _ = self.game()
        return bool(game) or self.running()

    def push_notice(self, tone, title, subtitle, lines):
        import recordings
        m = recordings.MONITOR
        if m: m.push_notice(tone, title, subtitle, lines)

    def say(self, message):
        with self.h.LOCK: self.h.event(message); self.h.persist()

    def managed_pids(self):
        import recordings
        return [pid for pid, name in recordings.processes() if name.lower() == 'obs64.exe' and inside_recorder(self.h, recordings.process_path(pid))]

    def running(self):
        if self.proc and self.proc.poll() is None: return True
        return bool(self.managed_pids())

    def launch(self):
        h = self.h
        if not self.on(): raise ValueError('Turn the recorder on first.')
        with self.lock:
            if self.running(): return False
            write_config(h)
            exe = obs_exe(h)
            si = subprocess.STARTUPINFO(); si.dwFlags |= 1; si.wShowWindow = 7  # start minimised without stealing focus
            args = [str(exe), '--portable', '--multi', '--minimize-to-tray', '--disable-shutdown-check']
            if settings(h)['replayEnabled']: args.append('--startreplaybuffer')
            self.proc = subprocess.Popen(args,
                                         cwd=str(exe.parent), startupinfo=si, creationflags=0x08000000)
            self.launched_at = time.time(); self.ready = False; self.restart_needed = False; self.connect_after = time.time() + 3
            self.say('Recorder started in the background')
            return True

    def shutdown_obs(self):
        with self.lock:
            if self.ws: self.ws.close()
            self.ws = None; self.ready = False; self.recording = False; self.replay = False
            if self.proc and self.proc.poll() is None: self.proc.terminate()
            self.proc = None
            if os.name == 'nt':
                for pid in self.managed_pids():
                    subprocess.run(['taskkill', '/PID', str(pid), '/T', '/F'], capture_output=True, creationflags=0x08000000)

    def restart(self):
        self.shutdown_obs()
        for _ in range(20):
            if not self.running(): break
            time.sleep(0.25)
        self.launch()

    # -- worker
    def run(self):
        while not self.stop:
            try: self.tick()
            except Exception as e: self.last_error = str(e)
            time.sleep(1.5)

    def game(self):
        import recordings
        m = recordings.MONITOR
        if not m: return None, False
        with m.lock: return (dict(m.game) if m.game else None), bool(m.presenter)

    def tick(self):
        h = self.h
        if not h or not self.on():
            with self.lock:
                if self.ws: self.ws.close(); self.ws = None
                self.ready = False
            if self.keys_on: self.apply_hotkeys(False)
            return
        s = settings(h)
        game, presenter = self.game()
        running = self.running()
        want = self.keys_wanted()
        if want != self.keys_on: self.apply_hotkeys(want)
        if game and s['autoLaunch'] and not running and not JOB['state'] in ('downloading', 'extracting', 'configuring'):
            try: self.launch(); running = True
            except Exception as e: self.last_error = str(e)
        if not running:
            with self.lock: self.ready = False; self.recording = False; self.replay = False
            return
        if game: self.game_gone_since = None
        elif self.game_gone_since is None: self.game_gone_since = time.time()
        if (not game and s['closeWithGame'] and self.game_gone_since and time.time() - self.game_gone_since > 20 and not self.recording
                and self.proc is not None and time.time() - self.launched_at > 60):
            self.shutdown_obs(); self.game_gone_since = None; return
        if time.time() < self.connect_after: return
        with self.lock:
            if not self.ws or not self.ws.connected:
                self.ready = False
                ws = ObsWs(s['wsPort'], s['wsPassword'])
                try: ws.connect()
                except (OSError, ObsError) as e:
                    self.last_error = 'Waiting for the recorder to start (' + str(e) + ')'
                    self.connect_after = time.time() + 2
                    return
                self.ws = ws
            try:
                if not self.ready: self.setup_scene()
                self.update_target(game, presenter)
                self.recording = bool(self.ws.request('GetRecordStatus').get('outputActive'))
                self.replay = bool(s['replayEnabled'] and self.ws.request('GetReplayBufferStatus').get('outputActive'))
                self.last_error = '; '.join(self.warnings[:3])
                if self.recording: self.start_meters()
            except (OSError, ObsError) as e:
                self.last_error = str(e)
                if self.ws: self.ws.close()
                self.ws = None; self.ready = False

    def soft(self, what, fn):
        """Run a non-essential setup step; a refusal from OBS is noted but does not stop the recorder."""
        try: return fn()
        except ObsError as e:
            self.warnings.append(str(e)); return None

    def setup_scene(self):
        ws, s = self.ws, settings(self.h)
        self.warnings = []
        try:
            video = ws.request('GetVideoSettings'); self.base = (int(video['baseWidth']), int(video['baseHeight']))
        except (ObsError, KeyError, TypeError, ValueError): pass
        scenes = [x['sceneName'] for x in ws.request('GetSceneList').get('scenes', [])]
        if SCENE not in scenes: ws.request('CreateScene', {'sceneName': SCENE})
        ws.request('SetCurrentProgramScene', {'sceneName': SCENE})
        existing = {x['inputName'] for x in ws.request('GetInputList').get('inputs', [])}
        def ensure(name, kind, settings_):
            if name in existing:
                self.soft(name, lambda: ws.request('SetInputSettings', {'inputName': name, 'inputSettings': settings_, 'overlay': True}))
            else:
                ws.request('CreateInput', {'sceneName': SCENE, 'inputName': name, 'inputKind': kind, 'inputSettings': settings_, 'sceneItemEnabled': False})
                existing.add(name)
            def in_scene():
                try: ws.request('GetSceneItemId', {'sceneName': SCENE, 'sourceName': name})
                except ObsError: ws.request('CreateSceneItem', {'sceneName': SCENE, 'sourceName': name, 'sceneItemEnabled': False})
            self.soft(name, in_scene)
        ensure('Game', 'game_capture', {'capture_mode': 'window', 'priority': 2, 'capture_cursor': True})
        ensure('Window', 'window_capture', {'method': 2, 'priority': 2, 'cursor': True})
        ensure('Display', 'monitor_capture', {'method': 2, 'capture_cursor': True})
        for name in ('Game', 'Window', 'Display'): self.soft(name, lambda n=name: self.fit(n))
        # Screen capture sits at the bottom: it shows through whenever game capture has nothing, instead of a black video.
        for index, name in enumerate(('Display', 'Window', 'Game')): self.soft(name, lambda n=name, i=index: self.item_index(n, i))
        # Game sound and (optionally) the microphone are OBS's own global audio sources, recorded without being in a scene.
        special = self.soft('audio', lambda: ws.request('GetSpecialInputs')) or {}
        desktop, mic = special.get('desktop1'), special.get('mic1')
        if not desktop: ensure('Desktop Audio', 'wasapi_output_capture', {'device_id': 'default'}); desktop = 'Desktop Audio'; self.soft('audio', lambda: self.item_enabled('Desktop Audio', True))
        game_only = self.ensure_game_sound(ensure) if s['audioSource'] == 'game' else False
        self.soft('audio', lambda: ws.request('SetInputMute', {'inputName': desktop, 'inputMuted': game_only}))
        if 'Desktop Audio' in existing and desktop != 'Desktop Audio':  # a source left by an earlier build
            self.soft('audio', lambda: ws.request('SetInputMute', {'inputName': 'Desktop Audio', 'inputMuted': game_only}))
        if 'Game Sound' in existing:
            self.soft('audio', lambda: ws.request('SetInputMute', {'inputName': 'Game Sound', 'inputMuted': not game_only}))
            if game_only: self.soft('audio', lambda: self.item_enabled('Game Sound', True))
        self.audio_names = {'Game sound' if game_only else 'Desktop sound': 'Game Sound' if game_only else desktop}
        if s['micOn']: self.audio_names['Microphone'] = mic or 'Microphone'
        self.audio_value = None
        if 'Microphone' in existing:  # a source left by an earlier build must follow the same switch
            self.soft('mic', lambda: ws.request('SetInputMute', {'inputName': 'Microphone', 'inputMuted': not s['micOn']}))
        if mic: self.soft('mic', lambda: ws.request('SetInputMute', {'inputName': mic, 'inputMuted': not s['micOn']}))
        elif s['micOn']:
            ensure('Microphone', 'wasapi_input_capture', {'device_id': 'default'})
            self.soft('mic', lambda: self.item_enabled('Microphone', True))
        self.target = ''; self.target_key = None; self.ready = True

    def ensure_game_sound(self, ensure):
        """OBS's application audio capture (Windows 10 2004 and later). Falls back to desktop sound if refused."""
        try: ensure('Game Sound', 'wasapi_process_output_capture', {'priority': 2})
        except ObsError as e:
            self.warnings.append('Game-only sound is not available, recording desktop sound instead (' + str(e) + ')'); return False
        return True

    def fit(self, name):
        w, hh = self.base
        sid = self.ws.request('GetSceneItemId', {'sceneName': SCENE, 'sourceName': name})['sceneItemId']
        self.ws.request('SetSceneItemTransform', {'sceneName': SCENE, 'sceneItemId': sid, 'sceneItemTransform': {
            'positionX': w / 2, 'positionY': hh / 2, 'alignment': 0, 'boundsType': 'OBS_BOUNDS_SCALE_INNER', 'boundsAlignment': 0,
            'boundsWidth': w, 'boundsHeight': hh}})

    def item_enabled(self, name, on):
        sid = self.ws.request('GetSceneItemId', {'sceneName': SCENE, 'sourceName': name})['sceneItemId']
        self.ws.request('SetSceneItemEnabled', {'sceneName': SCENE, 'sceneItemId': sid, 'sceneItemEnabled': bool(on)})

    def item_index(self, name, index):
        sid = self.ws.request('GetSceneItemId', {'sceneName': SCENE, 'sourceName': name})['sceneItemId']
        self.ws.request('SetSceneItemIndex', {'sceneName': SCENE, 'sceneItemId': sid, 'sceneItemIndex': index})

    def list_items(self, source, prop):
        try: return self.ws.request('GetInputPropertiesListPropertyItems', {'inputName': source, 'propertyName': prop}).get('propertyItems', [])
        except ObsError: return []

    def update_target(self, game, presenter):
        """Choose what gets recorded. The game's screen is always captured underneath; game capture sits on top of it.
        With frame gen the finished frames come from a separate presenter, so the screen itself is recorded."""
        import recordings
        mode = settings(self.h)['captureMode']
        top, exe = '', ''
        if mode == 'window':
            exe = recordings.PRESENTERS[0] if presenter else (game['process'] if game else '')
            top = 'Window' if exe else ''
        elif mode == 'auto' and game and not presenter:
            top, exe = 'Game', game['process']
        value = window_value(self.list_items(top, 'window'), exe) if top else ''  # re-read: the window may appear late
        screen = pick_monitor(self.list_items('Display', 'monitor_id'), window_screen_origin(game['pid']) if game else None)
        self.soft('audio', lambda: self.update_game_sound(game))  # sound comes from the game process, even with a frame-gen presenter
        key = (top, value, screen)
        if key == self.target_key: return
        if top: self.ws.request('SetInputSettings', {'inputName': top, 'inputSettings': {'window': value, 'priority': 2}, 'overlay': True})
        if screen: self.ws.request('SetInputSettings', {'inputName': 'Display', 'inputSettings': {'monitor_id': screen, 'method': 2}, 'overlay': True})
        for name in ('Game', 'Window'): self.item_enabled(name, name == top)
        self.item_enabled('Display', True)
        self.target_key = key; self.target = (top or 'Display') + ':' + exe
        self.say('Recorder capturing ' + (exe or 'the screen') + (' (screen as backup)' if top else ''))

    def update_game_sound(self, game):
        if 'Game sound' not in self.audio_names or not game: return
        value = window_value(self.list_items('Game Sound', 'window'), game['process'])
        if value == self.audio_value: return
        self.ws.request('SetInputSettings', {'inputName': 'Game Sound', 'inputSettings': {'window': value, 'priority': 2}, 'overlay': True})
        self.audio_value = value

    def start_meters(self):
        s = settings(self.h)
        self.meters.ensure(s['wsPort'], s['wsPassword'], lambda: self.recording)

    def levels(self):
        live = bool(self.recording)
        return {'recording': live, 'meters': [{'label': label, 'level': self.meters.read(name)} for label, name in self.audio_names.items()] if live else []}

    # -- actions
    def call(self, fn, wait=25):
        """Run fn(ws). If the recorder is not up yet, open it and wait for it (hotkeys work from a cold start)."""
        if not self.on(): raise ValueError('Turn the recorder on first.')
        if not self.running(): self.launch()
        deadline = time.time() + wait
        while True:
            with self.lock:
                if self.ws and self.ws.connected and self.ready:
                    try: return fn(self.ws)
                    except OSError as e: raise ValueError('Lost contact with the recorder: ' + str(e))
                    except ObsError as e: raise ValueError(str(e))
            if time.time() > deadline:
                raise ValueError('The recorder did not start in time.' + (' ' + self.last_error if self.last_error else ''))
            time.sleep(0.4)

    def toggle(self):
        def go(ws):
            if ws.request('GetRecordStatus').get('outputActive'): ws.request('StopRecord'); return False
            game, presenter = self.game(); self.update_target(game, presenter); ws.request('StartRecord'); return True
        try: started = self.call(go)
        except ValueError as e:
            self.last_error = str(e); self.push_notice('warn', 'RECORDER', 'Not ready', [(False, str(e))]); raise
        self.recording = started
        if started: self.start_meters()
        return 'Recording started' if started else 'Recording stopped'

    def save_replay(self):
        import recordings
        if not settings(self.h)['replayEnabled']: raise ValueError('Replay is turned off. Turn it on in Recorder settings.')
        def go(ws):
            if not ws.request('GetReplayBufferStatus').get('outputActive'):
                game, presenter = self.game(); self.update_target(game, presenter); ws.request('StartReplayBuffer')
                return None
            ws.request('SaveReplayBuffer')
            for _ in range(20):
                time.sleep(0.25)
                try: path = ws.request('GetLastReplayBufferReplay').get('savedReplayPath')
                except ObsError: path = None
                if path and path != (self.last_replay or {}).get('path') and Path(path).exists(): return path
            return ''
        try: path = self.call(go)
        except ValueError as e:
            self.last_error = str(e); self.push_notice('warn', 'CLIP NOT SAVED', 'Recorder', [(False, str(e))]); raise
        if path is None:
            self.push_notice('warn', 'REPLAY STARTING', 'Recorder', [(False, 'The replay buffer just started. Press again after a few seconds of play.')])
            return 'Replay buffer started'
        if not path:
            self.push_notice('warn', 'CLIP NOT SAVED', 'Recorder', [(False, 'OBS did not report a saved clip.')]); return 'No clip saved'
        secs = max(5, int(settings(self.h)['replaySeconds'])); now = time.time()
        with self.lock: self.last_replay = {'path': path, 'time': now}
        m = recordings.MONITOR
        launcher = (m.launcher_now() if m else '')
        threading.Thread(target=self.file_clip, args=(path, launcher, now - secs, now), daemon=True).start()
        self.push_notice('stop', 'CLIP SAVED', Path(path).name, [(True, 'Last %d seconds saved to your Recordings' % secs)])
        return 'Saved the last %d seconds' % secs

    def file_clip(self, path, launcher, start, stop):
        import recordings
        m = recordings.MONITOR
        if m:
            m.file_recording({'path': path, 'start': start, 'stop': stop}, launcher, wait=1)

    def on_hotkey(self, name):
        try:
            self.say(self.toggle() if name == 'record' else self.save_replay())
        except Exception as e: self.last_error = str(e)

    # -- status for the UI
    def status(self):
        h = self.h
        if not h: return {'available': False}
        s = settings(h)
        with self.lock:
            return {'available': os.name == 'nt', 'installed': is_installed(h), 'enabled': bool(s['enabled']), 'on': self.on(),
                    'version': s['version'], 'job': job(), 'running': self.running() if self.on() else False, 'ready': self.ready,
                    'recording': self.recording, 'replayActive': self.replay, 'target': self.target, 'error': self.last_error,
                    'hotkeyErrors': dict(self.hotkeys.errors), 'lastReplay': self.last_replay, 'restartNeeded': self.restart_needed, 'bitrates': QUALITY_BITRATE,
                    'settings': {k: s[k] for k in ('introSeen', 'toggleKey', 'replayKey', 'replaySeconds', 'captureMode', 'micOn', 'fps', 'quality',
                                                   'resolution', 'encoder', 'autoLaunch', 'closeWithGame', 'hotkeysAlways', 'replayEnabled', 'audioSource')}, 'keysActive': bool(self.keys_on)}

RECORDER = Recorder()

def start(h): RECORDER.start(h)
def levels(): return RECORDER.levels()
def status(h):
    RECORDER.h = RECORDER.h or h
    return RECORDER.status()


CHOICES = {'audioSource': ('desktop', 'game'), 'captureMode': ('auto', 'window', 'display'), 'quality': tuple(QUALITY_BITRATE), 'resolution': ('1080p', 'native'),
           'encoder': ('auto', 'x264')}
RESTART_KEYS = {'replayEnabled', 'replaySeconds', 'fps', 'quality', 'resolution', 'encoder'}

def action(h, name, args):
    R = RECORDER; R.h = R.h or h
    if name == 'rec-recorder-install':
        if 'replayEnabled' in args:
            with h.LOCK: settings(h)['replayEnabled'] = bool(args['replayEnabled']); h.persist()
        return start_install(h)
    if name == 'rec-recorder-cancel': return cancel_install()
    if name == 'rec-recorder-intro-seen':
        with h.LOCK: settings(h)['introSeen'] = True; h.persist()
        return
    if name == 'rec-recorder-enable':
        with h.LOCK:
            s = settings(h)
            if args.get('enabled') and not is_installed(h): raise ValueError('Download the recorder first.')
            s['enabled'] = bool(args.get('enabled')); h.persist()
        if not s['enabled']: R.shutdown_obs()
        R.apply_hotkeys(); return
    if name == 'rec-recorder-toggle': R.say(R.toggle()); return
    if name == 'rec-recorder-replay': R.say(R.save_replay()); return
    if name == 'rec-recorder-start':
        if not R.launch(): raise ValueError('The recorder is already running.')
        return
    if name == 'rec-recorder-restart':
        if R.recording: raise ValueError('Stop recording first.')
        R.restart(); return
    if name == 'rec-recorder-stop':
        if R.recording: raise ValueError('Stop recording first.')
        R.shutdown_obs(); return
    if name == 'rec-recorder-settings':
        with h.LOCK:
            s = settings(h); changed = set()
            for key in ('toggleKey', 'replayKey'):
                if key in args:
                    value = clean_hotkey(args[key]); changed.add(key); s[key] = value
            if s['toggleKey'].lower() == s['replayKey'].lower(): raise ValueError('Use two different keys.')
            if 'replaySeconds' in args:
                n = int(args['replaySeconds'])
                if not 5 <= n <= 1200: raise ValueError('Replay length must be 5 to 1200 seconds.')
                if n != s['replaySeconds']: s['replaySeconds'] = n; changed.add('replaySeconds')
            if 'fps' in args:
                if int(args['fps']) not in (30, 60): raise ValueError('Choose 30 or 60 FPS.')
                s['fps'] = int(args['fps']); changed.add('fps')
            for key, allowed in CHOICES.items():
                if key in args:
                    if args[key] not in allowed: raise ValueError('Unknown ' + key + '.')
                    s[key] = args[key]; changed.add(key)
            for key in ('micOn', 'autoLaunch', 'closeWithGame', 'hotkeysAlways'):
                if key in args: s[key] = bool(args[key]); changed.add(key)
            if 'replayEnabled' in args and bool(args['replayEnabled']) != s['replayEnabled']:
                s['replayEnabled'] = bool(args['replayEnabled']); changed.add('replayEnabled')
            h.persist()
        R.apply_hotkeys()
        if changed & RESTART_KEYS and R.running():
            if R.recording: R.restart_needed = True  # applied after this recording
            else: R.restart()
        if changed & {'captureMode', 'micOn', 'audioSource'}: R.ready = False; R.target = ''; R.target_key = None  # re-apply on the next tick
        return
    if name == 'rec-recorder-remove':
        import shutil
        R.shutdown_obs()
        with h.LOCK:
            s = settings(h); s.update(enabled=False, installed='', version=''); h.persist()
        R.apply_hotkeys()
        time.sleep(1)
        shutil.rmtree(root(h), ignore_errors=True)
        return
    raise ValueError('Unknown action.')
