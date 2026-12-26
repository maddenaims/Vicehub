"""Recordings browser and live F8 status.

OBS recordings and CapFrameX FPS captures are paired by time and grouped by the
launcher whose game was running. New recordings are filed into a library folder
(default Videos\\GTA Recordings\\<launcher>). Live status comes from tailing the OBS
and CapFrameX log files, so neither app needs any extra configuration.
"""
import hashlib, json, os, re, shutil, subprocess, threading, time
from datetime import datetime, timedelta, timezone
from pathlib import Path

VIDEO_EXT = {'.mp4', '.mkv', '.mov', '.flv', '.ts', '.webm'}
MIME = {
    '.mp4': 'video/mp4', '.mov': 'video/quicktime', '.mkv': 'video/x-matroska',
    '.webm': 'video/webm', '.flv': 'video/x-flv', '.ts': 'video/mp2t',
    '.mp3': 'audio/mpeg', '.wav': 'audio/wav', '.m4a': 'audio/mp4',
    '.aac': 'audio/aac', '.ogg': 'audio/ogg', '.flac': 'audio/flac',
    '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
    '.webp': 'image/webp', '.gif': 'image/gif',
}
STANDALONE_GAMES = ('darner.exe', 'coroq-engine.exe')  # games that run from outside every launcher folder; filed Unsorted
IGNORED_EXE = ('unins', 'uninstall', 'crash', 'helper', 'update', 'setup', 'redist', 'dxsetup', 'launcher', 'installer', 'elevate')
TOLERANCE = 8  # seconds of slack when pairing captures with recordings
INDEX_LOCK = threading.RLock()

# Overridable in tests.
OBS_DIR = None
CFX_DIR = None
CAPTURE_DIR = None


# ---------------------------------------------------------------- locations
def appdata():
    return Path(os.environ.get('APPDATA') or Path.home() / 'AppData' / 'Roaming')

def known_folder(csidl, fallback):
    """A Windows user folder, wherever the user has moved it (OneDrive, another drive)."""
    if os.name == 'nt':
        try:
            import ctypes
            buf = ctypes.create_unicode_buffer(32768)
            if ctypes.windll.shell32.SHGetFolderPathW(None, csidl, None, 0, buf) == 0 and buf.value:
                return Path(buf.value)
        except Exception:
            pass
    return Path.home() / fallback

def documents(): return known_folder(5, 'Documents')
def videos(): return known_folder(14, 'Videos')

def obs_dir():
    if OBS_DIR: return Path(OBS_DIR)
    import recorder  # the private recorder's OBS keeps its own config and logs
    private = recorder.active_obs_dir(recorder.RECORDER.h) if recorder.RECORDER.h else None
    return private or appdata() / 'obs-studio'
def cfx_dir(): return Path(CFX_DIR) if CFX_DIR else appdata() / 'CapFrameX'

def capture_root():
    if CAPTURE_DIR: return Path(CAPTURE_DIR)
    try: s = json.loads((cfx_dir() / 'Configuration' / 'AppSettings.json').read_text(encoding='utf-8-sig'))
    except (OSError, ValueError): s = {}
    raw = s.get('CaptureRootDirectory') or ''
    if raw.startswith('MyDocuments'): raw = str(documents()) + raw[len('MyDocuments'):]
    return Path(raw) if raw and Path(raw).is_absolute() else documents() / 'CapFrameX' / 'Captures'

def default_root():
    return str(videos() / 'GTA Recordings')

def settings(h):
    s = h.state.setdefault('recordings', {})
    s.setdefault('root', default_root())
    for key in ('sound', 'indicator', 'overlay'): s.setdefault(key, True)
    # These move files, open apps or change CapFrameX's hotkey, so each one is opt-in.
    for key in ('autoFile', 'autoStart', 'cfxControl'): s.setdefault(key, False)
    s.setdefault('obsPath', ''); s.setdefault('cfxPath', '')
    return s


# ---------------------------------------------------------------- CapFrameX control
CFX_FALLBACK_HOTKEY = 'Control+Shift+F8'

def cfx_settings_file(): return cfx_dir() / 'Configuration' / 'AppSettings.json'

def cfx_api_base():
    try: port = str(json.loads(cfx_settings_file().read_text(encoding='utf-8-sig')).get('WebservicePort') or '1337')
    except (OSError, ValueError): port = '1337'
    return 'http://127.0.0.1:' + (port if port.isdigit() else '1337') + '/api'

def cfx_api(method, path, body=None, timeout=4):
    """Call CapFrameX's local web API (POST/DELETE /api/capture, GET /api/processes)."""
    import urllib.request, urllib.error
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(cfx_api_base() + path, data=data, method=method, headers={'Content-Type': 'application/json'})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=timeout) as r: raw = r.read()
    except urllib.error.HTTPError as e:
        raw = e.read()
        try: msg = json.loads(raw).get('Message')
        except ValueError: msg = None
        raise ValueError(msg or ('CapFrameX answered ' + str(e.code)))
    except (urllib.error.URLError, OSError) as e:
        raise ValueError('CapFrameX web service is not reachable: ' + str(getattr(e, 'reason', e)))
    try: return json.loads(raw)
    except ValueError: return None

def capture_targets(h, procs):
    """Processes to capture, best first: the frame-gen presenter (what's on screen), then the game."""
    out = [n[:-4] for _, n in procs if n.lower() in PRESENTERS]
    with h.LOCK: game = running_game(h, procs)
    if game and game['process'].lower().endswith('.exe'): out.append(game['process'][:-4])
    return list(dict.fromkeys(out))

def fix_cfx_hotkey(running):
    """Move CapFrameX's own capture hotkey off F8 (the hub starts captures with OBS). Only while CapFrameX is closed."""
    if running: return False
    f = cfx_settings_file()
    try:
        raw = f.read_text(encoding='utf-8-sig'); cfg = json.loads(raw)
    except (OSError, ValueError): return False
    if str(cfg.get('CaptureHotKey', '')).upper() != 'F8': return False
    backup = f.with_name('AppSettings.before-vicehub.json')
    if not backup.exists(): backup.write_text(raw, encoding='utf-8')
    cfg['CaptureHotKey'] = CFX_FALLBACK_HOTKEY
    temp = f.with_suffix('.vicehub-tmp'); temp.write_text(json.dumps(cfg, indent=2), encoding='utf-8'); temp.replace(f)
    return True

def cfx_hotkey():
    try: return str(json.loads(cfx_settings_file().read_text(encoding='utf-8-sig')).get('CaptureHotKey', ''))
    except (OSError, ValueError): return ''


# ---------------------------------------------------------------- auto-start
APPS = {'obs': ('obs64.exe', 'OBS', ['--minimize-to-tray', '--disable-shutdown-check']), 'cfx': ('capframex.exe', 'CapFrameX', [])}

def app_candidates(kind, learned):
    pf, pf86 = os.environ.get('ProgramFiles', 'C:\\Program Files'), os.environ.get('ProgramFiles(x86)', 'C:\\Program Files (x86)')
    local = os.environ.get('LOCALAPPDATA', '')
    if kind == 'obs': extra = [Path(pf) / 'obs-studio/bin/64bit/obs64.exe', Path(pf86) / 'obs-studio/bin/64bit/obs64.exe']
    else: extra = [Path(pf86) / 'CapFrameX/CapFrameX.exe', Path(pf) / 'CapFrameX/CapFrameX.exe', Path(local) / 'Programs/CapFrameX/CapFrameX.exe']
    return [Path(learned)] + extra if learned else extra

def ensure_apps_async(h):
    def work():
        try: messages = ensure_apps(h)
        except Exception as e: messages = ['Recording apps: ' + str(e)]
        if messages:
            with h.LOCK:
                for m in messages: h.event(m)
                h.persist()
    threading.Thread(target=work, daemon=True).start()

def ensure_apps(h, procs=None):
    """Open OBS and CapFrameX if they are not running. Returns a list of messages."""
    s = settings(h)
    names = {n.lower() for _, n in (processes() if procs is None else procs)}
    if not names: return []  # process list unavailable: don't risk opening duplicates
    out = []
    import recorder
    for kind, (exe, label, args) in APPS.items():
        if kind == 'obs' and recorder.is_on(h): continue  # the private recorder opens its own OBS
        if exe in names: continue
        if kind == 'cfx' and s.get('cfxControl'):
            try:
                if fix_cfx_hotkey(False): out.append('Moved CapFrameX capture hotkey to ' + CFX_FALLBACK_HOTKEY + ' (Vicehub now starts captures with OBS)')
            except OSError as e: out.append('Could not change the CapFrameX hotkey: ' + str(e))
        path = next((p for p in app_candidates(kind, s.get(kind + 'Path')) if p.is_file()), None)
        if not path:
            out.append(label + ' was not opened: open it once so the hub learns where it is installed.'); continue
        try:
            os.startfile(str(path), 'open', ' '.join(args), str(path.parent))
            out.append('Opened ' + label + ' for recording')
        except OSError as e:
            out.append(label + ' could not be opened: ' + str(e))
    return out

def norm(p): return os.path.normcase(os.path.normpath(str(p)))
def rid(p): return hashlib.sha1(norm(p).encode('utf-8')).hexdigest()[:16]

def inside(path, folder):
    a, b = norm(path), norm(folder).rstrip('\\/')
    return a == b or a.startswith(b + os.sep)

def folder_name(name):
    clean = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '-', name or '').strip(' .')
    return clean or 'Unsorted'

def birth(st): return getattr(st, 'st_birthtime', None) or st.st_ctime


# ---------------------------------------------------------------- processes
_k32 = None
def _kernel():
    global _k32
    if _k32 is None:
        import ctypes
        from ctypes import wintypes
        k = ctypes.WinDLL('kernel32', use_last_error=True)
        class Entry(ctypes.Structure):
            _fields_ = [('dwSize', wintypes.DWORD), ('cntUsage', wintypes.DWORD), ('th32ProcessID', wintypes.DWORD),
                        ('th32DefaultHeapID', ctypes.c_size_t), ('th32ModuleID', wintypes.DWORD), ('cntThreads', wintypes.DWORD),
                        ('th32ParentProcessID', wintypes.DWORD), ('pcPriClassBase', ctypes.c_long), ('dwFlags', wintypes.DWORD),
                        ('szExeFile', ctypes.c_wchar * 260)]
        k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        k.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        k.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(Entry)]
        k.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(Entry)]
        k.OpenProcess.restype = wintypes.HANDLE
        k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        k.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
        k.CloseHandle.argtypes = [wintypes.HANDLE]
        _k32 = (k, Entry, ctypes, wintypes)
    return _k32

def processes():
    """[(pid, exe name)] of running processes (Windows only)."""
    if os.name != 'nt': return []
    k, Entry, ctypes, wintypes = _kernel()
    snap = k.CreateToolhelp32Snapshot(2, 0)
    if not snap or snap == ctypes.c_void_p(-1).value: return []
    out = []
    try:
        e = Entry(); e.dwSize = ctypes.sizeof(Entry)
        ok = k.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            out.append((int(e.th32ProcessID), e.szExeFile))
            ok = k.Process32NextW(snap, ctypes.byref(e))
    finally:
        k.CloseHandle(snap)
    return out

def process_path(pid):
    if os.name != 'nt' or not pid: return ''
    k, Entry, ctypes, wintypes = _kernel()
    handle = k.OpenProcess(0x1000, False, int(pid))
    if not handle: return ''
    try:
        buf = ctypes.create_unicode_buffer(32768); size = wintypes.DWORD(32768)
        return buf.value if k.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)) else ''
    finally:
        k.CloseHandle(handle)


PRESENTERS = ('framewarppresenter.exe',)  # separate processes that put frame-generated frames on screen
TITLE_FPS = re.compile(r'(\d+(?:\.\d+)?)\s*fps\b', re.I)

def window_titles(pid):
    """Visible top-level window titles of a process (Windows only)."""
    if os.name != 'nt' or not pid: return []
    import ctypes
    from ctypes import wintypes
    user = ctypes.windll.user32
    titles = []
    proto = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd, _):
        owner = wintypes.DWORD()
        user.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and user.IsWindowVisible(hwnd):
            n = user.GetWindowTextLengthW(hwnd)
            if n:
                buf = ctypes.create_unicode_buffer(n + 1); user.GetWindowTextW(hwnd, buf, n + 1); titles.append(buf.value)
        return True
    user.EnumWindows(proto(visit), 0)
    return titles

def title_fps(titles):
    """The game's own FPS counter from its window title, e.g. 'Americas | larp 61 fps 16.4 ms/frame'."""
    for t in titles:
        m = TITLE_FPS.search(t or '')
        if m: return float(m.group(1))
    return None

def summarize(samples):
    vals = [v for _, v in samples]
    if not vals: return None
    step = max(1, len(vals) // 120)
    return {'avg': round(sum(vals) / len(vals), 1), 'min': round(min(vals), 1), 'max': round(max(vals), 1), 'samples': len(vals),
            'series': [round(sum(vals[i:i + step]) / len(vals[i:i + step]), 1) for i in range(0, len(vals), step)]}


# ---------------------------------------------------------------- launchers
_exe_cache = {}
def launcher_exes(h):
    """Game executable name (lower case) -> [profile ids] found in each launcher's folder."""
    profiles = [(p['id'], p.get('exe', '')) for p in h.state['profiles']]
    key = tuple(profiles)
    if _exe_cache.get('key') == key: return _exe_cache['map']
    found = {}
    for pid, exe in profiles:
        if not exe: continue
        folder = Path(exe).parent
        own = Path(exe).name.lower()
        if not folder.is_dir() or folder == folder.parent: continue
        for base, dirs, names in os.walk(folder):
            if len(Path(base).relative_to(folder).parts) >= 3: dirs[:] = []
            for n in names:
                low = n.lower()
                if low.endswith('.exe') and low != own and not any(w in low for w in IGNORED_EXE):
                    ids = found.setdefault(low, [])
                    if pid not in ids: ids.append(pid)
    _exe_cache.update(key=key, map=found)
    return found

def profile_by_id(h, pid): return next((p for p in h.state['profiles'] if p['id'] == pid), None)

def launcher_for_path(h, exe_path):
    best, depth = '', -1
    for p in h.state['profiles']:
        if not p.get('exe'): continue
        folder = Path(p['exe']).parent
        if folder != folder.parent and inside(exe_path, folder) and len(folder.parts) > depth:
            best, depth = p['id'], len(folder.parts)
    return best

def launch_times(h):
    """[(epoch, profile id)] from the hub's launch history."""
    names = {p['name']: p['id'] for p in h.state['profiles']}
    out = []
    for e in h.state.get('events', []):
        msg = e.get('message', '')
        if msg.startswith('Opened ') and msg[7:] in names:
            try: out.append((time.mktime(time.strptime(e['time'], '%Y-%m-%d %H:%M:%S')), names[msg[7:]]))
            except (ValueError, KeyError): pass
    for p in h.state['profiles']:
        if p.get('lastLaunch'):
            try: out.append((time.mktime(time.strptime(p['lastLaunch'], '%Y-%m-%d %H:%M')), p['id']))
            except ValueError: pass
    return out

def launcher_for_process(h, name, when=None):
    """(profile id or '', how). Ambiguous names use the launcher opened most recently before `when`."""
    ids = launcher_exes(h).get((name or '').lower(), [])
    if len(ids) == 1: return ids[0], 'process'
    if len(ids) > 1:
        when = when or time.time()
        opened = [(t, pid) for t, pid in launch_times(h) if pid in ids and t <= when + 120]
        if opened: return max(opened)[1], 'launch history'
    return '', ''

def standalone_game(pid, name):
    """A known game that is not one of the hub's launchers, so it must not be filed under one by its program name."""
    name = name.lower()
    if name in STANDALONE_GAMES: return True
    # LarpCity (CNF-Larp builds) is also called larp.exe, like Larp More Better. Only its folder tells them apart.
    if name != 'larp.exe': return False
    return any(part.startswith('cnf-larp') for part in process_path(pid).lower().replace('\\', '/').split('/'))

def running_game(h, procs):
    """Best guess of the running game: {'launcher','process','pid'}."""
    exes = launcher_exes(h)
    hits = [(pid, name) for pid, name in procs if name.lower() in exes]
    for pid, name in hits:
        owner = launcher_for_path(h, process_path(pid))
        if owner: return {'launcher': owner, 'process': name, 'pid': pid}
    for pid, name in procs:
        if standalone_game(pid, name): return {'launcher': '', 'process': name, 'pid': pid, 'other': True}
    for pid, name in hits:
        owner, _ = launcher_for_process(h, name)
        if owner: return {'launcher': owner, 'process': name, 'pid': pid}
    if hits: return {'launcher': '', 'process': hits[0][1], 'pid': hits[0][0]}
    return None


# ---------------------------------------------------------------- log parsing
OBS_LINE = re.compile(r'^(\d\d):(\d\d):(\d\d)\.(\d{3}): ?(.*)$')
OBS_WRITING = re.compile(r"Writing .*?file '(.+?)'\.\.\.\s*$")

def obs_log_day(path):
    try: return datetime.strptime(Path(path).stem[:10], '%Y-%m-%d')
    except ValueError: return datetime.fromtimestamp(Path(path).stat().st_mtime).replace(hour=0, minute=0, second=0, microsecond=0)

class ObsParser:
    """Turns OBS log lines into recording start/file/stop events (local timestamps)."""
    def __init__(self, day):
        self.day = day; self.prev = None; self.current = None
    def feed(self, line):
        m = OBS_LINE.match(line.rstrip('\r\n'))
        if not m: return None
        hh, mm, ss, ms, msg = m.groups()
        t = self.day.replace(hour=int(hh), minute=int(mm), second=int(ss), microsecond=int(ms) * 1000)
        if self.prev and t < self.prev - timedelta(hours=1):
            self.day += timedelta(days=1); t += timedelta(days=1)
        self.prev = t; ts = t.timestamp()
        if msg.startswith('==== Recording Start'):
            self.current = {'start': ts, 'path': None}
            return ('start', ts, None)
        w = OBS_WRITING.search(msg)
        if w and self.current is not None and self.current['path'] is None:
            self.current['path'] = str(Path(w.group(1)))
            return ('file', ts, self.current['path'])
        if msg.startswith('==== Recording Stop'):
            rec = self.current or {'start': None, 'path': None}
            rec['stop'] = ts; self.current = None
            return ('stop', ts, rec)
        return None

_obs_history = {}
def obs_history():
    """All recordings mentioned in retained OBS logs: [{'path','start','stop'}]."""
    out = []
    logs = obs_dir() / 'logs'
    if not logs.is_dir(): return out
    for f in sorted(logs.glob('*.txt')):
        try: st = f.stat()
        except OSError: continue
        key = (st.st_size, st.st_mtime)
        cached = _obs_history.get(str(f))
        if not cached or cached[0] != key:
            parser, recs = ObsParser(obs_log_day(f)), []
            with f.open('r', encoding='utf-8-sig', errors='replace') as fh:
                for line in fh:
                    e = parser.feed(line)
                    if e and e[0] == 'stop' and e[2].get('path'): recs.append(e[2])
            if parser.current and parser.current.get('path'):
                recs.append(dict(parser.current, stop=None))
            cached = _obs_history[str(f)] = (key, recs)
        out.extend(cached[1])
    return out

def parse_utc(value):
    m = re.match(r'(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d):(\d\d)(?:\.(\d+))?', value or '')
    if not m: return None
    base = datetime(*map(int, m.groups()[:6]), tzinfo=timezone.utc).timestamp()
    return base + (float('0.' + m.group(7)) if m.group(7) else 0)

def cfx_event(line):
    line = line.strip().lstrip('\ufeff')
    if not line.startswith('{'): return None
    try: d = json.loads(line)
    except ValueError: return None
    mt, t = d.get('@mt', ''), parse_utc(d.get('@t'))
    if t is None: return None
    if mt.startswith('Capture start requested'): return ('cfx-start', t, {'process': d.get('process') or '', 'pid': d.get('pid')})
    if mt == '{FilePath} successfully written': return ('cfx-written', t, {'path': d.get('FilePath') or ''})
    if mt.startswith('Hotkey {combination} triggered') and d.get('hotkeyAction') == 'Capture': return ('cfx-hotkey', t, {})
    return None


# ---------------------------------------------------------------- captures
def capture_stats(path):
    d = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    info = d.get('Info') or {}
    times = []
    for run in d.get('Runs') or []:
        data = (run or {}).get('CaptureData') or {}
        times.extend(x for x in data.get('MsBetweenPresents') or [] if isinstance(x, (int, float)) and x > 0)
    if not times: raise ValueError('Capture has no frames.')
    total = sum(times) / 1000
    ordered = sorted(times)
    def pct(q):
        k = (len(ordered) - 1) * q; f = int(k); c = min(f + 1, len(ordered) - 1)
        return ordered[f] + (ordered[c] - ordered[f]) * (k - f)
    bins = max(1, min(120, int(total)))
    width, series, acc, count, elapsed, edge = total / bins, [], 0.0, 0, 0.0, total / bins
    for ft in times:
        elapsed += ft / 1000; acc += ft; count += 1
        if elapsed >= edge - 1e-9:
            series.append(round(count / (acc / 1000), 1)); acc, count = 0.0, 0; edge += width
    if count: series.append(round(count / (acc / 1000), 1))
    # High-resolution frametime series (~20 Hz, capped at 4000 points) for fast FPS readout & frametime graph
    ft_bins = max(1, min(4000, int(round(total * 20))))
    ft_w, ft_series, f_acc, f_cnt, f_el, f_edge = total / ft_bins, [], 0.0, 0, 0.0, total / ft_bins
    for ft in times:
        f_el += ft / 1000; f_acc += ft; f_cnt += 1
        if f_el >= f_edge - 1e-9:
            ft_series.append(round(f_acc / f_cnt, 1)); f_acc, f_cnt = 0.0, 0; f_edge += ft_w
    if f_cnt: ft_series.append(round(f_acc / f_cnt, 1))
    end = parse_utc(info.get('CreationDate')) or Path(path).stat().st_mtime
    # Frame generation shows up as extra presents a few ms after each real frame (e.g. 33 ms + 0.6 ms pairs).
    short = sum(1 for x in times if x < 3)
    fg = short / len(times) >= 0.2
    base_ft_series = []
    if fg:
        # Collapse <3ms generated frames into their parent real frame to get real base frametimes
        real_fts = []
        for x in times:
            if x < 3 and real_fts:
                real_fts[-1] += x
            else:
                real_fts.append(x)
        if real_fts:
            bf_bins = max(1, min(4000, int(round(total * 20))))
            bf_w, b_acc, b_cnt, b_el, b_edge = total / bf_bins, 0.0, 0, 0.0, total / bf_bins
            for ft in real_fts:
                b_el += ft / 1000; b_acc += ft; b_cnt += 1
                if b_el >= b_edge - 1e-9:
                    base_ft_series.append(round(b_acc / b_cnt, 1)); b_acc, b_cnt = 0.0, 0; b_edge += bf_w
            if b_cnt: base_ft_series.append(round(b_acc / b_cnt, 1))
    early, clock = 0, 0.0
    for x in times:
        clock += x
        if clock > 15000: break
        if x < 3: early += 1
    fg_lost = not fg and early >= 6
    return {'id': info.get('Id') or '', 'process': info.get('ProcessName') or '', 'game': info.get('GameName') or '',
            'start': end - total, 'end': end, 'duration': round(total, 2), 'frames': len(times),
            'avg': round(len(times) / total, 1), 'p1': round(1000 / pct(0.99), 1), 'p01': round(1000 / pct(0.999), 1),
            'min': round(1000 / ordered[-1], 1), 'max': round(1000 / ordered[0], 1),
            'resolution': info.get('ResolutionInfo') or '', 'gpu': info.get('GPU') or '', 'series': series,
            'ftSeries': ft_series, 'baseFtSeries': base_ft_series, 'ftHz': round(len(ft_series) / total, 2) if total > 0 else 20.0,
            'frameGen': fg, 'frameGenLost': fg_lost, 'baseFromPairs': round((len(times) - short) / total, 1) if fg else None}

def load_json(path, default):
    try: return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError): return default

def save_json(path, value):
    temp = Path(str(path) + '.tmp')
    temp.write_text(json.dumps(value, indent=1), encoding='utf-8')
    temp.replace(path)

def all_captures(h, extra=()):
    """Stats for every CapFrameX capture plus sidecar files, cached by size and mtime."""
    cache_file = h.DATA / 'capture-cache.json'
    cache = load_json(cache_file, {})
    paths = []
    root = capture_root()
    if root.is_dir():
        for base, dirs, names in os.walk(root):
            paths.extend(Path(base) / n for n in names if n.lower().endswith('.json'))
    paths.extend(extra)
    out, fresh, changed = [], {}, False
    for p in paths:
        try: st = p.stat()
        except OSError: continue
        key = norm(p); entry = cache.get(key)
        if not entry or entry.get('size') != st.st_size or entry.get('mtime') != st.st_mtime or (entry.get('stats') and 'frameGenLost' not in entry['stats']):
            try: stats = capture_stats(p)
            except Exception: stats = None
            entry = {'size': st.st_size, 'mtime': st.st_mtime, 'stats': stats}; changed = True
        fresh[key] = entry
        if entry['stats']: out.append(dict(entry['stats'], path=str(p)))
    if changed or len(fresh) != len(cache):
        try: save_json(cache_file, fresh)
        except OSError: pass
    return out


# ---------------------------------------------------------------- index + listing
def index_file(h): return h.DATA / 'recordings.json'

def load_index(h):
    d = load_json(index_file(h), {})
    d.setdefault('records', {}); d.setdefault('captureLaunchers', {})
    return d

def save_index(h, d):
    with INDEX_LOCK: save_json(index_file(h), d)

def sidecars(video):
    v = Path(video)
    return sorted(v.parent.glob(v.stem + '.fps*.json')) if v.parent.is_dir() else []

def library_launcher(h, path, root):
    """Profile id implied by a library sub-folder, '' for Unsorted, None when outside the library."""
    if not inside(path, root): return None
    rel = Path(path).parts[len(Path(root).parts):]
    if len(rel) < 2: return ''
    folder = rel[0].lower()
    return next((p['id'] for p in h.state['profiles'] if folder_name(p['name']).lower() == folder), '')

_last_paths = {}
def listing(h, live=None):
    with h.LOCK:
        s = dict(settings(h)); profiles = [dict(id=p['id'], name=p['name']) for p in h.state['profiles']]
    root = Path(s['root'])
    with INDEX_LOCK: index = load_index(h)
    history = {norm(r['path']): r for r in obs_history()}
    candidates = {}
    for key, r in history.items(): candidates[key] = r['path']
    for key, r in index['records'].items(): candidates[key] = r['path']
    video_folder = videos()
    for folder in (video_folder, video_folder / 'Captures'):
        for video in folder.glob('*'):
            if video.suffix.lower() in VIDEO_EXT:
                candidates[norm(video)] = str(video)
    if root.is_dir():
        for base, dirs, names in os.walk(root):
            if norm(base) == norm(root):
                dirs[:] = [d for d in dirs if d.lower() != 'projects']
            for n in names:
                if Path(n).suffix.lower() in VIDEO_EXT: candidates[norm(Path(base) / n)] = str(Path(base) / n)
    recording_now = norm(live['obs']['file']) if live and live['obs'].get('recording') and live['obs'].get('file') else None
    recs, extra = [], []
    for key, path in candidates.items():
        p = Path(path)
        try: st = p.stat()
        except OSError: continue
        if not p.is_file(): continue
        stored, hist = index['records'].get(key, {}), history.get(key, {})
        start = stored.get('start') or hist.get('start') or birth(st)
        stop = stored.get('stop') or hist.get('stop') or st.st_mtime
        lib = library_launcher(h, path, root)
        if lib is not None: launcher, how = lib, ('library folder' if lib else '')
        else: launcher, how = stored.get('launcher', ''), stored.get('source', '')
        cars = sidecars(path); extra.extend(cars)
        recs.append(dict(id=rid(path), key=key, path=str(p), name=p.name, folder=str(p.parent), inLibrary=lib is not None,
                         size=st.st_size, start=start, stop=max(stop, start), launcher=launcher, launcherSource=how,
                         live=key == recording_now, sidecars=[norm(c) for c in cars], captures=[],
                         note=stored.get('note', ''), clip=stored.get('clip'), trims=len(stored.get('trims', []))))
    captures = all_captures(h, extra)
    # Pair captures (sidecars first, then by time overlap) with recordings.
    by_key = {norm(c['path']): c for c in captures}
    used = set()
    for r in recs:
        for k in r['sidecars']:
            c = by_key.get(k)
            if c: r['captures'].append(c); used.add(c['id'] or k)
    for c in sorted(captures, key=lambda c: c['start']):
        if (c['id'] or norm(c['path'])) in used: continue
        best, overlap = None, 0
        for r in recs:
            if r.get('clip'): continue  # a clip's FPS data stays with the recording it was cut from
            o = min(r['stop'], c['end']) - max(r['start'], c['start'] - TOLERANCE)
            if o > overlap: best, overlap = r, o
        if best:
            best['captures'].append(c); used.add(c['id'] or norm(c['path']))
    orphans = [c for c in captures if (c['id'] or norm(c['path'])) not in used and not inside(c['path'], root)]
    def capture_launcher(c):
        known = index['captureLaunchers'].get(norm(c['path']))
        if known and any(p['id'] == known for p in profiles): return known, 'detected live'
        if known == '': return '', ''  # seen live in a game that has no launcher here
        with h.LOCK: return launcher_for_process(h, c['process'], c['start'])
    profile_ids = {p['id'] for p in profiles}
    for r in recs:
        if r['launcher'] not in profile_ids:
            r['launcher'], r['launcherSource'] = '', ''
        if not r['launcher']:
            for c in r['captures']:
                owner, how = capture_launcher(c)
                if owner: r['launcher'], r['launcherSource'] = owner, how + ' (' + c['process'] + ')'; break
        if not r['launcher'] and r['captures']:
            r['hint'] = 'Game process ' + r['captures'][0]['process'] + ' matches more than one launcher or none. Choose the launcher.'
    sessions = load_json(h.DATA / 'game-fps.json', [])
    def window(a, b):
        hit = [x for x in sessions if x['end'] >= a and x['start'] <= b]
        samples = [(t, v) for x in hit for t, v in x['samples'] if a <= t <= b]
        return hit, samples
    for c in captures:
        hit, samples = window(c['start'] - 2, c['end'] + 2)
        c['base'] = summarize(samples)
        c['presenter'] = any(x.get('presenter') for x in hit)
        own = c['process'].lower()
        c['measures'] = 'screen' if own in PRESENTERS else 'game'
        if c['base'] and own not in PRESENTERS and c['base']['avg'] > c['avg'] * 1.5 and not c.get('warning'):
            c['warning'] = ('The game reported about ' + str(c['base']['avg']) + ' FPS but CapFrameX logged only ' + str(c['avg']) +
                            ': most frames went through a process CapFrameX was not measuring, so this capture is incomplete.')
        if c.get('frameGenLost') and not c.get('warning'):
            c['warning'] = ('Frame generation was on when this capture started, then its frames stopped showing up in ' + c['process'] +
                            ' (they moved to another process, likely FrameWarpPresenter). This capture is incomplete: it is neither base nor on-screen FPS.')
        if c['presenter'] and own not in PRESENTERS:
            c['warning'] = ('CapFrameX measured ' + c['process'] + ', but frame generation (FrameWarpPresenter) was putting the frames on screen. '
                            'These numbers are neither your base FPS nor your on-screen FPS.')
        if not c.get('launcher'):
            c['launcher'] = next((x.get('launcher') for x in hit if x.get('launcher')), '')
    import projects as P
    for r in recs:
        hit, samples = window(r['start'], r['stop'])
        if not samples:
            bsc = P.load_base_sidecar(r['path'])
            if bsc: samples = bsc.get('samples', [])
        r['base'] = summarize(samples) if not r['captures'] else None
        if not r['launcher']:
            owner = next((x.get('launcher') for x in hit if x.get('launcher')), '')
            if owner and any(p['id'] == owner for p in profiles): r['launcher'], r['launcherSource'] = owner, 'game detected while recording'
    for c in orphans: c['launcher'] = c.get('launcher') or capture_launcher(c)[0]
    groups = []
    for p in profiles + [dict(id='', name='Unassigned')]:
        items = sorted([r for r in recs if r['launcher'] == p['id']], key=lambda r: r['start'], reverse=True)
        caps = sorted([c for c in orphans if c['launcher'] == p['id']], key=lambda c: c['start'], reverse=True)
        groups.append(dict(id=p['id'], name=p['name'], recordings=items, captures=caps))
    _last_paths.clear(); _last_paths.update({r['id']: r['path'] for r in recs})
    for r in recs: r.pop('key', None); r.pop('sidecars', None)
    return dict(settings=s, groups=groups, profiles=profiles, root=str(root), rootExists=root.is_dir(),
                captureRoot=str(capture_root()), live=live)

def path_for(h, ident):
    if ident not in _last_paths: listing(h)
    p = _last_paths.get(ident)
    if p and Path(p).is_file(): return Path(p)
    import projects as P
    pp = P.path_for(h, ident)
    if pp: return pp
    raise ValueError('Recording is no longer available. Refresh the list.')


_thumb_sem = threading.BoundedSemaphore(4)

def thumbnail_for(h, ident):
    """Return path to a cached 480px JPEG thumbnail extracted near the start of a recording."""
    src = path_for(h, ident)
    if src.suffix.lower() not in VIDEO_EXT:
        raise ValueError('Not a video file.')
    st = src.stat()
    thumbs_dir = h.DATA / 'thumbs'
    thumbs_dir.mkdir(parents=True, exist_ok=True)
    safe_id = re.sub(r'[^A-Za-z0-9_-]', '', str(ident))[:40] or 'vid'
    dest = thumbs_dir / f'{safe_id}_{int(st.st_mtime)}_{st.st_size}.jpg'
    if dest.is_file() and dest.stat().st_size > 0:
        return dest
    import clips as C
    ff = C.ffmpeg(h)
    if not ff:
        raise ValueError('ffmpeg not available for thumbnails.')
    tmp = thumbs_dir / f'{safe_id}_{os.getpid()}_{threading.get_ident()}.tmp.jpg'
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    with _thumb_sem:
        if dest.is_file() and dest.stat().st_size > 0:
            return dest
        try:
            for seek in ('0.5', '0'):
                cmd = [ff, '-hide_banner', '-loglevel', 'error', '-y', '-ss', seek,
                       '-i', str(src), '-vframes', '1', '-vf', 'scale=480:-2', '-q:v', '5', str(tmp)]
                subprocess.run(cmd, check=False, capture_output=True, timeout=15, creationflags=flags)
                if tmp.is_file() and tmp.stat().st_size > 0:
                    os.replace(tmp, dest)
                    return dest
        finally:
            tmp.unlink(missing_ok=True)
    raise ValueError('Could not generate thumbnail.')


def filmstrip_for(h, ident, frames=16):
    """Return path to a cached horizontal filmstrip JPEG (frames x 200x112) evenly sampled across a video."""
    src = path_for(h, ident)
    if src.suffix.lower() not in VIDEO_EXT:
        raise ValueError('Not a video file.')
    st = src.stat()
    thumbs_dir = h.DATA / 'thumbs'
    thumbs_dir.mkdir(parents=True, exist_ok=True)
    safe_id = re.sub(r'[^A-Za-z0-9_-]', '', str(ident))[:40] or 'vid'
    dest = thumbs_dir / f'{safe_id}_strip{frames}_{int(st.st_mtime)}_{st.st_size}.jpg'
    if dest.is_file() and dest.stat().st_size > 0:
        return dest
    import clips as C
    ff = C.ffmpeg(h)
    if not ff:
        raise ValueError('ffmpeg not available for filmstrips.')
    dur = C.duration(ff, src) or 0.0
    if dur <= 0.2:
        return thumbnail_for(h, ident)
    tmp = thumbs_dir / f'{safe_id}_strip_{os.getpid()}_{threading.get_ident()}.tmp.jpg'
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    with _thumb_sem:
        if dest.is_file() and dest.stat().st_size > 0:
            return dest
        try:
            times = [max(0.0, min(max(0.0, dur - 0.1), dur * (i + 0.5) / frames)) for i in range(frames)]
            cmd = [ff, '-hide_banner', '-loglevel', 'error', '-y']
            for t in times:
                cmd += ['-ss', f'{t:.2f}', '-i', str(src)]
            scales = ''.join(f'[{i}:v]scale=200:112:force_original_aspect_ratio=increase,crop=200:112[f{i}];' for i in range(frames))
            hstack = ''.join(f'[f{i}]' for i in range(frames)) + f'hstack=inputs={frames}[out]'
            cmd += ['-filter_complex', scales + hstack, '-map', '[out]', '-frames:v', '1', '-q:v', '5', str(tmp)]
            subprocess.run(cmd, check=False, capture_output=True, timeout=30, creationflags=flags)
            if tmp.is_file() and tmp.stat().st_size > 0:
                os.replace(tmp, dest)
                return dest
        finally:
            tmp.unlink(missing_ok=True)
    return thumbnail_for(h, ident)


# ---------------------------------------------------------------- moving
def unique(target):
    target = Path(target); stem, n, candidate = target.stem, 2, target
    while candidate.exists():
        candidate = target.with_name(f'{stem} ({n}){target.suffix}'); n += 1
    return candidate

def move_file(src, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if os.path.splitdrive(str(src.resolve()))[0].lower() == os.path.splitdrive(str(dest.parent.resolve()))[0].lower():
        os.replace(src, dest); return dest
    temp = dest.with_name(dest.name + '.vicehub-partial')
    try:
        shutil.copy2(src, temp); temp.replace(dest)
    finally:
        temp.unlink(missing_ok=True)
    src.unlink()
    return dest

def check_root(raw):
    if not raw or not Path(raw).is_absolute(): raise ValueError('Enter a full folder path for recordings, such as C:\\Videos\\GTA Recordings.')
    p = Path(raw)
    if p == Path(p.anchor): raise ValueError('Choose a folder on the drive, not the drive itself.')
    if not Path(p.anchor).is_dir(): raise ValueError('Drive ' + p.anchor + ' is not available.')
    return p

def relocate(h, path, launcher_id, index, start=None, stop=None, captures=()):
    """Move a recording (and its sidecars) into <root>/<launcher>/ and update the index."""
    with h.LOCK:
        s = settings(h); prof = profile_by_id(h, launcher_id)
    root = check_root(s['root'])
    src = Path(path)
    dest_dir = root / folder_name(prof['name'] if prof else 'Unsorted')
    if norm(src.parent) == norm(dest_dir): dest = src
    else: dest = move_file(src, unique(dest_dir / src.name))
    old = index['records'].pop(norm(src), {})
    for car in sidecars(src):
        if norm(car.parent) != norm(dest.parent):
            move_file(car, unique(dest.parent / car.name.replace(src.stem, dest.stem, 1)))
    for n, cap in enumerate(captures, 1):
        try: shutil.copy2(cap, unique(dest.with_name(dest.stem + ('.fps.json' if n == 1 else f'.fps-{n}.json'))))
        except OSError: pass
    index['records'][norm(dest)] = dict(old, path=str(dest), launcher=launcher_id or '', start=start or old.get('start'), stop=stop or old.get('stop'),
                                        source=old.get('source') or 'manual')
    return dest

def delete_recording(h, ident):
    """Move a recording, and the FPS files saved beside it, to the Recycle Bin."""
    import clips
    if ident not in _last_paths: listing(h)
    path = Path(_last_paths.get(ident) or '')
    if ident not in _last_paths or not path.is_file() or path.suffix.lower() not in VIDEO_EXT:
        raise ValueError('Recording is no longer available. Refresh the list.')
    m = MONITOR
    if m:
        with m.lock: busy = m.obs['recording'] and m.obs['file'] and norm(m.obs['file']) == norm(path)
        if busy: raise ValueError('Stop recording before deleting this video.')
    if any(j['rec'] == ident and j['state'] == 'running' for j in clips.jobs()):
        raise ValueError('This video is still being trimmed or clipped. Wait for that to finish.')
    extras = sidecars(path)
    try: clips.recycle(path, 0x4000)  # 0x4000: Windows asks first if it could only delete permanently
    except OSError: raise ValueError('Could not move the video to the Recycle Bin. Close any app that has it open and try again.')
    for extra in extras:
        try: clips.recycle(extra)
        except OSError: pass
    with INDEX_LOCK:
        index = load_index(h)
        if index['records'].pop(norm(path), None) is not None: save_index(h, index)
    _last_paths.pop(ident, None)
    if m:
        with m.lock: m.changed += 1
    with h.LOCK: h.event('Moved to Recycle Bin: ' + path.name); h.persist()

def delete_recordings(h, ids):
    """Delete several recordings. One that cannot be deleted does not stop the others."""
    if not isinstance(ids, list) or not ids: raise ValueError('Select at least one video.')
    ids = list(dict.fromkeys(str(i) for i in ids))
    listing(h)
    failed = []
    for ident in ids:
        name = Path(_last_paths.get(ident) or '').name or 'A video no longer in the list'
        try: delete_recording(h, ident)
        except (ValueError, OSError) as e: failed.append(name + ': ' + str(e))
    if failed:
        more = ' And %d more.' % (len(failed) - 3) if len(failed) > 3 else ''
        raise ValueError('Moved %d of %d to the Recycle Bin. Not deleted: %s%s' % (len(ids) - len(failed), len(ids), '; '.join(failed[:3]), more))

def action(h, name, args):
    if name.startswith('rec-recorder-'):
        import recorder
        return recorder.action(h, name, args)
    if name == 'rec-settings':
        with h.LOCK:
            s = settings(h)
            root = check_root(str(args.get('root', s['root'])).strip())
            root.mkdir(parents=True, exist_ok=True)
            s['root'] = str(root)
            for key in ('autoFile', 'sound', 'indicator', 'overlay', 'autoStart', 'cfxControl'):
                if key in args: s[key] = bool(args[key])
            h.persist()
        return
    if name == 'rec-start-apps':
        names = {n.lower() for _, n in processes()}
        if {'obs64.exe', 'capframex.exe'} <= names: raise ValueError('OBS and CapFrameX are already open.')
        ensure_apps_async(h); return
    if name == 'rec-delete': return delete_recording(h, args['id'])
    if name == 'rec-delete-many': return delete_recordings(h, args.get('ids'))
    if name == 'rec-open': os.startfile(str(path_for(h, args['id']))); return
    if name == 'rec-reveal':
        subprocess.Popen(['explorer', '/select,', str(path_for(h, args['id']))]); return
    if name == 'rec-open-library':
        with h.LOCK: root = check_root(settings(h)['root'])
        root.mkdir(parents=True, exist_ok=True); os.startfile(str(root)); return
    if name == 'rec-open-capture':
        c = Path(args.get('path', ''))
        allowed = [capture_root()] + [Path(p).parent for p in _last_paths.values()]
        if not c.is_file() or c.suffix.lower() != '.json' or not any(inside(c, a) for a in allowed): raise ValueError('Capture file not found.')
        subprocess.Popen(['explorer', '/select,', str(c)]); return
    if name in ('rec-assign', 'rec-move'):
        path = path_for(h, args['id'])
        launcher = args.get('launcher', '')
        if launcher and not profile_by_id(h, launcher): raise ValueError('Unknown launcher.')
        with INDEX_LOCK:
            index = load_index(h)
            with h.LOCK: root = Path(settings(h)['root'])
            if name == 'rec-move' or inside(path, root):
                caps = [c['path'] for g in listing(h)['groups'] for r in g['recordings'] if r['path'] == str(path) for c in r['captures'] if not inside(c['path'], path.parent)] if name == 'rec-move' else []
                hist = next((r for r in obs_history() if norm(r['path']) == norm(path)), {})
                old = index['records'].get(norm(path), {})
                dest = relocate(h, path, launcher, index, old.get('start') or hist.get('start') or birth(path.stat()), old.get('stop') or hist.get('stop') or path.stat().st_mtime, caps)
                index['records'][norm(dest)]['source'] = 'manual'
            else:
                rec = index['records'].setdefault(norm(path), dict(path=str(path)))
                rec.update(launcher=launcher, source='manual')
            save_index(h, index)
        with h.LOCK:
            prof = profile_by_id(h, launcher)
            h.event(('Filed ' if name == 'rec-move' else 'Assigned ') + path.name + ' to ' + (prof['name'] if prof else 'Unsorted')); h.persist()
        return
    import clips
    if name in clips.ACTIONS: return clips.action(h, name, args)
    raise ValueError('Unknown action.')


# ---------------------------------------------------------------- live monitor
class Monitor:
    def __init__(self, h):
        self.h = h
        self.lock = threading.RLock()
        self.obs = {'running': False, 'recording': False, 'start': None, 'file': None, 'lastFile': None}
        self.cfx = {'running': False, 'capturing': False, 'start': None, 'process': '', 'pid': None, 'launcher': '', 'lastFile': None}
        self.game = None
        self.rec_launcher = ''
        self.notice = None; self.seq = 0; self.pending = None
        self.obs_log = None; self.obs_pos = 0; self.obs_buf = b''; self.obs_parser = None
        self.cfx_pos = None; self.cfx_buf = b''
        self.recent_captures = []  # [(path, launcher id, t)]
        self.stopped = False
        self.changed = 0  # bumps whenever the library might have changed
        self.presenter = False
        self.hub_capture = False; self.hub_capture_note = ''
        self.session = None; self.last_sample = 0

    # -- process polling
    def refresh_processes(self):
        import recorder
        procs = processes()
        names = {n.lower() for _, n in procs}
        with self.h.LOCK:
            game = running_game(self.h, procs) if procs else None
            s = settings(self.h)
            for kind, (exe, _, _) in APPS.items():
                pid = next((pid for pid, n in procs if n.lower() == exe), None)
                found = process_path(pid) if pid else ''
                if found and kind == 'obs' and recorder.inside_recorder(self.h, found): continue  # the private recorder is not the user's OBS
                if found and norm(found) != norm(s.get(kind + 'Path') or '.'):
                    s[kind + 'Path'] = found; self.h.persist()
        with self.lock:
            self.obs['running'] = bool(names & {'obs64.exe', 'obs32.exe', 'obs.exe'})
            self.cfx['running'] = 'capframex.exe' in names
            self.game = game
            self.presenter = bool(names & set(PRESENTERS))
            if not self.obs['running'] and self.obs['recording'] and procs: self.obs['recording'] = False
            if not self.cfx['running'] and self.cfx['capturing'] and procs: self.cfx['capturing'] = False

    def launcher_now(self, pid=None):
        if pid:
            with self.h.LOCK: owner = launcher_for_path(self.h, process_path(pid))
            if owner: return owner
        procs = processes()
        with self.h.LOCK: g = running_game(self.h, procs) if procs else None
        return g['launcher'] if g else ''

    # -- OBS log
    def newest_obs_log(self):
        logs = obs_dir() / 'logs'
        try: files = [f for f in logs.glob('*.txt') if f.is_file()]
        except OSError: return None
        return max(files, key=lambda f: f.stat().st_mtime) if files else None

    def poll_obs(self, live=True):
        log = self.newest_obs_log()
        if log is None: return
        if self.obs_log is None or norm(log) != norm(self.obs_log):
            self.obs_log, self.obs_pos, self.obs_buf, self.obs_parser = log, 0, b'', ObsParser(obs_log_day(log))
            with self.lock: self.obs.update(recording=False, file=None, start=None)
        try:
            size = log.stat().st_size
            if size < self.obs_pos: self.obs_pos, self.obs_buf = 0, b''
            if size == self.obs_pos: return
            with log.open('rb') as fh:
                fh.seek(self.obs_pos); data = fh.read(size - self.obs_pos)
        except OSError: return
        self.obs_pos += len(data)
        lines = (self.obs_buf + data).split(b'\n'); self.obs_buf = lines.pop()
        for raw in lines:
            e = self.obs_parser.feed(raw.decode('utf-8', 'replace').lstrip('\ufeff'))
            if e: self.on_obs(e, live)

    def on_obs(self, e, live):
        kind, ts, value = e
        with self.lock:
            if kind == 'start':
                self.obs.update(recording=True, start=ts, file=None)
                if live:
                    self.rec_launcher = self.cfx['launcher'] if self.cfx['capturing'] and self.cfx['launcher'] else self.launcher_now()
                    self.open_notice('obs-start')
                    if self.controls_cfx() and not self.cfx['capturing']:
                        self.pending['deadline'] = time.time() + 2.5
                        threading.Thread(target=self.start_hub_capture, daemon=True).start()
            elif kind == 'file':
                self.obs['file'] = value
            elif kind == 'stop':
                self.obs.update(recording=False, lastFile=value.get('path'))
                if live:
                    self.open_notice('obs-stop')
                    if self.hub_capture and self.cfx['capturing']:
                        self.cfx['capturing'] = False; self.hub_capture = False
                        self.open_notice('cfx-stop')
                        threading.Thread(target=self.stop_hub_capture, daemon=True).start()
                    if value.get('path'):
                        threading.Thread(target=self.file_recording, args=(dict(value), self.rec_launcher), daemon=True).start()

    # -- CapFrameX control (hub starts/stops captures with OBS, on the right process)
    def controls_cfx(self):
        with self.h.LOCK: on = settings(self.h).get('cfxControl')
        return bool(on) and self.cfx['running']

    def start_hub_capture(self):
        errors = []
        for target in capture_targets(self.h, processes()):
            try:
                cfx_api('POST', '/capture', {'ProcessName': target, 'CaptureTime': 0, 'Comment': 'Vicehub · with OBS recording'})
                with self.lock:
                    self.hub_capture = True
                    self.hub_capture_note = 'on-screen FPS with frame gen' if target.lower() + '.exe' in PRESENTERS else 'game FPS'
                return
            except ValueError as e:
                errors.append(target + ': ' + str(e))
                if 'already running' in str(e).lower(): break
        with self.h.LOCK: self.h.event('CapFrameX capture not started by hub: ' + ('; '.join(errors) or 'no game or frame-gen process found'))

    def stop_hub_capture(self):
        try: cfx_api('DELETE', '/capture', timeout=20)
        except ValueError as e:
            with self.h.LOCK: self.h.event('CapFrameX capture stop failed: ' + str(e))

    # -- CapFrameX log
    def poll_cfx(self, live=True):
        log = cfx_dir() / 'Logs' / 'CapFrameX.log'
        try: size = log.stat().st_size
        except OSError: return
        if self.cfx_pos is None or size < self.cfx_pos:
            self.cfx_pos = 0 if live else max(0, size - 512 * 1024); self.cfx_buf = b''
        if size == self.cfx_pos: return
        try:
            with log.open('rb') as fh:
                fh.seek(self.cfx_pos); data = fh.read(size - self.cfx_pos)
        except OSError: return
        self.cfx_pos += len(data)
        lines = (self.cfx_buf + data).split(b'\n'); self.cfx_buf = lines.pop()
        for raw in lines:
            e = cfx_event(raw.decode('utf-8', 'replace'))
            if e: self.on_cfx(e, live)

    def on_cfx(self, e, live):
        kind, t, d = e
        with self.lock:
            if kind == 'cfx-start':
                launcher = self.launcher_now(d.get('pid')) if live else ''
                other = live and not launcher and bool((self.game or {}).get('other'))
                self.cfx.update(capturing=True, start=t, process=d['process'], pid=d.get('pid'), launcher=launcher, other=other)
                if live:
                    if self.obs['recording'] and not self.rec_launcher: self.rec_launcher = launcher
                    self.open_notice('cfx-start')
            elif kind == 'cfx-hotkey':
                if self.cfx['capturing']:
                    self.cfx['capturing'] = False
                    if live: self.open_notice('cfx-stop')
                elif live: self.open_notice('cfx-hotkey')
            elif kind == 'cfx-written':
                was = self.cfx['capturing']
                self.cfx.update(capturing=False, lastFile=d['path'])
                if live:
                    self.recent_captures.append((d['path'], self.cfx['launcher'], t))
                    self.recent_captures = self.recent_captures[-20:]
                    if self.cfx['launcher'] or self.cfx.get('other'):
                        with INDEX_LOCK:
                            index = load_index(self.h)
                            index['captureLaunchers'][norm(d['path'])] = self.cfx['launcher']
                            save_index(self.h, index)
                    self.changed += 1
                    if was: self.open_notice('cfx-saved')

    # -- notices
    def open_notice(self, trigger):
        now = time.time()
        if not self.pending: self.pending = {'triggers': set(), 'deadline': now + 1.5}
        self.pending['triggers'].add(trigger)

    def flush_notice(self, force=False):
        with self.lock:
            if not self.pending or (not force and time.time() < self.pending['deadline']): return
            triggers = self.pending['triggers']; self.pending = None
            self.seq += 1; self.notice = self.build_notice(triggers)

    def build_notice(self, triggers):
        obs, cfx = self.obs, self.cfx
        starting = obs['recording'] or cfx['capturing']
        lines = []
        if starting:
            if obs['recording']: lines.append((True, 'OBS is recording video'))
            elif not obs['running']: lines.append((False, 'OBS is not open: video is NOT recording'))
            elif 'obs-stop' in triggers: lines.append((False, 'OBS stopped recording (out of sync). Press F8 again'))
            else: lines.append((False, 'OBS did not start recording'))
            if cfx['capturing']:
                what = 'on-screen FPS (frame gen)' if (cfx['process'] or '').lower() + '.exe' in PRESENTERS else 'FPS'
                lines.append((True, 'CapFrameX is capturing ' + what + (' · ' + cfx['process'] if cfx['process'] else '')))
            elif not cfx['running']: lines.append((False, 'CapFrameX is not open: no FPS data'))
            elif triggers & {'cfx-stop', 'cfx-saved'}: lines.append((False, 'CapFrameX stopped capturing (out of sync). Press F8 again'))
            else: lines.append((False, 'CapFrameX did not start a capture'))
        else:
            if 'obs-stop' in triggers: lines.append((True, 'Video saved' + (': ' + Path(obs['lastFile']).name if obs['lastFile'] else '')))
            elif not obs['running']: lines.append((False, 'OBS is not open'))
            else: lines.append((False, 'OBS was not recording'))
            if triggers & {'cfx-stop', 'cfx-saved'}: lines.append((True, 'FPS capture stopped and saving'))
            elif not cfx['running']: lines.append((False, 'CapFrameX is not open'))
            elif 'cfx-hotkey' in triggers: lines.append((False, 'CapFrameX did not start a capture'))
            else: lines.append((False, 'CapFrameX was not capturing'))
        ok = all(l[0] for l in lines)
        if 'obs-start' in triggers and settings(self.h).get('cfxControl') and cfx_hotkey().upper() == 'F8':
            lines.append((False, "CapFrameX's own F8 hotkey is still on: close CapFrameX and use Open them now in Vicehub to hand capturing to the hub"))
        if starting and cfx['capturing'] and self.presenter and (cfx['process'] or '').lower() + '.exe' not in PRESENTERS:
            lines.append((False, 'Frame gen is on: CapFrameX is measuring ' + (cfx['process'] or 'the game') + ', not the frames on screen'))
        launcher = self.rec_launcher if obs['recording'] else (cfx['launcher'] or self.rec_launcher)
        with self.h.LOCK: prof = profile_by_id(self.h, launcher)
        if starting: title, tone = ('RECORDING' if ok else 'CHECK RECORDING'), ('rec' if ok else 'warn')
        else: title, tone = ('STOPPED' if ok else 'CHECK RECORDING'), ('stop' if ok else 'warn')
        sub = (prof['name'] if prof else (cfx['process'] or (self.game or {}).get('process') or ''))
        return {'seq': self.seq, 'time': time.time(), 'mode': 'start' if starting else 'stop', 'tone': tone, 'title': title,
                'subtitle': sub, 'lines': [{'ok': a, 'text': b} for a, b in lines]}

    def push_notice(self, tone, title, subtitle, lines):
        """Show a custom overlay message (used by the private recorder for saved clips and problems)."""
        with self.lock:
            self.seq += 1
            self.notice = {'seq': self.seq, 'time': time.time(), 'mode': 'stop', 'tone': tone, 'title': title, 'subtitle': subtitle,
                           'lines': [{'ok': a, 'text': b} for a, b in lines]}

    # -- filing
    def file_recording(self, rec, launcher, wait=30):
        h = self.h
        with h.LOCK: s = dict(settings(h))
        src = Path(rec['path'])
        dest = src
        for _ in range(240):
            if not src.exists(): time.sleep(0.5); continue
            try:
                if s['autoFile']:
                    with INDEX_LOCK:
                        index = load_index(h)
                        dest = relocate(h, src, launcher, index, rec.get('start'), rec.get('stop'))
                        index['records'][norm(dest)]['source'] = 'detected live'
                        save_index(h, index)
                else:
                    with INDEX_LOCK:
                        index = load_index(h)
                        index['records'][norm(src)] = dict(path=str(src), launcher=launcher or '', start=rec.get('start'), stop=rec.get('stop'), source='detected live')
                        save_index(h, index)
                break
            except PermissionError: time.sleep(0.5)
            except (OSError, ValueError) as e:
                with h.LOCK: h.event('Recording filing failed: ' + str(e)); h.persist()
                return
        else:
            return
        with h.LOCK:
            prof = profile_by_id(h, launcher)
            h.event('Recording saved: ' + dest.name + ' → ' + (prof['name'] if prof else 'Unsorted')); h.persist()
        self.changed += 1
        if not s['autoFile']: return
        # Copy the matching CapFrameX capture next to the video once CapFrameX writes it.
        start, stop = rec.get('start') or 0, rec.get('stop') or time.time()
        copied = set()
        deadline = time.time() + wait
        while time.time() < deadline:
            for path, _, t in list(self.recent_captures):
                if path in copied: continue
                try: c = capture_stats(path)
                except Exception: continue
                if min(stop, c['end']) - max(start, c['start'] - TOLERANCE) > 0:
                    n = len(copied) + 1
                    try: shutil.copy2(path, unique(dest.with_name(dest.stem + ('.fps.json' if n == 1 else f'.fps-{n}.json'))))
                    except OSError: pass
                    copied.add(path); self.changed += 1
            if copied and not self.cfx['capturing']: break
            time.sleep(1)

    # -- loop
    def prime(self):
        self.refresh_processes()
        self.poll_obs(live=False)
        self.cfx_pos = None; self.poll_cfx(live=False)
        with self.lock:
            if not self.obs['running']: self.obs['recording'] = False
            if not self.cfx['running']: self.cfx['capturing'] = False
            if self.obs['recording']: self.rec_launcher = self.launcher_now()

    def run(self):
        try: self.prime()
        except Exception as e:
            with self.h.LOCK: self.h.event('Recording monitor: ' + str(e))
        last = time.time()
        while not self.stopped:
            try:
                if time.time() - last >= 2: self.refresh_processes(); last = time.time()
                self.poll_obs(); self.poll_cfx(); self.flush_notice()
                if time.time() - self.last_sample >= 1: self.sample(); self.last_sample = time.time()
            except Exception as e:
                with self.h.LOCK: self.h.event('Recording monitor: ' + str(e))
                time.sleep(2)
            time.sleep(0.25)

    def sample(self, titles=None):
        """Once a second while recording or capturing, log the game's own FPS counter (its base FPS)."""
        with self.lock:
            active = self.obs['recording'] or self.cfx['capturing']
            game = dict(self.game) if self.game else None
        if active:
            if self.session is None:
                self.session = {'start': time.time(), 'end': time.time(), 'samples': [], 'presenter': False,
                                'process': (game or {}).get('process', ''), 'launcher': (game or {}).get('launcher', '') or self.rec_launcher}
            if titles is None: titles = window_titles(game['pid']) if game else []
            fps = title_fps(titles)
            now = time.time()
            if fps is not None: self.session['samples'].append((round(now, 1), fps))
            self.session['presenter'] = self.session['presenter'] or self.presenter
            self.session['end'] = now
        elif self.session is not None:
            done, self.session = self.session, None
            if done['samples'] or done['presenter']:
                with INDEX_LOCK:
                    path = self.h.DATA / 'game-fps.json'
                    sessions = load_json(path, [])
                    sessions.append(done)
                    save_json(path, sessions[-500:])
                self.changed += 1

    def status(self):
        with self.lock:
            now = time.time()
            with self.h.LOCK: s = dict(settings(self.h)); prof = profile_by_id(self.h, self.rec_launcher)
            game = dict(self.game) if self.game else None
            return {'now': now, 'seq': self.seq, 'notice': self.notice, 'changed': self.changed,
                    'obs': dict(self.obs, elapsed=(now - self.obs['start']) if self.obs['recording'] and self.obs['start'] else 0),
                    'cfx': dict(self.cfx, elapsed=(now - self.cfx['start']) if self.cfx['capturing'] and self.cfx['start'] else 0),
                    'game': game, 'gameRunning': bool(game), 'launcherName': prof['name'] if prof else '', 'presenter': self.presenter,
                    'baseFps': self.session['samples'][-1][1] if self.session and self.session['samples'] else None,
                    'hubCapture': self.hub_capture, 'cfxHotkey': cfx_hotkey(),
                    'settings': {k: s[k] for k in ('sound', 'indicator', 'overlay', 'autoStart', 'cfxControl')}}

MONITOR = None
def start_monitor(h):
    global MONITOR
    MONITOR = Monitor(h)
    threading.Thread(target=MONITOR.run, daemon=True).start()
    import recorder
    recorder.start(h)
    return MONITOR

def live_status(h):
    s = MONITOR.status() if MONITOR else None
    if s is not None:
        import clips, projects
        s['clipJobs'] = clips.jobs()
        s['exportJobs'] = projects.export_jobs()
        import recorder
        s['recorder'] = recorder.status(h)
    return s
