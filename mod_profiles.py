"""Mod loadouts (profiles), file-level conflict inspector/resolution, and inline mod config editor."""
import json, re, shutil, uuid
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
        if src:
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


def master_list_view(h):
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
    items = _read_master_list(h)
    kept = []
    removed_name = ''
    for x in items:
        match = (sid and x.get('id') == sid) or (mid and x.get('mod') == mid) or (url and _norm_url(x.get('url', '')) == url)
        if match and not removed_name:
            removed_name = x.get('name', 'Mod')
            continue
        kept.append(x)
    if len(kept) != len(items):
        _write_master_list(h, kept)
        h.event(f"Removed '{removed_name}' from Master Mod List")
    return dict(removed=bool(removed_name), name=removed_name)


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
    for pkg in pkgs.values():
        if pkg.get('kind') == 'installer':
            continue
        comp = pkg.get('compatibility') or mod_manager.classify_package(pkg.get('files') or [], None, pkg.get('name', ''), pkg.get('source', ''), pkg.get('kind', ''))
        if comp.get('isLoader') and comp.get('loaderFramework') == framework:
            return pkg
    return None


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
        if profile_id and data.get('profile') != profile_id:
            continue
        pid = data.get('profile', '')
        prof = next((p for p in h.state.get('profiles', []) if p['id'] == pid), None)
        resolved = [_resolve_loadout_entry(e, pkgs, by_src) for e in (data.get('mods') or [])]
        want_ids = {e['mod'] for e in resolved if e['mod']}
        cur_ids = installed_by_profile.get(pid, set())
        missing = [e['name'] for e in resolved if e.get('missing')]
        pending = [e['name'] for e in resolved if e.get('pendingDownload')]
        lo_fw = _infer_loadout_framework(resolved, pkgs, data.get('framework', ''))
        cur_fw = fw_by_profile.get(pid, 'none')
        fw_matches = (lo_fw not in ('vise', 'vicehook')) or (cur_fw == lo_fw)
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
            active=bool(prof) and (not pending) and (not missing) and (cur_ids == want_ids) and fw_matches,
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


def capture_loadout(h, args):
    p = _profile_by_id(h, args['profile'])
    name = str(args.get('name') or '').strip()
    if not name:
        raise ValueError('Give the mod loadout a name.')
    if len(name) > 80:
        name = name[:80]

    existing_id = str(args.get('id') or '').strip()
    now = h.time.strftime('%Y-%m-%d %H:%M:%S')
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
                ins = next((i for i in pkg.get('installations', []) if i['profile'] == p['id']), None)
                entries.append(dict(
                    mod=mid,
                    name=pkg['name'],
                    mode=(raw.get('mode') if isinstance(raw, dict) else None) or (ins.get('mode') if ins else mode),
                    prefix=(raw.get('prefix') if isinstance(raw, dict) else None) or (ins.get('prefix') if ins else prefix),
                    url=pkg.get('source', url),
                    author=author,
                    image=image,
                ))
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
        for pkg, ins in sorted(_installed_zip_mods_for_profile(h, p['id']), key=lambda x: x[0]['name'].lower()):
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
        profile=p['id'],
        launcher=p['name'],
        framework=explicit_fw,
        created=created,
        updated=now,
        mods=entries,
    )
    tmp = path.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(data, indent=2), encoding='utf-8')
    tmp.replace(path)
    h.event(f"Saved mod loadout '{name}' for {p['name']} ({len(entries)} mod{'s' if len(entries) != 1 else ''})")
    return data


def rename_loadout(h, args):
    path, data = _read_loadout(h, args['loadout'])
    name = str(args.get('name') or '').strip()
    if not name:
        raise ValueError('Give the mod loadout a name.')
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


def preview_loadout(h, lid, profile_id=''):
    _, data = _read_loadout(h, lid)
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
    if target_fw == 'any' and cur_fw == 'none':
        effective_fw = _default_vanilla_fw(want, pkgs, stashed_fws)
    elif target_fw in ('vise', 'vicehook'):
        effective_fw = target_fw
    else:
        effective_fw = cur_fw
    will_swap = bool(effective_fw in ('vise', 'vicehook') and effective_fw != cur_fw)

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
        if mid in cur and not will_swap:
            kept.append(dict(mod=mid, name=pkg['name']))
        else:
            chk = mod_manager.check_compatibility(pkg, p, assumed_framework=assumed)
            if not chk['compatible']:
                incompatible.append(dict(mod=mid, name=pkg['name'], reason=chk['reason']))
            else:
                to_install.append(dict(mod=mid, name=pkg['name']))
    has_stash = effective_fw in stashed_fws
    has_hub_loader = bool(_find_hub_loader_pkg(pkgs, effective_fw)) if effective_fw in ('vise', 'vicehook') else False
    return dict(
        id=data['id'],
        name=data['name'],
        profile=p['id'],
        launcher=p['name'],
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


def _stash_edited_files_before_remove(h, profile_id, pkg_root, pkg_data, ins):
    """Back up any locally edited files (especially configs) so loadout switching never fails or loses user tweaks."""
    changed = False
    stash_base = _saved_configs_dir(h) / profile_id / pkg_data['id']
    for rec in ins.get('files', []):
        if rec.get('overriddenBy'):
            continue
        path = Path(rec['target'])
        if not path.is_file() or path.is_symlink():
            continue
        cur_hash = h.digest(path)
        if cur_hash != rec.get('hash'):
            # Save the user's edited version so restoring this mod via a loadout brings their tweaks back.
            dest = stash_base / mod_manager.safe_name(rec['relative'])
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, dest)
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
        if stashed.is_file():
            target = Path(rec['target'])
            if target.is_file() and not target.is_symlink():
                h.backup_copy(stashed, target)
                rec['hash'] = h.digest(target)
                updated = True
    if updated:
        mod_manager.save(root, data)


def apply_loadout(h, args):
    is_vanilla = bool(args.get('vanilla') and args.get('profile'))
    if is_vanilla:
        p = _profile_by_id(h, args['profile'])
        data = dict(id='', name='Vanilla (no mods)', profile=p['id'], launcher=p['name'], framework='none', mods=[])
    else:
        _, data = _read_loadout(h, args['loadout'])
        p = _profile_by_id(h, args.get('profile') or data['profile'])
    if hasattr(h, 'save_manager'):
        rg = h.save_manager.running_game()
        if isinstance(rg, dict) and rg.get('running'):
            raise ValueError('Close the running game before switching mod loadouts.')

    pkgs = {m['id']: m for m in mod_manager.listing(h)}
    by_src = _pkg_by_source(pkgs)
    cur_list = _installed_zip_mods_for_profile(h, p['id'])
    cur_ids = {pkg['id'] for pkg, _ in cur_list}
    want = [_resolve_loadout_entry(e, pkgs, by_src) for e in (data.get('mods') or [])]
    want_ids = {e['mod'] for e in want if e.get('mod')}

    fw_info = mod_manager.detect_framework(p)
    cur_fw = fw_info['framework']
    stashed_fws = list(fw_info.get('stashedFrameworks') or [])
    if is_vanilla:
        target_fw = 'none'
    else:
        target_fw = _infer_loadout_framework(want, pkgs, data.get('framework', ''))
        if target_fw == 'any' and cur_fw == 'none':
            target_fw = _default_vanilla_fw(want, pkgs, stashed_fws)
    framework_changed = bool(
        (is_vanilla and cur_fw != 'none')
        or (target_fw in ('vise', 'vicehook') and target_fw != cur_fw)
    )

    removed = []
    installed = []
    kept = []
    skipped = []
    fw_swap = None

    # 1. Remove mods not in the target loadout — or all non-loader mods when flipping frameworks so shared mods re-route cleanly.
    # Framework loader packages are stashed/swapped intact in Step 2 so user vise.ini / ViceHook.ini edits stay preserved in .vicehub-stash.
    for pkg, ins in cur_list:
        comp = pkg.get('compatibility') or mod_manager.classify_package(pkg.get('files') or [], None, pkg.get('name', ''), pkg.get('source', ''), pkg.get('kind', ''))
        if comp.get('isLoader') and (framework_changed or target_fw in ('any', comp.get('loaderFramework'))):
            if not framework_changed:
                kept.append(pkg['name'])
            continue
        if pkg['id'] in want_ids and not framework_changed:
            kept.append(pkg['name'])
            continue
        root, fresh = mod_manager.package(h, pkg['id'])
        fresh_ins = next((i for i in fresh.get('installations', []) if i['profile'] == p['id']), None)
        if fresh_ins:
            _stash_edited_files_before_remove(h, p['id'], root, fresh, fresh_ins)
            mod_manager.remove(h, {'mod': pkg['id'], 'profile': p['id']})
            cur_ids.discard(pkg['id'])
            if pkg['id'] not in want_ids:
                removed.append(pkg['name'])

    # 2. Swap framework DLLs inside <launcher>\.vicehub-stash\ when switching between ViceHook, VISE, or Vanilla.
    if framework_changed:
        fw_swap = mod_manager.swap_launcher_framework(h, p, target_fw)
        if fw_swap.get('missingLoader') and target_fw in ('vise', 'vicehook'):
            loader_pkg = _find_hub_loader_pkg(pkgs, target_fw)
            if loader_pkg and loader_pkg['id'] not in want_ids:
                try:
                    mod_manager.install(h, {
                        'mod': loader_pkg['id'],
                        'profile': p['id'],
                        'mode': 'root' if target_fw == 'vise' else 'mods',
                        'prefix': '',
                        'allowOverrides': True,
                    })
                    fw_swap['framework'] = mod_manager.detect_framework(p)
                    fw_swap['missingLoader'] = bool(fw_swap['framework']['framework'] != target_fw)
                    fw_swap['autoInstalledLoader'] = loader_pkg['name']
                except Exception:
                    pass

    # 3. Install mods in the target loadout that aren't currently installed.
    for entry in want:
        if entry.get('pendingDownload'):
            skipped.append(dict(name=entry.get('name', 'Queued mod'), reason='Queued from Browse — download to install'))
            continue
        mid = entry['mod']
        if mid in cur_ids:
            continue
        if mid not in pkgs:
            skipped.append(dict(name=entry.get('name', 'Missing mod'), reason='Package was deleted from hub'))
            continue
        pkg = pkgs[mid]
        comp = pkg.get('compatibility') or mod_manager.classify_package(pkg.get('files') or [], None, pkg.get('name', ''), pkg.get('source', ''), pkg.get('kind', ''))
        if comp.get('isLoader') and fw_swap and not fw_swap.get('missingLoader') and comp.get('loaderFramework') == target_fw:
            kept.append(pkg['name'])
            continue
        chk = mod_manager.check_compatibility(pkg, p)
        if not chk['compatible']:
            skipped.append(dict(name=pkg['name'], reason=chk['reason']))
            continue
        try:
            inst_mode = entry.get('mode', 'mods')
            if comp.get('isLoader') and comp.get('loaderFramework') == 'vise':
                inst_mode = 'root'
            mod_manager.install(h, {
                'mod': mid,
                'profile': p['id'],
                'mode': inst_mode,
                'prefix': entry.get('prefix', ''),
                'allowOverrides': True,
            })
            _restore_stashed_configs(h, p['id'], mid)
            installed.append(pkg['name'])
        except Exception as exc:
            skipped.append(dict(name=pkg['name'], reason=str(exc)))

    swap_note = ''
    if fw_swap:
        swap_note = f", framework {_fw_label(fw_swap['previousFramework'])} -> {_fw_label(fw_swap['targetFramework'])} (stashed {len(fw_swap['stashed'])}, restored {len(fw_swap['restored'])})"
    h.event(f"Applied mod loadout '{data['name']}' on {p['name']} (+{len(installed)} installed, -{len(removed)} removed, {len(kept)} kept{swap_note})")
    return dict(
        id=data['id'],
        name=data['name'],
        profile=p['id'],
        launcher=p['name'],
        installed=installed,
        removed=removed,
        kept=kept,
        skipped=skipped,
        frameworkSwap=fw_swap,
    )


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
    mapped_pairs = []
    for rel in raw_files:
        base = rel.rsplit('/', 1)[-1].lower()
        if chk.get('stripViceHook') and base == 'vicehook.dll':
            continue
        mapped_pairs.append((rel, rel))
    asi_stems = {Path(m.rsplit('/', 1)[-1]).stem.lower() for _, m in mapped_pairs if m.lower().endswith('.asi')}
    out = []
    for _, mapped in mapped_pairs:
        dest_base = mods_dir
        dest_rel = mapped
        if vise_route:
            low = mapped.lower()
            parts = low.split('/')
            if low.endswith('.asi') or (len(parts) > 1 and parts[0] in asi_stems) or (parts[0] == 'plugins' and len(parts) > 1):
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


def action(h, name, args):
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
        return resolve_conflict(h, args)
    if name == 'mod-config-save':
        return save_mod_config(h, args)
    if name == 'mod-config-reset':
        return reset_mod_config(h, args)
    raise ValueError('Unknown mod profile action.')
