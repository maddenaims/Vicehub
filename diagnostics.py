"""Diagnostics, Automatic Crash Drawer, Launch in Safe Mode (No Mods), and System Health Check (Doctor)."""
import json, os, platform, re, shutil, subprocess, sys, time
from pathlib import Path
import mod_manager
import mod_profiles
import settings_manager

_CRASH_KEYWORDS = re.compile(r'(fatal|crash|exception|access violation|segfault|unhandled|abort|panic|error\b|failed to load|0xc000)', re.I)
_SAFE_MODE_EXTS = {'.asi', '.luau', '.lua', '.vmod'}
_SAFE_MODE_ROOT_FILES = ('vise_core.dll', 'vise.ini')
_SAFE_MODE_MODS_FILES = ('vicehook.dll', 'vicelua.asi', 'viceluau.asi', 'vicemenu.asi', 'vicejs.asi', 'vicemodsdk.asi')
_LOG_PATTERNS = ('larp*.log', 'vodka*.log', 'vicehook*.log', 'vise*.log', 'crash*.txt', 'crash*.log', '*.log')


def _safemode_dir(h):
    d = h.DATA / 'safemode'
    d.mkdir(parents=True, exist_ok=True)
    return d


def _last_crash_path(h):
    return h.DATA / 'last-crash.json'


# ------------------------------------------------------------------ Safe Mode (No Mods)

def safe_mode_status(h):
    root = _safemode_dir(h)
    out = []
    for sub in root.iterdir():
        mf = sub / 'manifest.json'
        if not sub.is_dir() or not mf.is_file():
            continue
        try:
            data = json.loads(mf.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        out.append(dict(
            profile=data.get('profile', sub.name),
            launcher=data.get('launcher', 'Launcher'),
            count=len(data.get('files', [])),
            enteredAt=data.get('enteredAt', ''),
        ))
    return out


def enter_safe_mode(h, profile_id):
    """Temporarily stash active mod loaders, ASI plugins, and scripts so the launcher boots clean."""
    p = next((x for x in h.state.get('profiles', []) if x['id'] == profile_id), None)
    if not p:
        raise ValueError('Launcher not found.')
    stage = _safemode_dir(h) / p['id']
    mf = stage / 'manifest.json'
    if mf.is_file():
        # Already in Safe Mode; do not overwrite the original manifest!
        data = json.loads(mf.read_text(encoding='utf-8'))
        return dict(profile=p['id'], launcher=p['name'], count=len(data.get('files', [])), alreadyActive=True)

    exe = Path(p['exe']) if p.get('exe') else None
    root = exe.parent if exe else None
    mods_dir = Path(p['mods']) if p.get('mods') else (root / 'mods' if root else None)

    targets = []
    seen = set()

    def add_file(fp):
        if not fp or not fp.is_file() or fp.is_symlink():
            return
        key = str(fp.resolve()).casefold()
        if key in seen:
            return
        seen.add(key)
        targets.append(fp)

    # 1. Mods folder: .asi/.luau/.lua/.vmod + ViceHook loader DLLs
    if mods_dir and mods_dir.is_dir() and not mods_dir.is_symlink():
        for item in mods_dir.iterdir():
            if item.is_file() and (item.suffix.lower() in _SAFE_MODE_EXTS or item.name.lower() in _SAFE_MODE_MODS_FILES):
                add_file(item)
        # Also scripts/ subfolder inside mods/
        scripts_sub = mods_dir / 'scripts'
        if scripts_sub.is_dir() and not scripts_sub.is_symlink():
            for fp in scripts_sub.rglob('*'):
                if fp.is_file() and fp.suffix.lower() in _SAFE_MODE_EXTS:
                    add_file(fp)

    # 2. VISE files + plugins/ + scripts/, beside the launcher and beside the runner (Larp keeps them in bin\)
    runner = mod_manager.runner_bin_dir(p) if root else None
    for folder in (root, runner):
        if not (folder and folder.is_dir() and not folder.is_symlink()):
            continue
        has_vise = bool(mod_manager._find_file_ci(folder, 'vise_core.dll'))
        for fn in _SAFE_MODE_ROOT_FILES:
            add_file(mod_manager._find_file_ci(folder, fn))
        if has_vise:
            add_file(mod_manager._find_file_ci(folder, 'xinput1_4.dll'))
        for sub_name in ('plugins', 'scripts'):
            sdir = folder / sub_name
            if sdir.is_dir() and not sdir.is_symlink():
                for fp in sdir.rglob('*'):
                    if fp.is_file() and fp.suffix.lower() in _SAFE_MODE_EXTS:
                        add_file(fp)

    # 3. Code the hub installed anywhere else (for example mods\homestead.dll, which the launcher loads itself)
    for pkg in mod_manager.listing(h):
        for ins in pkg.get('installations', []):
            if ins.get('profile') != p['id']:
                continue
            for item in ins.get('files', []):
                fp = Path(item['target'])
                if fp.suffix.lower() in _SAFE_MODE_EXTS | {'.dll'} and not fp.name.lower().startswith(('sdl', 'msvcp', 'vcruntime')):
                    add_file(fp)

    files_dir = stage / 'files'
    files_dir.mkdir(parents=True, exist_ok=True)
    moved = []
    try:
        for i, fp in enumerate(targets):
            dest = files_dir / f'{i}_{fp.name}'
            shutil.move(str(fp), str(dest))
            moved.append(dict(origin=str(fp), stashed=str(dest), name=fp.name))
        manifest = dict(
            profile=p['id'],
            launcher=p['name'],
            enteredAt=h.time.strftime('%Y-%m-%d %H:%M:%S'),
            files=moved,
        )
        tmp = mf.with_suffix('.json.tmp')
        tmp.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
        tmp.replace(mf)
    except Exception:
        # Roll back partial moves on error
        for rec in reversed(moved):
            st = Path(rec['stashed'])
            if st.is_file():
                Path(rec['origin']).parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(st), rec['origin'])
        shutil.rmtree(stage, ignore_errors=True)
        raise

    h.event(f"Entered Safe Mode for {p['name']} (temporarily stashed {len(moved)} mod file{'s' if len(moved) != 1 else ''})")
    return dict(profile=p['id'], launcher=p['name'], count=len(moved), alreadyActive=False)


def restore_safe_mode(h, profile_id=''):
    """Restore files stashed by Safe Mode back to their original locations."""
    root = _safemode_dir(h)
    targets = [root / profile_id] if profile_id else [d for d in root.iterdir() if d.is_dir()]
    restored_profiles = []
    total_files = 0
    for stage in targets:
        mf = stage / 'manifest.json'
        if not mf.is_file():
            continue
        try:
            data = json.loads(mf.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        count = 0
        for rec in data.get('files', []):
            st = Path(rec['stashed'])
            orig = Path(rec['origin'])
            if st.is_file():
                orig.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(st), str(orig))
                count += 1
        shutil.rmtree(stage, ignore_errors=True)
        total_files += count
        restored_profiles.append(data.get('launcher', stage.name))
        h.event(f"Restored {count} mod file{'s' if count != 1 else ''} after Safe Mode in {data.get('launcher', stage.name)}")
    return dict(restored=restored_profiles, count=total_files)


# ------------------------------------------------------------------ Automatic Crash Drawer & Log Collector

def _collect_log_tails(profile, max_lines=60):
    exe = Path(profile['exe']) if profile.get('exe') else None
    root = exe.parent if exe else None
    mods = Path(profile['mods']) if profile.get('mods') else (root / 'mods' if root else None)

    candidates = []
    seen = set()
    for folder in filter(None, [root, mods, (root / 'logs' if root else None), (root / 'plugins' if root else None)]):
        if not folder.is_dir() or folder.is_symlink():
            continue
        for pat in _LOG_PATTERNS:
            for fp in folder.glob(pat):
                if not fp.is_file() or fp.is_symlink():
                    continue
                key = str(fp.resolve()).casefold()
                if key in seen:
                    continue
                seen.add(key)
                try:
                    st = fp.stat()
                    candidates.append((st.st_mtime, st.st_size, fp))
                except OSError:
                    continue

    candidates.sort(key=lambda x: x[0], reverse=True)
    logs = []
    highlights = []
    for mtime, size, fp in candidates[:5]:
        try:
            # Read up to last 64 KB
            with fp.open('rb') as f:
                if size > 65536:
                    f.seek(size - 65536)
                raw = f.read().decode('utf-8', errors='replace')
            lines = raw.splitlines()[-max_lines:]
            hits = [ln.strip() for ln in lines if _CRASH_KEYWORDS.search(ln)][:8]
            for hline in hits:
                highlights.append(f'{fp.name}: {hline}')
            logs.append(dict(
                name=fp.name,
                path=str(fp),
                modified=time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(mtime)),
                size=size,
                tail='\n'.join(lines),
                errorCount=len(hits),
            ))
        except OSError:
            continue

    dumps = []
    for folder in filter(None, [root, mods, (root / 'crashes' if root else None)]):
        if not folder.is_dir():
            continue
        for fp in folder.glob('*.dmp'):
            try:
                st = fp.stat()
                dumps.append(dict(name=fp.name, path=str(fp), modified=time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(st.st_mtime)), size=st.st_size))
            except OSError:
                continue
    dumps.sort(key=lambda x: x['modified'], reverse=True)
    return logs, dumps[:5], highlights[:12]


def _windows_crash_events(exe_name=''):
    if os.name != 'nt':
        return []
    ps = (
        "$since=(Get-Date).AddHours(-24);"
        "Get-WinEvent -FilterHashtable @{LogName='Application';Level=2;Id=1000,1001;StartTime=$since} -MaxEvents 12 -ErrorAction SilentlyContinue "
        "| ForEach-Object { [PSCustomObject]@{ Time=$_.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss'); Id=$_.Id; Provider=$_.ProviderName; Message=($_.Message -replace '\\r\\n',' ' | Select-Object -First 1) } } "
        "| ConvertTo-Json -Compress"
    )
    try:
        cp = subprocess.run(
            ['powershell', '-NoProfile', '-NonInteractive', '-Command', ps],
            capture_output=True, text=True, timeout=4, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
        )
        if cp.returncode != 0 or not cp.stdout.strip():
            return []
        raw = json.loads(cp.stdout.strip())
        items = raw if isinstance(raw, list) else [raw]
        wanted = ('larp', 'vodka', 'americas', 'vicehook', 'vise', 'gta', 'sixm', 'fastermp')
        if exe_name:
            wanted = (Path(exe_name).stem.lower(),) + wanted
        out = []
        for it in items:
            msg = str(it.get('Message') or '')
            if any(w in msg.lower() for w in wanted):
                out.append(dict(
                    time=str(it.get('Time') or ''),
                    id=it.get('Id'),
                    provider=str(it.get('Provider') or ''),
                    message=msg[:600],
                ))
        return out[:5]
    except Exception:
        return []


def inspect_crash(h, profile_id='', duration_sec=None, quick_exit=False, save_report=False):
    """Collect logs, dumps, Event Viewer crash entries, and build a copyable diagnostic report."""
    profiles = h.state.get('profiles', [])
    p = next((x for x in profiles if x['id'] == profile_id), None)
    if not p:
        last_id = h.state.get('lastLaunchedId', '')
        p = next((x for x in profiles if x['id'] == last_id), None) or (profiles[0] if profiles else None)
    if not p:
        return dict(available=False, message='No launchers configured yet.')

    fw = mod_manager.detect_framework(p)
    installed_mods = [m['name'] for m in mod_manager.listing(h) if any(i['profile'] == p['id'] for i in m.get('installations', []))]
    logs, dumps, highlights = _collect_log_tails(p)
    win_events = _windows_crash_events(Path(p['exe']).name if p.get('exe') else '')
    version = ''
    vfile = h.HOME / 'VERSION'
    if vfile.is_file():
        version = vfile.read_text(encoding='utf-8').strip()

    lines = [
        f'=== Vicehub Diagnostic Report (v{version or "?"}) ===',
        f'Generated: {h.time.strftime("%Y-%m-%d %H:%M:%S")}',
        f'OS: {platform.platform()} | Python: {platform.python_version()}',
        f'Launcher: {p["name"]} ({p.get("exe", "")})',
        f'Framework: {fw["label"]} — {fw.get("detail", "")}',
        f'Installed Hub Mods ({len(installed_mods)}): {", ".join(installed_mods) or "None"}',
    ]
    if duration_sec is not None:
        lines.append(f'Last Session Duration: {round(duration_sec, 1)}s' + (' (quick exit detected)' if quick_exit else ''))
    if highlights:
        lines.append('\n--- Highlighted Log Errors ---')
        lines.extend(highlights)
    if win_events:
        lines.append('\n--- Windows Application Error Events (last 24h) ---')
        for ev in win_events:
            lines.append(f'[{ev["time"]}] Event {ev["id"]} ({ev["provider"]}): {ev["message"]}')
    if dumps:
        lines.append('\n--- Crash Dumps ---')
        for d in dumps:
            lines.append(f'{d["modified"]} · {d["name"]} ({d["size"]} bytes)')
    for lg in logs[:2]:
        lines.append(f'\n--- Tail of {lg["name"]} ({lg["modified"]}) ---')
        lines.append(lg['tail'])

    report = dict(
        available=True,
        profile=p['id'],
        launcher=p['name'],
        framework=fw['label'],
        installedMods=installed_mods,
        quickExit=bool(quick_exit),
        durationSec=round(duration_sec, 1) if duration_sec is not None else None,
        capturedAt=h.time.strftime('%Y-%m-%d %H:%M:%S'),
        highlights=highlights,
        logs=logs,
        dumps=dumps,
        windowsEvents=win_events,
        reportText='\n'.join(lines),
        unseen=bool(save_report and (quick_exit or highlights or dumps or win_events)),
    )
    if save_report:
        path = _last_crash_path(h)
        tmp = path.with_suffix('.json.tmp')
        tmp.write_text(json.dumps(report, indent=2), encoding='utf-8')
        tmp.replace(path)
    return report


def last_crash_summary(h):
    path = _last_crash_path(h)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def dismiss_crash(h):
    path = _last_crash_path(h)
    if not path.is_file():
        return
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        data['unseen'] = False
        path.write_text(json.dumps(data, indent=2), encoding='utf-8')
    except (OSError, ValueError):
        pass


# ------------------------------------------------------------------ System Health Check ("Doctor")

def run_doctor(h):
    """Run read-only environment, launcher, config, conflict, and disk-space checks."""
    checks = []

    # 1. Python & Desktop runtime
    checks.append(dict(
        id='python',
        category='Runtime',
        title='Python Runtime',
        status='ok',
        detail=f'Python {platform.python_version()} ({sys.executable})',
    ))

    # 2. FFmpeg check
    ffmpeg_path = shutil.which('ffmpeg')
    checks.append(dict(
        id='ffmpeg',
        category='Tools',
        title='FFmpeg (Clip Export & Timeline)',
        status='ok' if ffmpeg_path else 'warn',
        detail=f'Found at {ffmpeg_path}' if ffmpeg_path else 'Not found on PATH — needed for timeline clip exports (winget install Gyan.FFmpeg).',
    ))

    # 3. Safe Mode check
    sm = safe_mode_status(h)
    if sm:
        checks.append(dict(
            id='safemode',
            category='Mods',
            title='Safe Mode Active',
            status='warn',
            detail=f"{len(sm)} launcher(s) currently have mods stashed in Safe Mode: {', '.join(x['launcher'] for x in sm)}.",
            fixAction='diag-safemode-restore',
            fixLabel='Restore all mods',
        ))

    # 4. Per-launcher checks
    profiles = h.state.get('profiles', [])
    if not profiles:
        checks.append(dict(
            id='no-profiles',
            category='Launchers',
            title='Configured Launchers',
            status='warn',
            detail='No launchers added yet. Click Find launchers or + Add launcher on Home.',
        ))

    checked_drives = set()
    for p in profiles:
        pid = p['id']
        pname = p['name']
        exe = Path(p['exe']) if p.get('exe') else None
        if not exe or not exe.is_file():
            checks.append(dict(
                id=f'exe-{pid}',
                category='Launchers',
                title=f'{pname} — Executable',
                status='error',
                detail=f'Executable not found: {p.get("exe") or "(not set)"}',
            ))
            continue

        # Framework check
        fw = mod_manager.detect_framework(p)
        if fw['framework'] == 'conflict':
            checks.append(dict(
                id=f'fw-{pid}',
                category='Mods',
                title=f'{pname} — Framework Conflict',
                status='error',
                detail=fw['detail'],
                fixAction='mod-fix-conflict',
                fixArgs={'profile': pid},
                fixLabel='Fix conflict',
            ))
        else:
            checks.append(dict(
                id=f'fw-{pid}',
                category='Mods',
                title=f'{pname} — Mod Framework',
                status='ok',
                detail=f"{fw['label']} · {fw['detail']}",
            ))

        # Config file syntax check
        bad_configs = []
        for raw in p.get('settingsFiles', []):
            cf = Path(raw)
            if not cf.is_file():
                continue
            try:
                settings_manager.validate(cf, cf.read_text(encoding='utf-8-sig'))
            except Exception as exc:
                bad_configs.append(f'{cf.name}: {exc}')
        if bad_configs:
            checks.append(dict(
                id=f'cfg-{pid}',
                category='Settings',
                title=f'{pname} — Config Syntax Error',
                status='error',
                detail='; '.join(bad_configs),
            ))
        else:
            checks.append(dict(
                id=f'cfg-{pid}',
                category='Settings',
                title=f'{pname} — Config Files',
                status='ok',
                detail='All detected launcher config files parsed cleanly.',
            ))

        # Disk space check per unique drive
        drive_key = str(exe.anchor or exe.parent).upper()
        if drive_key not in checked_drives:
            checked_drives.add(drive_key)
            try:
                usage = shutil.disk_usage(exe.parent)
                free_gb = usage.free / (1024 ** 3)
                status = 'error' if free_gb < 3 else ('warn' if free_gb < 15 else 'ok')
                checks.append(dict(
                    id=f'disk-{drive_key}',
                    category='Storage',
                    title=f'Drive {drive_key} Free Space',
                    status=status,
                    detail=f'{free_gb:.1f} GB free' + (' — low space may cause launcher updates or recordings to fail.' if status != 'ok' else ''),
                ))
            except OSError:
                pass

    # 5. Active file-level mod conflicts
    conflicts = [c for c in mod_profiles.scan_conflicts(h) if c['severity'] == 'active']
    if conflicts:
        checks.append(dict(
            id='file-conflicts',
            category='Mods',
            title='Active Mod File Overrides',
            status='warn',
            detail=f'{len(conflicts)} file(s) are claimed by multiple installed mods. Review winners in Mod Library → File-Level Conflict Inspector.',
        ))

    # 6. Running / leftover game process
    if hasattr(h, 'save_manager'):
        rg = h.save_manager.running_game()
        if rg.get('running'):
            checks.append(dict(
                id='running-game',
                category='Runtime',
                title='Active Game Process',
                status='warn',
                detail=f"{rg.get('process') or 'Game'} (PID {rg.get('pid')}) is currently running. Close it before updating launchers or switching mod loadouts.",
            ))

    # 7. Shader cache & Hub storage summary checks
    try:
        sc = scan_shader_caches(h)
        sc_mb = sc['totalBytes'] / (1024 * 1024)
        checks.append(dict(
            id='shader-caches',
            category='Storage',
            title='GPU & Launcher Shader Caches',
            status='warn' if sc_mb >= 1024 else 'ok',
            detail=f"{sc['totalFiles']} file(s) across {sum(1 for b in sc['buckets'] if b['exists'])} cache location(s) ({sc_mb:.1f} MB)." + (' Clearing stale caches can fix stutter or shader heap errors after runner updates.' if sc_mb >= 1024 else ''),
        ))
    except Exception:
        pass

    try:
        st = storage_breakdown(h)
        cleanable_mb = sum(b['bytes'] for b in st['buckets'] if b['cleanable']) / (1024 * 1024)
        if cleanable_mb >= 500:
            checks.append(dict(
                id='hub-storage',
                category='Storage',
                title='Vicehub Cleanable Storage',
                status='warn',
                detail=f"{cleanable_mb:.1f} MB in backups, rollbacks, staging, and thumbnail caches can be safely cleaned below.",
            ))
    except Exception:
        pass

    errors = sum(1 for c in checks if c['status'] == 'error')
    warnings = sum(1 for c in checks if c['status'] == 'warn')
    passed = sum(1 for c in checks if c['status'] == 'ok')
    return dict(
        checkedAt=h.time.strftime('%Y-%m-%d %H:%M:%S'),
        passed=passed,
        warnings=warnings,
        errors=errors,
        checks=checks,
    )


# ------------------------------------------------------------------ Shader Cache Cleaner & Storage Manager

def _dir_stats(path):
    p = Path(path)
    if not p.is_dir() or p.is_symlink() or p.is_junction():
        return 0, 0
    files = 0
    total = 0
    try:
        for root, dirs, fnames in os.walk(p, followlinks=False):
            # Skip symlinked subdirectories
            dirs[:] = [d for d in dirs if not (Path(root) / d).is_symlink()]
            for fn in fnames:
                fp = Path(root) / fn
                try:
                    if not fp.is_symlink():
                        total += fp.stat().st_size
                        files += 1
                except OSError:
                    pass
    except OSError:
        pass
    return files, total


def _clear_dir_contents(path):
    p = Path(path)
    if not p.is_dir() or p.is_symlink() or p.is_junction():
        return 0, 0, 0
    removed = 0
    freed = 0
    skipped_locked = 0
    for child in list(p.iterdir()):
        try:
            if child.is_symlink() or child.is_junction():
                continue
            if child.is_file():
                sz = child.stat().st_size
                child.unlink()
                removed += 1
                freed += sz
            elif child.is_dir():
                c_files, c_bytes = _dir_stats(child)
                shutil.rmtree(child)
                removed += c_files
                freed += c_bytes
        except OSError:
            skipped_locked += 1
    return removed, freed, skipped_locked


def scan_shader_caches(h):
    """Scan NVIDIA, DirectX, AMD, and per-launcher shader cache directories."""
    import launcher_updates
    local_app = Path(os.environ.get('LOCALAPPDATA') or (Path.home() / 'AppData' / 'Local'))
    roam_app = Path(os.environ.get('APPDATA') or (Path.home() / 'AppData' / 'Roaming'))

    candidates = [
        dict(
            id='nvidia-dx',
            label='NVIDIA DXCache & GLCache',
            category='GPU Driver',
            paths=[
                local_app / 'NVIDIA' / 'DXCache',
                local_app / 'NVIDIA' / 'GLCache',
                local_app / 'NVIDIA Corporation' / 'NV_Cache',
                roam_app / 'NVIDIA' / 'ComputeCache',
            ],
        ),
        dict(
            id='directx-d3d',
            label='Windows DirectX Shader Cache (D3DSCache)',
            category='Windows DirectX',
            paths=[local_app / 'D3DSCache'],
        ),
        dict(
            id='amd-cache',
            label='AMD Shader Cache (DxCache / GLCache)',
            category='GPU Driver',
            paths=[local_app / 'AMD' / 'DxCache', local_app / 'AMD' / 'GLCache'],
        ),
    ]

    for p in h.state.get('profiles', []):
        dirs = launcher_updates.shader_cache_dirs(h, p)
        if dirs:
            candidates.append(dict(
                id='launcher-' + p['id'],
                label=f"{p['name']} Shader Cache",
                category='Launcher',
                paths=dirs,
            ))

    buckets = []
    total_files = 0
    total_bytes = 0
    for c in candidates:
        existing = [d for d in c['paths'] if d.is_dir() and not d.is_symlink() and not d.is_junction()]
        files = 0
        size = 0
        for d in existing:
            f, b = _dir_stats(d)
            files += f
            size += b
        if c['id'] == 'amd-cache' and not existing:
            continue
        buckets.append(dict(
            id=c['id'],
            label=c['label'],
            category=c['category'],
            paths=[str(d) for d in existing],
            exists=bool(existing),
            files=files,
            bytes=size,
        ))
        total_files += files
        total_bytes += size

    return dict(buckets=buckets, totalFiles=total_files, totalBytes=total_bytes)


def clear_shader_caches(h, target_ids=None):
    """Safely clear selected (or all) GPU and launcher shader caches."""
    if hasattr(h, 'save_manager'):
        rg = h.save_manager.running_game()
        if rg.get('running'):
            raise ValueError(f"{rg.get('process') or 'Game'} is currently running. Close the game first before clearing shader caches.")

    scan = scan_shader_caches(h)
    want = set(target_ids) if target_ids else {b['id'] for b in scan['buckets'] if b['exists']}
    removed_files = 0
    freed_bytes = 0
    skipped_locked = 0
    cleared = []
    for b in scan['buckets']:
        if b['id'] not in want or not b['exists']:
            continue
        b_rem = b_freed = b_lock = 0
        for raw in b['paths']:
            r, f, l = _clear_dir_contents(Path(raw))
            b_rem += r
            b_freed += f
            b_lock += l
        removed_files += b_rem
        freed_bytes += b_freed
        skipped_locked += b_lock
        cleared.append(dict(id=b['id'], label=b['label'], files=b_rem, bytes=b_freed, skippedLocked=b_lock))

    mb = freed_bytes / (1024 * 1024)
    msg = (
        f"Cleared {removed_files} shader cache file(s) ({mb:.1f} MB)"
        + (f" ({skipped_locked} in-use OS file(s) skipped)" if skipped_locked else '')
        if removed_files
        else ('Shader caches are already empty.' if not skipped_locked else f'All remaining shader files ({skipped_locked}) are currently locked by Windows/GPU driver.')
    )
    h.event('Shader Cache Cleaner: ' + msg)
    return dict(ok=True, removedFiles=removed_files, freedBytes=freed_bytes, skippedLocked=skipped_locked, cleared=cleared, message=msg)


def storage_breakdown(h):
    """Calculate disk usage across Vicehub data folders and configured recordings folder."""
    recs_dir = None
    try:
        rcfg = h.DATA / 'recordings-config.json'
        if rcfg.is_file():
            rd = json.loads(rcfg.read_text(encoding='utf-8')).get('folder') or ''
            if rd and Path(rd).is_dir():
                recs_dir = Path(rd)
    except Exception:
        pass

    specs = [
        dict(id='backups', label='File Replacement Backups', path=h.DATA / 'backups', cleanable=True, cleanNote='Removes old overwritten mod/settings backups from data/backups.'),
        dict(id='launcher_rollbacks', label='Launcher Update Rollbacks', path=h.DATA / 'launcher-rollbacks', cleanable=True, cleanNote='Removes saved pre-update launcher rollback snapshots.'),
        dict(id='staging', label='Staging & Update Cache', path=h.DATA / 'staging', cleanable=True, cleanNote='Removes temporary downloads and cached update preview ZIPs.'),
        dict(id='thumbs', label='Recording Thumbnails & Filmstrips', path=h.DATA / 'thumbs', cleanable=True, cleanNote='Safe to clear — thumbnails regenerate automatically when viewed.'),
        dict(id='hub_backups', label='Hub Backup ZIPs', path=h.DATA / 'hub-backups', cleanable=False, cleanNote='Manage individual ZIPs in the Backup & Desktop tab.'),
        dict(id='mods', label='Mod Library Packages', path=h.DATA / 'packages', cleanable=False, cleanNote='Managed in the Mod Library tab.'),
        dict(id='saves', label='Save Vault & History', path=h.DATA / 'saves', cleanable=False, cleanNote='Managed in the Saves tab.'),
    ]
    if recs_dir:
        specs.append(dict(id='recordings', label='OBS Recordings Folder', path=recs_dir, cleanable=False, cleanNote='Gameplay recordings (read-only breakdown).'))

    buckets = []
    total_bytes = 0
    for s in specs:
        files, size = _dir_stats(s['path'])
        buckets.append(dict(
            id=s['id'],
            label=s['label'],
            path=str(s['path']),
            files=files,
            bytes=size,
            cleanable=s['cleanable'],
            cleanNote=s['cleanNote'],
        ))
        total_bytes += size
    return dict(totalBytes=total_bytes, buckets=buckets)


def clean_storage(h, bucket_id):
    """Safely clean one of Vicehub's cleanable storage buckets."""
    allowed = {
        'backups': ('File Replacement Backups', h.DATA / 'backups'),
        'launcher_rollbacks': ('Launcher Update Rollbacks', h.DATA / 'launcher-rollbacks'),
        'staging': ('Staging & Update Cache', h.DATA / 'staging'),
        'thumbs': ('Recording Thumbnails & Filmstrips', h.DATA / 'thumbs'),
    }
    if bucket_id not in allowed:
        raise ValueError('This storage bucket cannot be auto-cleaned.')
    label, target = allowed[bucket_id]
    if not target.is_dir():
        return dict(ok=True, bucket=bucket_id, files=0, bytes=0, message=f'{label} is already empty.')
    removed, freed, skipped = _clear_dir_contents(target)
    mb = freed / (1024 * 1024)
    msg = f'Cleaned {label}: removed {removed} file(s) ({mb:.1f} MB).'
    h.event('Storage Manager: ' + msg)
    return dict(ok=True, bucket=bucket_id, files=removed, bytes=freed, skipped=skipped, message=msg)


def storage_overview(h):
    return dict(shaderCaches=scan_shader_caches(h), storage=storage_breakdown(h))


def action(h, name, args):
    if name == 'diag-safemode-enter':
        return enter_safe_mode(h, args['profile'])
    if name == 'diag-safemode-restore':
        return restore_safe_mode(h, args.get('profile', ''))
    if name == 'diag-crash-dismiss':
        dismiss_crash(h)
        return {'ok': True}
    if name == 'diag-clear-shaders':
        return clear_shader_caches(h, args.get('targets'))
    if name == 'diag-clean-storage':
        return clean_storage(h, args.get('bucket', ''))
    raise ValueError('Unknown diagnostics action.')
