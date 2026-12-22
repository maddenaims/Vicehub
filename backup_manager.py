"""Selective Vicehub data backup (.zip) export and safe restore with pre-restore rollback."""
import json, shutil, time, uuid, zipfile
from pathlib import Path

SECTIONS = {
    'config': {'label': 'Launchers & Hub Settings', 'paths': ['workspace-v2.json', 'state.json', 'mod-load-order.json', 'playtime.json', 'desktop-prefs.json']},
    'saves': {'label': 'Save Vault & Auto-Grab Config', 'paths': ['saves', 'save-auto-grab.json']},
    'mods': {'label': 'Mod Library Packages', 'paths': ['packages']},
    'loadouts': {'label': 'Mod Loadouts', 'paths': ['mod-loadouts']},
    'presets': {'label': 'Settings Presets', 'paths': ['presets']},
    'artwork': {'label': 'Custom Themes & Card Photos', 'paths': ['custom-art', 'hub-custom.json']},
}


def _backups_dir(h):
    d = h.DATA / 'hub-backups'
    d.mkdir(parents=True, exist_ok=True)
    return d


def summary(h):
    """Return available backup sections with file counts and sizes, plus existing backup archives."""
    sections = []
    for key, meta in SECTIONS.items():
        files = 0
        total_bytes = 0
        for rel in meta['paths']:
            p = h.DATA / rel
            if p.is_file():
                files += 1
                try:
                    total_bytes += p.stat().st_size
                except OSError:
                    pass
            elif p.is_dir():
                for fp in p.rglob('*'):
                    if fp.is_file() and not fp.is_symlink():
                        files += 1
                        try:
                            total_bytes += fp.stat().st_size
                        except OSError:
                            pass
        sections.append(dict(id=key, label=meta['label'], files=files, bytes=total_bytes))

    archives = []
    bdir = _backups_dir(h)
    for zf in sorted(bdir.glob('*.zip'), key=lambda x: x.stat().st_mtime, reverse=True):
        try:
            st = zf.stat()
            manifest = {}
            with zipfile.ZipFile(zf, 'r') as z:
                if 'vicehub-backup.json' in z.namelist():
                    manifest = json.loads(z.read('vicehub-backup.json').decode('utf-8'))
            archives.append(dict(
                name=zf.name,
                path=str(zf),
                size=st.st_size,
                created=manifest.get('created') or time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(st.st_mtime)),
                sections=manifest.get('sections', []),
                version=manifest.get('version', ''),
            ))
        except Exception:
            continue
    return dict(sections=sections, backups=archives, backupsDir=str(bdir))


def create_backup(h, args):
    chosen = [s for s in (args.get('sections') or list(SECTIONS.keys())) if s in SECTIONS]
    if not chosen:
        raise ValueError('Select at least one section to back up.')
    label = str(args.get('label') or '').strip()
    slug = ''.join(c if c.isalnum() or c in ('-', '_') else '-' for c in label).strip('-')[:40]
    stamp = time.strftime('%Y%m%d-%H%M%S')
    fname = f'vicehub-backup-{stamp}' + (f'-{slug}' if slug else '') + '.zip'
    out_path = _backups_dir(h) / fname
    tmp_path = out_path.with_suffix('.zip.tmp')

    version = ''
    vf = h.HOME / 'VERSION'
    if vf.is_file():
        version = vf.read_text(encoding='utf-8').strip()

    file_count = 0
    try:
        with zipfile.ZipFile(tmp_path, 'w', zipfile.ZIP_DEFLATED) as z:
            for key in chosen:
                for rel in SECTIONS[key]['paths']:
                    src = h.DATA / rel
                    if src.is_file() and not src.is_symlink():
                        z.write(src, 'data/' + rel)
                        file_count += 1
                    elif src.is_dir() and not src.is_symlink():
                        for fp in src.rglob('*'):
                            if fp.is_file() and not fp.is_symlink():
                                arc = 'data/' + fp.relative_to(h.DATA).as_posix()
                                z.write(fp, arc)
                                file_count += 1
            manifest = dict(
                format='vicehub-backup-v1',
                version=version,
                created=time.strftime('%Y-%m-%d %H:%M:%S'),
                sections=chosen,
                fileCount=file_count,
            )
            z.writestr('vicehub-backup.json', json.dumps(manifest, indent=2))
        tmp_path.replace(out_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise

    h.event(f'Created hub backup {fname} ({len(chosen)} sections, {file_count} files)')
    return dict(name=fname, path=str(out_path), size=out_path.stat().st_size, sections=chosen, fileCount=file_count)


def _validate_zip_path(member):
    norm = member.replace('\\', '/')
    if norm.startswith('/') or '..' in norm.split('/') or ':' in norm:
        raise ValueError('Unsafe path inside backup archive: ' + member)
    return norm


def restore_backup(h, args):
    name = Path(str(args.get('name') or '')).name
    if not name or not name.endswith('.zip'):
        raise ValueError('Choose a backup ZIP to restore.')
    zpath = (_backups_dir(h) / name).resolve()
    if not zpath.is_file() or not zpath.is_relative_to(_backups_dir(h).resolve()):
        raise ValueError('Backup archive not found.')

    # Create a quick automatic safety backup of config/saves/loadouts/presets before restoring
    if not args.get('skipSafetyBackup'):
        try:
            create_backup(h, {'sections': ['config', 'saves', 'loadouts', 'presets'], 'label': 'pre-restore'})
        except Exception:
            pass

    restored_files = 0
    with zipfile.ZipFile(zpath, 'r') as z:
        if 'vicehub-backup.json' not in z.namelist():
            raise ValueError('This ZIP is not a valid Vicehub backup archive.')
        manifest = json.loads(z.read('vicehub-backup.json').decode('utf-8'))
        allowed_sections = args.get('sections') or manifest.get('sections') or list(SECTIONS.keys())
        allowed_prefixes = []
        for sec in allowed_sections:
            if sec in SECTIONS:
                for rel in SECTIONS[sec]['paths']:
                    allowed_prefixes.append('data/' + rel)

        for info in z.infolist():
            if info.is_dir() or info.filename == 'vicehub-backup.json':
                continue
            norm = _validate_zip_path(info.filename)
            if not norm.startswith('data/'):
                continue
            if not any(norm == pref or norm.startswith(pref + '/') for pref in allowed_prefixes):
                continue
            rel = norm[len('data/'):]
            dest = (h.DATA / rel).resolve()
            if not dest.is_relative_to(h.DATA.resolve()):
                raise ValueError('Backup target escapes hub data folder.')
            dest.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, dest.open('wb') as out:
                shutil.copyfileobj(src, out)
            restored_files += 1

    # Reload in-memory state if workspace-v2.json/state.json was restored
    for cand in (h.DATA / 'workspace-v2.json', h.DATA / 'state.json'):
        if cand.is_file() and 'config' in allowed_sections:
            try:
                h.state = json.loads(cand.read_text(encoding='utf-8'))
                break
            except Exception:
                pass
    h.event(f'Restored hub backup {name} ({restored_files} files)')
    return dict(name=name, restoredFiles=restored_files, sections=allowed_sections)


def delete_backup(h, args):
    name = Path(str(args.get('name') or '')).name
    zpath = (_backups_dir(h) / name).resolve()
    if not zpath.is_file() or not zpath.is_relative_to(_backups_dir(h).resolve()):
        raise ValueError('Backup archive not found.')
    zpath.unlink()
    h.event('Deleted hub backup ' + name)


def action(h, name, args):
    if name == 'backup-create':
        return create_backup(h, args)
    if name == 'backup-restore':
        return restore_backup(h, args)
    if name == 'backup-delete':
        delete_backup(h, args)
        return {'ok': True}
    raise ValueError('Unknown backup action.')
