"""Mods from GitHub: add a release file, check for newer releases, and update installed copies.

A package added here keeps a `github` record (repository, file and version). Updating
replaces the package in place, so each launcher keeps its backups of the original files.
"""
import hashlib, json, re, shutil, time, urllib.error, uuid, zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

import mod_manager as mm

API = 'https://api.github.com/repos/'
GTAHUB_HOST = 'git.gtahub.st'
FILES = ('.zip', '.asi', '.exe')  # release files the hub can install or retain as installers
CONFIG = {'.ini', '.json', '.toml', '.xml', '.cfg', '.txt'}  # edited copies of these survive an update
NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,38}/[A-Za-z0-9._-]{1,100}$')


def host_info(host=''):
    h = str(host or '').strip().lower()
    if h in (GTAHUB_HOST, 'gtahub.st', 'www.gtahub.st'):
        return dict(host=GTAHUB_HOST, label='GTAHub', origin='https://' + GTAHUB_HOST + '/', api='https://' + GTAHUB_HOST + '/api/v1/repos/', kind='gitea')
    return dict(host='github.com', label='GitHub', origin='https://' + 'github.com/', api=API, kind='github')


def repo_url(repo, host='github.com'):
    return host_info(host)['origin'] + repo


# ---------------------------------------------------------------- reading GitHub / GTAHub
def parse_with_host(raw):
    """(host, owner/repo, tag or '', file name or '') from a GitHub or GTAHub link or owner/repo."""
    text = (raw or '').strip()
    host = 'github.com'
    m_gtahub = re.match(r'^(?:https?://)?(?:www\.)?(?:git\.)?gtahub\.st/(.+)$', text, flags=re.I)
    if m_gtahub:
        host = GTAHUB_HOST
        text = m_gtahub.group(1)
    else:
        text = re.sub(r'^(https?://)?(www\.)?github\.com/', '', text, flags=re.I)
    parts = [mm.urllib.parse.unquote(p) for p in text.split('#')[0].split('?')[0].strip('/').split('/')]
    repo = '/'.join(parts[:2]).removesuffix('.git')
    if '://' in text or not NAME.match(repo) or repo.endswith(('/.', '/..')):
        raise ValueError('Paste a GitHub or GTAHub link such as github.com/owner/mod or git.gtahub.st/owner/mod.')
    tag = name = ''
    if parts[2:4] == ['releases', 'download'] and len(parts) >= 6: tag, name = '/'.join(parts[4:-1]), parts[-1]
    elif parts[2:4] == ['releases', 'tag'] and len(parts) >= 5: tag = '/'.join(parts[4:])
    return host, repo, tag, name


def parse(raw):
    """(owner/repo, tag or '', file name or '') from a GitHub or GTAHub link or owner/repo."""
    _, repo, tag, name = parse_with_host(raw)
    return repo, tag, name


def api(path, host='github.com'):
    hi = host_info(host)
    try:
        return json.loads(mm.fetch(hi['api'] + path, 8 * 1024 * 1024))
    except urllib.error.HTTPError as e:
        if e.code == 404: raise ValueError(f"{hi['label']} repository not found. It may be private, renamed or deleted.")
        if e.code in (403, 429): raise ValueError(f"{hi['label']} is limiting requests from this PC. Try again in about an hour.")
        raise ValueError(f"{hi['label']} answered with error %d. Try again later." % e.code)
    except OSError as e:
        raise ValueError(f"{hi['label']} could not be reached: " + str(getattr(e, 'reason', e)))


def choices(repo, host='github.com'):
    """Installable files, newest release first. Repositories without any offer their current source instead."""
    hi = host_info(host)
    out = []
    q = '/releases?limit=30' if hi['kind'] == 'gitea' else '/releases?per_page=30'
    releases = [r for r in (api(repo + q, host) or []) if not r.get('draft')]
    for r in sorted(releases, key=lambda r: r.get('published_at') or r.get('created_at') or '', reverse=True):
        pub = r.get('published_at') or r.get('created_at') or ''
        for a in r.get('assets') or []:
            aname = a.get('name') or ''
            dl = a.get('browser_download_url') or ''
            if aname.lower().endswith(FILES) and dl and a.get('state', 'uploaded') == 'uploaded':
                aid = a.get('id') or a.get('uuid') or aname
                out.append(dict(kind='release', id='asset-%s' % aid, tag=r.get('tag_name') or '', file=aname, bytes=a.get('size') or 0, published=pub,
                                prerelease=bool(r.get('prerelease')), url=dl, digest=a.get('digest') or '', installer=aname.lower().endswith('.exe'),
                                notes=(r.get('body') or '').strip()))
    if not out:
        repo_meta = api(repo, host)
        branch = repo_meta.get('default_branch') or 'main'
        if hi['kind'] == 'gitea':
            br = api(repo + '/branches/' + mm.urllib.parse.quote(branch, safe=''), host)
            cm = br.get('commit') or {}
            sha = cm.get('id') or branch
            pub = cm.get('timestamp') or ''
            msg = (cm.get('message') or '').strip()
            src_url = f"{hi['origin']}{repo}/archive/{sha}.zip"
        else:
            commit = api(repo + '/commits/' + mm.urllib.parse.quote(branch, safe=''), host)
            sha = commit['sha']
            pub = commit['commit']['committer']['date']
            msg = (commit.get('commit', {}).get('message') or '').strip()
            src_url = 'https://' + 'codeload.github.com/%s/zip/%s' % (repo, sha)
        out.append(dict(kind='source', id='commit-' + sha, tag=sha[:7], file='Source code (%s)' % branch, bytes=0, published=pub,
                        prerelease=False, url=src_url, digest='', notes=msg))
    return out


def info(raw):
    host, repo, tag, name = parse_with_host(raw)
    found = choices(repo, host)
    pick = next((c for c in found if (not tag or c['tag'] == tag) and (not name or c['file'] == name)), None) if tag else None
    pick = pick or next((c for c in found if not c['prerelease']), found[0])
    hi = host_info(host)
    return dict(host=hi['host'], hostLabel=hi['label'], repo=repo, name=repo.split('/')[1], url=repo_url(repo, host), choices=found, selected=pick['id'])


def record(repo, c, host='github.com'):
    rec = {'repo': repo, **{k: c[k] for k in ('kind', 'id', 'tag', 'file', 'published', 'prerelease')}}
    h = host_info(host)['host']
    if h != 'github.com':
        rec['host'] = h
    return rec


# ---------------------------------------------------------------- checking
def pattern(name):
    """File name without its version, so Mod-v1.2.zip matches Mod-v1.3.zip."""
    return re.sub(r'v?\d+(?:[._-]\d+)*', '#', name.lower())


# Repositories also publish SDKs, examples and development tools.
_RUNTIME_FILES = {
    '0x000NULL/vicehook': r'ViceHook-v?[0-9.]+-windows-x64\.zip',
    'letilav0/VISE': r'VISE-Runner-Bundle-v?[0-9.]+-windows-x64\.zip',
    'c4k3ss/GTA-VI-Spotify-Radio': r'vi_radio\.zip',
}


def runtime_choices(repo, found):
    return [c for c in found if c['kind']=='release' and not c['prerelease']
            and re.fullmatch(_RUNTIME_FILES[repo], c['file'], re.I)]


def validate_runtime(key, files):
    names = {Path(f).name.lower() for f in files}
    spec = mm.KNOWN_DEPENDENCIES[key]
    required = {'vicehook.dll','vicelua.asi','viceluau.asi'} if spec['repo']=='0x000NULL/vicehook' else {spec['files'][0]}
    if not required.issubset(names):
        raise ValueError('Incomplete runtime archive. Missing ' + ', '.join(sorted(required-names)))


def newest(current, found):
    """(choice or None, note). The newest file matching the one already in the hub."""
    repo = current.get('repo')
    if repo in _RUNTIME_FILES and re.fullmatch(_RUNTIME_FILES[repo],current.get('file',''),re.I):
        found = runtime_choices(repo,found)
    pool = [c for c in found if c['kind'] == current['kind'] and (not c['prerelease'] or current.get('prerelease'))]
    if not pool:
        # e.g. the mod was added from source and its author has started publishing releases
        return None, '' if not found or found[0]['kind'] == current['kind'] else 'The author now publishes releases. Use Choose version to switch.'
    top = [c for c in pool if c['tag'] == pool[0]['tag']]
    if current['kind'] == 'source': return top[0], ''
    match = [c for c in top if c['file'] == current['file']] or [c for c in top if pattern(c['file']) == pattern(current['file'])]
    # A renamed file is safe to follow only when both releases have a single file; otherwise it may be another variant.
    if not match and len(top) == 1 and sum(c['tag'] == current['tag'] for c in found) == 1: match = top
    if len(match) == 1: return match[0], ''
    if any(c['id'] == current['id'] for c in top): return next(c for c in top if c['id'] == current['id']), ''
    return None, top[0]['tag'] + ' is out, but its files have different names. Use Choose version to pick one.'


def status(current, found):
    pick, note = newest(current, found)
    result = dict(checked=datetime.now(timezone.utc).isoformat(timespec='seconds'), available=False, tag='', currentTag=current.get('tag', ''), id='', note=note, notes='', published='')
    if pick:
        # Same version with a new ID means the author replaced the file.
        result.update(tag=pick['tag'], id=pick['id'], available=pick['id'] != current['id'] and pick['published'] >= current['published'],
                      notes=pick.get('notes', ''), published=pick.get('published', ''))
    return result


def check(h, only=None):
    """Look up every GitHub/GTAHub mod. Network calls run without the hub lock. Returns {package id: newest choice}."""
    with h.LOCK: mods = [(m['id'], m['github']) for m in mm.listing(h) if m.get('github') and (not only or m['id'] == only)]
    cache, picks = {}, {}
    for pid, gh in mods:
        gh_host = gh.get('host') or 'github.com'
        ckey = (gh_host, gh['repo'])
        try:
            if ckey not in cache: cache[ckey] = choices(gh['repo'], gh_host)
            latest = status(gh, cache[ckey])
            if latest['available']: picks[pid] = next(c for c in cache[ckey] if c['id'] == latest['id'])
        except (ValueError, KeyError, OSError) as e:
            latest = dict(checked=datetime.now(timezone.utc).isoformat(timespec='seconds'), available=False, tag='', id='', note='Check failed: ' + str(e))
        with h.LOCK:
            try: root, data = mm.package(h, pid)
            except ValueError: continue  # deleted meanwhile
            if data.get('github', {}).get('id') == gh['id']: data['latest'] = latest; mm.save(root, data)
    return picks


# ---------------------------------------------------------------- downloading
def _is_exe_choice(c):
    return bool(c and str(c.get('file') or '').lower().endswith('.exe'))


def get(h, c):
    """Download one choice as a ZIP or EXE in the library folder. The caller deletes it."""
    is_exe = _is_exe_choice(c)
    is_asi = str(c.get('file') or '').lower().endswith('.asi')
    path = mm.download(c['url'], mm.library(h), zip_only=not (is_asi or is_exe))
    try:
        if c['digest'].startswith('sha256:'):
            digest = hashlib.sha256()
            with path.open('rb') as f:
                for chunk in iter(lambda: f.read(1024 * 1024), b''): digest.update(chunk)
            if digest.hexdigest() != c['digest'][7:].lower(): raise ValueError('The download does not match the file on GitHub. Try again.')
        if is_exe:
            if not mm.is_pe_exe(path): raise ValueError('The downloaded file is not a valid Windows EXE installer.')
            return path
        if is_asi:  # a bare plugin: keep it as a one-file ZIP like every other package
            packed = path.with_name(path.name + '.packed')
            try:
                with zipfile.ZipFile(packed, 'w', zipfile.ZIP_DEFLATED) as z: z.write(path, mm.safe_name(c['file']))
                packed.replace(path)
            finally: packed.unlink(missing_ok=True)
        return path
    except Exception:
        path.unlink(missing_ok=True); raise


def find_choice(raw, cid=''):
    """(repository, chosen file, its update status)."""
    host, repo, tag, name = parse_with_host(raw)
    found = choices(repo, host)
    if not cid or cid == 'auto':
        pick = next((c for c in found if (not tag or c['tag'] == tag) and (not name or c['file'] == name)), None) if tag else None
        pick = pick or next((c for c in found if not c['prerelease']), found[0])
    else:
        pick = next((c for c in found if c['id'] == cid), None)
        if not pick: raise ValueError(f"That file is no longer on {host_info(host)['label']}. Search the repository again.")
    pick = dict(pick, host=host_info(host)['host'])
    return repo, pick, status(record(repo, pick, host), found)


def add(h, args):
    """Add a GitHub or GTAHub file as a new mod, or with `mod` switch an existing mod to it. Returns (messages, mod id)."""
    key = args.get('dependency')
    if key:
        repo = mm.KNOWN_DEPENDENCIES[key]['repo']
        candidates = runtime_choices(repo, choices(repo))
        if not candidates:
            raise ValueError('No stable Windows runtime ZIP found in '+repo)
        pick = candidates[0]
        latest = status(record(repo,pick),candidates)
    else:
        repo, pick, latest = find_choice(args.get('url'), args.get('choice') or '')
    host = pick.get('host') or 'github.com'
    latest['via'] = 'github'
    latest['autoUpdate'] = bool(latest['available'])
    path = get(h, pick)
    try:
        if key:
            with zipfile.ZipFile(path) as archive:
                validate_runtime(key,archive.namelist())
        with h.LOCK:
            if args.get('mod'):
                if _is_exe_choice(pick):
                    message = apply_exe(h, args['mod'], path, repo, pick, latest, host=host)
                else:
                    message = apply(h, args['mod'], path, repo, pick, latest, host=host)
                h.persist(); return [message], args['mod']
            source = (args.get('source') or '').strip() or repo_url(repo, host)
            if _is_exe_choice(pick):
                data = mm.import_exe(h, path, args.get('name') or repo.split('/')[1], pick['file'], source)
                msg = 'Added installer ' + data['name'] + ' ' + pick['tag'] + '. Open it in Mod library and click Run installer.'
            else:
                data = mm.import_zip(h, path, args.get('name') or repo.split('/')[1], source)
                msg = 'Added ' + data['name'] + ' ' + pick['tag'] + '. Choose a launcher to install it.'
            root, data = mm.package(h, data['id'])
            if key: data['managedDependency'] = key
            data.update(github=record(repo, pick, host), latest=latest); mm.save(root, data); h.persist()
            if not _is_exe_choice(pick):
                try:
                    import mod_profiles
                    mod_profiles.master_list_add(h, dict(mod=data['id'], name=data['name'], author=repo.split('/')[0], version=pick.get('tag', '')))
                    msg = 'Added ' + data['name'] + ' ' + pick['tag'] + ' to your library and Master Mod List.'
                except Exception:
                    pass
            return [msg], data['id']
    finally: path.unlink(missing_ok=True)


def _iso_dt(raw):
    try: return datetime.fromisoformat(str(raw or '').replace('Z', '+00:00'))
    except ValueError: return None


def _pkg_dt(pkg):
    raw = pkg.get('updated') or pkg.get('created') or ''
    if not raw: return None
    try: return datetime.strptime(raw[:19], '%Y-%m-%d %H:%M:%S').astimezone(timezone.utc)
    except ValueError: return None


def _pick_variant(top, pkg):
    """Pick the best matching release asset for an unlinked mod, or None if ambiguous."""
    if not top: return None
    if len(top) == 1: return top[0]
    hints = [i.get('launcher', '').lower() for i in pkg.get('installations') or []]
    hints.append((pkg.get('name') or '').lower())
    blob = ' '.join(hints)
    tokens = []
    if any(k in blob for k in ('larp', 'vodka', 'nerr', 'cnf')): tokens.append('larp')
    if any(k in blob for k in ('victory', 'darner', 'foxhound', 'ocean')): tokens.extend(['victory', 'darner'])
    if tokens:
        matched = [c for c in top if any(t in c['file'].lower() for t in tokens)]
        if len(matched) == 1: return matched[0]
    return None


def _site_changed(prev, curr):
    if not prev: return False
    if curr['published'] and prev.get('published') and curr['published'] > prev['published']: return True
    if curr['version'] and prev.get('version') and curr['version'] != prev['version']: return True
    if curr['downloads'] and prev.get('downloads') and curr['downloads'] != prev['downloads']: return True
    return False


def _norm_ver(v):
    return re.sub(r'^[vV]', '', str(v or '').strip()).lower()


def _installed_dt(pkg):
    """UTC timestamp of when this mod version was built/imported."""
    if not pkg.get('adopted'):
        return _pkg_dt(pkg)
    best = None
    for ins in pkg.get('installations') or []:
        for f in ins.get('files') or []:
            t = Path(f.get('target') or '')
            if t.suffix.lower() in ('.asi', '.dll', '.exe') and t.is_file():
                try:
                    dt = datetime.fromtimestamp(t.stat().st_mtime, tz=timezone.utc)
                    if best is None or dt > best: best = dt
                except OSError:
                    pass
    return best or _pkg_dt(pkg)


def detect_github_version(root, pkg, found, local_ver=''):
    """Identify which GitHub release a retained/adopted package corresponds to.
    Returns (current_tag, exact_choice_or_None, is_newer, top_choices)."""
    pool = [c for c in found if not c['prerelease']] or found
    top = [c for c in pool if c['tag'] == pool[0]['tag']]
    arch = root / 'archive.zip'
    if arch.is_file():
        try:
            arch_sha = 'sha256:' + mm._sha256_of(arch)
            hit = next((c for c in found if (c.get('digest') or '').lower() == arch_sha.lower()), None)
            if hit:
                st = status(record('', hit), found)
                return hit['tag'], hit, bool(st['available']), top
        except OSError:
            pass
    if local_ver:
        nv = _norm_ver(local_ver)
        hit = next((c for c in found if _norm_ver(c['tag']) == nv), None)
        if hit:
            st = status(record('', hit), found)
            return hit['tag'], hit, bool(st['available']), top
    top_dt = _iso_dt(top[0]['published'])
    inst_dt = _installed_dt(pkg)
    if top_dt and inst_dt and top_dt > inst_dt:
        earlier = [c for c in pool if (_iso_dt(c['published']) or top_dt) <= inst_dt]
        cur_tag = local_ver or (earlier[0]['tag'] if earlier else ('Pre-' + pool[-1]['tag']))
        return cur_tag, None, True, top
    cur_tag = local_ver or top[0]['tag']
    return cur_tag, None, False, top


def check_all(h, only=None):
    """Check every mod against its GitHub repo and/or Browse Mods page. Returns {package id: pick_info}."""
    import site_browser
    with h.LOCK:
        mods = [m for m in mm.listing(h) if not only or m['id'] == only]
    gh_cache, site_cache, picks = {}, {}, {}
    now = datetime.now(timezone.utc).isoformat(timespec='seconds')
    for m in mods:
        pid = m['id']
        pkg_root = mm.library(h) / pid
        gh = m.get('github')
        source = m.get('source') or ''
        local_ver = m.get('version') or mm.detect_local_version(package_files=m.get('files'), content_dir=pkg_root / 'content')
        identified = None
        if not gh and not source.startswith(site_browser.BASE.rsplit('/en/', 1)[0] + '/'):
            identified = mm.identify_package(m)
        detected_repo = m.get('detectedRepo') or (identified.get('repo') if identified else '')
        if not source and identified and identified.get('source'):
            source = identified['source']
        site_snap = None
        latest = None
        matched_gh = None
        detected_ver = local_ver
        if gh:
            gh_host = gh.get('host') or 'github.com'
            ckey = (gh_host, gh['repo'])
            try:
                if ckey not in gh_cache: gh_cache[ckey] = choices(gh['repo'], gh_host)
                latest = status(gh, gh_cache[ckey])
                latest['via'] = 'github'
                latest['currentTag'] = gh['tag']
                latest['autoUpdate'] = bool(latest['available'])
                detected_ver = gh['tag']
                if latest['available']:
                    pick = next(c for c in gh_cache[ckey] if c['id'] == latest['id'])
                    picks[pid] = dict(kind='github', repo=gh['repo'], host=gh_host, choice=pick)
            except (ValueError, KeyError, OSError) as e:
                latest = dict(checked=now, available=False, tag='', currentTag=gh['tag'], id='', via='github', autoUpdate=False, note='Check failed: ' + str(e))
        elif detected_repo:
            try:
                if detected_repo not in gh_cache: gh_cache[detected_repo] = choices(detected_repo)
                found = gh_cache[detected_repo]
                cur_tag, exact, is_newer, top = detect_github_version(pkg_root, m, found, local_ver)
                detected_ver = cur_tag
                if exact:
                    matched_gh = record(detected_repo, exact)
                variant = _pick_variant(top, m) if is_newer else None
                note = ''
                if is_newer and not variant:
                    note = top[0]['tag'] + ' is out on GitHub (' + detected_repo + '). Use Choose version to pick the right file.'
                latest = dict(checked=now, available=is_newer, tag=top[0]['tag'], currentTag=cur_tag,
                              id=variant['id'] if variant else '', via='github-detected', repo=detected_repo,
                              url='https://github.com/' + detected_repo, autoUpdate=bool(is_newer and variant), note=note,
                              notes=(variant or top[0]).get('notes', ''), published=(variant or top[0]).get('published', ''))
                if is_newer and variant:
                    picks[pid] = dict(kind='github', repo=detected_repo, choice=variant)
                elif is_newer:
                    picks[pid] = dict(kind='manual-github', repo=detected_repo, url='https://github.com/' + detected_repo, name=m['name'])
            except (ValueError, KeyError, OSError) as e:
                latest = dict(checked=now, available=False, tag='', currentTag=local_ver, id='', via='github-detected', repo=detected_repo,
                              url='https://github.com/' + detected_repo, autoUpdate=False, note='Check failed: ' + str(e))
        elif source.startswith(site_browser.BASE.rsplit('/en/', 1)[0] + '/'):
            try:
                if source not in site_cache:
                    site_cache[source] = site_browser.load_page(mm.fetch, source, 'detail', force=True)
                det = site_cache[source]
                site_snap = dict(published=det.get('published') or '', version=det.get('version') or '', downloads=[d['url'] for d in det.get('downloads') or []])
                gh_list = det.get('github') or []
                prev_site = m.get('site')
                if gh_list:
                    primary = gh_list[0]
                    repo = primary['repo']
                    if repo not in gh_cache: gh_cache[repo] = choices(repo)
                    found = gh_cache[repo]
                    cur_tag, exact, is_newer_gh, top = detect_github_version(pkg_root, m, found, local_ver)
                    detected_ver = cur_tag
                    is_newer = bool(is_newer_gh or _site_changed(prev_site, site_snap))
                    variant = _pick_variant(top, m) if is_newer else None
                    note = ''
                    if is_newer and not variant:
                        note = top[0]['tag'] + ' is out on GitHub (' + repo + '). Use Choose version to pick the right file.'
                    latest = dict(checked=now, available=is_newer, tag=top[0]['tag'], currentTag=cur_tag, id=variant['id'] if variant else '',
                                  via='site-github', repo=repo, url=primary['url'], sourceUrl=source,
                                  autoUpdate=bool(is_newer and variant), note=note,
                                  notes=(variant or top[0]).get('notes', ''), published=(variant or top[0]).get('published', ''))
                    if is_newer and variant:
                        picks[pid] = dict(kind='github', repo=repo, choice=variant, site=site_snap)
                    elif is_newer:
                        picks[pid] = dict(kind='manual-github', repo=repo, url=primary['url'], name=m['name'])
                else:
                    direct = next((d for d in det.get('downloads') or [] if not d.get('external') and not d.get('page')), None)
                    site_ver = site_snap['version'] or ''
                    if local_ver and site_ver:
                        is_newer = _norm_ver(local_ver) != _norm_ver(site_ver)
                    elif prev_site:
                        is_newer = _site_changed(prev_site, site_snap)
                    else:
                        pkg_date = (m.get('updated') or m.get('created') or '')[:10]
                        is_newer = bool(site_snap['published'] and pkg_date and site_snap['published'][:10] > pkg_date)
                    tag = site_ver or site_snap['published'] or 'New version'
                    note = '' if not is_newer else ('' if direct else 'Newer version on Browse Mods. Open the mod page to download.')
                    latest = dict(checked=now, available=is_newer, tag=tag if (is_newer or site_ver) else '', currentTag=local_ver,
                                  id='', via='site', sourceUrl=source, downloadUrl=direct['url'] if direct else '',
                                  autoUpdate=bool(is_newer and direct), note=note)
                    if is_newer and direct:
                        picks[pid] = dict(kind='site-exe' if direct.get('exe') else 'site-zip', url=direct['url'], site=site_snap, tag=tag)
                    elif is_newer:
                        picks[pid] = dict(kind='manual-site', url=source, name=m['name'])
            except (ValueError, KeyError, OSError) as e:
                latest = dict(checked=now, available=False, tag='', currentTag=local_ver, id='', via='site', sourceUrl=source, autoUpdate=False, note='Check failed: ' + str(e))
        if latest is None and not detected_ver:
            continue
        with h.LOCK:
            try: root, data = mm.package(h, pid)
            except ValueError: continue
            if gh and data.get('github', {}).get('id') != gh['id']: continue
            if latest is not None:
                data['latest'] = latest
            if detected_ver and not data.get('github'):
                data['version'] = detected_ver
            if detected_repo and not data.get('detectedRepo'):
                data['detectedRepo'] = detected_repo
            if matched_gh and not data.get('github'):
                data['github'] = matched_gh
            if source and not data.get('source'):
                data['source'] = source
            if site_snap and latest and not latest['available'] and not data.get('site'):
                data['site'] = site_snap
            mm.save(root, data)
    return picks


def refresh_dependencies(h, profile, framework, needed):
    # Only manage packages ViceHub fetched itself. Never rewrite another launcher
    # or a stashed loader as a side effect of applying this loadout.
    for pkg in mm.listing(h):
        key = pkg.get('managedDependency')
        if not key or key not in mm.KNOWN_DEPENDENCIES:
            continue
        if not any(mm.provides(pkg,k) for k in needed):
            continue
        if not any(i['profile']==profile for i in pkg['installations']):
            continue
        if pkg['compatibility'].get('isLoader') and pkg['compatibility']['loaderFramework']!=framework:
            continue
        gh = pkg.get('github') or {}
        if gh.get('repo') != mm.KNOWN_DEPENDENCIES[key]['repo'] or gh.get('host','github.com')!='github.com':
            continue
        latest = pkg.get('latest') or {}
        checked = _iso_dt(latest.get('checked'))
        if checked and checked.tzinfo and not latest.get('available') and time.time()-checked.timestamp()<21600:
            continue
        try:
            if len(pkg['installations'])>1:
                if check(h,pkg['id']):
                    h.event(pkg['name']+' is shared. Update all copies together in Mod Library.')
                continue
            if h.save_manager.running_game().get('running'):
                return
            update(h,{'mod':pkg['id'],'runtimeOnly':True})
        except (OSError,ValueError,zipfile.BadZipFile) as exc:
            h.event('Kept installed '+pkg['name']+'. Update failed: '+str(exc))


def update(h, args):
    """Update one mod, or every mod with a newer release. One failure does not stop the others."""
    picks = check(h, args.get('mod'))
    messages = []
    for pid, pick in picks.items():
        path = None
        try:
            with h.LOCK: _, data = mm.package(h, pid)
            gh_host = (data.get('github') or {}).get('host') or 'github.com'
            path = get(h, pick)
            if args.get('runtimeOnly') and h.save_manager.running_game().get('running'):
                raise ValueError('Game started during download.')
            done_latest = status(record(data['github']['repo'], pick, gh_host), [pick])
            with h.LOCK:
                if _is_exe_choice(pick):
                    messages.append(apply_exe(h, pid, path, data['github']['repo'], pick, done_latest, host=gh_host))
                else:
                    messages.append(apply(h, pid, path, data['github']['repo'], pick, done_latest, host=gh_host))
                h.persist()
        except (ValueError, OSError, zipfile.BadZipFile) as e:
            if args.get('mod'): raise ValueError(str(e))
            messages.append(data['name'] + ' was not updated: ' + str(e))
        finally:
            if path: path.unlink(missing_ok=True)
    return messages or ['No newer version was found.']


def update_all(h, args):
    """Update one mod, or every mod with an available update (GitHub and/or Browse Mods)."""
    picks = check_all(h, args.get('mod'))
    messages = []
    for pid, info_pick in picks.items():
        kind = info_pick['kind']
        if kind == 'manual-github':
            msg = info_pick['name'] + ': multiple files on GitHub (' + info_pick['repo'] + '). Open the mod and use Choose version.'
            if args.get('mod'): raise ValueError(msg)
            messages.append(msg); continue
        if kind == 'manual-site':
            msg = info_pick['name'] + ': open its Browse Mods page to download the update.'
            if args.get('mod'): raise ValueError(msg)
            messages.append(msg); continue
        path = None
        try:
            with h.LOCK: _, data = mm.package(h, pid)
            if kind == 'github':
                pick = info_pick['choice']
                repo = info_pick['repo']
                gh_host = info_pick.get('host') or 'github.com'
                path = get(h, pick)
                done_latest = status(record(repo, pick, gh_host), [pick])
                done_latest.update(via='github', autoUpdate=False)
                with h.LOCK:
                    if _is_exe_choice(pick):
                        messages.append(apply_exe(h, pid, path, repo, pick, done_latest, site=info_pick.get('site'), host=gh_host))
                    else:
                        messages.append(apply(h, pid, path, repo, pick, done_latest, site=info_pick.get('site'), host=gh_host))
                    h.persist()
            elif kind in ('site-zip', 'site-exe'):
                path = mm.download(info_pick['url'], mm.library(h), zip_only=(kind == 'site-zip'))
                done_latest = dict(checked=datetime.now(timezone.utc).isoformat(timespec='seconds'), available=False,
                                   tag=info_pick.get('tag', ''), id='', via='site', sourceUrl=data.get('source', ''),
                                   autoUpdate=False, note='')
                with h.LOCK:
                    if kind == 'site-exe' or (not zipfile.is_zipfile(path) and mm.is_pe_exe(path)):
                        fname = Path(mm.urllib.parse.urlsplit(info_pick['url']).path).name
                        messages.append(apply_exe(h, pid, path, None, None, done_latest, site=info_pick.get('site'), label=info_pick.get('tag', 'latest'), filename=fname))
                    else:
                        messages.append(apply(h, pid, path, None, None, done_latest, site=info_pick.get('site'), label=info_pick.get('tag', 'latest')))
                    h.persist()
        except (ValueError, OSError, zipfile.BadZipFile) as e:
            if args.get('mod'): raise ValueError(str(e))
            messages.append(data['name'] + ' was not updated: ' + str(e))
        finally:
            if path: path.unlink(missing_ok=True)
    return messages or ['No newer version was found.']


def apply_exe(h, pid, exe_path, repo, pick, latest, site=None, label='', filename='', host='github.com'):
    """Replace the retained EXE installer in package `pid` without auto-running it."""
    if not mm.is_pe_exe(exe_path): raise ValueError('The downloaded file is not a valid Windows EXE installer.')
    root, data = mm.package(h, pid)
    exe_name = mm.safe_exe_name((pick or {}).get('file') or filename or data.get('installer') or 'installer.exe')
    staged = root / ('update-' + uuid.uuid4().hex); staged.mkdir()
    try:
        inst_staged = staged / 'installer'; inst_staged.mkdir()
        dest = inst_staged / exe_name
        shutil.copyfile(exe_path, dest)
        was = (data.get('github') or {}).get('tag', '')
        tag_out = pick['tag'] if pick else (label or 'latest')
        new = dict(data, kind='installer', installer=exe_name, files=[exe_name], bytes=dest.stat().st_size,
                   sha256=mm._sha256_of(dest), version=tag_out, latest=latest, updated=h.time.strftime('%Y-%m-%d %H:%M:%S'),
                   pendingRun=bool(data.get('installations')))
        if repo and pick:
            new['github'] = record(repo, pick, host)
            if data.get('github') or not data.get('source'):
                new['source'] = repo_url(repo, host)
        if site is not None:
            new['site'] = site
        retired = staged / 'retired'; retired.mkdir()
        old_inst = root / 'installer'
        try:
            if old_inst.exists(): old_inst.rename(retired / 'installer')
            inst_staged.rename(old_inst)
            mm.save(root, new)
        except Exception:
            if old_inst.exists(): old_inst.rename(inst_staged)
            if (retired / 'installer').exists(): (retired / 'installer').rename(old_inst)
            mm.save(root, data); raise
    finally:
        shutil.rmtree(staged, ignore_errors=True)
    message = new['name'] + ' installer: ' + (was + ' → ' if was and was != tag_out else '') + tag_out + ' downloaded. Run the installer to apply it.'
    h.event('Updated ' + message)
    return 'Updated ' + message


# ---------------------------------------------------------------- updating installed copies
def layout(files, relatives, old_prefix, old_files):
    """The folder in the new ZIP that holds the files installed from the old one."""
    names = {f.casefold() for f in files}
    wanted = [r.casefold() for r in relatives]; wanted_set = set(wanted)
    def top(items):
        roots = {i.split('/')[0] for i in items}
        return roots.pop() if len(roots) == 1 and all('/' in i for i in items) else ''
    preferred = old_prefix or ''
    before, after = top(old_files), top(files)
    if preferred and before and after and preferred.split('/')[0] == before:  # Mod-1.0/... became Mod-1.1/...
        preferred = '/'.join([after, *preferred.split('/')[1:]])
    found = {preferred, ''}
    for f in files:
        parts = f.split('/')
        for i in range(1, len(parts)):
            if '/'.join(parts[i:]).casefold() in wanted_set: found.add('/'.join(parts[:i]))
    score = {p: sum((p.casefold() + '/' + r if p else r) in names for r in wanted) for p in found}
    best = max(score.values())
    if not best: raise ValueError('the new version has a different folder layout. Remove it from this launcher, update, then install it again.')
    winners = [p for p in score if score[p] == best]
    if preferred in winners: return preferred
    if len(winners) > 1: raise ValueError('the new version has several matching folders (' + ', '.join(sorted(winners)[:4]) + '). Remove it from this launcher, update, then install the right one.')
    return winners[0]


def base_of(rec):
    base = Path(rec['target'])
    for _ in PurePosixPath(rec['relative']).parts: base = base.parent
    return base


def current_files(ins, base):
    """The installed files' records, pointed at the launcher's present folder if it was moved."""
    if base_of(ins['files'][0]).is_dir(): return ins['files']
    return [dict(r, target=str(base / r['relative'])) for r in ins['files']]


def placement(h, ins, old_files):
    """(mode, prefix) of an installation; older records did not store them."""
    if ins.get('mode'): return ins['mode'], ins.get('prefix', '')
    p = next(p for p in h.state['profiles'] if p['id'] == ins['profile'])
    rec = ins['files'][0]
    # Compare folder names, not full paths, because the launcher may have been moved since.
    mode = 'mods' if p.get('mods') and base_of(rec).name.casefold() == Path(p['mods']).name.casefold() else 'root'
    first = rec['relative']
    prefix = next((f[:-len(first)].strip('/') for f in old_files if f == first or f.endswith('/' + first)), '')
    return mode, prefix


def apply(h, pid, zip_path, repo, pick, latest, site=None, label='', host='github.com'):
    """Swap package `pid` to a downloaded version and update every launcher that has it.
    Nothing is changed unless every launcher can be updated; a failure part-way is undone."""
    root, data = mm.package(h, pid)
    staged = root / ('update-' + uuid.uuid4().hex); staged.mkdir()
    journal, recoveries, kept = [], [], 0
    try:
        new = dict(data, **mm.unpack(zip_path, staged))
        key = data.get('managedDependency')
        if key:
            if repo != mm.KNOWN_DEPENDENCIES[key]['repo'] or host!='github.com' or not pick or not runtime_choices(repo,[pick]):
                raise ValueError('Choose the official stable runtime ZIP for this dependency.')
            validate_runtime(key,new['files'])
        jobs = []
        for ins in data['installations']:
            try:
                if not any(p['id'] == ins['profile'] for p in h.state['profiles']): raise ValueError('it is no longer in the hub.')
                mode, prefix = placement(h, ins, data['files'])
                prefix = layout(new['files'], [r['relative'] for r in ins['files']], prefix, data['files'])
                _, _, profile, entries = mm.plan(h, pid, ins['profile'], mode, prefix, files=new['files'], replacing=ins['id'])
                ins = dict(ins, files=current_files(ins, base_of(entries[0])))
                for rec in ins['files']:
                    t = Path(rec['target'])
                    if any(x.is_symlink() or x.is_junction() for x in [t, *t.parents]): raise ValueError('a destination folder became a link.')
            except ValueError as e: raise ValueError(ins['launcher'] + ': ' + str(e))
            jobs.append((ins, profile, entries, mode, prefix))
        installs = []
        for ins, profile, entries, mode, prefix in jobs:
            rollback = staged / 'rollback' / ins['id']; rollback.mkdir(parents=True)
            recovery = root / 'recovery' / uuid.uuid4().hex; recovery.mkdir(parents=True); recoveries.append(recovery)
            old = {str(Path(r['target'])).casefold(): r for r in ins['files']}
            def remember(dest):
                copy = rollback / str(len(journal))
                if dest.exists(): shutil.copy2(dest, copy)
                journal.append((dest, copy))
            def edited(rec, dest): return dest.is_file() and h.digest(dest) != rec['hash']
            records = []
            for i, e in enumerate(entries):
                dest, src = Path(e['target']), staged / 'content' / e['source']
                rec = old.pop(str(dest).casefold(), None)
                previous = rec['previous'] if rec else None
                if not rec and dest.exists():
                    shutil.copy2(dest, recovery / str(i)); previous = str(recovery / str(i))
                digest = h.digest(src)
                if rec and dest.suffix.lower() in CONFIG and edited(rec, dest):
                    if h.digest(dest) != digest: kept += 1  # the player's own settings win
                elif not dest.is_file() or h.digest(dest) != digest:
                    remember(dest); h.backup_copy(src, dest)
                records.append(dict(target=str(dest), previous=previous, relative=e['relative'], hash=digest))
            for rec in old.values():  # files the new version no longer has
                dest = Path(rec['target'])
                if edited(rec, dest):
                    kept += 1; continue
                remember(dest)
                if rec['previous']: h.backup_copy(Path(rec['previous']), dest)
                else: dest.unlink(missing_ok=True)
            installs.append((profile, dict(ins, files=records, mode=mode, prefix=prefix), [*records, *old.values()]))
        was = (data.get('github') or {}).get('tag', '') or data.get('version', '')
        tag_out = pick['tag'] if pick else (label or 'latest')
        updates = dict(installations=[i for _, i, _ in installs], version=tag_out, latest=latest, updated=h.time.strftime('%Y-%m-%d %H:%M:%S'))
        if repo and pick:
            updates['github'] = record(repo, pick, host)
            if data.get('github') or not data.get('source'):
                updates['source'] = repo_url(repo, host)
        if site is not None:
            updates['site'] = site
        new.update(**updates)
        retired = staged / 'retired'; retired.mkdir()
        swapped = []
        try:
            for name in ('content', 'archive.zip'):
                if (root / name).exists(): (root / name).rename(retired / name)
                swapped.append(name); (staged / name).rename(root / name)
            mm.save(root, new)
        except Exception:
            for name in reversed(swapped):
                if (root / name).exists(): (root / name).rename(staged / name)
                if (retired / name).exists(): (retired / name).rename(root / name)
            mm.save(root, data); raise
        for profile, _, touched in installs: mm.exclude_managed(h, profile, touched)
    except Exception as e:
        for dest, copy in reversed(journal):
            if copy.exists(): h.backup_copy(copy, dest)
            else: dest.unlink(missing_ok=True)
        for folder in recoveries: shutil.rmtree(folder, ignore_errors=True)
        if isinstance(e, PermissionError): raise ValueError('A mod file is in use. Close the game and launcher, then update again.')
        raise
    finally:
        shutil.rmtree(staged, ignore_errors=True)
    places = ', '.join(i['launcher'] for _, i, _ in installs)
    message = new['name'] + ': ' + (was + ' → ' if was and was != tag_out else '') + tag_out + (' in ' + places if places else ' in the hub')
    if kept: message += '. Kept %d file%s you edited' % (kept, '' if kept == 1 else 's')
    h.event('Updated ' + message)
    return 'Updated ' + message


def get_patch_notes(h, mod_id):
    """Return cached or freshly fetched Markdown patch notes for a mod's latest update."""
    with h.LOCK:
        root, data = mm.package(h, mod_id)
    latest = data.get('latest') or {}
    gh = data.get('github') or {}
    gh_host = gh.get('host') or 'github.com'
    repo = gh.get('repo') or data.get('detectedRepo') or latest.get('repo') or ''
    tag = latest.get('tag') or gh.get('tag') or ''
    cur_tag = latest.get('currentTag') or gh.get('tag') or data.get('version') or ''
    notes = str(latest.get('notes') or '').strip()
    published = str(latest.get('published') or '').strip()
    source_url = str(latest.get('sourceUrl') or data.get('source') or '').strip()
    url = ''
    is_html = False

    if repo:
        base_repo = repo_url(repo, gh_host)
        url = f'{base_repo}/releases' + (f'/tag/{mm.urllib.parse.quote(tag, safe="")}' if tag else '')
        if not notes:
            try:
                found = choices(repo, gh_host)
                pick = next((c for c in found if c['id'] == latest.get('id')), None) or next((c for c in found if tag and c['tag'] == tag), None) or (found[0] if found else None)
                if pick:
                    notes = str(pick.get('notes') or '').strip()
                    published = str(pick.get('published') or published).strip()
                    tag = tag or pick.get('tag', '')
                    url = f'{base_repo}/releases/tag/{mm.urllib.parse.quote(tag, safe="")}' if tag else url
                    if notes:
                        with h.LOCK:
                            try:
                                r2, d2 = mm.package(h, mod_id)
                                if isinstance(d2.get('latest'), dict):
                                    d2['latest']['notes'] = notes
                                    d2['latest']['published'] = published
                                    mm.save(r2, d2)
                            except ValueError:
                                pass
            except (ValueError, KeyError, OSError):
                pass
    elif source_url.startswith(site_browser.BASE.rsplit('/en/', 1)[0] + '/') and not notes:
        url = source_url
        try:
            det = site_browser.load_page(mm.fetch, source_url, 'detail', force=False)
            tabs = det.get('tabs') or []
            cl = next((t for t in tabs if re.search(r'change|log|patch|note|update', t.get('name', ''), re.I) and t.get('html')), None)
            if cl:
                notes = str(cl.get('html') or '').strip()
                is_html = True
        except (ValueError, KeyError, OSError):
            pass

    return dict(
        mod=mod_id,
        name=data.get('name', 'Mod'),
        currentTag=cur_tag,
        tag=tag,
        published=published,
        repo=repo,
        url=url or source_url,
        notes=notes,
        isHtml=is_html,
    )
