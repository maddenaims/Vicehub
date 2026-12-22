"""Pre-launch cross-launcher session check and import (saves, settings, mods)."""
import os
import shutil
import time
import uuid
from pathlib import Path

TRANSIENT_EXTS = {'.log', '.tmp', '.bak', '.dmp', '.pdb'}
TRANSIENT_NAMES = {'desktop.ini', 'thumbs.db'}


def _is_transient(rel_path):
    name = Path(rel_path).name.lower()
    if name in TRANSIENT_NAMES or '.vicehub-' in name:
        return True
    return Path(name).suffix.lower() in TRANSIENT_EXTS


def record_launch(hub, profile):
    """Record this launcher as the most recently launched setup."""
    if not profile:
        return
    now_short = time.strftime('%Y-%m-%d %H:%M')
    profile['lastLaunch'] = now_short
    hub.state['lastLaunchedId'] = profile['id']
    hub.state['lastLaunchedAt'] = time.strftime('%Y-%m-%d %H:%M:%S')


def last_launcher(hub):
    """Return the most recently launched profile, or None if no launcher has been opened yet."""
    profiles = hub.state.get('profiles') or []
    lid = hub.state.get('lastLaunchedId')
    if lid:
        found = next((p for p in profiles if p.get('id') == lid), None)
        if found:
            return found
    # Fallback for states upgraded from earlier versions that only tracked per-profile lastLaunch.
    launched = [p for p in profiles if p.get('lastLaunch')]
    if not launched:
        return None
    return max(launched, key=lambda p: str(p.get('lastLaunch') or ''))


def _same_dir(path_a, path_b):
    if not path_a or not path_b:
        return False
    try:
        return os.path.normcase(str(Path(path_a).resolve())) == os.path.normcase(str(Path(path_b).resolve()))
    except OSError:
        return False


def _files_different(hub, path_a, path_b):
    try:
        if path_a.stat().st_size != path_b.stat().st_size:
            return True
    except OSError:
        return True
    return hub.digest(path_a) != hub.digest(path_b)


def _scan_dir(hub, folder, ignore_transient=False):
    entries = hub.files(folder)
    out = {}
    for rel, path in entries.items():
        if ignore_transient and _is_transient(rel):
            continue
        out[rel.lower()] = (rel, path)
    return out


def _compare_dirs(hub, src_root, dst_root, ignore_transient=False):
    src_map = _scan_dir(hub, src_root, ignore_transient=ignore_transient)
    dst_map = _scan_dir(hub, dst_root, ignore_transient=ignore_transient)
    added, modified, removed = [], [], []
    for key, (rel, src_path) in sorted(src_map.items()):
        if key not in dst_map:
            added.append(rel)
        else:
            _, dst_path = dst_map[key]
            if _files_different(hub, src_path, dst_path):
                modified.append(rel)
    for key, (rel, _) in sorted(dst_map.items()):
        if key not in src_map:
            removed.append(rel)
    return added, modified, removed, src_map, dst_map


def _check_saves(hub, source, target):
    src_raw = str(source.get('saves') or '').strip()
    dst_raw = str(target.get('saves') or '').strip()
    if not src_raw or not dst_raw:
        return {
            'available': False, 'sameFolder': False, 'changed': False,
            'added': 0, 'modified': 0, 'removed': 0, 'totalFiles': 0,
            'latestMission': '', 'summary': 'Save folder not configured on both launchers.',
        }
    if _same_dir(src_raw, dst_raw):
        return {
            'available': False, 'sameFolder': True, 'changed': False,
            'added': 0, 'modified': 0, 'removed': 0, 'totalFiles': 0,
            'latestMission': '', 'summary': 'Both launchers already use the same save folder.',
        }
    src_root = Path(src_raw)
    dst_root = Path(dst_raw)
    if not src_root.is_dir():
        return {
            'available': False, 'sameFolder': False, 'changed': False,
            'added': 0, 'modified': 0, 'removed': 0, 'totalFiles': 0,
            'latestMission': '', 'summary': f"{source['name']} has no saves folder yet.",
        }
    added, modified, removed, src_map, _ = _compare_dirs(hub, src_root, dst_root, ignore_transient=False)
    total = len(src_map)
    if total == 0:
        return {
            'available': False, 'sameFolder': False, 'changed': False,
            'added': 0, 'modified': 0, 'removed': 0, 'totalFiles': 0,
            'latestMission': '', 'summary': f"No save files found in {source['name']}.",
        }
    latest_mission = ''
    try:
        slots = hub.save_manager.dir_slots(src_root) or []
        if slots:
            best = max(slots, key=lambda s: s.get('stamp') or 0)
            mission = best.get('mission') or ''
            comp = best.get('completion')
            if mission:
                latest_mission = f'{mission} ({comp}%)' if comp is not None else mission
    except Exception:
        pass
    changed = bool(added or modified)
    if changed:
        parts = []
        if added:
            parts.append(f'{len(added)} new')
        if modified:
            parts.append(f'{len(modified)} updated')
        summary = ', '.join(parts) + ' save file' + ('s' if (len(added) + len(modified)) != 1 else '')
        if latest_mission:
            summary += f' · latest: {latest_mission}'
    else:
        summary = 'Save files already match.'
    return {
        'available': True, 'sameFolder': False, 'changed': changed,
        'added': len(added), 'modified': len(modified), 'removed': len(removed),
        'totalFiles': total, 'latestMission': latest_mission, 'summary': summary,
    }


def _matched_settings_pairs(source, target):
    src_by_name = {}
    for raw in source.get('settingsFiles') or []:
        p = Path(raw)
        if p.is_file():
            src_by_name.setdefault(p.name.lower(), p)
    pairs = []
    for raw in target.get('settingsFiles') or []:
        dst = Path(raw)
        if not dst.is_file():
            continue
        src = src_by_name.get(dst.name.lower())
        if not src:
            continue
        try:
            if os.path.normcase(str(src.resolve())) == os.path.normcase(str(dst.resolve())):
                continue
        except OSError:
            continue
        pairs.append((src, dst))
    return pairs


def _check_settings(hub, source, target):
    pairs = _matched_settings_pairs(source, target)
    if not pairs:
        return {
            'available': False, 'changed': False,
            'changedCount': 0, 'matchedCount': 0, 'files': [],
            'summary': 'No matching settings files between these launchers.',
        }
    changed_files = [src.name for src, dst in pairs if _files_different(hub, src, dst)]
    changed = bool(changed_files)
    if changed:
        preview = ', '.join(changed_files[:4]) + ('…' if len(changed_files) > 4 else '')
        summary = f"{len(changed_files)} changed config file{'s' if len(changed_files) != 1 else ''}: {preview}"
    else:
        summary = 'Settings files already match.'
    return {
        'available': True, 'changed': changed,
        'changedCount': len(changed_files), 'matchedCount': len(pairs),
        'files': changed_files[:10], 'summary': summary,
    }


def _loose_mods(hub, source, target, src_root, dst_root):
    # Managed files need the destination loader's routing and ownership records.
    diff = _compare_dirs(hub, src_root, dst_root, ignore_transient=True)
    protected = set()
    for pkg in hub.mod_manager.listing(hub):
        for ins in pkg['installations']:
            for profile, root in ((source,src_root),(target,dst_root)):
                if ins['profile'] != profile['id']: continue
                for rec in ins['files']:
                    path = Path(rec['target'])
                    if path.is_relative_to(root):
                        protected.add(path.relative_to(root).as_posix().lower())
    protected.update(name.lower() for name in hub.mod_manager._VICEHOOK_LOADER_FILES)
    protected.update(('vise_core.dll','vise.ini'))
    return tuple([rel for rel in group if Path(rel).as_posix().lower() not in protected]
                 for group in diff[:3]) + diff[3:]


def _check_mods(hub, source, target):
    src_raw = str(source.get('mods') or '').strip()
    dst_raw = str(target.get('mods') or '').strip()
    if not src_raw or not dst_raw:
        return {
            'available': False, 'sameFolder': False, 'changed': False,
            'added': 0, 'modified': 0, 'removed': 0,
            'addedList': [], 'modifiedList': [], 'removedList': [],
            'summary': 'Mod folder not configured on both launchers.',
        }
    if _same_dir(src_raw, dst_raw):
        return {
            'available': False, 'sameFolder': True, 'changed': False,
            'added': 0, 'modified': 0, 'removed': 0,
            'addedList': [], 'modifiedList': [], 'removedList': [],
            'summary': 'Both launchers already use the same mod folder.',
        }
    src_root = Path(src_raw)
    dst_root = Path(dst_raw)
    if not src_root.is_dir():
        return {
            'available': False, 'sameFolder': False, 'changed': False,
            'added': 0, 'modified': 0, 'removed': 0,
            'addedList': [], 'modifiedList': [], 'removedList': [],
            'summary': f"{source['name']} has no mods folder yet.",
        }
    added, modified, removed, _, _ = _loose_mods(hub, source, target, src_root, dst_root)
    changed = bool(added or modified or removed)
    if changed:
        parts = []
        if added:
            parts.append(f'+{len(added)} added')
        if modified:
            parts.append(f'{len(modified)} updated')
        if removed:
            parts.append(f'{len(removed)} only in {target["name"]}')
        summary = ', '.join(parts)
    else:
        summary = 'Mod folders already match.'
    return {
        'available': True, 'sameFolder': False, 'changed': changed,
        'added': len(added), 'modified': len(modified), 'removed': len(removed),
        'addedList': added[:8], 'modifiedList': modified[:8], 'removedList': removed[:8],
        'summary': summary,
    }


def check(hub, target_id):
    """Check whether launching `target_id` differs from the most recently used launcher."""
    target = next((p for p in (hub.state.get('profiles') or []) if p.get('id') == target_id), None)
    if not target:
        raise ValueError('Launcher not found.')
    source = last_launcher(hub)
    if not source or source['id'] == target['id']:
        return {'needsPrompt': False, 'reason': 'same_or_first'}

    saves = _check_saves(hub, source, target)
    settings = _check_settings(hub, source, target)
    mods = _check_mods(hub, source, target)
    has_changes = bool(saves['changed'] or settings['changed'] or mods['changed'])

    return {
        'needsPrompt': has_changes,
        'hasAnyChanges': has_changes,
        'fromProfile': {
            'id': source['id'],
            'name': source['name'],
            'lastLaunch': source.get('lastLaunch') or hub.state.get('lastLaunchedAt') or '',
        },
        'toProfile': {
            'id': target['id'],
            'name': target['name'],
        },
        'changes': {
            'saves': saves,
            'settings': settings,
            'mods': mods,
        },
    }


def _backup_and_remove(hub, target_file, root_dir):
    dest = hub.DATA / 'backups' / uuid.uuid4().hex / target_file.name
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(target_file, dest)
    (dest.parent / 'origin.txt').write_text(str(target_file), encoding='utf-8')
    target_file.unlink()
    parent = target_file.parent
    while parent != root_dir and parent.is_relative_to(root_dir):
        try:
            parent.rmdir()
        except OSError:
            break
        parent = parent.parent


def import_session(
    hub,
    source_id,
    target_id,
    import_saves=False,
    import_settings=False,
    import_mods=False,
    remove_extra_mods=False,
):
    """Safely import selected saves, settings, and/or mod changes from `source_id` into `target_id`."""
    profiles = hub.state.get('profiles') or []
    source = next((p for p in profiles if p.get('id') == source_id), None)
    target = next((p for p in profiles if p.get('id') == target_id), None)
    if not source or not target:
        raise ValueError('Source or target launcher not found.')
    if source['id'] == target['id']:
        return {'saves': 0, 'settings': 0, 'modsCopied': 0, 'modsRemoved': 0}

    counts = {'saves': 0, 'settings': 0, 'modsCopied': 0, 'modsRemoved': 0}

    if import_saves and source.get('saves') and target.get('saves'):
        src_root = hub.directory(source['saves'])
        dst_root = hub.directory(target['saves'], create=True)
        if not _same_dir(src_root, dst_root):
            src_files = hub.files(src_root)
            if src_files:
                if hub.files(dst_root):
                    hub.snapshot(target, f"Before import from {source['name']} · {target['name']}"[:80])
                hub.save_manager.clear_containers(dst_root, src_root)
                for rel, src_path in src_files.items():
                    dst_path = dst_root / rel
                    if not dst_path.exists() or _files_different(hub, src_path, dst_path):
                        hub.backup_copy(src_path, dst_path)
                        counts['saves'] += 1

    if import_settings:
        for src_path, dst_path in _matched_settings_pairs(source, target):
            if _files_different(hub, src_path, dst_path):
                hub.backup_copy(src_path, dst_path)
                counts['settings'] += 1

    if import_mods and source.get('mods') and target.get('mods'):
        src_root = hub.directory(source['mods'])
        dst_root = hub.directory(target['mods'], create=True)
        if not _same_dir(src_root, dst_root):
            added, modified, removed, src_map, dst_map = _loose_mods(hub, source, target, src_root, dst_root)
            for rel in added + modified:
                _, src_path = src_map[rel.lower()]
                hub.backup_copy(src_path, dst_root / rel)
                counts['modsCopied'] += 1
            if remove_extra_mods:
                for rel in removed:
                    _, dst_path = dst_map[rel.lower()]
                    if dst_path.is_file():
                        _backup_and_remove(hub, dst_path, dst_root)
                        counts['modsRemoved'] += 1

    summary_parts = []
    if counts['saves']:
        summary_parts.append(f"{counts['saves']} save file{'s' if counts['saves'] != 1 else ''}")
    if counts['settings']:
        summary_parts.append(f"{counts['settings']} settings file{'s' if counts['settings'] != 1 else ''}")
    if counts['modsCopied']:
        summary_parts.append(f"{counts['modsCopied']} mod file{'s' if counts['modsCopied'] != 1 else ''}")
    if counts['modsRemoved']:
        summary_parts.append(f"{counts['modsRemoved']} extra mod{'s' if counts['modsRemoved'] != 1 else ''} backed up & removed")
    if summary_parts:
        hub.event(f"Imported from {source['name']} into {target['name']}: {', '.join(summary_parts)}")

    return counts


def reorder_profiles(hub, order):
    """Reorder hub.state['profiles'] to match the given list of profile IDs."""
    if not isinstance(order, list):
        raise ValueError('Order must be a list of launcher IDs.')
    profiles = hub.state.get('profiles') or []
    by_id = {p['id']: p for p in profiles}
    new_list = []
    seen = set()
    for pid in order:
        if pid in by_id and pid not in seen:
            new_list.append(by_id[pid])
            seen.add(pid)
    for p in profiles:
        if p['id'] not in seen:
            new_list.append(p)
    hub.state['profiles'] = new_list
    return new_list


def detach_mod_installations(hub, profile_id):
    """Remove Mod Library installation records pointing to `profile_id` without deleting hub packages."""
    try:
        mm = hub.mod_manager
        for pkg in mm.listing(hub):
            if any(i.get('profile') == profile_id for i in pkg.get('installations') or []):
                root, data = mm.package(hub, pkg['id'])
                data['installations'] = [i for i in (data.get('installations') or []) if i.get('profile') != profile_id]
                mm.save(root, data)
    except Exception:
        pass


_PROTECTED_NAMES = {
    'desktop', 'documents', 'downloads', 'pictures', 'videos', 'music',
    'program files', 'program files (x86)', 'windows', 'users', 'programdata',
    'appdata', 'games',
}


def _is_safe_delete_target(hub, folder, other_profiles):
    try:
        if not folder or not folder.is_dir() or folder.is_symlink() or folder.is_junction():
            return False
        resolved = folder.resolve()
    except OSError:
        return False

    if resolved == resolved.parent:
        return False
    protected = [hub.HOME.resolve(), hub.ROOT.resolve(), hub.DATA.resolve()]
    try:
        home_dir = Path.home().resolve()
        protected.append(home_dir)
    except OSError:
        home_dir = None

    for prot in protected:
        if resolved == prot or prot.is_relative_to(resolved):
            return False

    if resolved.name.lower() in _PROTECTED_NAMES:
        if resolved.parent == resolved.parent.parent or (home_dir and resolved.parent == home_dir):
            return False

    for other in other_profiles:
        for key in ('exe', 'saves', 'mods'):
            raw = str(other.get(key) or '').strip()
            if not raw:
                continue
            try:
                op = Path(raw).resolve()
                if op == resolved or op.is_relative_to(resolved) or resolved.is_relative_to(op):
                    return False
            except OSError:
                continue
    return True


def _send_to_recycle_bin(folder):
    import subprocess
    env = dict(os.environ, VH_DEL_PATH=str(folder))
    script = (
        "Add-Type -AssemblyName Microsoft.VisualBasic; "
        "[Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory("
        "$env:VH_DEL_PATH, "
        "[Microsoft.VisualBasic.FileIO.UIOption]::OnlyErrorDialogs, "
        "[Microsoft.VisualBasic.FileIO.RecycleOption]::SendToRecycleBin)"
    )
    shell = str(Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32/WindowsPowerShell/v1.0/powershell.exe')
    res = subprocess.run(
        [shell, '-NoProfile', '-Command', script],
        capture_output=True, text=True, encoding='utf-8', errors='replace',
        env=env, creationflags=0x08000000,
    )
    if res.returncode != 0:
        err = (res.stderr or res.stdout or '').strip()
        raise ValueError(f'Could not move {folder.name} to Recycle Bin: {err or "access denied (close the game first)."}')


def _recycle_or_archive(hub, target):
    try:
        _send_to_recycle_bin(target)
    except (ValueError, OSError) as exc:
        if not target.exists():
            return
        # Keep the directory intact. A rename cannot silently copy across volumes
        # or permanently erase files when the Windows shell is unavailable.
        recovery = hub.DATA / 'removed-launchers'
        try:
            recovery.mkdir(exist_ok=True)
            if recovery.is_symlink() or recovery.is_junction() or target.is_symlink() or target.is_junction():
                raise ValueError('Cannot move a linked folder into recovery.')
            dest = recovery / (target.name + '-' + time.strftime('%Y%m%d-%H%M%S') + '-' + uuid.uuid4().hex[:8])
            target.rename(dest)
        except OSError as error:
            raise ValueError(f'Windows could not recycle or move {target}. Close the game and launcher, then retry. {error}') from exc
        return str(dest)
    if target.exists():
        raise ValueError(f'Windows did not remove {target}. Close the game and launcher, then retry.')


def delete_launcher_files(hub, profile, use_recycle_bin=True, recovery_paths=None):
    """Safely delete a launcher's local folder (and separate saves/mods folders if dedicated)."""
    other_profiles = [p for p in (hub.state.get('profiles') or []) if p.get('id') != profile.get('id')]
    candidates = []
    exe_raw = str(profile.get('exe') or '').strip()
    if exe_raw:
        candidates.append(Path(exe_raw).parent)
    for key in ('saves', 'mods'):
        raw = str(profile.get(key) or '').strip()
        if raw:
            candidates.append(Path(raw))

    unique = []
    for c in candidates:
        try:
            if c.is_symlink() or c.is_junction():
                raise ValueError(f'Cannot delete a linked launcher folder: {c}')
            r = c.resolve()
        except OSError:
            continue
        if any(r == u or r.is_relative_to(u) for u in unique):
            continue
        unique = [u for u in unique if not u.is_relative_to(r)]
        unique.append(r)

    deleted = []
    for target in unique:
        if not _is_safe_delete_target(hub, target, other_profiles):
            continue
        if os.name == 'nt' and use_recycle_bin:
            archived = _recycle_or_archive(hub, target)
            if archived:
                hub.event('Recycle Bin unavailable. Kept launcher files in ' + archived)
                if recovery_paths is not None:
                    recovery_paths.append(archived)
        else:
            shutil.rmtree(target)
        deleted.append(str(target))

    if not deleted and unique:
        raise ValueError('Launcher files were kept because the folder looks shared or protected.')
    return deleted

