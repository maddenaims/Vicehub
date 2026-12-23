"""Game saves per launcher: lists each launcher's save slots with mission and
completion percentage, imports single slots into the hub's save vault, and
renames or deletes vault entries.

Save layout (shared by every runtime here):
    <saves>/<user>/<service>/SARC0001~<hash>/v<N>/{0,1,manifest}
The runtime loads the highest complete v<N>. Blob `0` starts with an `ASAV`
header: UTF-16 mission name at 0x28 and the completion percentage as a
little-endian float at 0x158."""
import hashlib, io, json, math, os, re, shutil, struct, subprocess, threading, time, uuid, zipfile
from pathlib import Path

SLOT = re.compile(r'^SARC(\d{4})~[0-9A-Fa-f]{1,32}$')
CONTAINER = re.compile(r'^(SARC\d{4}|Player|SettingsProfileSettings)~[0-9A-Fa-f]{1,32}$')
VERSION = re.compile(r'^v([1-9]\d{0,8})$')
GUID = re.compile(r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$')
DEFAULT_HOME = ('0009000000000001', '00000000-0000-0000-0000-00007952987a')
HEADER = 0x180
MAX_DEPTH = 6
MAX_SOURCES = 60
_cache = {}


def parse_header(raw):
    """Mission, completion % and autosave flag from the start of blob `0`."""
    if len(raw) < 0x15c or raw[:4] != b'ASAV':
        return None
    mission = raw[0x28:0x128].decode('utf-16-le', 'replace').split('\0')[0].strip()
    pct = struct.unpack_from('<f', raw, 0x158)[0]
    if not math.isfinite(pct) or pct < 0 or pct > 100.5:
        pct = None
    autosave = mission.startswith('(Autosave)')
    if autosave:
        mission = mission[len('(Autosave)'):].strip()
    return {'mission': mission or 'Untitled save', 'completion': None if pct is None else round(min(pct, 100.0), 2), 'autosave': autosave}


def _plain_dir(p):
    try:
        return p.is_dir() and not p.is_symlink() and not p.is_junction()
    except OSError:
        return False


def _subdirs(p):
    try:
        return sorted(d for d in p.iterdir() if _plain_dir(d))
    except OSError:
        return []


def _find_containers(root, depth=0):
    found = []
    if depth > MAX_DEPTH:
        return found
    for d in _subdirs(root):
        if SLOT.match(d.name):
            found.append(d)
        elif not CONTAINER.match(d.name) and not VERSION.match(d.name):
            found.extend(_find_containers(d, depth + 1))
    return found


def _newest_version(container):
    """The version the runtime loads: highest v<N> holding a manifest and blob 0."""
    versions = sorted(((int(m.group(1)), d) for d in _subdirs(container) if (m := VERSION.match(d.name))), reverse=True)
    for n, d in versions:
        if (d / 'manifest').is_file() and (d / '0').is_file():
            return n, d
    return None


def _header_from_file(path):
    st = path.stat()
    key = ('f', str(path), st.st_mtime_ns, st.st_size)
    if key not in _cache:
        with path.open('rb') as f:
            _cache[key] = parse_header(f.read(HEADER))
    return _cache[key]


def _slot_info(rel_parts, slot_number, version, header, modified, size):
    info = {'key': '/'.join(rel_parts), 'slot': 'SARC%04d' % slot_number, 'number': slot_number, 'version': version,
            'modified': time.strftime('%Y-%m-%d %H:%M', time.localtime(modified)) if modified else '', 'stamp': modified, 'bytes': size}
    info.update(header or {'mission': 'Unreadable save header', 'completion': None, 'autosave': slot_number == 15})
    return info


def dir_slots(root):
    out = []
    for c in _find_containers(root):
        found = _newest_version(c)
        if not found:
            continue
        n, vdir = found
        try:
            files = [f for f in vdir.iterdir() if f.is_file() and not f.is_symlink()]
            modified = max(f.stat().st_mtime for f in files)
            size = sum(f.stat().st_size for f in files)
            header = _header_from_file(vdir / '0')
        except OSError:
            continue
        out.append(_slot_info(c.relative_to(root).parts, int(SLOT.match(c.name).group(1)), n, header, modified, size))
    return sorted(out, key=lambda s: (-s['stamp'], s['number']))


def _zip_versions(z):
    """{container path parts: (version, version prefix)} for the newest complete version in a ZIP."""
    names = {i.filename.replace('\\', '/') for i in z.infolist() if not i.is_dir()}
    best = {}
    for name in names:
        parts = name.split('/')
        if len(parts) < 3 or parts[-1] != '0' or '..' in parts:
            continue
        m, s = VERSION.match(parts[-2]), SLOT.match(parts[-3])
        prefix = '/'.join(parts[:-1])
        if not (m and s) or prefix + '/manifest' not in names:
            continue
        cpath = tuple(parts[:-2])
        n = int(m.group(1))
        if n > best.get(cpath, (0, ''))[0]:
            best[cpath] = (n, prefix)
    return best


def zip_slots(path):
    st = path.stat()
    key = ('z', str(path), st.st_mtime_ns, st.st_size)
    if key in _cache:
        return _cache[key]
    out = []
    try:
        with zipfile.ZipFile(path) as z:
            for cpath, (n, prefix) in _zip_versions(z).items():
                info = z.getinfo(prefix + '/0')
                with z.open(info) as f:
                    header = parse_header(f.read(HEADER))
                size = sum(z.getinfo(n2).file_size for n2 in z.namelist() if n2.replace('\\', '/').startswith(prefix + '/'))
                modified = time.mktime(info.date_time + (0, 0, -1))
                out.append(_slot_info(cpath, int(SLOT.match(cpath[-1]).group(1)), n, header, modified, size))
    except (OSError, zipfile.BadZipFile, KeyError, ValueError):
        out = None
    if out is not None:
        out.sort(key=lambda s: (-s['stamp'], s['number']))
    _cache[key] = out
    return out


def backup_folders(p):
    """Read-only places where a launcher keeps exports or backup copies of its saves."""
    seen, out = set(), []
    candidates = [p.get('saveExports') or '']
    candidates += [str(Path(f).parent / 'saves') for f in p.get('settingsFiles') or []]
    if p.get('saves'):
        candidates.append(str(Path(p['saves']).parent / 'save-backups'))
    live = str(Path(p['saves']).resolve()).lower() if p.get('saves') else None
    for c in candidates:
        if not c or not Path(c).is_absolute():
            continue
        path = Path(c)
        try:
            resolved = path.resolve()
        except OSError:
            continue
        k = str(resolved).lower()
        if k in seen or k == live or not _plain_dir(resolved):
            continue
        seen.add(k)
        out.append(resolved)
    return out


def _sources(folder):
    """Backup copies (folders) and ZIP exports inside a backup folder, newest first."""
    items = []
    try:
        for e in folder.iterdir():
            if e.is_symlink() or e.name.endswith(('.part', '.tmp')):
                continue
            if e.is_file() and e.suffix.lower() == '.zip':
                items.append(e)
            elif _plain_dir(e):
                items.append(e)
    except OSError:
        return []
    def mtime(e):
        try:
            return e.stat().st_mtime
        except OSError:
            return 0
    items.sort(key=mtime, reverse=True)
    out = []
    for e in items[:MAX_SOURCES]:
        if e.is_file():
            slots = zip_slots(e)
            label = e.stem
        else:
            slots = dir_slots(e)
            label = e.name
            try:
                label = (e / 'name.txt').read_text(encoding='utf-8').strip()[:80] or label
            except OSError:
                pass
        if slots:
            out.append({'source': str(e), 'label': label, 'kind': 'zip' if e.is_file() else 'folder',
                        'modified': time.strftime('%Y-%m-%d %H:%M', time.localtime(mtime(e))), 'slots': slots})
    return out


def launcher_saves(h, p):
    entry = {'id': p['id'], 'name': p['name'], 'folder': p.get('saves') or '', 'slots': [], 'backups': [], 'error': ''}
    if p.get('saves'):
        try:
            entry['slots'] = dir_slots(h.directory(p['saves']))
            if not entry['slots']:
                entry['error'] = 'No story save slots found in this folder yet.'
        except (OSError, ValueError) as e:
            entry['error'] = str(e)
    else:
        entry['error'] = 'No live save folder set. Open Settings on the Launchers page to choose one.'
    for folder in backup_folders(p):
        for src in _sources(folder):
            src['folder'] = str(folder)
            entry['backups'].append(src)
    entry['backups'].extend(_sibling_backups(p))
    return entry


def _sibling_backups(p):
    """Launcher backups kept beside the live folder, e.g. VODKA's `saves-backup-v1-<time>`."""
    if not p.get('saves'):
        return []
    live = Path(p['saves'])
    try:
        dirs = [d for d in live.parent.iterdir() if d.name.lower().startswith('saves-backup-') and _plain_dir(d)]
    except OSError:
        return []
    dirs.sort(key=lambda d: d.name, reverse=True)
    out = []
    for d in dirs[:MAX_SOURCES]:
        slots = dir_slots(d)
        if not slots:
            continue
        label = d.name
        try:
            meta = json.loads((d / 'backup.json').read_text(encoding='utf-8'))
            label = str(meta.get('reason') or label)[:60]
        except (OSError, ValueError, AttributeError):
            pass
        try:
            modified = time.strftime('%Y-%m-%d %H:%M', time.localtime(d.stat().st_mtime))
        except OSError:
            modified = ''
        out.append({'source': str(d), 'label': label, 'kind': 'folder', 'modified': modified, 'slots': slots, 'folder': str(live.parent)})
    return out


def vault_slots(h):
    vault = h.DATA / 'saves'
    out = {}
    if vault.is_dir():
        for z in vault.glob('*.zip'):
            out[z.stem] = zip_slots(z) or []
    return out


def listing(h):
    launchers = []
    for p in h.state['profiles']:
        try:
            launchers.append(launcher_saves(h, p))
        except Exception as e:  # never break the dashboard over one launcher
            launchers.append({'id': p['id'], 'name': p['name'], 'folder': p.get('saves') or '', 'slots': [], 'backups': [], 'error': str(e)})
    if len(_cache) > 4000:
        _cache.clear()
    return {'launchers': launchers, 'vault': vault_slots(h), 'recent': recent(h, launchers), 'autoGrab': auto_grab_status(h)}


def _arc_prefix(parts):
    """Root-relative container path: keep <user>/<service>/<container> when present."""
    parts = list(parts)
    if len(parts) >= 3 and GUID.match(parts[-2]) and re.match(r'^[0-9A-Za-z]{1,32}$', parts[-3]):
        return parts[-3:]
    return [*DEFAULT_HOME, parts[-1]]


def _profile(h, pid):
    p = next((p for p in h.state['profiles'] if p['id'] == pid), None)
    if not p:
        raise ValueError('Launcher not found.')
    return p


def _find_live(h, p, key):
    root = h.directory(p['saves'])
    slot = next((s for s in dir_slots(root) if s['key'] == key), None)
    if not slot:
        raise ValueError('That save is no longer in the launcher. Refresh and try again.')
    return root, slot


def _find_backup(p, source, key):
    for src in [s for f in backup_folders(p) for s in _sources(f)] + _sibling_backups(p):
        if src['source'] == source:
            slot = next((s for s in src['slots'] if s['key'] == key), None)
            if slot:
                return Path(src['source']), src, slot
    raise ValueError('That backup save is no longer available. Refresh and try again.')


def valid_name(name):
    name = (name or '').strip()
    if not name or len(name) > 80 or any(ord(c) < 32 for c in name):
        raise ValueError('Enter a name of 1–80 characters.')
    return name


def _write_vault(h, data, meta):
    sid = time.strftime('%Y%m%d-%H%M%S') + '-' + uuid.uuid4().hex[:8]
    vault = h.DATA / 'saves'
    vault.mkdir(exist_ok=True)
    part = vault / (sid + '.zip.part')
    part.write_bytes(data)
    part.replace(vault / (sid + '.zip'))
    meta = dict(id=sid, created=time.strftime('%Y-%m-%d %H:%M:%S'), **meta)
    (vault / (sid + '.json')).write_text(json.dumps(meta), encoding='utf-8')
    return sid


def _default_name(slot):
    pct = '' if slot.get('completion') is None else ' · %s%%' % ('%g' % slot['completion'])
    return (('Autosave · ' if slot.get('autosave') else '') + slot['mission'])[:80 - len(pct)] + pct


def import_slot(h, args):
    p = _profile(h, args.get('id'))
    key = args.get('slot', '')
    buf = io.BytesIO()
    count = 0
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as out:
        if args.get('source'):
            path, src, slot = _find_backup(p, args['source'], key)
            origin = p['name'] + ' backup · ' + src['label']
            if path.is_file():
                with zipfile.ZipFile(path) as z:
                    cpath = tuple(key.split('/'))
                    n, prefix = _zip_versions(z)[cpath]
                    dest = '/'.join(_arc_prefix(cpath)) + '/v%d/' % n
                    for i in z.infolist():
                        name = i.filename.replace('\\', '/')
                        if not i.is_dir() and name.startswith(prefix + '/') and '/' not in name[len(prefix) + 1:]:
                            out.writestr(dest + name[len(prefix) + 1:], z.read(i)); count += 1
            else:
                count = _zip_version_dir(out, path / key, key, slot)
        else:
            root, slot = _find_live(h, p, key)
            origin = p['name']
            count = _zip_version_dir(out, root / key, key, slot)
    if not count:
        raise ValueError('The save had no files to import.')
    data = buf.getvalue()
    fp = _zip_bytes_fingerprint(data)
    name = valid_name(args.get('name') or _default_name(slot))
    meta = dict(name=name, profile=origin, files=count, kind='slot', slot=slot['slot'],
                mission=slot['mission'], completion=slot['completion'])
    if fp:
        meta['fingerprint'] = fp
    sid = _write_vault(h, data, meta)
    h.event('Imported save into hub: ' + name)
    return sid


def _zip_version_dir(out, container, key, slot):
    vdir = container / ('v%d' % slot['version'])
    if not _plain_dir(container) or not _plain_dir(vdir):
        raise ValueError('That save is no longer available. Refresh and try again.')
    dest = '/'.join(_arc_prefix(key.split('/'))) + '/v%d/' % slot['version']
    count = 0
    for f in sorted(vdir.iterdir()):
        if f.is_file() and not f.is_symlink():
            out.write(f, dest + f.name); count += 1
    return count


def delete_slot(h, args):
    """Remove one save slot from a launcher's live folder, keeping a vault copy first."""
    p = _profile(h, args.get('id'))
    root, slot = _find_live(h, p, args.get('slot', ''))
    import_slot(h, {'id': p['id'], 'slot': slot['key'], 'name': ('Deleted from ' + p['name'] + ' · ' + _default_name(slot))[:80]})
    target = (root / slot['key']).resolve()
    if not target.is_relative_to(root) or not SLOT.match(target.name) or not _plain_dir(target):
        raise ValueError('Invalid save location.')
    shutil.rmtree(target)
    h.event(p['name'] + ': deleted save ' + slot['slot'] + ' (' + slot['mission'] + '); a copy is in the hub')


def rename(h, args):
    h.archive(args.get('snapshot'))
    meta_path = h.DATA / 'saves' / (args['snapshot'] + '.json')
    meta = json.loads(meta_path.read_text(encoding='utf-8')) if meta_path.exists() else {'id': args['snapshot'], 'profile': 'Hub', 'created': '', 'files': 0}
    old = meta.get('name', '')
    meta['name'] = valid_name(args.get('name'))
    meta['userRenamed'] = True
    tmp = meta_path.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(meta), encoding='utf-8')
    tmp.replace(meta_path)
    h.event('Renamed hub save “' + old + '” to “' + meta['name'] + '”')


def delete(h, args):
    z = h.archive(args.get('snapshot'))
    meta_path = z.with_suffix('.json')
    name = args['snapshot']
    meta = {}
    try:
        meta = json.loads(meta_path.read_text(encoding='utf-8'))
        name = meta.get('name', name)
    except (OSError, ValueError):
        pass
    fp = meta.get('fingerprint') or _zip_slot_fingerprint(z)
    if fp:
        dismissed = auto_grab_settings(h)['dismissed']
        if fp not in dismissed:
            dismissed.append(fp)
            if len(dismissed) > 300:
                del dismissed[:-300]
    z.unlink()
    meta_path.unlink(missing_ok=True)
    h.event('Deleted hub save: ' + name)


def clear_containers(root, extracted):
    """Before a restore: remove destination containers that the archive replaces.
    The runtime loads the highest version folder, so merging an older version
    beside a newer one would silently keep the newer save."""
    root = Path(root).resolve()
    for c in [c for c in _all_containers(extracted)]:
        rel = c.relative_to(extracted)
        target = (root / rel).resolve()
        if target != root and target.is_relative_to(root) and CONTAINER.match(target.name) and _plain_dir(target):
            shutil.rmtree(target)


def _all_containers(root, depth=0):
    found = []
    if depth > MAX_DEPTH:
        return found
    for d in _subdirs(root):
        if CONTAINER.match(d.name):
            found.append(d)
        elif not VERSION.match(d.name):
            found.extend(_all_containers(d, depth + 1))
    return found


def prepare_launch(h, p, args):
    """Get the chosen save into launcher `p` before it is launched.
    args: {'snapshot': hub save id} or {'fromLauncher': launcher id, 'slot': live slot key}."""
    if not p:
        raise ValueError('Choose a launcher.')
    if not p.get('saves'):
        raise ValueError(p['name'] + ' has no save folder set. Open its Settings first.')
    exe = Path(p['exe'])
    if not exe.is_file() or exe.suffix.lower() not in ('.exe', '.cmd', '.bat'):
        raise ValueError('Choose an existing launcher EXE, CMD or BAT.')
    if args.get('snapshot'):
        slots = zip_slots(h.archive(args['snapshot'])) or []
        h.restore(p, args['snapshot'])
        meta = _vault_meta(h, args['snapshot'])
        best = max(slots, key=lambda s: s['stamp'], default=None)
        _remember(h, p, 'hub', mission=meta.get('mission') or (best or {}).get('mission') or meta.get('name', 'Hub save'),
                  completion=meta.get('completion') if meta.get('completion') is not None else (best or {}).get('completion'),
                  snapshot=args['snapshot'], name=meta.get('name', ''))
        h.event('Loaded hub save into ' + p['name'] + ' for launch')
    elif args.get('fromLauncher'):
        src = _profile(h, args['fromLauncher'])
        root, slot = _find_live(h, src, args.get('slot', ''))
        if src['id'] != p['id']:
            _copy_live_slot(h, root, slot, p)
            h.event('Copied ' + slot['mission'] + ' from ' + src['name'] + ' into ' + p['name'] + ' for launch')
        _remember(h, p, 'live', mission=slot['mission'], completion=slot['completion'], fromLauncher=src['id'], slot=slot['key'])


def _vault_meta(h, sid):
    try:
        return json.loads((h.DATA / 'saves' / (sid + '.json')).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def _copy_live_slot(h, src_root, slot, p):
    """Copy one live slot into launcher `p`, replacing that slot there (its saves are captured first)."""
    dest_root = h.directory(p['saves'])
    if h.files(dest_root):
        h.snapshot(p, ('Before playing ' + slot['mission'] + ' · ' + p['name'])[:80])
    parts = _arc_prefix(slot['key'].split('/'))
    target = dest_root.joinpath(*parts).resolve()
    if not target.is_relative_to(dest_root) or not SLOT.match(target.name):
        raise ValueError('Invalid save location.')
    source = src_root / slot['key'] / ('v%d' % slot['version'])
    if not _plain_dir(source):
        raise ValueError('That save is no longer available. Refresh and try again.')
    tmp = target.with_name(target.name + '.vicehub-' + uuid.uuid4().hex[:8])
    shutil.copytree(source, tmp / source.name)
    if target.exists():
        shutil.rmtree(target)
    tmp.replace(target)


def _remember(h, p, kind, **info):
    history = h.state.setdefault('playHistory', [])
    history.insert(0, dict(time=time.time(), launcher=p['id'], kind=kind, **info))
    del history[50:]


RECENT = 10


def recent(h, launchers):
    """The most recently played saves: slots the game wrote in each launcher, plus saves the hub launched."""
    names = {p['id']: p['name'] for p in h.state['profiles']}
    items = []
    for l in launchers:
        for s in l['slots']:
            items.append({'kind': 'live', 'stamp': s['stamp'], 'launcher': l['id'], 'mission': s['mission'], 'completion': s['completion'],
                          'autosave': s['autosave'], 'label': ('Autosave' if s['autosave'] else 'Slot %d' % s['number']),
                          'fromLauncher': l['id'], 'slot': s['key']})
    vault = h.DATA / 'saves'
    for e in h.state.get('playHistory', []):
        if e.get('launcher') not in names:
            continue
        if e.get('kind') == 'hub':
            if not (vault / (str(e.get('snapshot')) + '.zip')).is_file():
                continue
            items.append({'kind': 'hub', 'stamp': e['time'], 'launcher': e['launcher'], 'mission': e.get('mission', ''), 'completion': e.get('completion'),
                          'autosave': False, 'label': 'Hub save' + (' · ' + e['name'] if e.get('name') else ''), 'snapshot': e['snapshot']})
        elif e.get('kind') == 'live' and e.get('fromLauncher') in names:
            items.append({'kind': 'live', 'stamp': e['time'], 'launcher': e['launcher'], 'mission': e.get('mission', ''), 'completion': e.get('completion'),
                          'autosave': False, 'label': 'From ' + names[e['fromLauncher']], 'fromLauncher': e['fromLauncher'], 'slot': e.get('slot', '')})
    items.sort(key=lambda i: -i['stamp'])
    seen, out = set(), []
    for i in items:
        key = (i['launcher'], i['mission'], i['completion'])
        if key in seen:
            continue
        seen.add(key)
        i['launcherName'] = names.get(i['launcher'], '')
        i['when'] = time.strftime('%Y-%m-%d %H:%M', time.localtime(i['stamp']))
        out.append(i)
        if len(out) == RECENT:
            break
    return out


def _fingerprint_entries(entries):
    if not entries:
        return ''
    sha = hashlib.sha256()
    for fname, raw in sorted(entries, key=lambda x: x[0].lower()):
        sha.update(fname.lower().encode('utf-8'))
        sha.update(b'\0')
        sha.update(str(len(raw)).encode('ascii'))
        sha.update(b'\0')
        sha.update(raw)
    return sha.hexdigest()


def _slot_fingerprint(vdir):
    try:
        if not _plain_dir(vdir):
            return ''
        entries = []
        for f in vdir.iterdir():
            if f.is_file() and not f.is_symlink():
                entries.append((f.name, f.read_bytes()))
        return _fingerprint_entries(entries)
    except OSError:
        return ''


def _zip_bytes_fingerprint(data):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            versions = _zip_versions(z)
            if len(versions) != 1:
                return ''
            _, prefix = next(iter(versions.values()))
            entries = []
            for i in z.infolist():
                name = i.filename.replace('\\', '/')
                if not i.is_dir() and name.startswith(prefix + '/') and '/' not in name[len(prefix) + 1:]:
                    entries.append((name[len(prefix) + 1:], z.read(i)))
            return _fingerprint_entries(entries)
    except (OSError, zipfile.BadZipFile, KeyError, ValueError):
        return ''


def _zip_slot_fingerprint(zpath):
    try:
        st = zpath.stat()
    except OSError:
        return ''
    key = ('zfp', str(zpath), st.st_mtime_ns, st.st_size)
    if key in _cache:
        return _cache[key]
    try:
        fp = _zip_bytes_fingerprint(zpath.read_bytes())
    except OSError:
        fp = ''
    _cache[key] = fp
    return fp


def auto_grab_settings(h):
    cfg = h.state.setdefault('saveAutoGrab', {})
    if 'enabled' not in cfg:
        cfg['enabled'] = True
    cfg.setdefault('lastRun', '')
    cfg.setdefault('lastGrabbed', 0)
    cfg.setdefault('lastUpdated', 0)
    if not isinstance(cfg.get('dismissed'), list):
        cfg['dismissed'] = []
    return cfg


def auto_grab_status(h):
    cfg = h.state.get('saveAutoGrab') or {}
    return {
        'enabled': bool(cfg.get('enabled', True)),
        'lastRun': str(cfg.get('lastRun') or ''),
        'lastGrabbed': int(cfg.get('lastGrabbed') or 0),
        'lastUpdated': int(cfg.get('lastUpdated') or 0),
    }


def auto_grab(h, force=False, include_dismissed=False, profiles=None):
    """Automatically grab live save slots from existing launchers into the hub vault so they can be used in other launchers."""
    cfg = auto_grab_settings(h)
    if not force and not cfg.get('enabled', True):
        return {'grabbed': 0, 'updated': 0, 'total': 0, 'skipped': 'disabled', 'enabled': False, 'lastRun': cfg.get('lastRun', '')}
    if not force and running_game().get('running'):
        return {'grabbed': 0, 'updated': 0, 'total': 0, 'skipped': 'running', 'enabled': True, 'lastRun': cfg.get('lastRun', '')}
    vault = h.DATA / 'saves'
    vault.mkdir(parents=True, exist_ok=True)
    known_fps = set()
    by_auto_key = {}
    for meta_path in vault.glob('*.json'):
        sid = meta_path.stem
        zpath = vault / (sid + '.zip')
        if not zpath.is_file():
            continue
        try:
            meta = json.loads(meta_path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            meta = {}
        fp = meta.get('fingerprint') or _zip_slot_fingerprint(zpath)
        if fp:
            known_fps.add(fp)
        if meta.get('autoGrab') and meta.get('autoGrabKey') and not meta.get('userRenamed'):
            by_auto_key[meta['autoGrabKey']] = (sid, meta)
    dismissed = set() if include_dismissed else set(cfg.get('dismissed') or [])
    target_profiles = list(profiles) if profiles is not None else list(h.state.get('profiles') or [])
    grabbed = 0
    updated = 0
    now = time.time()
    for p in target_profiles:
        if not p.get('saves'):
            continue
        try:
            root = h.directory(p['saves'])
            slots = dir_slots(root)
        except (OSError, ValueError):
            continue
        for slot in slots:
            if not force and (now - (slot.get('stamp') or 0)) < 2.0:
                continue
            container = root / slot['key']
            vdir = container / ('v%d' % slot['version'])
            fp = _slot_fingerprint(vdir)
            if not fp or fp in known_fps:
                continue
            if not include_dismissed and fp in dismissed:
                continue
            buf = io.BytesIO()
            try:
                with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as out:
                    count = _zip_version_dir(out, container, slot['key'], slot)
            except (OSError, ValueError):
                continue
            if not count:
                continue
            data = buf.getvalue()
            auto_key = p['id'] + '::' + slot['key']
            name = _default_name(slot)
            meta = dict(
                name=name,
                profile=p['name'],
                files=count,
                kind='slot',
                slot=slot['slot'],
                mission=slot['mission'],
                completion=slot['completion'],
                autoGrab=True,
                autoGrabKey=auto_key,
                sourceLauncherId=p['id'],
                fingerprint=fp,
            )
            if auto_key in by_auto_key:
                sid, prev_meta = by_auto_key[auto_key]
                history = list(prev_meta.get('history') or [])
                prev_zip = vault / (sid + '.zip')
                if prev_zip.is_file() and prev_meta.get('fingerprint') != fp:
                    hdir = vault / 'history' / sid
                    hdir.mkdir(parents=True, exist_ok=True)
                    rev_id = time.strftime('%Y%m%d-%H%M%S') + '-' + uuid.uuid4().hex[:6]
                    shutil.copy2(prev_zip, hdir / (rev_id + '.zip'))
                    history.insert(0, dict(
                        id=rev_id,
                        created=prev_meta.get('created', ''),
                        mission=prev_meta.get('mission', ''),
                        completion=prev_meta.get('completion'),
                        files=prev_meta.get('files', 0),
                        fingerprint=prev_meta.get('fingerprint', ''),
                    ))
                    max_hist = int(cfg.get('maxHistory', 5) or 5)
                    for old in history[max_hist:]:
                        (hdir / (old['id'] + '.zip')).unlink(missing_ok=True)
                    history = history[:max_hist]
                part = vault / (sid + '.zip.part')
                part.write_bytes(data)
                part.replace(vault / (sid + '.zip'))
                full_meta = dict(id=sid, created=time.strftime('%Y-%m-%d %H:%M:%S'), **meta)
                if history:
                    full_meta['history'] = history
                for keep_key in ('notes', 'tags', 'pinned'):
                    if keep_key in prev_meta:
                        full_meta[keep_key] = prev_meta[keep_key]
                mpath = vault / (sid + '.json')
                mtmp = mpath.with_suffix('.json.tmp')
                mtmp.write_text(json.dumps(full_meta), encoding='utf-8')
                mtmp.replace(mpath)
                by_auto_key[auto_key] = (sid, full_meta)
                updated += 1
            else:
                sid = _write_vault(h, data, meta)
                by_auto_key[auto_key] = (sid, meta)
                grabbed += 1
            known_fps.add(fp)
            if fp in cfg['dismissed']:
                cfg['dismissed'] = [x for x in cfg['dismissed'] if x != fp]
    cfg['lastRun'] = time.strftime('%Y-%m-%d %H:%M:%S')
    cfg['lastGrabbed'] = grabbed
    cfg['lastUpdated'] = updated
    if grabbed or updated:
        parts = []
        if grabbed:
            parts.append(f'{grabbed} new save' + ('' if grabbed == 1 else 's'))
        if updated:
            parts.append(f'updated {updated} save' + ('' if updated == 1 else 's'))
        h.event('Auto-grabbed ' + ' and '.join(parts) + ' into the hub')
        h.persist()
    return {'grabbed': grabbed, 'updated': updated, 'total': grabbed + updated, 'enabled': bool(cfg.get('enabled', True)), 'lastRun': cfg['lastRun']}


def update_meta(h, args):
    """Update notes, tags, and pinned state on a vault save."""
    sid = str(args.get('save') or '').strip()
    mpath = _vault_meta_path(h, sid)
    meta = json.loads(mpath.read_text(encoding='utf-8'))
    if 'notes' in args:
        meta['notes'] = str(args.get('notes') or '').strip()[:500]
    if 'tags' in args:
        raw_tags = args.get('tags') or []
        if isinstance(raw_tags, str):
            raw_tags = [t.strip() for t in raw_tags.split(',')]
        clean = []
        seen = set()
        for t in raw_tags:
            s = str(t or '').strip()[:24]
            if s and s.lower() not in seen:
                seen.add(s.lower())
                clean.append(s)
        meta['tags'] = clean[:8]
    if 'pinned' in args:
        meta['pinned'] = bool(args.get('pinned'))
    mtmp = mpath.with_suffix('.json.tmp')
    mtmp.write_text(json.dumps(meta), encoding='utf-8')
    mtmp.replace(mpath)
    h.event('Updated save details: ' + meta.get('name', sid))
    return meta


def restore_revision(h, args):
    """Roll back a vault save to one of its archived auto-grab history revisions."""
    sid = str(args.get('save') or '').strip()
    rev_id = str(args.get('revision') or '').strip()
    if not re.fullmatch(r'[A-Za-z0-9_-]{6,40}', rev_id):
        raise ValueError('Invalid revision ID.')
    mpath = _vault_meta_path(h, sid)
    meta = json.loads(mpath.read_text(encoding='utf-8'))
    history = list(meta.get('history') or [])
    rev = next((r for r in history if r.get('id') == rev_id), None)
    if not rev:
        raise ValueError('Save revision not found.')
    vault = h.DATA / 'saves'
    rev_zip = vault / 'history' / sid / (rev_id + '.zip')
    if not rev_zip.is_file():
        raise ValueError('Save revision archive is missing.')
    cur_zip = vault / (sid + '.zip')
    # Archive current zip before replacing so rollback is itself reversible
    if cur_zip.is_file():
        hdir = vault / 'history' / sid
        hdir.mkdir(parents=True, exist_ok=True)
        bak_id = time.strftime('%Y%m%d-%H%M%S') + '-' + uuid.uuid4().hex[:6]
        shutil.copy2(cur_zip, hdir / (bak_id + '.zip'))
        history.insert(0, dict(
            id=bak_id,
            created=meta.get('created', ''),
            mission=meta.get('mission', ''),
            completion=meta.get('completion'),
            files=meta.get('files', 0),
            fingerprint=meta.get('fingerprint', ''),
        ))
    shutil.copy2(rev_zip, cur_zip)
    meta['created'] = rev.get('created') or time.strftime('%Y-%m-%d %H:%M:%S')
    if rev.get('mission') is not None:
        meta['mission'] = rev['mission']
    if rev.get('completion') is not None:
        meta['completion'] = rev['completion']
    if rev.get('files'):
        meta['files'] = rev['files']
    if rev.get('fingerprint'):
        meta['fingerprint'] = rev['fingerprint']
    meta['history'] = history[:8]
    mtmp = mpath.with_suffix('.json.tmp')
    mtmp.write_text(json.dumps(meta), encoding='utf-8')
    mtmp.replace(mpath)
    h.event(f"Restored revision {rev_id} for save '{meta.get('name', sid)}'")
    return meta


def _vault_meta_path(h, sid):
    if not re.fullmatch(r'[A-Za-z0-9_-]{4,80}', sid):
        raise ValueError('Invalid save ID.')
    p = (h.DATA / 'saves' / (sid + '.json')).resolve()
    if not p.is_file() or not p.is_relative_to((h.DATA / 'saves').resolve()):
        raise ValueError('Save not found in hub vault.')
    return p


_AUTO_GRAB_MONITOR_STARTED = False
_EXIT_HOOKS = []


def register_exit_hook(fn):
    if fn not in _EXIT_HOOKS:
        _EXIT_HOOKS.append(fn)


def start_auto_grab_monitor(h):
    """Background daemon that grabs launcher saves on startup, after a game closes, and periodically when idle."""
    global _AUTO_GRAB_MONITOR_STARTED
    if _AUTO_GRAB_MONITOR_STARTED:
        return
    _AUTO_GRAB_MONITOR_STARTED = True

    def loop():
        time.sleep(1.0)
        try:
            with h.LOCK:
                auto_grab(h)
        except Exception:
            pass
        was_running = False
        last_check = time.monotonic()
        while True:
            time.sleep(5.0)
            try:
                is_running = bool(running_game().get('running'))
                now = time.monotonic()
                if was_running and not is_running:
                    time.sleep(2.0)
                    for hook in list(_EXIT_HOOKS):
                        try:
                            hook(h)
                        except Exception:
                            pass
                    with h.LOCK:
                        auto_grab(h)
                    last_check = time.monotonic()
                elif not is_running and (now - last_check) >= 30.0:
                    with h.LOCK:
                        auto_grab(h)
                    last_check = time.monotonic()
                was_running = is_running
            except Exception:
                pass

    threading.Thread(target=loop, daemon=True, name='vicehub-save-autograb').start()


def action(h, name, args):
    if name == 'save-import':
        import_slot(h, args)
    elif name == 'save-delete-slot':
        delete_slot(h, args)
    elif name == 'save-rename':
        rename(h, args)
    elif name == 'save-delete':
        delete(h, args)
    elif name == 'save-meta':
        return update_meta(h, args)
    elif name == 'save-restore-revision':
        return restore_revision(h, args)
    elif name == 'save-auto-grab':
        return auto_grab(h, force=True, include_dismissed=bool(args.get('includeDismissed', True)))
    elif name == 'save-auto-grab-toggle':
        cfg = auto_grab_settings(h)
        enabled = bool(args.get('enabled', True))
        cfg['enabled'] = enabled
        h.event(('Enabled' if enabled else 'Paused') + ' automatic save grabbing from launchers')
        if enabled:
            return auto_grab(h)
        return {'grabbed': 0, 'updated': 0, 'total': 0, 'enabled': False, 'lastRun': cfg.get('lastRun', '')}
    else:
        raise ValueError('Unknown save action.')


# ---- Play now: start the game itself, skipping the launcher's own Play button ----
NO_WINDOW = 0x08000000  # CREATE_NO_WINDOW


def _flag(v):
    return '1' if v else '0'


_VODKA_FLAGS = {}


def _vodka_flags(engine):
    """Return the set of CLI flags accepted by `vodka.exe run --help` (cached by mtime), or None if unavailable."""
    try:
        key = (str(engine), engine.stat().st_mtime_ns)
    except OSError:
        return None
    if key in _VODKA_FLAGS:
        return _VODKA_FLAGS[key]
    flags = None
    try:
        r = subprocess.run([str(engine), 'run', '--help'], capture_output=True, text=True, timeout=3,
                           creationflags=NO_WINDOW if os.name == 'nt' else 0)
        if r.returncode == 0 and r.stdout:
            flags = set(re.findall(r'--[a-z0-9-]+', r.stdout))
    except (OSError, subprocess.SubprocessError):
        flags = None
    _VODKA_FLAGS[key] = flags
    return flags


def _vodka_command(p, exe):
    """VODKA's launcher has no documented play-on-start switch, so start its engine (vodka.exe) the way
    its own command line does, with the launcher's saved settings from launcher-config.json."""
    cfg_path = next((Path(f) for f in p.get('settingsFiles') or [] if Path(f).name.lower() == 'launcher-config.json'), None)
    if not cfg_path or not cfg_path.is_file():
        return None
    cfg = json.loads(cfg_path.read_text(encoding='utf-8-sig'))
    paths, launch = cfg.get('paths') or {}, cfg.get('launch') or {}
    engine = Path(paths.get('larpExe') or (exe.parent / 'vodka.exe'))
    game = Path(paths.get('gameDir') or '')
    title = game / 'game_scarlett_master.exe'
    if not engine.is_file() or not title.is_file():
        return None
    env = {'LARP_GAME_DIR': str(game), 'NO_COLOR': '1', 'LARP_LOG': 'info'}
    for key, var in (('dataDir', 'LARP_DATA_DIR'), ('cacheDir', 'LARP_CACHE_DIR'), ('bindings', 'LARP_MNK_BINDINGS'), ('shaderReplace', 'LARP_SHADER_REPLACE')):
        if paths.get(key):
            env[var] = paths[key]
    for name, var in (('dlss', 'LARP_DLSS_PATH'), ('fsr', 'LARP_FSR_PATH'), ('xess', 'LARP_XESS_PATH'), ('streamline', 'LARP_STREAMLINE_DIR'), ('shader-replace', 'LARP_SHADER_REPLACE')):
        if var not in env and (engine.parent / name).is_dir():
            env[var] = str(engine.parent / name)
    simple = {'resolution': 'LARP_RESOLUTION', 'rt': 'LARP_RT', 'subrenderWorkers': 'LARP_SUBRENDER_WORKERS', 'dsTriggerStrength': 'LARP_DS_TRIGGER_STRENGTH'}
    for key, var in simple.items():
        if launch.get(key) not in (None, ''):
            env[var] = str(launch[key])
    for key, var in (('lazyPipelines', 'LARP_LAZY_PIPELINES'), ('perfOverlay', 'LARP_PERF_OVERLAY'), ('weatherFix', 'LARP_WEATHER_FIX'),
                     ('ultrawide', 'LARP_ULTRAWIDE'), ('dsHaptics', 'LARP_DS_HAPTICS')):
        if key in launch and launch[key] is not None:
            env[var] = _flag(launch[key])
    if launch.get('dlssPreset'):
        env['LARP_DLSS_PRESET'] = str(launch['dlssPreset']).lower()
    if (cfg.get('theme') or {}).get('preset'):
        env['LARP_OVERLAY_THEME'] = cfg['theme']['preset']
    console = launch.get('console') if launch.get('console') in ('series-x', 'series-s') else 'series-x'
    argv = [str(engine), 'run', str(title), '--execute', '--console', console]
    supported = _vodka_flags(engine)
    if launch.get('prepareMode') in ('full', 'balanced', 'fast') and supported and '--prepare-mode' in supported:
        argv += ['--prepare-mode', launch['prepareMode']]
    if launch.get('skipIntro'):
        argv += ['--', '-skipToIIS']
    log = cfg_path.parent / 'logs' / 'hub-play.log'
    return argv, engine.parent, env, log


def amer_settings(root):
    config = root / 'launcher-config.ini'
    if not config.is_file():
        return {}
    lines = config.read_text(encoding='utf-8-sig').splitlines()
    return {k.strip().lower(): v.strip() for line in lines
            if '=' in line and not line.lstrip().startswith((';', '#'))
            for k, v in [line.split('=', 1)]}


def _amer_command(root, fallback):
    cfg = amer_settings(root)
    # Legacy and No-RT need AMER's own graphics setup before startup.
    if cfg.get('gpu_mode', 'standard').lower() != 'standard':
        return None
    folder = root / 'bin'
    engine = next((folder / n for n in ('AmerAsli.exe', 'larp.exe') if (folder / n).is_file()), None)
    if not engine:
        return None
    marker = root / 'game-dir.txt'
    paths = marker.read_text(encoding='utf-8-sig').splitlines() if marker.is_file() else []
    for value in [*paths, fallback]:
        game = Path(str(value or '').strip().strip('"'))
        title = game / 'game_scarlett_master.exe'
        if game.is_absolute() and title.is_file():
            break
    else:
        return None
    console = cfg.get('console', 'series-x').lower()
    argv = [str(engine), 'run', str(title), '--console',
            console if console in ('series-x', 'series-s') else 'series-x', '--execute']
    if cfg.get('stream_budget', '').isdigit():
        argv.extend(['--stream-budget', cfg['stream_budget']])
    if cfg.get('skip_intro', '').lower() in ('1', 'true', 'yes', 'on'):
        argv.extend(['--', '-skipToIIS'])
    env = dict(LARP_GAME_DIR=str(game), LARP_DATA_DIR=str(root / 'data'),
               LARP_CACHE_DIR=str(root / 'cache'), LARP_SDL_PATH=str(folder))
    for name, key in [('dlss','DLSS_PATH'), ('fsr','FSR_PATH'), ('streamline','STREAMLINE_DIR'),
                      ('xess','XESS_PATH'), ('shader-replace','SHADER_REPLACE'),
                      ('shader-replace-hybrid','SHADER_REPLACE')]:
        if (folder / name).is_dir():
            env['LARP_' + key] = str(folder / name)
    for key in ('disabled_mods', 'resolution', 'display_mode', 'upscaler', 'dlss_preset', 'prompts'):
        value = cfg.get(key, '')
        if value and value.lower() != 'auto':
            env['LARP_' + ('MODS_DISABLED' if key == 'disabled_mods' else key.upper())] = value
    if cfg.get('fps_cap', '').isdigit():
        env['LARP_FRAME_RATE'] = cfg['fps_cap']
    return argv, root, env, root / 'logs' / 'hub-play.log'


def direct_command(p, game_dir=''):
    """(argv, cwd, extra env, log file or None) that starts the game without the launcher window, or None."""
    exe = Path(p.get('exe') or '')
    if not exe.is_file():
        return None
    name = exe.name.lower()
    if name == 'amerlauncher.exe':
        try:
            return _amer_command(exe.parent, game_dir)
        except (OSError, ValueError):
            return None
    if name == 'larp-launcher.exe' and (exe.parent / 'bin' / 'launch.ps1').is_file():
        # LarpMoreBetter 0.6.x: the launcher's Play runs bin\launch.ps1 with the saved options.
        return (['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(exe.parent / 'bin' / 'launch.ps1')], exe.parent, {}, None)
    if name in ('larp-launcher.exe', 'victory-suspect-launcher.exe'):
        # LarpMoreBetter 0.7 (README: "larp-launcher.exe --play") and Victory Suspect (cli.rs: --play).
        return ([str(exe), '--play'], exe.parent, {}, None)
    if name == 'vodka-launcher.exe':
        try:
            return _vodka_command(p, exe)
        except (OSError, ValueError):
            return None
    return None


def _open_launcher(exe):
    if exe.suffix.lower() == '.exe':
        subprocess.Popen([str(exe)], cwd=exe.parent)
    else:
        os.startfile(str(exe), cwd=str(exe.parent))


def direct_play(h, p, extra_env=None):
    """Start the game for launcher `p` directly. False when this launcher has no direct start
    (the caller then opens the launcher). If the game process fails within a few seconds,
    the launcher is opened instead."""
    amer = Path(p['exe']).name.lower() == 'amerlauncher.exe'
    cmd = direct_command(p)
    if amer and not cmd:
        import launcher_installer
        cmd = direct_command(p, launcher_installer.get_game_dir(h))
    if not cmd:
        return False
    argv, cwd, extra, log = cmd
    env = dict(os.environ)
    if amer:
        env = {k: v for k, v in env.items() if not k.upper().startswith('LARP_')}
        for name in ('mods', 'cache', 'data'):
            (cwd / name).mkdir(exist_ok=True)
    env.update(extra)
    if extra_env:
        env.update(extra_env)
    out = subprocess.DEVNULL
    if log:
        log.parent.mkdir(parents=True, exist_ok=True)
        out = open(log, 'wb')
    flags = NO_WINDOW if os.name == 'nt' else 0
    try:
        proc = subprocess.Popen(argv, cwd=str(cwd), env=env, stdout=out, stderr=subprocess.STDOUT if log else subprocess.DEVNULL, creationflags=flags)
    except OSError:
        if log:
            out.close()
        return False
    _LAUNCHED_PIDS.add(proc.pid)
    exe = Path(p['exe'])

    def watch():
        try:
            code = proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            code = None
        finally:
            if log:
                out.close()
        if code is not None:
            _LAUNCHED_PIDS.discard(proc.pid)
        if code not in (None, 0):
            with h.LOCK:
                h.event(p['name'] + ': the game did not start directly (exit %s); opened the launcher instead' % code)
                h.persist()
            _open_launcher(exe)
    threading.Thread(target=watch, daemon=True).start()
    return True


GAME_WINDOW_EXES = {
    'vodka.exe', 'larp.exe', 'amerasli.exe', 'larp-legacy.exe', 'americas.exe', 'gta6.exe',
    'game_scarlett_master.exe', 'larpmorebetter.exe', 'larpcity.exe',
    'victorysuspect.exe', 'victory-suspect.exe',
}
_LAUNCHED_PIDS = set()


def _running_game_processes():
    """Return running game processes matching GAME_WINDOW_EXES, even before a window is visible."""
    if os.name != 'nt':
        return []
    try:
        import ctypes
        from ctypes import wintypes

        TH32CS_SNAPPROCESS = 0x00000002
        MAX_PATH = 260

        class PROCESSENTRY32W(ctypes.Structure):
            _fields_ = [
                ('dwSize', wintypes.DWORD),
                ('cntUsage', wintypes.DWORD),
                ('th32ProcessID', wintypes.DWORD),
                ('th32DefaultHeapID', ctypes.c_size_t),
                ('th32ModuleID', wintypes.DWORD),
                ('cntThreads', wintypes.DWORD),
                ('th32ParentProcessID', wintypes.DWORD),
                ('pcPriClassBase', wintypes.LONG),
                ('dwFlags', wintypes.DWORD),
                ('szExeFile', wintypes.WCHAR * MAX_PATH),
            ]

        kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        kernel32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
        kernel32.Process32FirstW.restype = wintypes.BOOL
        kernel32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
        kernel32.Process32NextW.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL

        snap = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        invalid = ctypes.c_void_p(-1).value
        if not snap or snap == invalid:
            return []
        procs = []
        try:
            entry = PROCESSENTRY32W()
            entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
            ok = kernel32.Process32FirstW(snap, ctypes.byref(entry))
            while ok:
                exe_name = str(entry.szExeFile)
                if exe_name.lower() in GAME_WINDOW_EXES:
                    procs.append({'pid': int(entry.th32ProcessID), 'process': exe_name})
                ok = kernel32.Process32NextW(snap, ctypes.byref(entry))
        finally:
            kernel32.CloseHandle(snap)
        return procs
    except Exception:
        return []


def _terminate_pid(pid):
    """Force-terminate a Windows process tree via taskkill, falling back to TerminateProcess."""
    if os.name != 'nt' or not pid:
        return
    try:
        subprocess.run(
            ['taskkill', '/PID', str(pid), '/T', '/F'],
            capture_output=True, text=True, timeout=5,
            creationflags=NO_WINDOW,
        )
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        import ctypes
        from ctypes import wintypes
        PROCESS_TERMINATE = 0x0001
        kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
        kernel32.TerminateProcess.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL
        hproc = kernel32.OpenProcess(PROCESS_TERMINATE, False, int(pid))
        if hproc:
            try:
                kernel32.TerminateProcess(hproc, 1)
            finally:
                kernel32.CloseHandle(hproc)
    except Exception:
        pass


def _visible_game_windows():
    """Return visible top-level Windows belonging to known GTA/runner game executables."""
    if os.name != 'nt':
        return []
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        windows = []

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def enum_cb(hwnd, _lparam):
            if not user32.IsWindowVisible(hwnd):
                return True
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if not pid.value:
                return True
            hproc = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
            if not hproc:
                return True
            try:
                buf = ctypes.create_unicode_buffer(1024)
                size = wintypes.DWORD(len(buf))
                if not kernel32.QueryFullProcessImageNameW(hproc, 0, buf, ctypes.byref(size)):
                    return True
                exe_name = Path(buf.value).name
            finally:
                kernel32.CloseHandle(hproc)
            if exe_name.lower() not in GAME_WINDOW_EXES:
                return True
            tlen = user32.GetWindowTextLengthW(hwnd)
            tbuf = ctypes.create_unicode_buffer(tlen + 1)
            if tlen > 0:
                user32.GetWindowTextW(hwnd, tbuf, tlen + 1)
            rect = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            if (rect.right - rect.left) <= 0 or (rect.bottom - rect.top) <= 0:
                return True
            windows.append({'hwnd': int(hwnd), 'pid': int(pid.value), 'process': exe_name, 'title': tbuf.value.strip()})
            return True

        user32.EnumWindows(enum_cb, 0)
        return windows
    except Exception:
        return []


def running_game():
    """Return status dict describing whether a game window or process is currently running."""
    wins = _visible_game_windows()
    procs = _running_game_processes()
    if not wins and not procs:
        return {'running': False, 'pid': 0, 'process': '', 'title': '', 'pids': []}
    pids = list(dict.fromkeys([w['pid'] for w in wins] + [p['pid'] for p in procs]))
    if wins:
        first = wins[0]
        return {
            'running': True,
            'pid': first['pid'],
            'process': first['process'],
            'title': first['title'] or first['process'],
            'pids': pids,
        }
    first = procs[0]
    return {
        'running': True,
        'pid': first['pid'],
        'process': first['process'],
        'title': first['process'],
        'pids': pids,
    }


def stop_game(h=None):
    """Close any open game windows cleanly, then force-terminate all remaining game processes."""
    wins = _visible_game_windows()
    procs = _running_game_processes()
    all_pids = list(dict.fromkeys([w['pid'] for w in wins] + [p['pid'] for p in procs] + list(_LAUNCHED_PIDS)))
    names = list(dict.fromkeys([w['title'] or w['process'] for w in wins] + [p['process'] for p in procs]))
    if not all_pids:
        return {'stopped': [], 'runningGame': running_game()}
    if os.name == 'nt':
        if wins:
            try:
                import ctypes
                WM_CLOSE = 0x0010
                for w in wins:
                    ctypes.windll.user32.PostMessageW(w['hwnd'], WM_CLOSE, 0, 0)
            except Exception:
                pass
            deadline = time.time() + 0.6
            while time.time() < deadline:
                if not _running_game_processes() and not _visible_game_windows():
                    break
                time.sleep(0.1)
        kill_pids = list(dict.fromkeys(
            [p['pid'] for p in _running_game_processes()]
            + [w['pid'] for w in _visible_game_windows()]
            + all_pids
        ))
        for pid in kill_pids:
            _terminate_pid(pid)
        _LAUNCHED_PIDS.clear()
        deadline = time.time() + 0.6
        while time.time() < deadline:
            if not _running_game_processes() and not _visible_game_windows():
                break
            time.sleep(0.1)
    stopped_names = names or ['Game']
    if h is not None and stopped_names:
        with h.LOCK:
            h.event('Stopped ' + ', '.join(stopped_names[:2]))
            h.persist()
    return {'stopped': stopped_names, 'runningGame': running_game()}
