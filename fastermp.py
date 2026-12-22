"""FasterMP (SixM) server browser, direct-connect launcher, client settings, and character notes."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile
from pathlib import Path

DEFAULT_SITE = 'https://fastermp.app'
GITHUB_OWNER = 'traidy2222'
GITHUB_REPO = 'FasterMP'
USER_AGENT = 'Vicehub-FasterMP/1.0'
HEX64_RE = re.compile(r'^[0-9a-fA-F]{64}$')
INVITE_RE = re.compile(r'^sixm-[a-zA-Z0-9]{4}-[a-zA-Z0-9]{4}-[a-zA-Z0-9]{4}$')
BUILD_RE = re.compile(r'(?:build\s*|p\d+\.)(\d+)', re.I)

_CACHE_LOCK = threading.Lock()
_SERVERS_CACHE = {'at': 0.0, 'site': '', 'data': None}
_STATS_CACHE = {'at': 0.0, 'site': '', 'data': None}
_RELEASE_CACHE = {'at': 0.0, 'data': None}
_INSTALL_JOBS_LOCK = threading.Lock()
_INSTALL_JOBS = {}


def _github_latest_api():
    return urllib.parse.urlunparse(('https', 'api.github.com', f'/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest', '', '', ''))


def _github_releases_web():
    return f'https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest'


def local_appdata():
    raw = os.environ.get('LOCALAPPDATA') or ''
    if raw:
        return Path(raw)
    return Path.home() / 'AppData' / 'Local'


def sixm_data_dir():
    return local_appdata() / 'larp' / 'mods-data' / 'sixm'


def sixm_logs_dir():
    return local_appdata() / 'larp' / 'logs'


def _atomic_write_text(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f'{path.name}.{uuid.uuid4().hex[:8]}.tmp')
    try:
        tmp.write_text(text, encoding='utf-8')
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def _atomic_write_json(path, obj):
    _atomic_write_text(path, json.dumps(obj, indent=2))


def _read_json(path, default):
    path = Path(path)
    if not path.is_file():
        return default
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except Exception:
        return default


def _http_json(url, timeout=12):
    headers = {
        'User-Agent': USER_AGENT,
        'Accept': 'application/json',
    }
    try:
        import mod_manager
        headers.update(mod_manager.github_auth_headers(url))
    except Exception:
        pass
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read(8 * 1024 * 1024)
    return json.loads(raw.decode('utf-8', errors='replace'))


def _sha256_file(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def _hub_config_path(hub):
    return hub.DATA / 'fastermp-hub.json'


def _notes_path(hub):
    return hub.DATA / 'fastermp-notes.json'


def get_hub_prefs(hub):
    raw = _read_json(_hub_config_path(hub), {})
    if not isinstance(raw, dict):
        raw = {}
    mode = raw.get('mode', 'free')
    if mode not in ('free', 'story', 'any'):
        mode = 'free'
    return {
        'profileId': str(raw.get('profileId') or ''),
        'mode': mode,
    }


def save_hub_prefs(hub, args):
    prefs = get_hub_prefs(hub)
    if 'profileId' in args:
        prefs['profileId'] = str(args.get('profileId') or '').strip()
    if 'mode' in args:
        mode = str(args.get('mode') or 'free').strip().lower()
        if mode not in ('free', 'story', 'any'):
            raise ValueError('Join mode must be free, story, or any.')
        prefs['mode'] = mode
    _atomic_write_json(_hub_config_path(hub), prefs)
    return prefs


def site_url():
    p = sixm_data_dir() / 'site.txt'
    if p.is_file():
        val = p.read_text(encoding='utf-8', errors='replace').strip().rstrip('/')
        if val.startswith(('http://', 'https://')):
            return val
    return DEFAULT_SITE


# ---------------------------------------------------------------------------
# Favorites & History (synced with sixm.dll's favourites.json & history.json)
# ---------------------------------------------------------------------------

def read_favourites():
    data = _read_json(sixm_data_dir() / 'favourites.json', {})
    items = data.get('servers') if isinstance(data, dict) else []
    if not isinstance(items, list):
        return []
    out = []
    seen = set()
    for k in items:
        if isinstance(k, str) and k.strip() and len(k) <= 128 and k not in seen:
            out.append(k)
            seen.add(k)
    return out[:512]


def save_favourites(keys):
    cleaned = []
    seen = set()
    for k in keys:
        k = str(k or '').strip()
        if k and len(k) <= 128 and k not in seen:
            cleaned.append(k)
            seen.add(k)
    _atomic_write_json(sixm_data_dir() / 'favourites.json', {'servers': cleaned[:512]})
    return cleaned[:512]


def toggle_favorite(key):
    key = str(key or '').strip()
    if not key or len(key) > 128:
        raise ValueError('Invalid server key.')
    favs = read_favourites()
    if key in favs:
        favs = [k for k in favs if k != key]
        starred = False
    else:
        favs.insert(0, key)
        starred = True
    favs = save_favourites(favs)
    return {'favourites': favs, 'starred': starred}


def read_history():
    data = _read_json(sixm_data_dir() / 'history.json', {})
    items = data.get('servers') if isinstance(data, dict) else []
    if not isinstance(items, list):
        return []
    out = []
    for v in items:
        if not isinstance(v, dict):
            continue
        join = str(v.get('join') or '').strip()
        name = str(v.get('name') or join).strip()
        if not join:
            continue
        out.append({
            'key': str(v.get('key') or '')[:128],
            'name': name[:128],
            'join': join[:300],
            'fingerprint': str(v.get('fingerprint') or '')[:64].lower(),
            'at': int(v.get('at') or 0),
        })
    return out[:20]


def record_history(name, join, fingerprint='', key=''):
    join = str(join or '').strip()
    if not join:
        return read_history()
    hist = [h for h in read_history() if h['join'].lower() != join.lower()]
    hist.insert(0, {
        'key': str(key or '').strip()[:128],
        'name': (str(name or '').strip() or join)[:128],
        'join': join[:300],
        'fingerprint': str(fingerprint or '').strip().lower()[:64],
        'at': int(time.time()),
    })
    hist = hist[:20]
    _atomic_write_json(sixm_data_dir() / 'history.json', {'servers': hist})
    return hist


def clear_history():
    _atomic_write_json(sixm_data_dir() / 'history.json', {'servers': []})
    return []


# ---------------------------------------------------------------------------
# Live Server List & Stats
# ---------------------------------------------------------------------------

def _server_key(s):
    return str(s.get('key') or s.get('fingerprint') or s.get('join') or '').strip()


def fetch_servers(hub, refresh=False):
    base = site_url()
    now = time.time()
    raw_servers = None
    error = ''
    with _CACHE_LOCK:
        if (
            not refresh
            and _SERVERS_CACHE['data'] is not None
            and _SERVERS_CACHE['site'] == base
            and (now - _SERVERS_CACHE['at']) < 20
        ):
            raw_servers = _SERVERS_CACHE['data']

    if raw_servers is None:
        try:
            payload = _http_json(f'{base}/api/servers', timeout=12)
            rows = payload.get('servers', []) if isinstance(payload, dict) else []
            if not isinstance(rows, list):
                rows = []
            raw_servers = rows
            with _CACHE_LOCK:
                _SERVERS_CACHE.update({'at': now, 'site': base, 'data': raw_servers})
        except Exception as e:
            error = f'Could not reach {base}: {e}'
            with _CACHE_LOCK:
                raw_servers = _SERVERS_CACHE['data'] or []

    stats = fetch_stats(refresh=refresh)
    favs = set(read_favourites())
    hist = read_history()
    hist_by_join = {h['join'].lower(): h['at'] for h in hist}
    notes = list_notes(hub)
    notes_by_key = {}
    notes_by_join = {}
    for n in notes:
        if n.get('serverKey'):
            notes_by_key[n['serverKey'].lower()] = notes_by_key.get(n['serverKey'].lower(), 0) + 1
        if n.get('serverJoin'):
            notes_by_join[n['serverJoin'].lower()] = notes_by_join.get(n['serverJoin'].lower(), 0) + 1

    enriched = []
    for s in raw_servers:
        if not isinstance(s, dict):
            continue
        join = str(s.get('join') or '').strip()
        fp = str(s.get('fingerprint') or '').strip().lower()
        skey = _server_key(s)
        players = s.get('players') if isinstance(s.get('players'), list) else []
        player_count = s.get('player_count')
        if not isinstance(player_count, int):
            player_count = len(players)
        icon = str(s.get('icon') or '').strip()
        is_fav = (skey in favs) or (fp and fp in favs) or (join and join in favs)
        ncount = max(
            notes_by_key.get(skey.lower(), 0) if skey else 0,
            notes_by_join.get(join.lower(), 0) if join else 0,
        )
        enriched.append({
            'key': skey,
            'name': str(s.get('name') or 'Unnamed server'),
            'description': str(s.get('description') or ''),
            'tags': [str(t) for t in (s.get('tags') or []) if isinstance(t, str)],
            'join': join,
            'port': s.get('port'),
            'players': players,
            'playerCount': player_count,
            'maxPlayers': int(s.get('max_players') or 0),
            'fingerprint': fp,
            'version': s.get('version'),
            'iconUrl': f'{base}/api/icon/{icon}' if icon else '',
            'isFavorite': is_fav,
            'lastVisited': hist_by_join.get(join.lower(), 0) if join else 0,
            'noteCount': ncount,
        })

    return {
        'siteUrl': base,
        'servers': enriched,
        'stats': stats,
        'favourites': sorted(favs),
        'history': hist,
        'error': error,
        'fetchedAt': int(now),
    }


def fetch_stats(refresh=False):
    base = site_url()
    now = time.time()
    with _CACHE_LOCK:
        if (
            not refresh
            and _STATS_CACHE['data'] is not None
            and _STATS_CACHE['site'] == base
            and (now - _STATS_CACHE['at']) < 60
        ):
            return _STATS_CACHE['data']
    try:
        data = _http_json(f'{base}/api/stats', timeout=10)
        if isinstance(data, dict):
            with _CACHE_LOCK:
                _STATS_CACHE.update({'at': now, 'site': base, 'data': data})
            return data
    except Exception:
        pass
    with _CACHE_LOCK:
        return _STATS_CACHE['data'] or {}


# ---------------------------------------------------------------------------
# Direct-Connect Boot & Process Detection
# ---------------------------------------------------------------------------

def running_game_process():
    """Check if a GTA / larp runner process is currently active on Windows."""
    if os.name != 'nt':
        return None
    try:
        res = subprocess.run(
            ['tasklist', '/FO', 'CSV', '/NH'],
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            creationflags=0x08000000,
            timeout=5,
        )
        targets = {'larp.exe', 'vodka.exe', 'gta6.exe', 'americas.exe', 'larpmorebetter.exe', 'larpcity.exe'}
        for line in (res.stdout or '').splitlines():
            parts = line.split(',')
            if not parts:
                continue
            name = parts[0].strip().strip('"')
            if name.lower() in targets:
                return name
    except Exception:
        pass
    return None


def validate_direct_join(address, fingerprint=''):
    address = str(address or '').strip()
    fp = str(fingerprint or '').strip().lower()
    if not address:
        raise ValueError('Enter a server address (host:port) or invite code (sixm-xxxx-xxxx-xxxx).')
    if any(c.isspace() for c in address):
        raise ValueError('Server address cannot contain spaces.')
    if not INVITE_RE.match(address):
        if ':' not in address:
            raise ValueError('Enter an invite code (sixm-xxxx-xxxx-xxxx) or host:port.')
        host, port = address.rsplit(':', 1)
        if not host or not port.isdigit() or not (1 <= int(port) <= 65535):
            raise ValueError('Enter a valid host:port (port 1-65535).')
    if fp and not HEX64_RE.match(fp):
        raise ValueError('Fingerprint must be 64 hexadecimal characters (or leave blank).')
    return address, fp


def write_launch_join(address, fingerprint, mode='free'):
    """Write sixm.dll's native launch-join.txt consumed when SIXM_LAUNCH_JOIN=1."""
    if mode not in ('free', 'story', 'any'):
        mode = 'free'
    data_dir = sixm_data_dir()
    data_dir.mkdir(parents=True, exist_ok=True)
    # Remove stale markers so sixm.dll takes the fresh choice cleanly.
    for stale in ('launch-join.used', 'launch-join.pending'):
        (data_dir / stale).unlink(missing_ok=True)
    if fingerprint and HEX64_RE.match(fingerprint):
        line = f'{address} {fingerprint.lower()} {mode}\n'
        _atomic_write_text(data_dir / 'launch-join.txt', line)
        return True
    # Without a 64-hex fingerprint, sixm's launch.rs requires a pin, so fall back to last-server.txt.
    (data_dir / 'launch-join.txt').unlink(missing_ok=True)
    _atomic_write_text(data_dir / 'last-server.txt', f'{address}\n')
    return False


def boot_server(hub, args):
    profile_id = str(args.get('profileId') or '').strip()
    if not profile_id:
        profile_id = get_hub_prefs(hub).get('profileId', '')
    profile = next((p for p in hub.state['profiles'] if p['id'] == profile_id), None)
    if not profile and hub.state['profiles']:
        for cand in hub.state['profiles']:
            if inspect_profile(cand)['installed'] == 'yes':
                profile = cand
                break
        profile = profile or hub.state['profiles'][0]
    if not profile:
        raise ValueError('No launcher configured in Vicehub yet. Add a launcher first.')

    exe = Path(profile['exe'])
    if not exe.is_file() or exe.suffix.lower() not in ('.exe', '.cmd', '.bat'):
        raise ValueError(f"Launcher executable not found for {profile['name']}.")

    st = inspect_profile(profile)
    if st['installed'] != 'yes':
        raise ValueError(
            f"FasterMP is not fully installed in {profile['name']} ({st['statusLabel']}). "
            'Open the Launcher & Install tab and click Install FasterMP first.'
        )

    running = running_game_process()
    if running:
        raise ValueError(f'{running} is already running. Close the game first, then boot into the server.')

    join, fp = validate_direct_join(args.get('join', ''), args.get('fingerprint', ''))
    mode = str(args.get('mode') or get_hub_prefs(hub).get('mode') or 'free').strip().lower()
    if mode not in ('free', 'story', 'any'):
        mode = 'free'
    name = str(args.get('name') or join).strip()
    skey = str(args.get('key') or '').strip()

    save_hub_prefs(hub, {'profileId': profile['id'], 'mode': mode})

    if hasattr(hub, 'recordings') and hub.recordings.settings(hub).get('autoStart'):
        hub.recordings.ensure_apps_async(hub)

    used_launch_join = write_launch_join(join, fp, mode)
    record_history(name, join, fp, skey)

    sixm_env = {'SIXM_LAUNCH_JOIN': '1', 'SIXM_HOST_LOG': str(sixm_logs_dir() / 'sixm-host.log')}
    if profile.get('mods'):
        sixm_env['LARP_MODS_DIR'] = str(profile['mods'])
        client_dll = Path(profile['mods']) / 'sixm.dll'
        if client_dll.is_file():
            sixm_env['SIXM_CLIENT_DLL'] = str(client_dll)

    started_direct = hasattr(hub, 'save_manager') and hub.save_manager.direct_play(hub, profile, extra_env=sixm_env)
    if not started_direct:
        env = dict(os.environ, **sixm_env)
        if exe.suffix.lower() == '.exe':
            subprocess.Popen([str(exe)], cwd=exe.parent, env=env)
        else:
            subprocess.Popen(['cmd.exe', '/c', str(exe)], cwd=exe.parent, env=env)

    if hasattr(hub, 'session_sync'):
        hub.session_sync.record_launch(hub, profile)
    else:
        profile['lastLaunch'] = time.strftime('%Y-%m-%d %H:%M')
    hub.event(f"FasterMP: booted {profile['name']} -> {name}")
    hub.persist()
    return {
        'ok': True,
        'profile': profile['name'],
        'server': name,
        'join': join,
        'mode': mode,
        'directJoinArmed': used_launch_join,
        'note': (
            f"Armed direct connect to {name} ({mode}) and launched {profile['name']}."
            if used_launch_join
            else f"Launched {profile['name']} with {join} saved as last server (no 64-char fingerprint provided; use F8 -> /connect {join} if it doesn't auto-join)."
        ),
    }


# ---------------------------------------------------------------------------
# Launcher Replacement: Release Check, Install/Update, Strays, Log Diagnostics
# ---------------------------------------------------------------------------

def _parse_build_num(tag, name=''):
    for text in (name, tag):
        m = BUILD_RE.search(str(text or ''))
        if m:
            try:
                return int(m.group(1))
            except ValueError:
                pass
    return 0


def latest_release(refresh=False):
    now = time.time()
    with _CACHE_LOCK:
        if not refresh and _RELEASE_CACHE['data'] is not None and (now - _RELEASE_CACHE['at']) < 600:
            return _RELEASE_CACHE['data']
    try:
        rel = _http_json(_github_latest_api(), timeout=12)
        assets = rel.get('assets') if isinstance(rel.get('assets'), list) else []
        mod_asset = None
        launcher_asset = None
        server_asset = None
        for a in assets:
            aname = str(a.get('name') or '')
            low = aname.lower()
            if low.startswith('sixm-mod') and low.endswith('.zip'):
                mod_asset = a
            elif 'launcher' in low and low.endswith('.zip'):
                launcher_asset = a
            elif low.startswith('sixm-server') and low.endswith('.zip'):
                server_asset = a
        tag = str(rel.get('tag_name') or '')
        title = str(rel.get('name') or tag)
        data = {
            'tag': tag,
            'name': title,
            'build': _parse_build_num(tag, title),
            'publishedAt': str(rel.get('published_at') or ''),
            'htmlUrl': str(rel.get('html_url') or _github_releases_web()),
            'body': str(rel.get('body') or '')[:3000],
            'modAsset': {
                'name': mod_asset.get('name'),
                'url': mod_asset.get('browser_download_url'),
                'size': mod_asset.get('size', 0),
                'digest': mod_asset.get('digest', ''),
            } if mod_asset else None,
            'launcherAssetUrl': launcher_asset.get('browser_download_url') if launcher_asset else '',
            'serverAssetUrl': server_asset.get('browser_download_url') if server_asset else '',
            'error': '',
        }
        with _CACHE_LOCK:
            _RELEASE_CACHE.update({'at': now, 'data': data})
        return data
    except Exception as e:
        with _CACHE_LOCK:
            if _RELEASE_CACHE['data'] is not None:
                return dict(_RELEASE_CACHE['data'], error=str(e))
        return {'tag': '', 'name': '', 'build': 0, 'modAsset': None, 'error': str(e)}


def _norm_path(p):
    try:
        return os.path.normcase(str(Path(p).resolve()))
    except Exception:
        return os.path.normcase(str(p))


def find_strays(profile):
    """Find misplaced sixm.dll / sixm_host.dll copies that this runner will not load."""
    mods_str = str(profile.get('mods') or '').strip()
    exe_str = str(profile.get('exe') or '').strip()
    if not mods_str:
        return []
    mods_dir = Path(mods_str)
    active_norm = _norm_path(mods_dir)
    candidates = []
    if exe_str:
        exe_dir = Path(exe_str).parent
        candidates.extend([
            exe_dir / 'mods',
            exe_dir / 'bin' / 'mods',
            exe_dir.parent / 'mods',
        ])
    if mods_dir.is_dir():
        try:
            for child in list(mods_dir.iterdir())[:100]:
                if child.is_dir():
                    candidates.append(child)
        except OSError:
            pass
    for c in list(candidates):
        if c.is_dir():
            try:
                for sub in list(c.iterdir())[:50]:
                    if sub.is_dir():
                        candidates.append(sub)
            except OSError:
                pass

    out = []
    seen = set()
    for folder in candidates:
        if not folder.is_dir():
            continue
        if _norm_path(folder) == active_norm:
            continue
        for fname in ('sixm.dll', 'sixm_host.dll'):
            fp = folder / fname
            if fp.is_file():
                nf = _norm_path(fp)
                if nf not in seen:
                    seen.add(nf)
                    out.append(str(fp))
    return out


def inspect_profile(profile):
    mods_str = str(profile.get('mods') or '').strip()
    mods_dir = Path(mods_str) if mods_str else None
    has_client = bool(mods_dir and (mods_dir / 'sixm.dll').is_file())
    has_host = bool(mods_dir and (mods_dir / 'sixm_host.dll').is_file())
    if has_client and has_host:
        installed = 'yes'
        status_label = 'Installed'
    elif has_host and not has_client:
        installed = 'missing_client'
        status_label = 'Missing sixm.dll'
    elif has_client and not has_host:
        installed = 'missing_host'
        status_label = 'Missing sixm_host.dll'
    else:
        installed = 'no'
        status_label = 'Not installed'

    state_meta = {}
    if mods_dir and (mods_dir / '.sixm-launcher-state.json').is_file():
        state_meta = _read_json(mods_dir / '.sixm-launcher-state.json', {})
        if not isinstance(state_meta, dict):
            state_meta = {}

    pinned_file = mods_dir / 'same-build.txt' if mods_dir else None
    pinned_build = ''
    if pinned_file and pinned_file.is_file():
        pinned_build = pinned_file.read_text(encoding='utf-8', errors='replace').strip()

    strays = find_strays(profile)
    return {
        'id': profile['id'],
        'name': profile['name'],
        'exe': profile.get('exe', ''),
        'mods': mods_str,
        'installed': installed,
        'statusLabel': status_label,
        'hasClient': has_client,
        'hasHost': has_host,
        'build': state_meta.get('build', 0),
        'tag': state_meta.get('tag', ''),
        'pinnedBuild': pinned_build,
        'strays': strays,
    }


def host_log_diagnostics(profiles=None):
    candidates = [sixm_logs_dir() / 'sixm-host.log']
    for p in (profiles or []):
        if p.get('mods'):
            candidates.append(Path(p['mods']) / 'sixm-host.log')
    existing = []
    for c in candidates:
        try:
            if c.is_file():
                existing.append((c.stat().st_mtime, c))
        except OSError:
            pass
    if not existing:
        return {'path': '', 'problem': '', 'tail': ''}
    existing.sort(key=lambda item: item[0], reverse=True)
    newest = existing[0][1]
    try:
        size = newest.stat().st_size
        with newest.open('rb') as f:
            if size > 128 * 1024:
                f.seek(size - 128 * 1024)
            raw = f.read().decode('utf-8', errors='replace')
    except OSError:
        return {'path': str(newest), 'problem': '', 'tail': ''}

    idx = raw.rfind('host: DLL loaded')
    recent = raw[idx:] if idx >= 0 else raw
    problem = ''
    if 'neither by LARP_GAME_EXE nor the command line' in recent:
        problem = (
            'Last start, FasterMP loaded but could not find the game executable '
            '(neither LARP_GAME_EXE nor command line was passed). Boot from Vicehub or check your runner path.'
        )
    lines = [ln for ln in raw.splitlines() if ln.strip()]
    tail = '\n'.join(lines[-45:])
    return {
        'path': str(newest),
        'problem': problem,
        'tail': tail,
    }


VC_REDIST_URL = 'https://aka.ms/vs/17/release/vc_redist.x64.exe'
_VC_REDIST_DLLS = ('vcruntime140.dll', 'vcruntime140_1.dll', 'msvcp140.dll')
_COMPANION_EXTS = {'.dll', '.asi', '.pak', '.json', '.toml', '.ini', '.cfg', '.dat', '.bin', '.pem', '.crt'}


def _fmt_mb(n):
    return f'{n / (1024 * 1024):.1f} MB'


def ensure_profile_mods_dir(hub, profile):
    """Ensure `profile` has a valid, existing mods folder on disk, creating and saving it if needed."""
    mods_str = str(profile.get('mods') or '').strip()
    existed_before = bool(mods_str and Path(mods_str).is_dir())
    if not mods_str:
        exe_str = str(profile.get('exe') or '').strip()
        if not exe_str:
            raise ValueError(f"Set a launcher executable or mods folder for {profile.get('name') or 'this launcher'} first.")
        try:
            import discovery
            discovery.complete(profile, create_missing=True)
        except Exception:
            pass
        mods_str = str(profile.get('mods') or '').strip()
        if not mods_str:
            fallback = Path(exe_str).parent / 'mods'
            mods_dir = hub.directory(str(fallback), create=True)
            profile['mods'] = str(mods_dir)
            mods_str = profile['mods']
    mods_dir = hub.directory(mods_str, create=True)
    if str(profile.get('mods') or '').strip() != str(mods_dir):
        profile['mods'] = str(mods_dir)
    created = not existed_before
    if created:
        hub.event(f"FasterMP: created mods folder for {profile['name']} ({mods_dir})")
        hub.persist()
    return mods_dir, created


def _missing_vc_redist_dlls():
    if os.name != 'nt':
        return []
    sys32 = Path(os.environ.get('SystemRoot') or os.environ.get('WINDIR') or r'C:\Windows') / 'System32'
    return [dll for dll in _VC_REDIST_DLLS if not (sys32 / dll).is_file()]


def ensure_runtime_dependencies(hub, progress_cb=None):
    """Auto-create FasterMP runtime folders and install missing Windows C++ runtime dependencies."""
    def report(pct, stage, detail=''):
        if progress_cb:
            try:
                progress_cb(pct, stage, detail)
            except Exception:
                pass

    created_dirs = []
    for folder in (sixm_data_dir(), sixm_logs_dir()):
        if not folder.is_dir():
            folder.mkdir(parents=True, exist_ok=True)
            created_dirs.append(str(folder))

    vc_installed = False
    vc_note = ''
    missing = _missing_vc_redist_dlls()
    if missing:
        report(10, 'Downloading Visual C++ Redistributable (x64)…', f"Missing: {', '.join(missing)}")
        fd, exe_path = tempfile.mkstemp(suffix='.exe', prefix='vc_redist-', dir=hub.DATA / 'staging')
        os.close(fd)
        installer = Path(exe_path)
        try:
            req = urllib.request.Request(VC_REDIST_URL, headers={'User-Agent': USER_AGENT})
            with urllib.request.urlopen(req, timeout=90) as resp, installer.open('wb') as out:
                total = 0
                while True:
                    chunk = resp.read(1024 * 256)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > 64 * 1024 * 1024:
                        raise ValueError('Visual C++ Redistributable download exceeded 64 MB limit.')
                    out.write(chunk)
            report(14, 'Installing Visual C++ Redistributable (x64)…', 'Running silent setup')
            res = subprocess.run(
                [str(installer), '/install', '/quiet', '/norestart'],
                capture_output=True,
                creationflags=0x08000000,
                timeout=180,
            )
            if res.returncode in (0, 1638, 3010):
                vc_installed = True
                hub.event('FasterMP: installed Microsoft Visual C++ Redistributable (x64)')
            else:
                vc_note = f'Visual C++ Redistributable installer returned code {res.returncode} (may require administrator approval).'
        except Exception as e:
            vc_note = f'Could not auto-install Visual C++ Redistributable: {e}'
        finally:
            installer.unlink(missing_ok=True)

    return {
        'createdDirs': created_dirs,
        'vcRedistInstalled': vc_installed,
        'vcRedistNote': vc_note,
    }


def _safe_zip_relpath(raw_name, strip_prefix=''):
    norm = raw_name.replace('\\', '/').lstrip('/')
    if strip_prefix and norm.startswith(strip_prefix):
        norm = norm[len(strip_prefix):]
    parts = [p for p in norm.split('/') if p and p != '.']
    if not parts or any(p == '..' or ':' in p for p in parts):
        return None
    return Path(*parts)


def install_to_profile(hub, profile_id, progress_cb=None):
    def report(pct, stage, detail=''):
        if progress_cb:
            try:
                progress_cb(pct, stage, detail)
            except Exception:
                pass

    report(5, 'Checking launcher & mods folder…')
    profile = next((p for p in hub.state['profiles'] if p['id'] == profile_id), None)
    if not profile:
        raise ValueError('Launcher not found.')

    running = running_game_process()
    if running:
        raise ValueError(f'{running} is running. Close the game first so sixm.dll and sixm_host.dll can be updated safely.')

    mods_dir, created_mods = ensure_profile_mods_dir(hub, profile)
    if created_mods:
        report(8, 'Created mods folder…', str(mods_dir))

    report(9, 'Checking FasterMP dependencies…')
    deps = ensure_runtime_dependencies(hub, progress_cb=report)

    report(16, 'Fetching latest FasterMP release…')
    rel = latest_release(refresh=True)
    asset = rel.get('modAsset')
    if not asset or not asset.get('url'):
        raise ValueError(rel.get('error') or 'Could not find sixm-mod-*.zip in the latest FasterMP GitHub release.')

    expected_size = int(asset.get('size') or 0)
    asset_name = str(asset.get('name') or 'FasterMP release')
    report(20, f'Downloading {asset_name}…', f'0.0 MB / {_fmt_mb(expected_size)}' if expected_size > 0 else '')

    fd, tmp_path = tempfile.mkstemp(suffix='.zip', prefix='fastermp-', dir=hub.DATA / 'staging')
    os.close(fd)
    tmp = Path(tmp_path)
    try:
        req = urllib.request.Request(asset['url'], headers={'User-Agent': USER_AGENT})
        with urllib.request.urlopen(req, timeout=60) as resp, tmp.open('wb') as out:
            hdr_len = 0
            try:
                hdr_len = int(getattr(resp, 'headers', {}).get('Content-Length') or 0)
            except (TypeError, ValueError):
                hdr_len = 0
            known_size = hdr_len or expected_size
            total = 0
            while True:
                chunk = resp.read(1024 * 256)
                if not chunk:
                    break
                total += len(chunk)
                if total > 128 * 1024 * 1024:
                    raise ValueError('FasterMP release archive exceeded 128 MB limit.')
                out.write(chunk)
                if known_size > 0:
                    frac = min(1.0, total / known_size)
                    pct = 20 + int(frac * 55)
                    report(pct, f'Downloading {asset_name}…', f'{_fmt_mb(total)} / {_fmt_mb(known_size)}')
                else:
                    pct = min(72, 20 + int(total / (256 * 1024)))
                    report(pct, f'Downloading {asset_name}…', f'{_fmt_mb(total)} downloaded')

        report(78, 'Verifying download integrity…')
        digest_spec = str(asset.get('digest') or '')
        if digest_spec.startswith('sha256:'):
            expected = digest_spec.split(':', 1)[1].strip().lower()
            actual = _sha256_file(tmp).lower()
            if expected and actual != expected:
                raise ValueError('Downloaded FasterMP ZIP failed SHA-256 verification.')

        installed_companions = []
        with zipfile.ZipFile(tmp, 'r') as zf:
            if zf.testzip():
                raise ValueError('Downloaded FasterMP ZIP is corrupted.')
            found_dlls = {}
            file_infos = [info for info in zf.infolist() if not info.is_dir()]
            for info in file_infos:
                base = Path(info.filename.replace('\\', '/')).name.lower()
                if base in ('sixm.dll', 'sixm_host.dll'):
                    found_dlls[base] = info
            if 'sixm.dll' not in found_dlls or 'sixm_host.dll' not in found_dlls:
                raise ValueError('Release ZIP did not contain both sixm.dll and sixm_host.dll.')

            # Determine common wrapper prefix (e.g. "sixm-mod/") if all files share one
            top_dirs = {info.filename.replace('\\', '/').lstrip('/').split('/')[0] for info in file_infos if '/' in info.filename.replace('\\', '/').lstrip('/')}
            all_nested = all('/' in info.filename.replace('\\', '/').lstrip('/') for info in file_infos)
            strip_prefix = (next(iter(top_dirs)) + '/') if (all_nested and len(top_dirs) == 1) else ''

            report(85, 'Extracting FasterMP files & dependencies…')
            scratch = hub.DATA / 'staging' / ('fmp-' + uuid.uuid4().hex[:8])
            scratch.mkdir(parents=True, exist_ok=True)
            try:
                installed_hashes = {}
                for idx, fname in enumerate(('sixm.dll', 'sixm_host.dll')):
                    raw_bytes = zf.read(found_dlls[fname])
                    if not raw_bytes.startswith(b'MZ'):
                        raise ValueError(f'{fname} is not a valid Windows DLL.')
                    src = scratch / fname
                    src.write_bytes(raw_bytes)
                    report(89 + idx * 3, f"Installing {fname} into {profile['name']}…")
                    hub.backup_copy(src, mods_dir / fname)
                    installed_hashes[fname] = hashlib.sha256(raw_bytes).hexdigest()

                # Install any bundled companion dependency files from the release ZIP
                for info in file_infos:
                    base_low = Path(info.filename.replace('\\', '/')).name.lower()
                    if base_low in ('sixm.dll', 'sixm_host.dll'):
                        continue
                    ext = Path(base_low).suffix.lower()
                    if ext not in _COMPANION_EXTS:
                        continue
                    rel_path = _safe_zip_relpath(info.filename, strip_prefix=strip_prefix)
                    if not rel_path:
                        continue
                    raw_bytes = zf.read(info)
                    if ext == '.dll' and not raw_bytes.startswith(b'MZ'):
                        continue
                    src = scratch / rel_path
                    src.parent.mkdir(parents=True, exist_ok=True)
                    src.write_bytes(raw_bytes)
                    dest = mods_dir / rel_path
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    hub.backup_copy(src, dest)
                    installed_companions.append(str(rel_path).replace('\\', '/'))
            finally:
                shutil.rmtree(scratch, ignore_errors=True)

        report(97, 'Finalizing installation…')
        (mods_dir / 'same-build.txt').unlink(missing_ok=True)
        _atomic_write_json(mods_dir / '.sixm-launcher-state.json', {
            'build': rel.get('build', 0),
            'tag': rel.get('tag', ''),
            'sha256': installed_hashes['sixm.dll'],
            'host_sha256': installed_hashes['sixm_host.dll'],
        })
        hub.event(f"FasterMP: installed {rel.get('tag') or 'latest'} into {profile['name']}")
        hub.persist()
        report(100, 'FasterMP installed!', f"{rel.get('tag') or 'Latest'} -> {profile['name']}")
        return {
            'ok': True,
            'tag': rel.get('tag', ''),
            'build': rel.get('build', 0),
            'profile': profile['name'],
            'modsDir': str(mods_dir),
            'createdModsDir': created_mods,
            'companions': installed_companions,
            'dependencies': deps,
        }
    finally:
        tmp.unlink(missing_ok=True)


def _prune_install_jobs():
    now = time.time()
    stale = [jid for jid, j in _INSTALL_JOBS.items() if j.get('status') != 'running' and (now - j.get('updatedAt', 0)) > 600]
    for jid in stale:
        _INSTALL_JOBS.pop(jid, None)


def start_install_job(hub, profile_id='', profile_ids=None, auto_detect=False):
    targets = []
    if isinstance(profile_ids, list) and profile_ids:
        targets = [str(pid).strip() for pid in profile_ids if str(pid).strip()]
    elif str(profile_id or '').strip():
        targets = [str(profile_id).strip()]
    if not targets and not auto_detect:
        raise ValueError('Choose a launcher to install FasterMP into.')

    valid = []
    seen = set()
    for pid in targets:
        if pid in seen:
            continue
        prof = next((p for p in hub.state['profiles'] if p['id'] == pid), None)
        if not prof:
            raise ValueError('Launcher not found.')
        if not str(prof.get('mods') or '').strip() and not str(prof.get('exe') or '').strip():
            raise ValueError(f"Set a launcher executable or mods folder for {prof['name']} in Launcher settings first.")
        seen.add(pid)
        valid.append(prof)

    running = running_game_process()
    if running:
        raise ValueError(f'{running} is running. Close the game first so sixm.dll and sixm_host.dll can be updated safely.')

    job_id = uuid.uuid4().hex[:12]
    now = time.time()
    init_stage = 'Searching for installed launchers…' if (auto_detect and not valid) else 'Starting FasterMP installation…'
    job = {
        'id': job_id,
        'status': 'running',
        'percent': 3,
        'stage': init_stage,
        'detail': '',
        'error': '',
        'result': None,
        'createdAt': now,
        'updatedAt': now,
    }
    with _INSTALL_JOBS_LOCK:
        _prune_install_jobs()
        _INSTALL_JOBS[job_id] = job

    def update_job(**fields):
        with _INSTALL_JOBS_LOCK:
            cur = _INSTALL_JOBS.get(job_id)
            if cur is not None:
                cur.update(fields)
                cur['updatedAt'] = time.time()

    def worker():
        try:
            run_profiles = list(valid)
            if auto_detect and not run_profiles:
                update_job(percent=6, stage='Searching for installed launchers…', detail='Scanning for supported GTA launchers')
                import discovery
                home_dir = getattr(hub, 'HOME', hub.DATA.parent)
                paths = discovery.discover(home_dir)
                if paths and hasattr(hub, 'add_found'):
                    hub.add_found(paths)
                    hub.persist()
                run_profiles = [p for p in hub.state['profiles'] if p.get('mods') or p.get('exe')]
                if not run_profiles:
                    raise ValueError('No supported launchers were found automatically. Add your launcher on the Launchers tab first.')

            results = []
            count = len(run_profiles)
            for idx, prof in enumerate(run_profiles):
                seg_start = int((idx / count) * 100)
                seg_span = max(1, int(100 / count))
                prefix = f'[{idx + 1}/{count}] ' if count > 1 else ''

                def cb(pct, stage, detail='', _s=seg_start, _span=seg_span, _pre=prefix):
                    scaled = min(99, _s + int((max(0, min(100, pct)) / 100.0) * _span))
                    update_job(percent=max(3, scaled), stage=_pre + stage, detail=detail)

                results.append(install_to_profile(hub, prof['id'], progress_cb=cb))

            last = results[-1]
            names = ', '.join(r['profile'] for r in results)
            update_job(
                status='done',
                percent=100,
                stage='FasterMP installed!',
                detail=f"{last.get('tag') or 'Latest'} installed into {names}",
                result={
                    'ok': True,
                    'tag': last.get('tag', ''),
                    'build': last.get('build', 0),
                    'profile': names,
                    'profiles': [r['profile'] for r in results],
                    'createdModsDir': any(r.get('createdModsDir') for r in results),
                },
            )
        except Exception as e:
            update_job(
                status='error',
                stage='Installation failed',
                error=str(e),
            )

    threading.Thread(target=worker, daemon=True).start()
    return {
        'jobId': job_id,
        'status': 'running',
        'percent': 3,
        'stage': job['stage'],
        'detail': '',
    }


def install_job_status(hub, job_id):
    jid = str(job_id or '').strip()
    with _INSTALL_JOBS_LOCK:
        job = _INSTALL_JOBS.get(jid)
        if not job:
            raise ValueError('Install job not found.')
        snap = dict(job)
    if snap.get('status') == 'done':
        snap['overview'] = overview(hub)
    return snap


def uninstall_from_profile(hub, profile_id):
    profile = next((p for p in hub.state['profiles'] if p['id'] == profile_id), None)
    if not profile:
        raise ValueError('Launcher not found.')
    mods_str = str(profile.get('mods') or '').strip()
    if not mods_str:
        raise ValueError('This launcher has no mods folder configured.')
    mods_dir = hub.directory(mods_str)

    running = running_game_process()
    if running:
        raise ValueError(f'{running} is running. Close the game first before removing FasterMP.')

    removed = []
    for fname in ('sixm.dll', 'sixm_host.dll'):
        target = mods_dir / fname
        if target.is_file():
            dest = hub.DATA / 'backups' / uuid.uuid4().hex / fname
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, dest)
            (dest.parent / 'origin.txt').write_text(str(target), encoding='utf-8')
            target.unlink()
            removed.append(fname)
    (mods_dir / '.sixm-launcher-state.json').unlink(missing_ok=True)
    if not removed:
        raise ValueError('FasterMP is not installed in this launcher.')
    hub.event(f"FasterMP: removed {', '.join(removed)} from {profile['name']}")
    hub.persist()
    return {'ok': True, 'removed': removed}


def move_strays(hub, profile_id):
    profile = next((p for p in hub.state['profiles'] if p['id'] == profile_id), None)
    if not profile:
        raise ValueError('Launcher not found.')
    mods_dir = hub.directory(profile.get('mods', ''), create=True)
    strays = find_strays(profile)
    if not strays:
        return {'ok': True, 'message': 'No stray FasterMP files found.'}
    moved = []
    skipped = []
    for s in strays:
        src = Path(s)
        dest = mods_dir / src.name
        if dest.exists():
            skipped.append(src.name)
            continue
        shutil.move(str(src), str(dest))
        moved.append(src.name)
    if moved:
        hub.event(f"FasterMP: moved stray {', '.join(moved)} into {profile['name']}")
        hub.persist()
        msg = f"Moved {', '.join(moved)} to {mods_dir}."
    else:
        msg = f"Skipped {', '.join(skipped)} because a copy is already in {mods_dir}."
    return {'ok': True, 'moved': moved, 'skipped': skipped, 'message': msg}


def open_folder(hub, kind, profile_id=''):
    if os.name != 'nt':
        raise ValueError('Opening folders is only supported on Windows.')
    if kind == 'data':
        target = sixm_data_dir()
        target.mkdir(parents=True, exist_ok=True)
    elif kind == 'logs':
        target = sixm_logs_dir()
        target.mkdir(parents=True, exist_ok=True)
    elif kind == 'mods':
        profile = next((p for p in hub.state['profiles'] if p['id'] == profile_id), None)
        if not profile or not profile.get('mods'):
            raise ValueError('Choose a launcher with a mods folder configured.')
        target = hub.directory(profile['mods'], create=True)
    else:
        raise ValueError('Unknown folder.')
    os.startfile(str(target))
    return {'ok': True, 'path': str(target)}


# ---------------------------------------------------------------------------
# Client Settings (live read/write to %LOCALAPPDATA%\larp\mods-data\sixm\)
# ---------------------------------------------------------------------------

def _read_txt(name):
    p = sixm_data_dir() / name
    if not p.is_file():
        return None
    try:
        return p.read_text(encoding='utf-8', errors='replace').strip()
    except OSError:
        return None


def _set_marker(name, present, body='set by Vicehub\n'):
    p = sixm_data_dir() / name
    if present:
        _atomic_write_text(p, body)
    else:
        p.unlink(missing_ok=True)


def _set_on_off(name, enabled):
    _atomic_write_text(sixm_data_dir() / name, 'on\n' if enabled else 'off\n')


def read_client_settings():
    d = sixm_data_dir()
    name = _read_txt('name.txt') or ''
    scale_raw = (_read_txt('ui-scale.txt') or '100').rstrip('%')
    try:
        ui_scale = max(50, min(250, int(scale_raw)))
    except ValueError:
        ui_scale = 100
    discord_raw = _read_txt('discord.txt')
    discord_on = True if discord_raw is None else (discord_raw.lower() != 'off')
    discord_servers = (_read_txt('discord-servers.txt') or '').lower() == 'on'
    pings_on = (_read_txt('server-pings.txt') or '').lower() == 'on'
    free_next = (_read_txt('free-roam-next.txt') or '').lower()
    free_mode = 'own' if free_next == 'own' else 'builtin'

    return {
        'dataDir': str(d),
        'playerName': name,
        'uiScale': ui_scale,
        'siteUrl': _read_txt('site.txt') or DEFAULT_SITE,
        'freeRoamSave': free_mode,
        'autoJoin': not (d / 'no-autojoin.txt').exists(),
        'voiceEnabled': not (d / 'voice-off.txt').exists(),
        'autoUpdate': not (d / 'no-update.txt').exists(),
        'discordPresence': discord_on,
        'discordShowServer': discord_servers,
        'serverPings': pings_on,
        'chatFilter': (d / 'chat-filter.txt').exists(),
        'chatIds': (d / 'chat-ids.txt').exists(),
        'nameplates': not (d / 'no-nameplates.txt').exists(),
        'serverRadio': not (d / 'server-radio-off.txt').exists(),
        'serverSounds': not (d / 'server-sounds-off.txt').exists(),
        'killcam': not (d / 'no-killcam.txt').exists(),
        'skycam': not (d / 'no-skycam.txt').exists(),
        'gestureAsks': not (d / 'gesture-asks-off.txt').exists(),
        'hideNudity': (d / 'hide-nudity.txt').exists(),
        'weatherGuard': not (d / 'weather-guard-off.txt').exists(),
        'classicBrowser': (d / 'classic-browser.txt').exists(),
    }


def save_client_settings(hub, args):
    d = sixm_data_dir()
    d.mkdir(parents=True, exist_ok=True)

    if 'playerName' in args:
        pname = str(args.get('playerName') or '').strip()[:32]
        if pname:
            _atomic_write_text(d / 'name.txt', pname)
        else:
            (d / 'name.txt').unlink(missing_ok=True)

    if 'uiScale' in args:
        try:
            scale = int(args['uiScale'])
        except (TypeError, ValueError):
            raise ValueError('UI scale must be a number between 50 and 250.')
        scale = max(50, min(250, scale))
        _atomic_write_text(d / 'ui-scale.txt', f'{scale}\n')

    if 'siteUrl' in args:
        surl = str(args.get('siteUrl') or '').strip().rstrip('/')
        if not surl or surl == DEFAULT_SITE:
            (d / 'site.txt').unlink(missing_ok=True)
        elif surl.startswith(('http://', 'https://')):
            _atomic_write_text(d / 'site.txt', surl + '\n')
        else:
            raise ValueError('Server list URL must start with http:// or https://.')

    if 'freeRoamSave' in args:
        val = str(args.get('freeRoamSave') or 'builtin').strip().lower()
        if val == 'own':
            _atomic_write_text(d / 'free-roam-next.txt', 'own')
        else:
            (d / 'free-roam-next.txt').unlink(missing_ok=True)

    if 'discordPresence' in args:
        _set_on_off('discord.txt', bool(args['discordPresence']))
    if 'discordShowServer' in args:
        _set_on_off('discord-servers.txt', bool(args['discordShowServer']))
    if 'serverPings' in args:
        _set_on_off('server-pings.txt', bool(args['serverPings']))

    off_markers = {
        'autoJoin': ('no-autojoin.txt', 'off'),
        'voiceEnabled': ('voice-off.txt', 'Voice chat disabled in Vicehub.\n'),
        'autoUpdate': ('no-update.txt', 'Automatic updates disabled in Vicehub.\n'),
        'nameplates': ('no-nameplates.txt', 'Player nameplates disabled in Vicehub.\n'),
        'serverRadio': ('server-radio-off.txt', 'off\n'),
        'serverSounds': ('server-sounds-off.txt', 'Server sounds disabled in Vicehub.\n'),
        'killcam': ('no-killcam.txt', 'Killcam disabled in Vicehub.\n'),
        'skycam': ('no-skycam.txt', 'Skycam disabled in Vicehub.\n'),
        'gestureAsks': ('gesture-asks-off.txt', 'Gesture prompts disabled in Vicehub.\n'),
        'weatherGuard': ('weather-guard-off.txt', 'Weather guard disabled in Vicehub.\n'),
    }
    for key, (fname, body) in off_markers.items():
        if key in args:
            _set_marker(fname, not bool(args[key]), body)

    on_markers = {
        'chatFilter': ('chat-filter.txt', 'Swear filter for text chat turned on in Vicehub.\n'),
        'chatIds': ('chat-ids.txt', 'Player IDs in chat turned on in Vicehub.\n'),
        'hideNudity': ('hide-nudity.txt', 'Hide nudity turned on in Vicehub.\n'),
        'classicBrowser': ('classic-browser.txt', 'F8 opens the classic browser.\n'),
    }
    for key, (fname, body) in on_markers.items():
        if key in args:
            _set_marker(fname, bool(args[key]), body)

    hub.event('FasterMP: saved client settings')
    hub.persist()
    return read_client_settings()


# ---------------------------------------------------------------------------
# Character Notes & RP Profiles
# ---------------------------------------------------------------------------

def list_notes(hub):
    raw = _read_json(_notes_path(hub), {'notes': []})
    items = raw.get('notes') if isinstance(raw, dict) else []
    if not isinstance(items, list):
        return []
    out = [n for n in items if isinstance(n, dict) and n.get('id')]
    out.sort(key=lambda n: (not bool(n.get('pinned')), -(n.get('updatedAt') or 0)))
    return out


def _save_notes_list(hub, notes):
    _atomic_write_json(_notes_path(hub), {'notes': notes})


def save_note(hub, args):
    name = str(args.get('name') or '').strip()
    if not name:
        raise ValueError('Enter a character or note name.')
    notes = list_notes(hub)
    nid = str(args.get('id') or '').strip()
    now_ts = int(time.time())
    now_str = time.strftime('%Y-%m-%d %H:%M')

    raw_tags = args.get('tags', '')
    if isinstance(raw_tags, list):
        tags = [str(t).strip() for t in raw_tags if str(t).strip()]
    else:
        tags = [t.strip() for t in str(raw_tags or '').split(',') if t.strip()]
    tags = tags[:12]

    existing = next((n for n in notes if n['id'] == nid), None) if nid else None
    entry = {
        'id': existing['id'] if existing else uuid.uuid4().hex[:12],
        'name': name[:80],
        'serverName': str(args.get('serverName') or '').strip()[:120],
        'serverKey': str(args.get('serverKey') or '').strip()[:128],
        'serverJoin': str(args.get('serverJoin') or '').strip()[:300],
        'serverFingerprint': str(args.get('serverFingerprint') or '').strip().lower()[:64],
        'role': str(args.get('role') or '').strip()[:100],
        'alias': str(args.get('alias') or '').strip()[:80],
        'phone': str(args.get('phone') or '').strip()[:40],
        'vehicles': str(args.get('vehicles') or '').strip()[:240],
        'location': str(args.get('location') or '').strip()[:160],
        'money': str(args.get('money') or '').strip()[:80],
        'tags': tags,
        'body': str(args.get('body') or '')[:20000],
        'pinned': bool(args.get('pinned', existing.get('pinned', False) if existing else False)),
        'created': existing['created'] if existing else now_str,
        'updated': now_str,
        'updatedAt': now_ts,
    }
    if existing:
        notes = [entry if n['id'] == existing['id'] else n for n in notes]
    else:
        notes.insert(0, entry)
    _save_notes_list(hub, notes)
    return {'note': entry, 'notes': list_notes(hub)}


def delete_note(hub, note_id):
    nid = str(note_id or '').strip()
    notes = list_notes(hub)
    after = [n for n in notes if n['id'] != nid]
    if len(after) == len(notes):
        raise ValueError('Note not found.')
    _save_notes_list(hub, after)
    return {'notes': list_notes(hub)}


def toggle_pin_note(hub, note_id):
    nid = str(note_id or '').strip()
    notes = list_notes(hub)
    found = None
    for n in notes:
        if n['id'] == nid:
            n['pinned'] = not bool(n.get('pinned'))
            found = n
            break
    if not found:
        raise ValueError('Note not found.')
    _save_notes_list(hub, notes)
    return {'note': found, 'notes': list_notes(hub)}


# ---------------------------------------------------------------------------
# Combined Overview & Action Router
# ---------------------------------------------------------------------------

def overview(hub, refresh=False):
    profiles = [inspect_profile(p) for p in hub.state['profiles']]
    prefs = get_hub_prefs(hub)
    return {
        'prefs': prefs,
        'profiles': profiles,
        'running': running_game_process() or '',
        'release': latest_release(refresh=refresh),
        'diagnostics': host_log_diagnostics(hub.state['profiles']),
        'settings': read_client_settings(),
        'notes': list_notes(hub),
    }


def action(hub, act, args):
    if act == 'fmp-prefs':
        return {'prefs': save_hub_prefs(hub, args)}
    if act == 'fmp-favorite':
        return toggle_favorite(args.get('key', ''))
    if act == 'fmp-clear-history':
        return {'history': clear_history()}
    if act == 'fmp-boot':
        return boot_server(hub, args)
    if act == 'fmp-install':
        res = install_to_profile(hub, args.get('profileId', ''))
        return dict(res, overview=overview(hub))
    if act == 'fmp-install-start':
        return start_install_job(hub, args.get('profileId', ''), args.get('profileIds'), bool(args.get('autoDetect')))
    if act == 'fmp-uninstall':
        res = uninstall_from_profile(hub, args.get('profileId', ''))
        return dict(res, overview=overview(hub))
    if act == 'fmp-move-strays':
        res = move_strays(hub, args.get('profileId', ''))
        return dict(res, overview=overview(hub))
    if act == 'fmp-open-folder':
        return open_folder(hub, args.get('kind', ''), args.get('profileId', ''))
    if act == 'fmp-settings-save':
        return {'settings': save_client_settings(hub, args)}
    if act == 'fmp-note-save':
        return save_note(hub, args)
    if act == 'fmp-note-delete':
        return delete_note(hub, args.get('id', ''))
    if act == 'fmp-note-pin':
        return toggle_pin_note(hub, args.get('id', ''))
    raise ValueError('Unknown FasterMP action.')
