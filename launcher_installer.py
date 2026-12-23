"""One-click launcher catalog, background installer, and instant-play auto-configuration."""
import json, os, re, shutil, threading, time, urllib.request, uuid, zipfile
from pathlib import Path

import discovery
import launcher_updates


CATALOG = [
    {
        'id': 'vodka',
        'name': 'VODKA',
        'shortName': 'VODKA',
        'tagline': 'Lightweight launcher with instant direct play, isolated saves, and fast updates.',
        'folderName': 'VODKA',
        'exeNames': ('vodka-launcher.exe',),
        'nameTokens': ('vodka',),
        'primaryRepo': discovery.KNOWN_RELEASES['vodka-launcher.exe'],
        'fallbackRepos': (),
        'includePrerelease': True,
        'oneClick': True,
        'accentClass': 'a0',
    },
    {
        'id': 'lmb',
        'name': 'Larp More Better',
        'shortName': 'LMB',
        'tagline': 'Full-featured GTA VI launcher with graphics presets, shader tools, and direct boot.',
        'folderName': 'LarpMoreBetter',
        'exeNames': ('larp-launcher.exe',),
        'nameTokens': ('larp more better', 'lmb'),
        'primaryRepo': 'https://github.com/larp-more-better/larp-more-better',
        'fallbackRepos': ('https://git.gtahub.st/larp-more-better/larp-more-better',),
        'includePrerelease': False,
        'oneClick': True,
        'accentClass': 'a1',
    },
    {
        'id': 'amer',
        'name': 'AMER',
        'shortName': 'AMER',
        'tagline': 'For low-VRAM graphics cards (~6 GB).',
        'folderName': 'AMER',
        'exeNames': ('amerlauncher.exe',),
        'nameTokens': ('amer',),
        'primaryRepo': 'https://github.com/MorizBrasco/amer',
        'fallbackRepos': (),
        'includePrerelease': False,
        'oneClick': True,
        'accentClass': 'a3',
    },
    {
        'id': 'victory-suspect',
        'name': 'Victory Suspect',
        'shortName': 'VS',
        'tagline': 'Alternative GTA VI launcher with custom runtime options.',
        'folderName': 'VictorySuspect',
        'exeNames': ('victory-suspect-launcher.exe',),
        'nameTokens': ('victory suspect',),
        'primaryRepo': '',
        'fallbackRepos': (),
        'includePrerelease': False,
        'oneClick': False,
        'accentClass': 'a2',
    },
]

CATALOG_BY_ID = {entry['id']: entry for entry in CATALOG}

_BAD_ASSET_TOKENS = (
    'dropin', 'drop-in', 'patch', 'diff', 'source', 'src', 'benchmark',
    'virage', 'linux', 'macos', 'darwin', 'arm64', '.sha256', '.sha512',
    '.sig', '.asc', '.txt', '.md', '.pdb',
)
_SPLIT_ZIP_RE = re.compile(r'^(?P<base>.+\.zip)\.(?P<part>\d{3})$', re.I)

_JOBS_LOCK = threading.Lock()
_JOBS = {}  # job_id -> dict


def _is_valid_game_dir(path_str):
    if not path_str:
        return False
    try:
        p = Path(str(path_str).strip().strip('"'))
        if not p.is_dir():
            return False
        for child in p.iterdir():
            if child.is_file() and child.name.lower() == 'game_scarlett_master.exe':
                return True
    except OSError:
        return False
    return False


def _read_lmb_game_dir(toml_path):
    try:
        text = Path(toml_path).read_text(encoding='utf-8', errors='replace')
    except OSError:
        return ''
    m = re.search(r'^\s*game_dir\s*=\s*[\'"]([^\'"]+)[\'"]', text, re.M)
    if m and _is_valid_game_dir(m.group(1)):
        return str(Path(m.group(1)).resolve())
    return ''


def _vodka_config_path():
    appdata = os.environ.get('APPDATA')
    if appdata:
        return Path(appdata) / 'app.skuza.vodka' / 'launcher-config.json'
    return Path.home() / 'AppData' / 'Roaming' / 'app.skuza.vodka' / 'launcher-config.json'


def _read_vodka_game_dir(cfg_path):
    try:
        data = json.loads(Path(cfg_path).read_text(encoding='utf-8'))
        gd = (data.get('paths') or {}).get('gameDir', '')
        if _is_valid_game_dir(gd):
            return str(Path(gd).resolve())
    except Exception:
        pass
    return ''


def _shallow_find_game_dir(roots, max_depth=3, skip_roots=()):
    skip = set()
    for sr in skip_roots:
        try:
            skip.add(Path(sr).resolve())
        except OSError:
            pass
    queue = []
    seen = set()
    for r in roots:
        try:
            rp = Path(r).resolve()
        except OSError:
            continue
        if rp in seen or not rp.is_dir():
            continue
        seen.add(rp)
        queue.append((rp, 0))
    while queue:
        cur, depth = queue.pop(0)
        if cur in skip:
            continue
        if _is_valid_game_dir(cur):
            return str(cur)
        if depth >= max_depth:
            continue
        try:
            for child in cur.iterdir():
                if not child.is_dir():
                    continue
                low = child.name.lower()
                if low.startswith('.') or low in ('windows', 'program files', 'program files (x86)', '$recycle.bin', 'system volume information', 'node_modules', '__pycache__'):
                    continue
                try:
                    cp = child.resolve()
                except OSError:
                    continue
                if cp not in seen and cp not in skip:
                    seen.add(cp)
                    queue.append((cp, depth + 1))
        except OSError:
            continue
    return ''


def detect_game_dir(hub):
    """Find the GTA VI game directory (containing game_scarlett_master.exe)."""
    saved = str(hub.state.get('gameDir', '') or '').strip()
    if _is_valid_game_dir(saved):
        return str(Path(saved).resolve())

    # 1. Check existing profiles' configs (lmb.toml / launcher-config.json)
    for p in hub.state.get('profiles', []):
        exe = str(p.get('exe', '') or '').strip()
        if not exe:
            continue
        folder = Path(exe).parent
        gd = _read_lmb_game_dir(folder / 'lmb.toml')
        if gd:
            hub.state['gameDir'] = gd
            return gd
        gd = _read_vodka_game_dir(folder / 'launcher-config.json')
        if gd:
            hub.state['gameDir'] = gd
            return gd

    # 2. Check VODKA AppData config
    gd = _read_vodka_game_dir(_vodka_config_path())
    if gd:
        hub.state['gameDir'] = gd
        return gd

    # 3. Shallow scan of hub.ROOT and ~/Games
    roots = []
    if getattr(hub, 'ROOT', None) and hub.ROOT.parent != hub.ROOT:
        roots.append(hub.ROOT)
    games_home = Path.home() / 'Games'
    if games_home.is_dir():
        roots.append(games_home)
    skip = [getattr(hub, 'HOME', None), getattr(hub, 'DATA', None)]
    gd = _shallow_find_game_dir(roots, max_depth=3, skip_roots=[s for s in skip if s])
    if gd:
        hub.state['gameDir'] = gd
        return gd
    return ''


def get_game_dir(hub):
    """Return cached or detected GTA VI game folder without throwing."""
    try:
        return detect_game_dir(hub)
    except Exception:
        return ''


def set_game_dir(hub, raw_path):
    """Validate and save the GTA VI game folder."""
    raw = str(raw_path or '').strip().strip('"')
    if not raw:
        hub.state['gameDir'] = ''
        hub.persist()
        return ''
    p = Path(raw)
    if p.is_file() and p.name.lower() == 'game_scarlett_master.exe':
        p = p.parent
    if not _is_valid_game_dir(p):
        raise ValueError('That folder does not contain game_scarlett_master.exe. Pick your GTA VI game folder.')
    resolved = str(p.resolve())
    hub.state['gameDir'] = resolved
    hub.event('Set GTA VI game folder')
    hub.persist()
    return resolved


def is_installed(entry, profiles):
    """Return True if any configured profile already matches this catalog launcher."""
    exe_set = {e.lower() for e in entry.get('exeNames', ())}
    tokens = [t.lower() for t in entry.get('nameTokens', ())]
    for p in (profiles or []):
        exe_name = Path(str(p.get('exe', '') or '')).name.lower()
        if exe_name and exe_name in exe_set:
            return True
        pname = str(p.get('name', '') or '').strip().lower()
        if not pname:
            continue
        for tok in tokens:
            if pname == tok or re.search(r'(^|[^a-z0-9])' + re.escape(tok) + r'([^a-z0-9]|$)', pname):
                return True
    return False


def _is_safe_install_parent(hub, parent):
    try:
        p = Path(parent).resolve()
    except OSError:
        return False
    if p.parent == p:
        return False
    for blocked in (getattr(hub, 'HOME', None), getattr(hub, 'DATA', None)):
        if not blocked:
            continue
        try:
            b = Path(blocked).resolve()
            if p == b or p.is_relative_to(b):
                return False
        except OSError:
            pass
    low = str(p).lower()
    if low.startswith(('c:\\windows', 'c:\\program files')):
        return False
    return True


def default_install_dir(hub, entry):
    """Pick a safe default install folder outside ViceHub's own directory."""
    folder = entry['folderName']
    root = getattr(hub, 'ROOT', None)
    if root and _is_safe_install_parent(hub, root):
        base = Path(root)
    else:
        base = Path.home() / 'Games' / 'ViceHub Launchers'
    candidate = base / folder
    if candidate.exists():
        try:
            if any(candidate.iterdir()):
                for i in range(2, 20):
                    alt = base / f'{folder}-{i}'
                    if not alt.exists():
                        candidate = alt
                        break
        except OSError:
            pass
    return str(candidate)


def _active_job_for(catalog_id):
    with _JOBS_LOCK:
        for job in reversed(list(_JOBS.values())):
            if job.get('catalogId') == catalog_id and job.get('status') in ('starting', 'running'):
                return dict(job)
    return None


def catalog_view(hub):
    """Return catalog entries with installed status and active install job metadata."""
    profiles = hub.state.get('profiles', [])
    out = []
    for entry in CATALOG:
        installed = is_installed(entry, profiles)
        out.append({
            'id': entry['id'],
            'name': entry['name'],
            'shortName': entry['shortName'],
            'tagline': entry['tagline'],
            'oneClick': bool(entry['oneClick']),
            'installed': installed,
            'accentClass': entry['accentClass'],
            'repoUrl': entry['primaryRepo'],
            'defaultInstallDir': '' if installed else default_install_dir(hub, entry),
            'activeJob': _active_job_for(entry['id']),
        })
    return out


def pick_install_assets(assets, catalog_id=''):
    """Select either ('single_zip', [asset]) or ('split_zip', [part1, ...]) for a fresh install."""
    filtered = []
    for a in (assets or []):
        name = str(a.get('name', '') or '').strip()
        url = str(a.get('url', '') or '').strip()
        if not name or not url:
            continue
        low = name.lower()
        if any(tok in low for tok in _BAD_ASSET_TOKENS):
            continue
        filtered.append(a)

    # 1. Prefer a full standalone .zip
    zips = [a for a in filtered if str(a.get('name', '')).lower().endswith('.zip')]
    if zips:
        def _zip_score(a):
            low = a['name'].lower()
            score = 0
            if 'win64' in low or 'win-x64' in low or 'windows' in low:
                score += 50
            elif 'win' in low:
                score += 20
            if catalog_id and catalog_id in low:
                score += 15
            if 'portable' in low:
                score += 10
            # Prefer larger full bundles over tiny helper zips
            return (score, int(a.get('size') or 0))
        zips.sort(key=_zip_score, reverse=True)
        return ('single_zip', [zips[0]])

    # 2. Fall back to multi-part split ZIPs (.zip.001, .zip.002, ...)
    groups = {}
    for a in filtered:
        m = _SPLIT_ZIP_RE.match(a['name'])
        if not m:
            continue
        base = m.group('base').lower()
        part = int(m.group('part'))
        groups.setdefault(base, []).append((part, a))

    best_group = None
    best_size = -1
    for base, items in groups.items():
        items.sort(key=lambda x: x[0])
        parts = [p for p, _ in items]
        if parts == list(range(1, len(parts) + 1)):
            total = sum(int(a.get('size') or 0) for _, a in items)
            if total > best_size:
                best_size = total
                best_group = [a for _, a in items]
    if best_group:
        return ('split_zip', best_group)

    raise ValueError('No downloadable Windows ZIP archive was found in the latest release.')


def _fetch_install_release(entry):
    """Fetch latest release with a valid full install archive, trying primary then fallback repos."""
    repos = [r for r in (entry['primaryRepo'], *entry.get('fallbackRepos', ())) if r]
    errors = []
    for repo_url in repos:
        # Try preferred prerelease flag first, then allow prereleases as fallback if no stable release exists
        prerelease_modes = [bool(entry.get('includePrerelease', False))]
        if not prerelease_modes[0]:
            prerelease_modes.append(True)
        for inc_pre in prerelease_modes:
            try:
                rels = launcher_updates.fetch_releases(repo_url, include_prerelease=inc_pre)
                if not rels:
                    continue
                for rel in rels:
                    try:
                        mode, chosen = pick_install_assets(rel.get('assets', []), entry['id'])
                        return repo_url, rel, mode, chosen, inc_pre
                    except ValueError:
                        continue
            except Exception as e:
                errors.append(f'{repo_url}: {e}')
    detail = errors[-1] if errors else 'No release repository configured.'
    raise ValueError(f"Could not find a full {entry['name']} release to install ({detail}).")


def _download_with_progress(url, dest_path, job, base_downloaded, total_bytes, part_label=''):
    req = urllib.request.Request(url, headers={'User-Agent': launcher_updates.USER_AGENT})
    with launcher_updates.open_archive(req, timeout=45) as r:
        hdr_len = int(getattr(r, 'headers', {}).get('Content-Length') or 0)
        if total_bytes <= 0 and hdr_len > 0:
            total_bytes = base_downloaded + hdr_len
        done_part = 0
        with open(dest_path, 'wb') as out:
            while True:
                chunk = r.read(256 * 1024)
                if not chunk:
                    break
                out.write(chunk)
                done_part += len(chunk)
                cur = base_downloaded + done_part
                with _JOBS_LOCK:
                    job['downloadedBytes'] = cur
                    if total_bytes > 0:
                        job['totalBytes'] = total_bytes
                        # Download phase spans 5% -> 75%
                        pct = 5 + int(min(1.0, cur / total_bytes) * 70)
                        job['percent'] = pct
                        mb_cur = cur / (1024 * 1024)
                        mb_tot = total_bytes / (1024 * 1024)
                        job['detail'] = f'{part_label}Downloading {mb_cur:.1f} / {mb_tot:.1f} MB'
                    else:
                        mb_cur = cur / (1024 * 1024)
                        job['detail'] = f'{part_label}Downloading {mb_cur:.1f} MB'
    return done_part


def _safe_extract_zip(zip_path, extract_dir):
    extract_dir = Path(extract_dir).resolve()
    extract_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, 'r') as zf:
        for info in zf.infolist():
            target = (extract_dir / info.filename).resolve()
            if not target.is_relative_to(extract_dir):
                raise ValueError('Archive contains an unsafe file path.')
        zf.extractall(extract_dir)
    # Strip a single top-level wrapper folder if present
    entries = [p for p in extract_dir.iterdir() if p.name != '__MACOSX']
    if len(entries) == 1 and entries[0].is_dir():
        return entries[0]
    return extract_dir


def _find_installed_exe(install_dir, exe_names):
    want = {e.lower() for e in exe_names}
    root = Path(install_dir)
    # Check root first
    for child in root.iterdir():
        if child.is_file() and child.name.lower() in want:
            return child
    # Check up to depth 2
    for p in root.rglob('*.exe'):
        try:
            rel = p.relative_to(root)
        except ValueError:
            continue
        if len(rel.parts) <= 3 and p.name.lower() in want:
            return p
    return None


def detect_gpu_hardware():
    """Return {'name', 'vendor', 'vendorId', 'vramGb'} for the primary discrete GPU via DXGI, or None."""
    if os.name != 'nt':
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class LUID(ctypes.Structure):
            _fields_ = [('LowPart', wintypes.DWORD), ('HighPart', wintypes.LONG)]

        class DXGI_ADAPTER_DESC1(ctypes.Structure):
            _fields_ = [
                ('Description', wintypes.WCHAR * 128),
                ('VendorId', wintypes.UINT),
                ('DeviceId', wintypes.UINT),
                ('SubSysId', wintypes.UINT),
                ('Revision', wintypes.UINT),
                ('DedicatedVideoMemory', ctypes.c_size_t),
                ('DedicatedSystemMemory', ctypes.c_size_t),
                ('SharedSystemMemory', ctypes.c_size_t),
                ('AdapterLuid', LUID),
                ('Flags', wintypes.UINT),
            ]

        class GUID(ctypes.Structure):
            _fields_ = [
                ('Data1', wintypes.DWORD),
                ('Data2', wintypes.WORD),
                ('Data3', wintypes.WORD),
                ('Data4', ctypes.c_ubyte * 8),
            ]

        iid_factory1 = GUID(
            0x770aae78, 0xf26f, 0x4dba,
            (ctypes.c_ubyte * 8)(0xa8, 0x29, 0x25, 0x3c, 0x83, 0xd1, 0xb3, 0x87),
        )
        dxgi = ctypes.WinDLL('dxgi')
        factory = ctypes.c_void_p()
        if dxgi.CreateDXGIFactory1(ctypes.byref(iid_factory1), ctypes.byref(factory)) != 0 or not factory.value:
            return None

        vtbl = ctypes.cast(ctypes.cast(factory, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
        enum_adapters1 = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.UINT, ctypes.POINTER(ctypes.c_void_p))(vtbl[12])
        release_factory = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl[2])

        vendor_map = {0x10DE: 'nvidia', 0x1002: 'amd', 0x8086: 'intel'}
        best = None
        try:
            idx = 0
            while idx < 16:
                adp = ctypes.c_void_p()
                if enum_adapters1(factory, idx, ctypes.byref(adp)) != 0 or not adp.value:
                    break
                avtbl = ctypes.cast(ctypes.cast(adp, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
                get_desc1 = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(DXGI_ADAPTER_DESC1))(avtbl[10])
                release_adp = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(avtbl[2])
                try:
                    desc = DXGI_ADAPTER_DESC1()
                    if get_desc1(adp, ctypes.byref(desc)) == 0:
                        if not (desc.Flags & 2):  # skip software adapters (DXGI_ADAPTER_FLAG_SOFTWARE)
                            vram_gb = round(desc.DedicatedVideoMemory / (1024 ** 3), 2)
                            cand = {
                                'name': str(desc.Description).strip(),
                                'vendor': vendor_map.get(int(desc.VendorId), 'other'),
                                'vendorId': int(desc.VendorId),
                                'vramGb': vram_gb,
                            }
                            if best is None or cand['vramGb'] > best['vramGb']:
                                best = cand
                finally:
                    release_adp(adp)
                idx += 1
        finally:
            release_factory(factory)
        return best
    except Exception:
        return None


def recommended_lmb_preset(gpu):
    """Map detected GPU/VRAM to LMB's predetermined hardware preset (profile, console)."""
    if not isinstance(gpu, dict) or not gpu.get('vramGb'):
        return ('series-x', 'series-x')
    vram = float(gpu.get('vramGb') or 0)
    if vram >= 15.0:
        return ('high-end-pc', 'series-x')
    if vram >= 11.0:
        return ('ps5-pro', 'series-x')
    if vram >= 9.0:
        return ('series-x', 'series-x')
    return ('low-spec-8gb', 'series-s')


def recommended_vodka_launch(gpu):
    """Map detected GPU/VRAM to VODKA's recommended launch defaults for fresh installs."""
    if not isinstance(gpu, dict) or not gpu.get('vramGb'):
        return {'console': 'series-x', 'prepareMode': 'balanced', 'skipIntro': True}
    vram = float(gpu.get('vramGb') or 0)
    vendor = str(gpu.get('vendor') or '').lower()
    name = str(gpu.get('name') or '').lower()
    console = 'series-x' if vram >= 11.0 else 'series-s'
    has_hw_rt = vram >= 11.0 and (
        (vendor == 'nvidia' and 'rtx' in name)
        or (vendor == 'amd' and any(tok in name for tok in ('rx 6', 'rx 7', 'rx 9')))
    )
    launch = {
        'console': console,
        'rt': 'hardware' if has_hw_rt else 'software',
        'prepareMode': 'balanced',
        'skipIntro': True,
    }
    if vendor == 'nvidia' and 'rtx' in name:
        launch['dlssPreset'] = 'K'
    return launch


def _configure_vodka(exe_path, game_dir, config_path=None, gpu_info=None):
    """Create or update VODKA's launcher-config.json for instant direct play.

    Applies hardware-recommended launch defaults ONLY on a fresh install (when no config existed).
    """
    cfg_path = Path(config_path) if config_path else _vodka_config_path()
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    is_fresh = not cfg_path.exists()
    cfg = {}
    if not is_fresh:
        try:
            cfg = json.loads(cfg_path.read_text(encoding='utf-8'))
            if not isinstance(cfg, dict):
                cfg = {}
        except Exception:
            cfg = {}
    paths = cfg.setdefault('paths', {})
    if not isinstance(paths, dict):
        paths = {}
        cfg['paths'] = paths

    vodka_exe = exe_path.parent / 'vodka.exe'
    if vodka_exe.exists():
        paths['larpExe'] = str(vodka_exe)
    if not str(paths.get('dataDir', '') or '').strip():
        data_dir = cfg_path.parent / 'data'
        data_dir.mkdir(parents=True, exist_ok=True)
        paths['dataDir'] = str(data_dir)
    if game_dir and not _is_valid_game_dir(paths.get('gameDir', '')):
        paths['gameDir'] = str(game_dir)

    if is_fresh and not cfg.get('launch'):
        hw = gpu_info if gpu_info is not None else detect_gpu_hardware()
        cfg['launch'] = recommended_vodka_launch(hw)

    cfg_path.write_text(json.dumps(cfg, indent=2), encoding='utf-8')
    return cfg_path


def _toml_literal(val):
    s = str(val)
    if "'" not in s:
        return f"'{s}'"
    escaped = s.replace('\\', '\\\\').replace('"', '\\"')
    return f'"{escaped}"'


def _configure_lmb(exe_path, game_dir, gpu_info=None):
    """Create or update LMB's lmb.toml with game_dir and setup_done = true for instant --play boot.

    Selects the hardware-recommended LMB preset ONLY when creating a brand-new lmb.toml.
    """
    toml_path = exe_path.parent / 'lmb.toml'
    if toml_path.exists():
        text = toml_path.read_text(encoding='utf-8', errors='replace')
        if '[meta]' not in text:
            header = '[meta]\nschema_version = 1\nprofile = "custom"\nconsole = "series-x"\n'
            if game_dir:
                header += f'game_dir = {_toml_literal(game_dir)}\n'
            header += 'setup_done = true\n\n'
            toml_path.write_text(header + text, encoding='utf-8')
            return toml_path

        # Update or add game_dir and setup_done inside [meta] without changing existing profile/console
        lines = text.splitlines()
        out = []
        in_meta = False
        has_game_dir = False
        has_setup_done = False
        meta_end_idx = None

        for i, line in enumerate(lines):
            stripped = line.strip()
            if stripped.startswith('[') and stripped.endswith(']'):
                if in_meta:
                    meta_end_idx = len(out)
                in_meta = (stripped.lower() == '[meta]')
            if in_meta:
                if re.match(r'^\s*game_dir\s*=', line):
                    has_game_dir = True
                    m = re.search(r'^\s*game_dir\s*=\s*[\'"]([^\'"]+)[\'"]', line)
                    cur_gd = m.group(1) if m else ''
                    if game_dir and not _is_valid_game_dir(cur_gd):
                        line = f'game_dir = {_toml_literal(game_dir)}'
                elif re.match(r'^\s*setup_done\s*=', line):
                    has_setup_done = True
                    if game_dir:
                        line = 'setup_done = true'
            out.append(line)

        if in_meta and meta_end_idx is None:
            meta_end_idx = len(out)
        insert_lines = []
        if game_dir and not has_game_dir:
            insert_lines.append(f'game_dir = {_toml_literal(game_dir)}')
        if game_dir and not has_setup_done:
            insert_lines.append('setup_done = true')
        if insert_lines and meta_end_idx is not None:
            out[meta_end_idx:meta_end_idx] = insert_lines

        toml_path.write_text('\n'.join(out) + '\n', encoding='utf-8')
        return toml_path

    # Fresh lmb.toml: apply hardware-recommended preset
    hw = gpu_info if gpu_info is not None else detect_gpu_hardware()
    profile, console = recommended_lmb_preset(hw)
    lines = [
        '[meta]',
        'schema_version = 1',
        f'profile = "{profile}"',
        f'console = "{console}"',
    ]
    if game_dir:
        lines.append(f'game_dir = {_toml_literal(game_dir)}')
        lines.append('setup_done = true')
    else:
        lines.append('setup_done = false')
    toml_path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return toml_path


def _update_job(job, **fields):
    with _JOBS_LOCK:
        job.update(fields)


def _run_install_job(hub, job, entry, install_dir_str, game_dir_str):
    staging = hub.DATA / 'staging' / f"install-{entry['id']}-{uuid.uuid4().hex[:8]}"
    staging.mkdir(parents=True, exist_ok=True)
    try:
        _update_job(job, status='running', phase='fetching', percent=3, detail=f"Checking latest {entry['name']} release…")
        repo_url, rel, mode, assets, inc_pre = _fetch_install_release(entry)
        tag = str(rel.get('tag', '') or '').strip()
        total_bytes = sum(int(a.get('size') or 0) for a in assets)

        _update_job(
            job,
            phase='downloading',
            percent=5,
            version=tag,
            totalBytes=total_bytes,
            detail=f"Downloading {entry['name']} {tag}…",
        )

        downloaded_files = []
        base_downloaded = 0
        for idx, asset in enumerate(assets):
            part_label = f'Part {idx + 1}/{len(assets)} · ' if len(assets) > 1 else ''
            dst = staging / asset['name']
            got = _download_with_progress(asset['url'], dst, job, base_downloaded, total_bytes, part_label=part_label)
            base_downloaded += got
            downloaded_files.append(dst)

        if mode == 'split_zip':
            _update_job(job, phase='joining', percent=78, detail=f'Combining {len(downloaded_files)} archive parts…')
            combined = staging / 'combined.zip'
            with open(combined, 'wb') as out:
                for part_path in downloaded_files:
                    with open(part_path, 'rb') as inp:
                        shutil.copyfileobj(inp, out, length=1024 * 1024)
            archive_path = combined
        else:
            archive_path = downloaded_files[0]

        _update_job(job, phase='extracting', percent=84, detail=f"Extracting {entry['name']}…")
        extracted_root = _safe_extract_zip(archive_path, staging / 'extracted')

        install_dir = Path(install_dir_str).resolve()
        if not _is_safe_install_parent(hub, install_dir):
            raise ValueError('Choose an install folder outside ViceHub and system directories.')
        install_dir.mkdir(parents=True, exist_ok=True)

        # Copy extracted files into install_dir
        for item in extracted_root.iterdir():
            dest = install_dir / item.name
            if item.is_dir():
                shutil.copytree(item, dest, dirs_exist_ok=True)
            else:
                shutil.copy2(item, dest)

        exe_path = _find_installed_exe(install_dir, entry['exeNames'])
        if not exe_path:
            raise ValueError(f"Installed archive did not contain {entry['exeNames'][0]}.")

        # Write release marker so launcher_updates knows this install is up to date
        marker = {
            'tag': tag,
            'releaseUrl': repo_url,
            'asset': assets[0]['name'],
            'installedAt': time.strftime('%Y-%m-%d %H:%M:%S'),
        }
        try:
            (install_dir / '.vicehub-release.json').write_text(json.dumps(marker, indent=2), encoding='utf-8')
        except OSError:
            pass

        _update_job(job, phase='configuring', percent=93, detail='Configuring for instant play…')
        game_dir = game_dir_str if _is_valid_game_dir(game_dir_str) else detect_game_dir(hub)
        if entry['id'] == 'vodka':
            _configure_vodka(exe_path, game_dir)
        elif entry['id'] == 'lmb':
            _configure_lmb(exe_path, game_dir)
        elif entry['id'] == 'amer' and game_dir:
            marker = exe_path.parent / 'game-dir.txt'
            if not marker.exists():
                marker.write_text(str(Path(game_dir).resolve()), encoding='utf-8')

        with hub.LOCK:
            # Avoid duplicate profile if user added it while download was running
            existing = next((p for p in hub.state['profiles'] if Path(str(p.get('exe', '') or '')).resolve() == exe_path.resolve()), None)
            if existing:
                p = existing
            else:
                p = hub.new_profile()
                hub.state['profiles'].append(p)
            p['name'] = entry['name']
            p['exe'] = str(exe_path)
            p['releaseUrl'] = repo_url
            p['installedVersion'] = tag
            p['includePrerelease'] = bool(inc_pre)
            p.pop('releaseStatus', None)
            p.pop('needsReleasePrompt', None)
            discovery.complete(p, create_missing=True)
            if game_dir:
                hub.state['gameDir'] = game_dir
            hub.event(f"Installed {p['name']}" + (f' ({tag})' if tag else ''))
            hub.persist()
            profile_id = p['id']

        _update_job(
            job,
            status='done',
            phase='done',
            percent=100,
            profileId=profile_id,
            exe=str(exe_path),
            installDir=str(install_dir),
            gameDirConfigured=bool(game_dir),
            detail=f"{entry['name']} {tag} is ready to play!" if game_dir else f"{entry['name']} {tag} installed. Set your GTA VI game folder to instant-boot.",
        )
    except Exception as e:
        _update_job(job, status='error', phase='error', error=str(e), detail=str(e))
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def start_install_job(hub, catalog_id, install_dir='', game_dir=''):
    """Start a background one-click install job for a supported catalog launcher."""
    cid = str(catalog_id or '').strip().lower()
    entry = CATALOG_BY_ID.get(cid)
    if not entry:
        raise ValueError('Unknown launcher.')
    if not entry.get('oneClick'):
        raise ValueError(f"One-click install is not yet available for {entry['name']}. Use + Add launcher or Find launchers.")

    with hub.LOCK:
        if is_installed(entry, hub.state.get('profiles', [])):
            raise ValueError(f"{entry['name']} is already set up in ViceHub.")

    existing_job = _active_job_for(cid)
    if existing_job:
        return existing_job

    target_dir = str(install_dir or '').strip().strip('"') or default_install_dir(hub, entry)
    if not _is_safe_install_parent(hub, target_dir):
        raise ValueError('Choose an install folder outside ViceHub and system directories.')

    gd = str(game_dir or '').strip().strip('"')
    if gd and not _is_valid_game_dir(gd):
        raise ValueError('The selected GTA VI folder does not contain game_scarlett_master.exe.')

    job_id = 'inst_' + uuid.uuid4().hex[:10]
    job = {
        'id': job_id,
        'catalogId': cid,
        'name': entry['name'],
        'status': 'starting',
        'phase': 'starting',
        'percent': 1,
        'downloadedBytes': 0,
        'totalBytes': 0,
        'version': '',
        'detail': f"Preparing {entry['name']} install…",
        'error': '',
        'profileId': '',
        'installDir': target_dir,
        'gameDirConfigured': False,
        'startedAt': time.time(),
    }
    with _JOBS_LOCK:
        _JOBS[job_id] = job

    t = threading.Thread(
        target=_run_install_job,
        args=(hub, job, entry, target_dir, gd),
        daemon=True,
    )
    t.start()
    return dict(job)


def install_job_status(hub, job_id):
    """Return current status dict for a background install job."""
    jid = str(job_id or '').strip()
    with _JOBS_LOCK:
        if jid:
            job = _JOBS.get(jid)
            if not job:
                raise ValueError('Install job not found.')
            return dict(job)
        return {'jobs': [dict(j) for j in _JOBS.values()]}
