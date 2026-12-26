"""Mod loadouts (profiles), file-level conflict inspector/resolution, and inline mod config editor."""
import hashlib, json, re, shutil, uuid
from pathlib import Path
import mod_manager
import settings_manager

CONFIG_EXTS = {'.ini', '.toml', '.json', '.xml', '.cfg', '.txt'}
IGNORED_CONFIG_NAMES = {
    'readme.txt', 'license.txt', 'licence.txt', 'changelog.txt',
    'manifest.txt', 'version.txt', 'credits.txt', 'notes.txt',
    'install.txt', 'instructions.txt', 'origin.txt',
}
MAX_CONFIG_BYTES = 512 * 1024


def _loadouts_dir(h):
    d = h.DATA / 'mod-loadouts'
    d.mkdir(parents=True, exist_ok=True)
    return d


def _saved_configs_dir(h):
    d = _loadouts_dir(h) / 'saved-configs'
    d.mkdir(parents=True, exist_ok=True)
    return d


def _load_order_path(h):
    return h.DATA / 'mod-load-order.json'


def _read_load_order(h):
    p = _load_order_path(h)
    if not p.is_file():
        return {}
    try:
        data = json.loads(p.read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_load_order(h, data):
    p = _load_order_path(h)
    tmp = p.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(data, indent=2), encoding='utf-8')
    tmp.replace(p)


def _profile_by_id(h, profile_id):
    p = next((x for x in h.state.get('profiles', []) if x['id'] == profile_id), None)
    if not p:
        raise ValueError('Launcher not found.')
    return p


def _installed_zip_mods_for_profile(h, profile_id):
    """Return list of (pkg_dict, installation_dict) for non-installer hub mods installed on profile_id."""
    out = []
    for pkg in mod_manager.listing(h):
        if pkg.get('kind') == 'installer':
            continue
        ins = next((i for i in pkg.get('installations', []) if i['profile'] == profile_id), None)
        if ins:
            out.append((pkg, ins))
    return out


def _master_list_path(h):
    return h.DATA / 'mod-master-list.json'


def _read_master_list(h):
    p = _master_list_path(h)
    if not p.is_file():
        return []
    try:
        data = json.loads(p.read_text(encoding='utf-8'))
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def _write_master_list(h, items):
    p = _master_list_path(h)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(items, indent=2), encoding='utf-8')
    tmp.replace(p)


def _norm_url(url):
    return str(url or '').strip().rstrip('/').lower()


def _pkg_by_source(pkgs):
    by_src = {}
    for m in pkgs.values():
        src = _norm_url(m.get('source', ''))
        if src and m.get('kind')!='installer':
            by_src[src] = m
    return by_src


def _entry_key(e):
    if e.get('mod'):
        return 'pkg:' + str(e['mod'])
    if e.get('url') or e.get('source'):
        return 'url:' + _norm_url(e.get('url') or e.get('source'))
    return 'name:' + str(e.get('name', '')).strip().lower()


def _resolve_loadout_entry(entry, pkgs, by_src):
    mid = str(entry.get('mod') or '').strip()
    url = str(entry.get('url') or entry.get('source') or '').strip()
    if mid and mid in pkgs:
        pkg = pkgs[mid]
        return dict(
            mod=mid,
            name=pkg['name'],
            mode=entry.get('mode', 'mods'),
            prefix=entry.get('prefix', ''),
            url=pkg.get('source', url),
            author=entry.get('author', ''),
            image=entry.get('image', ''),
            pendingDownload=False,
            missing=False,
        )
    if url and _norm_url(url) in by_src:
        pkg = by_src[_norm_url(url)]
        return dict(
            mod=pkg['id'],
            name=pkg['name'],
            mode=entry.get('mode', 'mods'),
            prefix=entry.get('prefix', ''),
            url=pkg.get('source', url),
            author=entry.get('author', ''),
            image=entry.get('image', ''),
            pendingDownload=False,
            missing=False,
        )
    if entry.get('pendingDownload') or (url and not mid):
        return dict(
            mod='',
            name=entry.get('name', 'Queued mod'),
            mode=entry.get('mode', 'mods'),
            prefix=entry.get('prefix', ''),
            url=url,
            author=entry.get('author', ''),
            image=entry.get('image', ''),
            pendingDownload=True,
            missing=False,
        )
    return dict(
        mod=mid,
        name=entry.get('name', 'Missing mod'),
        mode=entry.get('mode', 'mods'),
        prefix=entry.get('prefix', ''),
        url=url,
        author=entry.get('author', ''),
        image=entry.get('image', ''),
        pendingDownload=False,
        missing=True,
    )


def master_list_view(h, *, include_ids=False):
    """Unified master mod list: every mod in at least one loadout + explicitly staged/browsed mods."""
    pkgs = {m['id']: m for m in mod_manager.listing(h) if m.get('kind') != 'installer'}
    by_src = _pkg_by_source(pkgs)
    items_map = {}

    def ensure_item(key, base):
        if key not in items_map:
            items_map[key] = dict(
                key=key,
                type=base.get('type', 'browsed'),
                mod=base.get('mod', ''),
                stagedId=base.get('stagedId', ''),
                name=base.get('name', 'Mod'),
                url=base.get('url', ''),
                author=base.get('author', ''),
                version=base.get('version', ''),
                image=base.get('image', ''),
                downloaded=bool(base.get('downloaded')),
                missing=bool(base.get('missing')),
                staged=bool(base.get('staged')),
                loadouts=[],
                addedAt=base.get('addedAt', ''),
            )
        else:
            cur = items_map[key]
            if base.get('staged'):
                cur['staged'] = True
                cur['stagedId'] = base.get('stagedId') or cur['stagedId']
            if not cur['url'] and base.get('url'):
                cur['url'] = base['url']
            if not cur['image'] and base.get('image'):
                cur['image'] = base['image']
            if not cur['author'] and base.get('author'):
                cur['author'] = base['author']
            if not cur['version'] and base.get('version'):
                cur['version'] = base['version']
            if base.get('downloaded') and not cur['downloaded']:
                cur['downloaded'] = True
                cur['type'] = 'package'
                cur['mod'] = base.get('mod', cur['mod'])
                cur['missing'] = False
        if include_ids and base.get('stagedId'):
            items_map[key].setdefault('stagedIds', []).append(base['stagedId'])
        return items_map[key]

    # 1. Include every mod currently in at least one saved loadout.
    for lo in loadouts_listing(h):
        ref = dict(id=lo['id'], name=lo['name'], launcher=lo['launcher'])
        for e in lo.get('mods') or []:
            k = _entry_key(e)
            is_pkg = bool(e.get('mod')) and e['mod'] in pkgs
            it = ensure_item(k, dict(
                type='package' if is_pkg else 'browsed',
                mod=e.get('mod', ''),
                name=e.get('name', 'Mod'),
                url=e.get('url', ''),
                author=e.get('author', ''),
                image=e.get('image', ''),
                downloaded=is_pkg,
                missing=bool(e.get('missing')),
            ))
            if not any(x['id'] == ref['id'] for x in it['loadouts']):
                it['loadouts'].append(ref)

    # 2. Merge explicitly added/staged master list entries (e.g. from Browse Mods or Library).
    for raw in _read_master_list(h):
        mid = str(raw.get('mod') or '').strip()
        url = str(raw.get('url') or '').strip()
        if mid and mid in pkgs:
            pkg = pkgs[mid]
            k = 'pkg:' + mid
            ensure_item(k, dict(
                type='package',
                mod=mid,
                stagedId=raw.get('id', ''),
                name=pkg['name'],
                url=pkg.get('source', url),
                author=raw.get('author', ''),
                version=raw.get('version', ''),
                image=raw.get('image', ''),
                downloaded=True,
                staged=True,
                addedAt=raw.get('addedAt', ''),
            ))
        elif url and _norm_url(url) in by_src:
            pkg = by_src[_norm_url(url)]
            k = 'pkg:' + pkg['id']
            ensure_item(k, dict(
                type='package',
                mod=pkg['id'],
                stagedId=raw.get('id', ''),
                name=pkg['name'],
                url=pkg.get('source', url),
                author=raw.get('author', ''),
                version=raw.get('version', ''),
                image=raw.get('image', ''),
                downloaded=True,
                staged=True,
                addedAt=raw.get('addedAt', ''),
            ))
        else:
            k = 'url:' + _norm_url(url) if url else 'staged:' + str(raw.get('id', ''))
            ensure_item(k, dict(
                type='browsed',
                mod='',
                stagedId=raw.get('id', ''),
                name=raw.get('name', 'Queued mod'),
                url=url,
                author=raw.get('author', ''),
                version=raw.get('version', ''),
                image=raw.get('image', ''),
                downloaded=False,
                staged=True,
                addedAt=raw.get('addedAt', ''),
            ))

    result = list(items_map.values())
    for it in result:
        it['loadoutCount'] = len(it['loadouts'])
        if it['mod'] and it['mod'] in pkgs:
            it['compatibility'] = pkgs[it['mod']].get('compatibility')
            it['installations'] = pkgs[it['mod']].get('installations', [])
    result.sort(key=lambda x: (0 if x['loadoutCount'] else 1, x['name'].lower()))
    return result


def master_list_add(h, args):
    items = _read_master_list(h)
    mid = str(args.get('mod') or '').strip()
    url = str(args.get('url') or '').strip()
    name = str(args.get('name') or '').strip()[:120]
    if not mid and not url:
        raise ValueError('Select a mod package or browsed mod URL to add.')

    pkgs = {m['id']: m for m in mod_manager.listing(h)}
    if mid:
        if mid not in pkgs:
            raise ValueError('Mod package not found in library.')
        pkg = pkgs[mid]
        if any(x.get('mod') == mid for x in items):
            return dict(added=False, already=True, name=pkg['name'])
        entry = dict(
            id=uuid.uuid4().hex,
            type='package',
            mod=mid,
            name=pkg['name'],
            url=pkg.get('source', ''),
            author=str(args.get('author') or '').strip()[:80],
            version=str(args.get('version') or '').strip()[:40],
            image=str(args.get('image') or '').strip()[:500],
            addedAt=h.time.strftime('%Y-%m-%d %H:%M:%S'),
        )
    else:
        if not name:
            raise ValueError('Mod name is required.')
        nu = _norm_url(url)
        if any(_norm_url(x.get('url', '')) == nu for x in items):
            return dict(added=False, already=True, name=name)
        entry = dict(
            id=uuid.uuid4().hex,
            type='browsed',
            mod='',
            name=name,
            url=url,
            author=str(args.get('author') or '').strip()[:80],
            version=str(args.get('version') or '').strip()[:40],
            image=str(args.get('image') or '').strip()[:500],
            addedAt=h.time.strftime('%Y-%m-%d %H:%M:%S'),
        )
    items.append(entry)
    _write_master_list(h, items)
    h.event(f"Added '{entry['name']}' to Master Mod List")
    return dict(added=True, entry=entry)


def master_list_remove(h, args):
    sid = str(args.get('id') or '').strip()
    mid = str(args.get('mod') or '').strip()
    url = _norm_url(args.get('url') or '')
    # Resolve the displayed entry before touching disk. A stale ID must never
    # fall back to a different download with the same source URL.
    def matches(row):
        if sid:
            return row['stagedId'] == sid
        if mid:
            return row['mod'] == mid
        return bool(url) and _norm_url(row['url']) == url

    rows = [x for x in master_list_view(h, include_ids=True) if x['staged'] and matches(x)]
    if not rows:
        return dict(removed=False, name='')
    if len(rows) != 1:
        raise ValueError('Multiple downloads match this source. Select the specific mod in the Master Mod List.')
    row = rows[0]
    if mid and mid != row['mod']:
        raise ValueError('This download changed. Refresh the Master Mod List and try again.')
    if row['loadoutCount']:
        raise ValueError('Remove this mod from its saved loadouts before deleting the download.')
    items = _read_master_list(h)
    kept = [x for x in items if x.get('id') not in row['stagedIds']]
    if row['mod']:
        mod_manager.delete(h, row['mod'])
    _write_master_list(h, kept)
    h.event(f"Removed '{row['name']}' from Master Mod List")
    return dict(removed=True, name=row['name'], deleted=bool(row['mod']))


# ------------------------------------------------------------------ Mod Loadouts (Profiles)

def _infer_loadout_framework(resolved_entries, pkgs, explicit_fw=''):
    """Infer whether a loadout targets 'vise', 'vicehook', 'mixed', or 'any'."""
    explicit = str(explicit_fw or '').strip().lower()
    needs_vise = False
    needs_vh = False
    loader_fws = set()
    for e in (resolved_entries or []):
        mid = e.get('mod') or ''
        pkg = pkgs.get(mid)
        if not pkg:
            continue
        comp = pkg.get('compatibility') or mod_manager.classify_package(pkg.get('files') or [], None, pkg.get('name', ''), pkg.get('source', ''), pkg.get('kind', ''))
        if comp.get('isLoader') and comp.get('loaderFramework') in ('vise', 'vicehook'):
            loader_fws.add(comp['loaderFramework'])
            continue
        compat = set(comp.get('compat') or ['any'])
        if 'any' in compat or ('vise' in compat and 'vicehook' in compat):
            continue
        if 'vise' in compat:
            needs_vise = True
        elif 'vicehook' in compat:
            needs_vh = True
    if 'vise' in loader_fws:
        needs_vise = True
    if 'vicehook' in loader_fws:
        needs_vh = True
    if needs_vise and needs_vh:
        return 'mixed'
    if needs_vise:
        return 'vise'
    if needs_vh:
        return 'vicehook'
    if explicit in ('vise', 'vicehook'):
        return explicit
    return 'any'


def _find_hub_loader_pkg(pkgs, framework):
    if framework not in ('vise', 'vicehook'):
        return None
    return next((pkg for pkg in pkgs.values() if mod_manager.provides(pkg,framework)),None)


def _fw_label(fw):
    return {'vise': 'VISE', 'vicehook': 'ViceHook', 'mixed': 'Mixed', 'none': 'Vanilla', 'any': 'Any'}.get(fw, 'Any')


def _loadout_needs_framework(resolved_entries, pkgs):
    for e in (resolved_entries or []):
        pkg = pkgs.get(e.get('mod') or '')
        if not pkg:
            continue
        comp = pkg.get('compatibility') or mod_manager.classify_package(pkg.get('files') or [], None, pkg.get('name', ''), pkg.get('source', ''), pkg.get('kind', ''))
        if comp.get('isLoader') or 'any' not in (comp.get('compat') or ['any']):
            return True
    return False


def _default_vanilla_fw(want, pkgs, stashed_fws):
    """When applying a framework-agnostic mod loadout to a Vanilla launcher, prefer VISE (runs VISE + ViceHook mods)."""
    if not _loadout_needs_framework(want, pkgs):
        return 'none'
    if 'vise' in stashed_fws or _find_hub_loader_pkg(pkgs, 'vise'):
        return 'vise'
    if 'vicehook' in stashed_fws or _find_hub_loader_pkg(pkgs, 'vicehook'):
        return 'vicehook'
    return 'vise'


def _missing_vise_bridge(h,runner):
    """Match the exact installed core, never a standalone ViceHook download."""
    if not runner or not (runner/'vise_core.dll').is_file(): return None
    if any((d/'ViceHook.dll').exists() for d in (runner,runner/'compat',runner/'plugins')):
        return None
    for pkg in mod_manager.listing(h):
        if not mod_manager.provides(pkg,'vise'): continue
        content=mod_manager.library(h)/pkg['id']/'content'
        for rel in pkg['files']:
            if Path(rel).name.lower()!='vise_core.dll': continue
            core=content/mod_manager.safe_name(rel)
            bridge=core.parent/'ViceHook.dll'
            if not core.is_file() or not bridge.is_file(): continue
            if h.digest(core)==h.digest(runner/'vise_core.dll'):
                return bridge
    return None


def _missing_vise_library(h, runner):
    """Use only the library shipped alongside an identical VISE core."""
    if not runner or not (runner/'vise_core.dll').is_file(): return {}
    for pkg in mod_manager.listing(h):
        if not mod_manager.provides(pkg,'vise'): continue
        content=mod_manager.library(h)/pkg['id']/'content'
        for rel in pkg['files']:
            if Path(rel).name.lower()!='vise_core.dll': continue
            core=content/mod_manager.safe_name(rel)
            lib=core.parent/'scripts'/'lib'
            if not core.is_file() or not lib.is_dir(): continue
            if h.digest(core)!=h.digest(runner/'vise_core.dll'): continue
            missing={}
            for name in pkg['files']:
                source=content/mod_manager.safe_name(name)
                if not source.is_relative_to(lib) or source.suffix.lower() not in ('.luau','.png'): continue
                relative=source.relative_to(core.parent).as_posix()
                if (runner/relative).exists(): continue
                if source.is_file() and not any(x.is_symlink() or x.is_junction() for x in (source,*source.parents)):
                    missing[relative]=source
            return missing
    return {}


def _vise_library_plan(h,runner,owned):
    missing=_missing_vise_library(h,runner)
    return {rel:h.digest(src) for rel,src in missing.items() if runner/rel not in owned}


def _restore_vise_library(h,runner,plan):
    available=_missing_vise_library(h,runner)
    for rel,revision in plan.items():
        source=available.get(rel)
        if not source or h.digest(source)!=revision:
            raise ValueError('VISE files changed. Check mods again before restoring scripts.')
        dest=runner/rel
        mod_manager.remember(dest)
        dest.parent.mkdir(parents=True,exist_ok=True)
        with source.open('rb') as src, dest.open('xb') as out:
            shutil.copyfileobj(src,out)
        if h.digest(dest)!=revision: raise ValueError('Could not verify '+rel)


def health(h, profile_id, quick=False):
    p = _profile_by_id(h,profile_id)
    info = mod_manager.detect_framework(p)
    rows = []
    repairs = []
    owned = set()
    if Path(p.get('exe') or '').name.lower() == 'amerlauncher.exe':
        import save_manager
        root = Path(p['exe']).parent
        mods = root / 'mods'
        issues = []
        try:
            disabled = save_manager.amer_settings(root).get('disabled_mods', '')
            if disabled:
                issues.append('Disabled in AMER: ' + disabled + '. Enable wanted files in AMER Mods.')
        except (OSError, ValueError):
            issues.append('Cannot read AMER launcher-config.ini')
        if p.get('mods') and Path(p['mods']).resolve() != mods.resolve():
            issues.append('Set the AMER mods folder to ' + str(mods) + ' and reapply the loadout.')
        if info['hasVise']:
            for file in ('vise_core.dll', 'xinput1_4.dll'):
                if not (root / 'bin' / file).is_file():
                    issues.append('Missing bin/' + file + ' beside the AMER runner')
        if (mods / 'Kerosene.asi').is_file() and not (mods / 'ViceHook.dll').is_file():
            issues.append('Kerosene in mods needs mods/ViceHook.dll. With VISE use bin/plugins instead.')
        if issues:
            rows.append(dict(name='AMER startup', issues=issues))
    for pkg,ins in _installed_zip_mods_for_profile(h,profile_id):
        comp = pkg['compatibility']
        if comp.get('isLoader') and comp['loaderFramework'] in info['stashedFrameworks']:
            continue
        issues = []
        if _misplaced(pkg,ins,p,info['framework']):
            issues.append('Wrong folder for this loader. Reapply the loadout to move the files.')
        for f in ins['files']:
            path = Path(f['target'])
            owned.add(path)
            if mod_manager.package_document(f.get('relative','')) and f.get('overriddenBy'): continue
            if f.get('overriddenBy'):
                issues.append('Overridden by another mod: '+path.name)
            elif not path.is_file() and _turned_off(path):
                continue
            elif not path.is_file() or (not quick and not _is_config_file(path) and h.digest(path)!=f.get('hash')):
                issues.append(('Modified: ' if path.is_file() else 'Missing: ')+f['relative'])
                if not quick and not path.is_symlink() and not path.is_junction():
                    root = mod_manager.library(h)/pkg['id']
                    source = _repair_source(h,root,pkg,ins,f)
                    if source:
                        repairs.append(dict(mod=pkg['id'],installation=ins['id'],relative=f['relative'],
                                            revision=h.digest(path) if path.is_file() else None))
        compat = mod_manager.check_compatibility(pkg,p)
        if not compat['compatible']: issues.append(compat['reason'])
        deps = mod_manager.check_dependencies(h,pkg,p)
        if deps['missing']: issues.append('Needs '+ ' or '.join(x['name'] for x in deps['missing']))
        rows.append(dict(mod=pkg['id'],name=pkg['name'],issues=issues,missing=deps['missing']))
    outside = []
    runner = mod_manager.runner_bin_dir(p)
    if info['framework']=='vise' and runner and (runner/'ViceHook.dll') not in owned:
        bridge=_missing_vise_bridge(h,runner)
        if bridge:
            rows.append(dict(name='VISE compatibility bridge',issues=['Missing ViceHook.dll beside vise_core.dll. ViceHook plugins cannot load.']))
            repairs.append(dict(bridge=True,relative='VISE compatibility bridge (ViceHook.dll)',revision=h.digest(bridge)))
    if info['framework']=='vise' and runner:
        scripts=_vise_library_plan(h,runner,owned)
        if scripts:
            label=f"VISE shared library ({len(scripts)} missing files)"
            names=[Path(rel).name for rel in scripts]
            rows.append(dict(name=label,issues=[', '.join(names[:5])+(' and more' if len(names)>5 else '')]))
            repairs.append(dict(viseLibrary=scripts,relative=label))
    folders = [Path(p['mods'])] if p.get('mods') else []
    if runner: folders.extend([runner/'scripts',runner/'plugins'])
    for folder in set(folders) if not quick else ():
        if folder.is_dir() and not folder.is_junction() and not folder.is_symlink():
            outside.extend(x.name for x in folder.iterdir() if x.is_file() and x not in owned
                           and x.suffix.lower() in ('.asi','.lua','.luau','.vmod','.dll'))
    return dict(rows=rows, repairs=repairs, external=sorted(set(outside)), framework=info)


def _repair_source(h,root,pkg,ins,rec):
    # Do not substitute a different version or guess between similarly named assets.
    src=_find_package_default(root,pkg,ins,rec['relative'])
    if src and not src.is_symlink() and h.digest(src)==rec.get('hash'):
        return src
    if _is_config_file(rec['relative']):
        saved=_saved_configs_dir(h)/ins['profile']/pkg['id']/mod_manager.safe_name(rec['relative'])
        if saved.is_file() and h.digest(saved)==rec.get('hash'): return saved
    return None


def repair_files(h,args):
    profile=_profile_by_id(h,args['profile'])
    mod_manager.validate_launcher(h,profile)
    if hasattr(h,'save_manager') and h.save_manager.running_game().get('running'):
        raise ValueError('Close the game before repairing files.')
    requested=args.get('repairs') or []
    if not requested: raise ValueError('Check mods again to select missing or changed files.')
    pkgs={pkg['id']:(pkg,ins) for pkg,ins in _installed_zip_mods_for_profile(h,profile['id'])}
    info=mod_manager.detect_framework(profile)
    with mod_manager.reversible_switch(h):
        for item in requested:
            if item.get('viseLibrary'):
                if info['framework']!='vise': raise ValueError('VISE is no longer enabled.')
                _restore_vise_library(h,mod_manager.runner_bin_dir(profile),item['viseLibrary'])
                continue
            if item.get('bridge'):
                runner=mod_manager.runner_bin_dir(profile)
                source=_missing_vise_bridge(h,runner)
                if info['framework']!='vise' or not source or h.digest(source)!=item['revision']:
                    raise ValueError('Loader changed. Check mods again.')
                dest=runner/'ViceHook.dll'
                mod_manager.remember(dest)
                h.backup_copy(source,dest)
                if h.digest(dest)!=item['revision']: raise ValueError('Bridge verification failed.')
                continue
            pkg,ins=pkgs[item['mod']]
            comp=pkg['compatibility']
            if comp.get('isLoader') and (comp['loaderFramework'] in info['stashedFrameworks'] or
                    info['framework'] not in ('none',comp['loaderFramework'])):
                raise ValueError('The loader is disabled. Apply its loadout to enable it.')
            rec=next((f for f in ins['files'] if f['relative']==item['relative']),None)
            if ins['id']!=item['installation'] or not rec or rec.get('overriddenBy'):
                raise ValueError('Installation changed. Check mods again.')
            dest=Path(rec['target'])
            mod_manager.remember(dest)
            if dest.exists():
                if _is_config_file(dest) or h.digest(dest)!=item['revision']:
                    raise ValueError('File changed since review. Check mods again.')
            elif item['revision'] is not None:
                raise ValueError('File moved since review. Check mods again.')
            source=_repair_source(h,mod_manager.library(h)/pkg['id'],pkg,ins,rec)
            if not source: raise ValueError('Original file unavailable. Reimport '+pkg['name']+'.')
            h.backup_copy(source,dest)
            if h.digest(dest)!=rec['hash']: raise ValueError('Could not verify '+dest.name)
        h.event(f"Repaired {len(requested)} mod files on {profile['name']}")


def loadouts_listing(h, profile_id=''):
    folder = _loadouts_dir(h)
    pkgs = {m['id']: m for m in mod_manager.listing(h)}
    by_src = _pkg_by_source(pkgs)
    installed_by_profile = {}
    for m in pkgs.values():
        if m.get('kind') == 'installer':
            continue
        for ins in m.get('installations', []):
            installed_by_profile.setdefault(ins['profile'], set()).add(m['id'])
    fw_by_profile = {p['id']: mod_manager.detect_framework(p)['framework'] for p in h.state.get('profiles', [])}

    items = []
    for f in sorted(folder.glob('*.json'), key=lambda x: x.stat().st_mtime, reverse=True):
        try:
            data = json.loads(f.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        pid = data.get('profile', '')
        prof = next((p for p in h.state.get('profiles', []) if p['id'] == pid), None)
        resolved = [_resolve_loadout_entry(e, pkgs, by_src) for e in (data.get('mods') or [])]
        want_ids = {e['mod'] for e in resolved if e['mod']}
        missing = [e['name'] for e in resolved if e.get('missing')]
        pending = [e['name'] for e in resolved if e.get('pendingDownload')]
        lo_fw = _infer_loadout_framework(resolved, pkgs, data.get('framework', ''))
        matches = []
        if not missing and not pending and lo_fw!='mixed':
            for target_id, framework in fw_by_profile.items():
                if not resolved and framework!='none': continue
                if framework=='conflict' or lo_fw in ('vise','vicehook') and lo_fw!=framework: continue
                if framework=='none' and _loadout_needs_framework(resolved,pkgs): continue
                current = installed_by_profile.get(target_id,set())
                if not want_ids.issubset(current): continue
                if any(i.get('mode','mods')!=e['mode'] or i.get('prefix','')!=e['prefix']
                       for e in resolved if not pkgs[e['mod']]['compatibility'].get('isLoader')
                       for i in pkgs[e['mod']]['installations'] if i['profile']==target_id): continue
                extra = [pkgs[mid] for mid in current-want_ids if not pkgs[mid]['compatibility'].get('isLoader')]
                target_profile = _profile_by_id(h,target_id)
                deps = _requirements(h,resolved,pkgs,framework)
                if not all(mod_manager.dependency_present(target_profile,k) for k in deps): continue
                if any(not any(mod_manager.provides(m,k) for k in deps) for m in extra): continue
                if any(_needs_repair(ins) or _misplaced(pkgs[mid],ins,target_profile,framework) for mid in want_ids for ins in pkgs[mid]['installations']
                       if ins['profile']==target_id): continue
                matches.append(target_id)
        items.append(dict(
            id=data['id'],
            name=data.get('name', 'Loadout'),
            profile=pid,
            launcher=prof['name'] if prof else data.get('launcher', 'Unknown launcher'),
            profileExists=bool(prof),
            created=data.get('created', ''),
            updated=data.get('updated', data.get('created', '')),
            framework=lo_fw,
            frameworkLabel=_fw_label(lo_fw),
            mods=resolved,
            count=len(resolved),
            missingCount=len(missing),
            pendingCount=len(pending),
            active=profile_id in matches if profile_id else bool(matches), matchingProfiles=matches,
        ))
    items.sort(key=lambda x: (not x['active'], x['launcher'].lower(), x['name'].lower()))
    return items


def _read_loadout(h, lid):
    if not re.fullmatch('[a-f0-9]{32}', str(lid or '')):
        raise ValueError('Invalid loadout ID.')
    path = _loadouts_dir(h) / f'{lid}.json'
    if not path.is_file():
        raise ValueError('Mod loadout not found.')
    return path, json.loads(path.read_text(encoding='utf-8'))


def _loadout_named(h, name):
    for path in _loadouts_dir(h).glob('*.json'):
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        if str(data.get('name', '')).strip().casefold() == name.casefold():
            yield path.stem


def capture_loadout(h, args):
    # Only snapshots need a source launcher. Library lists have no install target.
    p = _profile_by_id(h, args['profile']) if args.get('profile') else None
    if not p and not (args.get('empty') or isinstance(args.get('mods'), list)):
        raise ValueError('Choose a launcher to copy installed mods.')
    name = str(args.get('name') or '').strip()
    if not name:
        raise ValueError('Give the mod loadout a name.')
    if len(name) > 80:
        name = name[:80]

    existing_id = str(args.get('id') or '').strip()
    now = h.time.strftime('%Y-%m-%d %H:%M:%S')
    matches = list(_loadout_named(h, name))
    if len(matches) > 1 or (existing_id and matches and existing_id not in matches):
        raise ValueError('Another loadout already has that name. Choose a different name.')
    existing_id = existing_id or next(iter(matches), '')
    if existing_id:
        path, prev = _read_loadout(h, existing_id)
        lid = prev['id']
        created = prev.get('created', now)
    else:
        lid = uuid.uuid4().hex
        path = _loadouts_dir(h) / f'{lid}.json'
        created = now

    if args.get('empty'):
        entries = []
    elif isinstance(args.get('mods'), list):
        pkgs = {m['id']: m for m in mod_manager.listing(h)}
        by_src = _pkg_by_source(pkgs)
        entries = []
        seen = set()
        for raw in args['mods']:
            if isinstance(raw, dict):
                mid = str(raw.get('mod') or '').strip()
                url = str(raw.get('url') or raw.get('source') or '').strip()
                rname = str(raw.get('name') or '').strip()[:120]
                mode = raw.get('mode') or 'mods'
                prefix = raw.get('prefix') or ''
                author = str(raw.get('author') or '').strip()[:80]
                image = str(raw.get('image') or '').strip()[:500]
            else:
                mid = str(raw or '').strip()
                url = ''
                rname = ''
                mode = 'mods'
                prefix = ''
                author = ''
                image = ''
            if (not mid or mid not in pkgs) and url and _norm_url(url) in by_src:
                mid = by_src[_norm_url(url)]['id']
            if mid and mid in pkgs:
                pkg = pkgs[mid]
                if pkg.get('kind') == 'installer':
                    continue
                key = 'pkg:' + mid
                if key in seen:
                    continue
                seen.add(key)
                ins = next((i for i in pkg.get('installations', []) if i['profile'] == p['id']), None) if p else None
                entries.append(dict(
                    mod=mid,
                    name=pkg['name'],
                    mode=(raw.get('mode') if isinstance(raw, dict) else None) or (ins.get('mode') if ins else mode),
                    prefix=(raw.get('prefix') if isinstance(raw, dict) else None) or (ins.get('prefix') if ins else prefix),
                    url=pkg.get('source', url),
                    author=author,
                    image=image,
                ))
            elif mid and not url:
                if 'pkg:'+mid not in seen:
                    seen.add('pkg:'+mid)
                    entries.append(dict(mod=mid,name=rname or 'Missing mod',mode=mode,prefix=prefix,url=''))
            elif url:
                key = 'url:' + _norm_url(url)
                if key in seen:
                    continue
                seen.add(key)
                entries.append(dict(
                    mod='',
                    name=rname or 'Queued mod',
                    mode=mode,
                    prefix=prefix,
                    url=url,
                    author=author,
                    image=image,
                    pendingDownload=True,
                ))
    else:
        entries = []
        current_fw = mod_manager.detect_framework(p)['framework']
        for pkg, ins in sorted(_installed_zip_mods_for_profile(h, p['id']), key=lambda x: x[0]['name'].lower()):
            if pkg['compatibility'].get('isLoader') and pkg['compatibility']['loaderFramework'] != current_fw:
                continue
            entries.append(dict(
                mod=pkg['id'],
                name=pkg['name'],
                mode=ins.get('mode', 'mods'),
                prefix=ins.get('prefix', ''),
                url=pkg.get('source', ''),
            ))

    explicit_fw = str(args.get('framework') or '').strip().lower()
    if explicit_fw not in ('vise', 'vicehook'):
        if not args.get('empty') and not isinstance(args.get('mods'), list):
            det = mod_manager.detect_framework(p)['framework']
            explicit_fw = det if det in ('vise', 'vicehook') else ''
        else:
            explicit_fw = ''
    data = dict(
        id=lid,
        name=name,
        profile=p['id'] if p else '',
        launcher=p['name'] if p else '',
        framework=explicit_fw,
        created=created,
        updated=now,
        mods=entries,
    )
    tmp = path.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(data, indent=2), encoding='utf-8')
    tmp.replace(path)
    h.event(f"Saved mod loadout '{name}' ({len(entries)} mod{'s' if len(entries) != 1 else ''})")
    return data


def rename_loadout(h, args):
    path, data = _read_loadout(h, args['loadout'])
    name = str(args.get('name') or '').strip()
    if not name:
        raise ValueError('Give the mod loadout a name.')
    if any(mid != data['id'] for mid in _loadout_named(h, name[:80])):
        raise ValueError('Another loadout already has that name.')
    data['name'] = name[:80]
    data['updated'] = h.time.strftime('%Y-%m-%d %H:%M:%S')
    tmp = path.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(data, indent=2), encoding='utf-8')
    tmp.replace(path)
    h.event(f"Renamed mod loadout to '{data['name']}'")
    return data


def delete_loadout(h, args):
    path, data = _read_loadout(h, args['loadout'])
    path.unlink(missing_ok=True)
    h.event(f"Deleted mod loadout '{data.get('name', 'Loadout')}'")


def preview_loadout(h, lid, profile_id='', data=None):
    vanilla = lid == '__vanilla__'
    if data is None:
        data = dict(id=lid,name='Vanilla',profile=profile_id,mods=[]) if vanilla else _read_loadout(h,lid)[1]
    p = _profile_by_id(h, profile_id or data['profile'])
    pkgs = {m['id']: m for m in mod_manager.listing(h)}
    by_src = _pkg_by_source(pkgs)
    cur = {pkg['id']: pkg for pkg, _ in _installed_zip_mods_for_profile(h, p['id'])}
    want = [_resolve_loadout_entry(e, pkgs, by_src) for e in (data.get('mods') or [])]
    want_ids = {e['mod'] for e in want if e.get('mod')}

    fw_info = mod_manager.detect_framework(p)
    cur_fw = fw_info['framework']
    stashed_fws = list(fw_info.get('stashedFrameworks') or [])
    target_fw = _infer_loadout_framework(want, pkgs, data.get('framework', ''))
    if target_fw == 'mixed':
        choices = []
        for framework in ('vise','vicehook'):
            include, exclude = [], []
            for e in want:
                pkg = pkgs.get(e['mod'])
                compat = (pkg or {}).get('compatibility',{}).get('compat',[])
                if pkg and ('any' in compat or framework in compat):
                    include.append(e)
                else:
                    exclude.append(e['name'])
            choices.append(dict(framework=framework,label=_fw_label(framework),mods=include,excluded=exclude))
        return dict(id=lid,name=data['name'],profile=p['id'],launcher=p['name'],alternatives=choices)
    if target_fw == 'any' and cur_fw == 'none':
        effective_fw = _default_vanilla_fw(want, pkgs, stashed_fws)
    elif target_fw in ('vise', 'vicehook'):
        effective_fw = target_fw
    else:
        effective_fw = cur_fw
    if vanilla or not want: effective_fw = 'none'
    will_swap = effective_fw != cur_fw

    to_remove = [dict(mod=mid, name=pkg['name']) for mid, pkg in cur.items() if mid not in want_ids]
    to_install = []
    kept = []
    missing = []
    pending_download = []
    incompatible = []
    assumed = effective_fw if effective_fw in ('vise', 'vicehook', 'none') else None
    for e in want:
        if e.get('pendingDownload'):
            pending_download.append(dict(name=e.get('name', 'Queued mod'), url=e.get('url', '')))
            continue
        mid = e['mod']
        if mid not in pkgs:
            missing.append(dict(mod=mid, name=e.get('name', 'Missing mod')))
            continue
        pkg = pkgs[mid]
        ins = next((i for i in pkg['installations'] if i['profile']==p['id']), None)
        if (ins and not will_swap and not _needs_repair(ins) and not _misplaced(pkg,ins,p,effective_fw) and
                ins.get('mode','mods')==e['mode'] and ins.get('prefix','')==e['prefix']):
            kept.append(dict(mod=mid, name=pkg['name']))
        else:
            chk = mod_manager.check_compatibility(pkg, p, assumed_framework=assumed)
            if not chk['compatible']:
                incompatible.append(dict(mod=mid, name=pkg['name'], reason=chk['reason']))
            else:
                to_install.append(dict(mod=mid, name=pkg['name']))
    fixes = _fixes(h,p,want,pkgs,effective_fw)
    protected = {x.get('mod') for x in fixes}
    to_remove = [x for x in to_remove if x['mod'] not in protected and not pkgs[x['mod']]['compatibility'].get('isLoader')]
    has_stash = effective_fw in stashed_fws
    has_hub_loader = bool(_find_hub_loader_pkg(pkgs, effective_fw)) if effective_fw in ('vise', 'vicehook') else False
    plan = dict(
        id=data['id'],
        name=data['name'],
        profile=p['id'],
        launcher=p['name'],
        fixes=fixes,
        toInstall=to_install,
        toRemove=to_remove,
        kept=kept,
        missing=missing,
        pendingDownload=pending_download,
        incompatible=incompatible,
        frameworkSwap=dict(
            fromFramework=cur_fw,
            fromLabel=_fw_label(cur_fw),
            toFramework=effective_fw,
            toLabel=_fw_label(effective_fw),
            willSwap=will_swap,
            hasStash=has_stash,
            hasHubLoader=has_hub_loader,
            missingLoader=bool(will_swap and not has_stash and not has_hub_loader),
        ),
    )
    # Detect changes made in another window between preview and confirmation.
    if cur_fw==effective_fw=='vise':
        owned={Path(f['target']) for pkg in cur.values() for ins in pkg['installations']
               if ins['profile']==p['id'] for f in ins['files']}
        plan['viseLibrary']=_vise_library_plan(h,mod_manager.runner_bin_dir(p),owned)
    revision = [plan, want, p.get('exe'), p.get('mods'), sorted(cur)]
    plan['revision'] = hashlib.sha256(json.dumps(revision,sort_keys=True).encode()).hexdigest()
    return plan


def _stash_edited_files_before_remove(h, profile_id, pkg_root, pkg_data, ins):
    """Back up any locally edited files (especially configs) so loadout switching never fails or loses user tweaks."""
    changed = False
    stash_base = _saved_configs_dir(h) / profile_id / pkg_data['id']
    wrapper = _old_prefix(pkg_data,ins)
    for rec in ins.get('files', []):
        if rec.get('overriddenBy'):
            continue
        path = Path(rec['target'])
        if not path.is_file() or path.is_symlink():
            continue
        cur_hash = h.digest(path)
        if _is_config_file(path):
            saved = stash_base / mod_manager.safe_name(rec['relative'].removeprefix(wrapper))
            default = _find_package_default(pkg_root,pkg_data,ins,rec['relative'])
            if default and h.digest(default)==cur_hash:
                if saved.exists():
                    mod_manager.remember(saved)
                    saved.unlink()
            else:
                mod_manager.remember(saved)
                saved.parent.mkdir(parents=True,exist_ok=True)
                shutil.copy2(path,saved)
        if cur_hash != rec.get('hash'):
            if not _is_config_file(path):
                raise ValueError('Modified mod file. Move it aside to preserve it, then retry: '+str(path))
            rec['hash'] = cur_hash
            changed = True
    if changed:
        mod_manager.save(pkg_root, pkg_data)


def _restore_stashed_configs(h, profile_id, pkg_id):
    """After a loadout re-installs a mod, restore any stashed user config edits and update tracked hashes."""
    stash_base = _saved_configs_dir(h) / profile_id / pkg_id
    if not stash_base.is_dir():
        return
    root, data = mod_manager.package(h, pkg_id)
    ins = next((i for i in data.get('installations', []) if i['profile'] == profile_id), None)
    if not ins:
        return
    updated = False
    for rec in ins.get('files', []):
        if rec.get('overriddenBy'):
            continue
        stashed = stash_base / mod_manager.safe_name(rec['relative'])
        if stashed.is_file() and _is_config_file(stashed):
            target = Path(rec['target'])
            if target.is_file() and not target.is_symlink():
                h.backup_copy(stashed, target)
                rec['hash'] = h.digest(target)
                updated = True
    if updated:
        mod_manager.save(root, data)


def _requirements(h, want, pkgs, framework):
    required = set()
    for entry in want:
        pkg = pkgs.get(entry['mod'])
        if not pkg: continue
        keys = mod_manager.detect_dependencies(pkg['files'], mod_manager.library(h)/pkg['id']/'content',
            pkg['name'], pkg.get('source',''), pkg.get('kind',''), pkg.get('compatibility'))
        required.update(keys)
    if framework == 'vise':
        required.discard('viceluau')
    return sorted(required - {'vise','vicehook','vicehook_or_vise'})


def _fixes(h, p, want, pkgs, fw):
    info = mod_manager.detect_framework(p)
    keys = _requirements(h, want, pkgs, fw)
    if fw in ('vise','vicehook'):
        keys.insert(0,fw)
    fixes = []
    for key in keys:
        spec = mod_manager.KNOWN_DEPENDENCIES[key]
        owned = None
        if any(mod_manager.provides(pkgs[e['mod']], key) for e in want if e['mod'] in pkgs):
            continue
        if key == fw:
            if info['framework'] == fw:
                damaged = next((m for m in pkgs.values() if mod_manager.provides(m,fw)
                    and any(i['profile']==p['id'] and _needs_repair(i) for i in m['installations'])),None)
                if not damaged: continue
                fixes.append(dict(id=key,name=spec['name'],source='library',mod=damaged['id']))
                continue
            if fw in info['stashedFrameworks']:
                fixes.append(dict(id=key,name=spec['name'],source='stash'))
                continue
        else:
            # Managed providers must survive removal, even when already present.
            owned = next((m for m in pkgs.values() if mod_manager.provides(m,key)
                and any(i['profile']==p['id'] for i in m['installations'])), None)
            if not owned and info['framework']==fw and mod_manager.dependency_present(p,key):
                continue
        if key in ('vicelua','viceluau') and fw=='vicehook':
            hook = next((x for x in fixes if x['id']=='vicehook'),None)
            if hook and hook['source']=='stash':
                stash = mod_manager.framework_stash_dir(p,fw)
                if mod_manager._find_file_ci(stash,spec['files'][0]): continue
            if hook and hook.get('mod') and mod_manager.provides(pkgs[hook['mod']],key): continue
        provider = owned or next((m for m in pkgs.values() if mod_manager.provides(m,key)),None)
        fixes.append(dict(id=key,name=spec['name'],source='library' if provider else spec['repo'],
                          mod=provider['id'] if provider else ''))
    for fix in fixes:
        owners = []
        for e in want:
            pkg = pkgs.get(e['mod'])
            if not pkg: continue
            if fix['id'] in ('vise','vicehook'):
                needed = _loadout_needs_framework([e],pkgs)
            else:
                needed = fix['id'] in _requirements(h,[e],pkgs,fw)
            if needed: owners.append(dict(mod=pkg['id'],name=pkg['name']))
        fix['requiredBy'] = owners
    return fixes


def _ordered_removals(pairs):
    remaining = {m['id']:(m,i) for m,i in pairs}
    while remaining:
        for mid,(pkg,ins) in remaining.items():
            if all(f.get('overriddenBy') not in remaining for f in ins['files']):
                break
        else:
            raise ValueError('File overrides prevent this switch. Remove the overriding mod first.')
        yield remaining.pop(mid)


def _old_prefix(pkg,ins):
    """Return the extra wrapper installed by older versions of the ZIP planner."""
    if ins.get('prefix') or ins.get('mode','mods')!='mods' or pkg['compatibility'].get('isLoader'):
        return ''
    prefix=mod_manager.automatic_prefix(pkg['files'])
    if prefix and any(f['relative'].startswith(prefix+'/') for f in ins['files']):
        return prefix+'/'
    return ''


def _misplaced(pkg,ins,profile,fw):
    if _old_prefix(pkg,ins): return True
    if ins.get('mode','mods')!='mods' or pkg['compatibility'].get('isLoader'): return False
    runner=mod_manager.runner_bin_dir(profile)
    if fw not in ('vise','vicehook') or not runner: return False
    for f in ins['files']:
        target=Path(f['target'])
        if target.suffix.lower()!='.asi': continue
        if fw=='vise' and not target.is_relative_to(runner/'plugins'): return True
        if fw=='vicehook' and profile.get('mods') and not target.is_relative_to(Path(profile['mods'])): return True
    return False


def _turned_off(path):
    """VISE's own off switch: the plugin was moved into a .disabled folder beside it."""
    return (path.parent/'.disabled'/path.name).is_file()


def _needs_repair(ins):
    return any(not f.get('overriddenBy') and not Path(f['target']).is_file()
               and not _turned_off(Path(f['target'])) for f in ins['files'])


def _prepare_fixes(h,args,fixes,want,pkgs):
    for fix in fixes:
        if fix['source']=='stash': continue
        mid = fix['mod'] or next((e['mod'] for e in want if mod_manager.provides(pkgs[e['mod']],fix['id'])), '')
        if not mid:
            if not args.get('installFixes'):
                raise ValueError('Approve the dependency download first: '+fix['name'])
            pkg = mod_manager.fetch_dependency(h,fix['id'],fix.get('requiredBy'))
            mid = pkg['id']
            pkgs[mid] = pkg
        if not mod_manager.provides(pkgs[mid],fix['id']):
            raise ValueError(f"{fix['source']} did not provide {fix['name']}. Import its ZIP in Mod Library.")
        if not any(e['mod']==mid for e in want):
            want.insert(0,dict(mod=mid,name=fix['name'],mode='mods',prefix=''))


def single_plan(h,p,pkg):
    pkgs = {m['id']:m for m in mod_manager.listing(h)}
    want = [dict(mod=pkg['id'])]
    info = mod_manager.detect_framework(p)
    target = _infer_loadout_framework(want,pkgs)
    if target == 'any':
        target = info['framework']
        if target == 'none':
            target = _default_vanilla_fw(want,pkgs,info['stashedFrameworks'])
    return target, _fixes(h,p,want,pkgs,target)


def install_single(h,args):
    p = _profile_by_id(h,args['profile'])
    mod_manager.validate_launcher(h,p)
    pkgs = {m['id']:m for m in mod_manager.listing(h)}
    pkg = pkgs[args['mod']]
    check = mod_manager.check_compatibility(pkg,p)
    if not check['compatible']: raise ValueError(check['reason'])
    target,fixes = single_plan(h,p,pkg)
    if fixes and not args.get('installFixes'):
        raise ValueError('Preview again to approve the required components.')
    want = []
    _prepare_fixes(h,args,fixes,want,pkgs)
    if hasattr(h,'save_manager') and h.save_manager.running_game().get('running'):
        raise ValueError('Close the game before installing mods.')
    with mod_manager.reversible_switch(h):
        if any(f['source']=='stash' for f in fixes):
            mod_manager.swap_launcher_framework(h,p,target)
        for e in sorted(want,key=lambda e:not pkgs[e['mod']]['compatibility'].get('isLoader')):
            provider = pkgs[e['mod']]
            if any(i['profile']==p['id'] for i in provider['installations']): continue
            mode = 'root' if provider['compatibility'].get('loaderFramework')=='vise' else 'mods'
            mod_manager.install(h,dict(profile=p['id'],mod=e['mod'],mode=mode))
        mod_manager.install(h,args)
        if mod_manager.detect_framework(p)['framework']!=target or not mod_manager.check_dependencies(h,pkg,p)['ok']:
            raise ValueError('Verification failed. Check the loader and dependency ZIP folders. Changes reverted.')


def apply_loadout(h, args, data=None):
    """data: an unsaved mod list (used by the per-launcher switches) instead of a saved loadout."""
    vanilla = bool(args.get('vanilla'))
    if data is None:
        data = dict(id='', name='Vanilla', mods=[], profile=args.get('profile')) if vanilla else _read_loadout(h,args['loadout'])[1]
    p = _profile_by_id(h,args.get('profile') or data['profile'])
    pid = p['id']
    mod_manager.validate_launcher(h,p)
    if hasattr(h,'save_manager') and h.save_manager.running_game().get('running'):
        raise ValueError('Close the game before switching loadouts.')
    pkgs = {m['id']:m for m in mod_manager.listing(h)}
    by_src = _pkg_by_source(pkgs)
    want = [_resolve_loadout_entry(e,pkgs,by_src) for e in data['mods']]
    info = mod_manager.detect_framework(p)
    target = 'none'
    fixes = []
    preview = preview_loadout(h,'__vanilla__' if vanilla else data['id'],pid,data=None if vanilla else data)
    if args.get('revision') and args['revision']!=preview.get('revision'):
        raise ValueError('The launcher or loadout changed. Review the updated switch before applying.')
    if not vanilla:
        if preview.get('alternatives'):
            raise ValueError('This loadout needs two different loaders. Create a compatible copy first.')
        issues = preview['missing'] + preview['pendingDownload'] + preview['incompatible']
        if issues:
            raise ValueError('Resolve these mods before switching: '+', '.join(x['name'] for x in issues))
        target = preview['frameworkSwap']['toFramework']
        fixes = preview['fixes']
    if target == 'conflict':
        raise ValueError('Resolve the duplicate loaders in Mod Library before applying.')
    _prepare_fixes(h,args,fixes,want,pkgs)
    if hasattr(h,'save_manager') and h.save_manager.running_game().get('running'):
        raise ValueError('Close the game before switching loadouts.')
    changing = target != info['framework']
    wanted = {e['mod']:e for e in want}
    remove, kept, installed, removed = [], [], [], []
    active = set()
    for pkg,ins in _installed_zip_mods_for_profile(h,pid):
        mid = pkg['id']
        entry = wanted.get(mid)
        comp = pkg['compatibility']
        if comp.get('isLoader') and comp.get('loaderFramework') != info['framework'] and comp.get('loaderFramework') in info['stashedFrameworks']:
            continue
        if comp.get('isLoader') and mid in wanted and _needs_repair(ins):
            remove.append((pkg,ins))
            continue
        if comp.get('isLoader') and (changing or comp.get('loaderFramework') == target):
            if not changing:
                active.add(mid)
                kept.append(pkg['name'])
            continue
        if (entry and not changing and not _needs_repair(ins) and not _misplaced(pkg,ins,p,target)
                and ins.get('mode','mods')==entry['mode'] and ins.get('prefix','')==entry['prefix']):
            active.add(mid)
            kept.append(pkg['name'])
        else:
            remove.append((pkg,ins))
    swap = None
    with mod_manager.reversible_switch(h):
        if preview.get('viseLibrary'):
            _restore_vise_library(h,mod_manager.runner_bin_dir(p),preview['viseLibrary'])
        for pkg,_ in _ordered_removals(remove):
            mid = pkg['id']
            root,fresh = mod_manager.package(h,mid)
            ins = next(i for i in fresh['installations'] if i['profile']==pid)
            _stash_edited_files_before_remove(h,pid,root,fresh,ins)
            mod_manager.remove(h,dict(mod=mid,profile=pid))
            if mid not in wanted: removed.append(pkg['name'])
        if changing:
            swap = mod_manager.swap_launcher_framework(h,p,target)
        for mid,entry in sorted(wanted.items(),key=lambda pair: not pkgs[pair[0]]['compatibility'].get('isLoader')):
            pkg = pkgs[mid]
            comp = pkg['compatibility']
            if mid in active: continue
            if comp.get('isLoader') and mod_manager.detect_framework(p)['framework']==target:
                kept.append(pkg['name'])
                continue
            mode = 'root' if comp.get('loaderFramework')=='vise' else entry['mode']
            mod_manager.install(h,dict(mod=mid,profile=pid,mode=mode,prefix=entry['prefix']))
            _restore_stashed_configs(h,pid,mid)
            installed.append(pkg['name'])
        actual = mod_manager.detect_framework(p)
        if actual['framework'] != target:
            raise ValueError('Loader verification failed. Check the ZIP folder layout and reinstall the loader.')
        if swap: swap.update(framework=actual,missingLoader=False)
        for mid in wanted:
            pkg = pkgs[mid]
            missing = mod_manager.check_dependencies(h,pkg,p)['missing']
            if missing:
                raise ValueError(pkg['name']+' still needs '+', '.join(d['name'] for d in missing)+'. Check the dependency ZIP layout.')
        h.event(f"Applied {data['name']} on {p['name']}")
    if args.get('installFixes') and target in ('vise','vicehook'):
        import github_mods
        needed = {target, *_requirements(h,want,pkgs,target)}
        github_mods.refresh_dependencies(h,pid,target,needed)
    return dict(id=data['id'],name=data['name'],profile=pid,launcher=p['name'],installed=installed,
                removed=removed,kept=kept,skipped=[],frameworkSwap=swap)


# ------------------------------------------------------------------ File-Level Conflict Inspector

def _simulate_package_targets(h, pkg, profile):
    """Return list of (normalized_target_key, target_str, display_rel) for a ZIP package on profile."""
    if pkg.get('kind') == 'installer':
        return []
    ins = next((i for i in pkg.get('installations', []) if i['profile'] == profile['id']), None)
    if ins:
        out = []
        for rec in ins.get('files', []):
            t = Path(rec['target'])
            key = str(t.resolve()).casefold()
            out.append((key, str(t), rec.get('relative') or t.name, not bool(rec.get('overriddenBy'))))
        return out

    # Not installed: simulate default mods-folder routing without raising on ownership
    if not profile.get('mods'):
        return []
    mods_dir = Path(profile['mods'])
    if not mods_dir.is_dir():
        return []
    chk = mod_manager.check_compatibility(pkg, profile)
    if not chk['compatible']:
        return []
    launcher_bin = mod_manager.runner_bin_dir(profile)
    vise_route = bool(chk.get('routeMode') == 'vise' and launcher_bin)
    raw_files = list(pkg.get('files') or [])
    prefix = mod_manager.automatic_prefix(raw_files)
    routes = mod_manager.special_routes(raw_files, mod_manager.package(h, pkg['id'])[0]/'content',
                                        mod_manager.runner_root_dir(profile), launcher_bin, mods_dir) if vise_route else {}
    mapped_pairs = []
    for rel in raw_files:
        if isinstance(routes.get(rel), str): continue
        base = rel.rsplit('/', 1)[-1].lower()
        if chk.get('stripViceHook') and base == 'vicehook.dll':
            continue
        if prefix and not rel.startswith(prefix+'/'): continue
        mapped = rel[len(prefix)+1:] if prefix else rel
        if mod_manager.package_document(mapped): continue
        mapped_pairs.append((rel,mapped))
    asi_stems = {Path(m.rsplit('/', 1)[-1]).stem.lower() for _, m in mapped_pairs if m.lower().endswith('.asi')}
    out = []
    for _, mapped in mapped_pairs:
        dest_base = mods_dir
        dest_rel = mapped
        if _ in routes:
            dest_base, dest_rel = routes[_][:2]
        elif vise_route:
            low = mapped.lower()
            parts = low.split('/')
            if mod_manager.vise_plugin_path(low, parts, asi_stems):
                dest_base = launcher_bin / 'plugins'
                if parts[0] == 'plugins' and len(parts) > 1:
                    dest_rel = '/'.join(mapped.split('/')[1:])
            elif low.endswith(('.luau', '.vmod')):
                dest_base = launcher_bin / 'scripts'
                if parts[0] == 'scripts' and len(parts) > 1:
                    dest_rel = '/'.join(mapped.split('/')[1:])
            elif parts[0] == 'scripts' and len(parts) > 1:
                dest_base = launcher_bin / 'scripts'
                dest_rel = '/'.join(mapped.split('/')[1:])
        try:
            path = dest_base / dest_rel
            key = str(path.resolve()).casefold()
            out.append((key, str(path), mapped, False))
        except OSError:
            continue
    return out


def scan_conflicts(h, profile_id=''):
    """Find file-level overlaps across hub-managed mods per launcher."""
    pkgs = mod_manager.listing(h)
    load_orders = _read_load_order(h)
    profiles = [p for p in h.state.get('profiles', []) if not profile_id or p['id'] == profile_id]
    conflicts = []

    for prof in profiles:
        pid = prof['id']
        order = load_orders.get(pid, [])
        # key -> {target, relative, claimants: [...]}
        by_path = {}
        for pkg in pkgs:
            ins = next((i for i in pkg.get('installations', []) if i['profile'] == pid), None)
            installed = bool(ins)
            for key, target_str, rel, owns_disk in _simulate_package_targets(h, pkg, prof):
                entry = by_path.setdefault(key, dict(target=target_str, relative=rel, claimants=[]))
                prio = order.index(pkg['id']) if pkg['id'] in order else 9999
                entry['claimants'].append(dict(
                    mod=pkg['id'],
                    name=pkg['name'],
                    installed=installed,
                    isOwner=bool(installed and owns_disk),
                    priority=prio,
                ))

        for key, entry in by_path.items():
            if len(entry['claimants']) < 2:
                continue
            claimants = entry['claimants']
            installed_count = sum(1 for c in claimants if c['installed'])
            # Sort: current disk owner first, then installed, then load order priority, then name
            claimants.sort(key=lambda c: (not c['isOwner'], not c['installed'], c['priority'], c['name'].lower()))
            owner = next((dict(mod=c['mod'], name=c['name']) for c in claimants if c['isOwner']), None)
            conflicts.append(dict(
                id=h.hashlib.sha256((pid + ':' + key).encode('utf-8')).hexdigest()[:16],
                profile=pid,
                launcher=prof['name'],
                relative=entry['relative'],
                target=entry['target'],
                owner=owner,
                installedCount=installed_count,
                severity='active' if installed_count >= 2 else ('warning' if installed_count == 1 else 'potential'),
                claimants=claimants,
            ))

    severity_rank = {'active': 0, 'warning': 1, 'potential': 2}
    conflicts.sort(key=lambda c: (severity_rank.get(c['severity'], 3), c['launcher'].lower(), c['relative'].lower()))
    return conflicts


def resolve_conflict(h, args):
    """Give a chosen installed mod ownership of a contested file and write its copy to disk."""
    p = _profile_by_id(h, args['profile'])
    target_raw = str(args.get('target') or '').strip()
    winner_id = str(args.get('winner') or '').strip()
    if not target_raw or not winner_id:
        raise ValueError('Choose a conflicting file and a winning mod.')
    target_key = str(Path(target_raw).resolve()).casefold()

    win_root, win_data = mod_manager.package(h, winner_id)
    win_ins = next((i for i in win_data.get('installations', []) if i['profile'] == p['id']), None)
    if not win_ins:
        raise ValueError(f"{win_data['name']} is not installed in {p['name']} yet. Install it first to make it the owner.")

    win_rec = next((r for r in win_ins.get('files', []) if str(Path(r['target']).resolve()).casefold() == target_key), None)
    if not win_rec:
        raise ValueError(f"{win_data['name']} does not contain that file.")

    # Locate the winner's original file inside its retained package content/
    prefix = (win_ins.get('prefix') or '').strip('/')
    src_rel = (prefix + '/' + win_rec['relative']) if prefix else win_rec['relative']
    src_file = win_root / 'content' / mod_manager.safe_name(src_rel)
    if not src_file.is_file():
        # Fallback: match by relative suffix in package files
        match = next((f for f in win_data.get('files', []) if f.lower() == win_rec['relative'].lower() or f.lower().endswith('/' + win_rec['relative'].lower())), None)
        if not match:
            raise ValueError('Original file is missing from the hub package.')
        src_file = win_root / 'content' / mod_manager.safe_name(match)

    dest = Path(win_rec['target'])
    # Promote the selected copy while keeping the displaced owner's file and original backup.
    if win_rec.get('overriddenBy'):
        owner = win_rec['overriddenBy']
        if any(rec.get('overriddenBy') == owner for m,i in _installed_zip_mods_for_profile(h,p['id'])
               if m['id'] != winner_id for rec in i['files'] if Path(rec['target'])==dest):
            raise ValueError('Resolve the other overrides for this file first.')
        owner_root,owner_data = mod_manager.package(h,owner)
        owner_rec = next(rec for i in owner_data['installations'] if i['profile']==p['id']
                         for rec in i['files'] if Path(rec['target'])==dest)
        if owner_rec.get('overriddenBy'):
            raise ValueError('Choose the next mod in the override order first.')
        if any(rec.get('overriddenBy') == winner_id for m,i in _installed_zip_mods_for_profile(h,p['id'])
               for rec in i['files'] if Path(rec['target'])==dest):
            raise ValueError('Resolve the lower overrides for this file first.')
        if win_rec.get('previous'):
            original = owner_root/'recovery'/uuid.uuid4().hex/'original'
            original.parent.mkdir(parents=True)
            shutil.copy2(win_rec['previous'],original)
            owner_rec['previous'] = str(original)
        else:
            owner_rec['previous'] = None
        owner_rec.pop('previousOwner',None)
        previous = win_root/'recovery'/uuid.uuid4().hex/'previous'
        previous.parent.mkdir(parents=True)
        shutil.copy2(dest,previous)
        win_rec.update(previous=str(previous),previousOwner=owner)
        mod_manager.save(owner_root,owner_data)
    mod_manager.remember(dest)
    h.backup_copy(src_file, dest)
    win_rec['hash'] = h.digest(dest)
    win_rec.pop('overriddenBy', None)
    mod_manager.save(win_root, win_data)

    # Mark any other installed mod claiming this same path as overridden by winner_id
    for pkg in mod_manager.listing(h):
        if pkg['id'] == winner_id:
            continue
        ins = next((i for i in pkg.get('installations', []) if i['profile'] == p['id']), None)
        if not ins:
            continue
        changed = False
        for rec in ins.get('files', []):
            if str(Path(rec['target']).resolve()).casefold() == target_key:
                rec['overriddenBy'] = winner_id
                changed = True
        if changed:
            proot, _ = mod_manager.package(h, pkg['id'])
            mod_manager.save(proot, pkg)

    # Record load-order preference (put winner at the top of this launcher's priority list)
    orders = _read_load_order(h)
    cur_order = [m for m in orders.get(p['id'], []) if m != winner_id]
    cur_order.insert(0, winner_id)
    orders[p['id']] = cur_order
    _write_load_order(h, orders)

    h.event(f"Resolved file conflict for {win_rec['relative']} in {p['name']} → {win_data['name']} now owns it")
    return dict(profile=p['id'], target=str(dest), winner=winner_id, winnerName=win_data['name'])


# ------------------------------------------------------------------ Inline Mod Config Editor

def _is_config_file(path):
    p = Path(path)
    if p.suffix.lower() not in CONFIG_EXTS:
        return False
    if p.name.lower() in IGNORED_CONFIG_NAMES:
        return False
    return True


def _find_package_default(pkg_root, pkg_data, ins, relative):
    """Return Path to pristine default config inside package content/, or None."""
    content = pkg_root / 'content'
    if not content.is_dir():
        return None
    prefix = (ins.get('prefix') or '').strip('/')
    candidates = []
    if prefix:
        candidates.append(prefix + '/' + relative)
    candidates.append(relative)
    for rel in candidates:
        try:
            cand = content / mod_manager.safe_name(rel)
            if cand.is_file():
                return cand
        except ValueError:
            pass
    low = relative.replace('\\', '/').lower()
    for f in pkg_data.get('files', []):
        fl = f.replace('\\', '/').lower()
        if fl == low or fl.endswith('/' + low):
            cand = content / mod_manager.safe_name(f)
            if cand.is_file():
                return cand
    return None


def _mod_config_entries(h, mod_id, profile_id=''):
    """Collect all editable config files for a mod across its installations (tracked + runtime-generated companion configs)."""
    root, data = mod_manager.package(h, mod_id)
    results = []
    seen = set()

    for ins in data.get('installations', []):
        pid = ins['profile']
        if profile_id and pid != profile_id:
            continue
        prof = next((p for p in h.state.get('profiles', []) if p['id'] == pid), None)
        if not prof:
            continue

        # 1. Tracked config files
        companion_dirs = set()
        asi_stems = set()
        for rec in ins.get('files', []):
            if rec.get('overriddenBy'):
                continue
            fp = Path(rec['target'])
            if fp.suffix.lower() in ('.asi', '.dll'):
                asi_stems.add((fp.parent, fp.stem))
            if fp.parent != Path(prof.get('mods') or ''):
                companion_dirs.add(fp.parent)
            if not fp.is_file() or fp.is_symlink() or not _is_config_file(fp):
                continue
            try:
                if fp.stat().st_size > MAX_CONFIG_BYTES:
                    continue
            except OSError:
                continue
            key = str(fp.resolve()).casefold()
            if key in seen:
                continue
            seen.add(key)
            default_src = _find_package_default(root, data, ins, rec['relative'])
            modified = bool(default_src and h.digest(fp) != h.digest(default_src))
            results.append(dict(
                mod=mod_id,
                profile=pid,
                launcher=prof['name'],
                name=fp.name,
                relative=rec['relative'].replace('\\', '/'),
                path=str(fp),
                format=fp.suffix.lower()[1:],
                canReset=bool(default_src),
                modified=modified,
                tracked=True,
                _defaultPath=default_src,
            ))

        # 2. Runtime-generated companion configs (e.g., ModName.ini next to ModName.asi, or files in ModName/)
        extra_candidates = []
        for parent_dir, stem in asi_stems:
            for ext in ('.ini', '.toml', '.json', '.cfg'):
                cand = parent_dir / (stem + ext)
                if cand.is_file() and not cand.is_symlink():
                    extra_candidates.append((cand, cand.name))
            sub = parent_dir / stem
            if sub.is_dir() and not sub.is_symlink() and not sub.is_junction():
                companion_dirs.add(sub)
        for cdir in companion_dirs:
            if not cdir.is_dir() or cdir.is_symlink() or cdir.is_junction():
                continue
            # Only scan if inside the launcher's mods or root folder
            mods_root = Path(prof['mods']).resolve() if prof.get('mods') else None
            launcher_root = Path(prof['exe']).parent.resolve() if prof.get('exe') else None
            try:
                cdir_res = cdir.resolve()
            except OSError:
                continue
            if not ((mods_root and cdir_res.is_relative_to(mods_root)) or (launcher_root and cdir_res.is_relative_to(launcher_root))):
                continue
            for fp in sorted(cdir.iterdir(), key=lambda x: x.name.lower()):
                if fp.is_file() and not fp.is_symlink() and _is_config_file(fp):
                    rel = (cdir.name + '/' + fp.name)
                    extra_candidates.append((fp, rel))

        for fp, rel in extra_candidates:
            try:
                if fp.stat().st_size > MAX_CONFIG_BYTES:
                    continue
                key = str(fp.resolve()).casefold()
            except OSError:
                continue
            if key in seen:
                continue
            seen.add(key)
            results.append(dict(
                mod=mod_id,
                profile=pid,
                launcher=prof['name'],
                name=fp.name,
                relative=rel.replace('\\', '/'),
                path=str(fp),
                format=fp.suffix.lower()[1:],
                canReset=False,
                modified=False,
                tracked=False,
                _defaultPath=None,
            ))

    results.sort(key=lambda x: (x['launcher'].lower(), x['relative'].lower()))
    return results


def list_mod_configs(h, mod_id, profile_id=''):
    entries = _mod_config_entries(h, mod_id, profile_id)
    return [{k: v for k, v in e.items() if not k.startswith('_')} for e in entries]


def read_mod_config(h, mod_id, profile_id, relative):
    entries = _mod_config_entries(h, mod_id, profile_id)
    want = str(relative or '').replace('\\', '/').lower()
    entry = next((e for e in entries if e['relative'].lower() == want), None)
    if not entry:
        raise ValueError('Config file not found for this mod.')
    fp = Path(entry['path'])
    if any(x.is_symlink() or x.is_junction() for x in [fp, *fp.parents]):
        raise ValueError('Linked config files are unsupported.')
    content = fp.read_text(encoding='utf-8-sig', errors='replace')
    out = {k: v for k, v in entry.items() if not k.startswith('_')}
    out['content'] = content
    out['revision'] = h.digest(fp)
    return out


def save_mod_config(h, args):
    mod_id = args['mod']
    profile_id = args['profile']
    relative = args['relative']
    content = args.get('content', '')
    revision = args.get('revision', '')

    entries = _mod_config_entries(h, mod_id, profile_id)
    want = str(relative or '').replace('\\', '/').lower()
    entry = next((e for e in entries if e['relative'].lower() == want), None)
    if not entry:
        raise ValueError('Config file not found for this mod.')
    fp = Path(entry['path'])
    if any(x.is_symlink() or x.is_junction() for x in [fp, *fp.parents]):
        raise ValueError('Linked config files are unsupported.')
    if revision and h.digest(fp) != revision:
        raise ValueError('This config file changed on disk. Reload it before saving.')

    settings_manager.validate(fp, content)
    settings_manager.write(h, fp, content)
    new_hash = h.digest(fp)

    # Update tracked hash in package.json so removing the mod later doesn't falsely complain about local edits
    root, data = mod_manager.package(h, mod_id)
    ins = next((i for i in data.get('installations', []) if i['profile'] == profile_id), None)
    if ins:
        fp_key = str(fp.resolve()).casefold()
        changed = False
        for rec in ins.get('files', []):
            if str(Path(rec['target']).resolve()).casefold() == fp_key:
                rec['hash'] = new_hash
                changed = True
        if changed:
            mod_manager.save(root, data)

    h.event(f"Updated mod config {entry['relative']} ({data['name']} · {entry['launcher']})")
    return read_mod_config(h, mod_id, profile_id, entry['relative'])


def reset_mod_config(h, args):
    mod_id = args['mod']
    profile_id = args['profile']
    relative = args['relative']

    entries = _mod_config_entries(h, mod_id, profile_id)
    want = str(relative or '').replace('\\', '/').lower()
    entry = next((e for e in entries if e['relative'].lower() == want), None)
    if not entry:
        raise ValueError('Config file not found for this mod.')
    default_path = entry.get('_defaultPath')
    if not default_path or not Path(default_path).is_file():
        raise ValueError('No default config exists in the retained mod package.')

    fp = Path(entry['path'])
    if any(x.is_symlink() or x.is_junction() for x in [fp, *fp.parents]):
        raise ValueError('Linked config files are unsupported.')
    h.backup_copy(Path(default_path), fp)
    new_hash = h.digest(fp)

    root, data = mod_manager.package(h, mod_id)
    ins = next((i for i in data.get('installations', []) if i['profile'] == profile_id), None)
    if ins:
        fp_key = str(fp.resolve()).casefold()
        changed = False
        for rec in ins.get('files', []):
            if str(Path(rec['target']).resolve()).casefold() == fp_key:
                rec['hash'] = new_hash
                changed = True
        if changed:
            mod_manager.save(root, data)

    h.event(f"Reset mod config {entry['relative']} to package default ({data['name']} · {entry['launcher']})")
    return read_mod_config(h, mod_id, profile_id, entry['relative'])


def edit_membership(h,args):
    """Apply one Browse action to the latest saved loadout, including in-flight imports."""
    _,data = _read_loadout(h,args['loadout'])
    entries = list(data['mods'])
    if args.get('remove'):
        url = _norm_url(args.get('url',''))
        mid = args.get('mod')
        if not url and not mid: raise ValueError('Choose the mod to remove.')
        pkgs = {m['id']:m for m in mod_manager.listing(h)}
        by_src = _pkg_by_source(pkgs)
        def selected(e):
            resolved = _resolve_loadout_entry(e,pkgs,by_src)
            if mid: return resolved.get('mod')==mid
            return _norm_url(resolved.get('url',''))==url
        entries = [e for e in entries if not selected(e)]
        if len(entries)==len(data['mods']): raise ValueError('Mod is no longer in this loadout.')
    else:
        _,pkg = mod_manager.package(h,args['mod'])
        if pkg.get('kind')=='installer':
            raise ValueError('Run EXE installers manually from Mod Library.')
        url = _norm_url(pkg.get('source',''))
        if any(e.get('mod')==pkg['id'] for e in entries): return data
        entries = [e for e in entries if not url or _norm_url(e.get('url',''))!=url]
        entries.append(dict(mod=pkg['id'],name=pkg['name'],url=pkg.get('source',''),
                            author=args.get('author',''),image=args.get('image','')))
    if not any(p['id'] == data.get('profile') for p in h.state.get('profiles', [])):
        data['profile'] = ''
    return capture_loadout(h,dict(data,mods=entries))


def action(h, name, args):
    if name == 'mod-repair-files':
        return repair_files(h,args)
    if name == 'mod-loadout-member':
        return edit_membership(h,args)
    if name == 'mod-loadout-save':
        return capture_loadout(h, args)
    if name == 'mod-loadout-rename':
        return rename_loadout(h, args)
    if name == 'mod-loadout-delete':
        delete_loadout(h, args)
        return None
    if name == 'mod-loadout-apply':
        return apply_loadout(h, args)
    if name == 'mod-master-add':
        return master_list_add(h, args)
    if name == 'mod-master-remove':
        return master_list_remove(h, args)
    if name == 'mod-conflict-resolve':
        with mod_manager.reversible_switch(h):
            return resolve_conflict(h, args)
    if name == 'mod-config-save':
        return save_mod_config(h, args)
    if name == 'mod-config-reset':
        return reset_mod_config(h, args)
    raise ValueError('Unknown mod profile action.')
