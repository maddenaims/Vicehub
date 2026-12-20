"""Mods from GitHub: add a release file, check for newer releases, and update installed copies.

A package added here keeps a `github` record (repository, file and version). Updating
replaces the package in place, so each launcher keeps its backups of the original files.
"""
import hashlib, json, re, shutil, time, urllib.error, uuid, zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

import mod_manager as mm

API = 'https://api.github.com/repos/'
FILES = ('.zip', '.asi')  # release files the hub can install
CONFIG = {'.ini', '.json', '.toml', '.xml', '.cfg', '.txt'}  # edited copies of these survive an update
NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9._-]{1,100}$')


# ---------------------------------------------------------------- reading GitHub
def parse(raw):
    """(owner/repo, tag or '', file name or '') from a GitHub link or owner/repo."""
    text = (raw or '').strip()
    text = re.sub(r'^(https?://)?(www\.)?github\.com/', '', text, flags=re.I)
    parts = [mm.urllib.parse.unquote(p) for p in text.split('#')[0].split('?')[0].strip('/').split('/')]
    repo = '/'.join(parts[:2]).removesuffix('.git')
    if '://' in text or not NAME.match(repo) or repo.endswith(('/.', '/..')):
        raise ValueError('Paste a GitHub link such as https://github.com/owner/mod.')
    tag = name = ''
    if parts[2:4] == ['releases', 'download'] and len(parts) >= 6: tag, name = '/'.join(parts[4:-1]), parts[-1]
    elif parts[2:4] == ['releases', 'tag'] and len(parts) >= 5: tag = '/'.join(parts[4:])
    return repo, tag, name


def api(path):
    try:
        return json.loads(mm.fetch(API + path, 8 * 1024 * 1024))
    except urllib.error.HTTPError as e:
        if e.code == 404: raise ValueError('GitHub repository not found. It may be private, renamed or deleted.')
        if e.code in (403, 429): raise ValueError('GitHub is limiting requests from this PC. Try again in about an hour.')
        raise ValueError('GitHub answered with error %d. Try again later.' % e.code)
    except OSError as e:
        raise ValueError('GitHub could not be reached: ' + str(getattr(e, 'reason', e)))


def choices(repo):
    """Installable files, newest release first. Repositories without any offer their current source instead."""
    out = []
    releases = [r for r in api(repo + '/releases?per_page=30') if not r.get('draft')]
    for r in sorted(releases, key=lambda r: r.get('published_at') or '', reverse=True):
        for a in r.get('assets') or []:
            if a['name'].lower().endswith(FILES) and a.get('state', 'uploaded') == 'uploaded':
                out.append(dict(kind='release', id='asset-%d' % a['id'], tag=r['tag_name'], file=a['name'], bytes=a.get('size') or 0, published=r.get('published_at') or '',
                                prerelease=bool(r.get('prerelease')), url=a['browser_download_url'], digest=a.get('digest') or ''))
    if not out:
        branch = api(repo)['default_branch']
        commit = api(repo + '/commits/' + mm.urllib.parse.quote(branch, safe=''))
        sha = commit['sha']
        out.append(dict(kind='source', id='commit-' + sha, tag=sha[:7], file='Source code (%s)' % branch, bytes=0, published=commit['commit']['committer']['date'],
                        prerelease=False, url='https://codeload.github.com/%s/zip/%s' % (repo, sha), digest=''))
    return out


def info(raw):
    repo, tag, name = parse(raw)
    found = choices(repo)
    pick = next((c for c in found if (not tag or c['tag'] == tag) and (not name or c['file'] == name)), None) if tag else None
    pick = pick or next((c for c in found if not c['prerelease']), found[0])
    return dict(repo=repo, name=repo.split('/')[1], url='https://github.com/' + repo, choices=found, selected=pick['id'])


def record(repo, c):
    return {'repo': repo, **{k: c[k] for k in ('kind', 'id', 'tag', 'file', 'published', 'prerelease')}}


# ---------------------------------------------------------------- checking
def pattern(name):
    """File name without its version, so Mod-v1.2.zip matches Mod-v1.3.zip."""
    return re.sub(r'v?\d+(?:[._-]\d+)*', '#', name.lower())


def newest(current, found):
    """(choice or None, note). The newest file matching the one already in the hub."""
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
    result = dict(checked=datetime.now(timezone.utc).isoformat(timespec='seconds'), available=False, tag='', id='', note=note)
    if pick:
        # Same version with a new ID means the author replaced the file.
        result.update(tag=pick['tag'], id=pick['id'], available=pick['id'] != current['id'] and pick['published'] >= current['published'])
    return result


def check(h, only=None):
    """Look up every GitHub mod. Network calls run without the hub lock. Returns {package id: newest choice}."""
    with h.LOCK: mods = [(m['id'], m['github']) for m in mm.listing(h) if m.get('github') and (not only or m['id'] == only)]
    cache, picks = {}, {}
    for pid, gh in mods:
        try:
            if gh['repo'] not in cache: cache[gh['repo']] = choices(gh['repo'])
            latest = status(gh, cache[gh['repo']])
            if latest['available']: picks[pid] = next(c for c in cache[gh['repo']] if c['id'] == latest['id'])
        except (ValueError, KeyError, OSError) as e:
            latest = dict(checked=datetime.now(timezone.utc).isoformat(timespec='seconds'), available=False, tag='', id='', note='Check failed: ' + str(e))
        with h.LOCK:
            try: root, data = mm.package(h, pid)
            except ValueError: continue  # deleted meanwhile
            if data.get('github', {}).get('id') == gh['id']: data['latest'] = latest; mm.save(root, data)
    return picks


# ---------------------------------------------------------------- downloading
def get(h, c):
    """Download one choice as a ZIP in the library folder. The caller deletes it."""
    path = mm.download(c['url'], mm.library(h), zip_only=not c['file'].lower().endswith('.asi'))
    try:
        if c['digest'].startswith('sha256:'):
            digest = hashlib.sha256()
            with path.open('rb') as f:
                for chunk in iter(lambda: f.read(1024 * 1024), b''): digest.update(chunk)
            if digest.hexdigest() != c['digest'][7:].lower(): raise ValueError('The download does not match the file on GitHub. Try again.')
        if c['file'].lower().endswith('.asi'):  # a bare plugin: keep it as a one-file ZIP like every other package
            packed = path.with_name(path.name + '.packed')
            try:
                with zipfile.ZipFile(packed, 'w', zipfile.ZIP_DEFLATED) as z: z.write(path, mm.safe_name(c['file']))
                packed.replace(path)
            finally: packed.unlink(missing_ok=True)
        return path
    except Exception:
        path.unlink(missing_ok=True); raise


def find_choice(raw, cid):
    """(repository, chosen file, its update status)."""
    repo = parse(raw)[0]
    found = choices(repo)
    pick = next((c for c in found if c['id'] == cid), None)
    if not pick: raise ValueError('That file is no longer on GitHub. Search the repository again.')
    return repo, pick, status(record(repo, pick), found)


def add(h, args):
    """Add a GitHub file as a new mod, or with `mod` switch an existing mod to it. Returns (messages, mod id)."""
    repo, pick, latest = find_choice(args.get('url'), args.get('choice'))
    path = get(h, pick)
    try:
        with h.LOCK:
            if args.get('mod'):
                message = apply(h, args['mod'], path, repo, pick, latest)
                h.persist(); return [message], args['mod']
            data = mm.import_zip(h, path, args.get('name') or repo.split('/')[1], 'https://github.com/' + repo)
            root, data = mm.package(h, data['id'])
            data.update(github=record(repo, pick), latest=latest); mm.save(root, data); h.persist()
            return ['Added ' + data['name'] + ' ' + pick['tag'] + '. Choose a launcher to install it.'], data['id']
    finally: path.unlink(missing_ok=True)


def update(h, args):
    """Update one mod, or every mod with a newer release. One failure does not stop the others."""
    picks = check(h, args.get('mod'))
    messages = []
    for pid, pick in picks.items():
        path = None
        try:
            with h.LOCK: _, data = mm.package(h, pid)
            path = get(h, pick)
            with h.LOCK: messages.append(apply(h, pid, path, data['github']['repo'], pick, status(record(data['github']['repo'], pick), [pick]))); h.persist()
        except (ValueError, OSError, zipfile.BadZipFile) as e:
            if args.get('mod'): raise ValueError(str(e))
            messages.append(data['name'] + ' was not updated: ' + str(e))
        finally:
            if path: path.unlink(missing_ok=True)
    return messages or ['No newer version was found.']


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


def apply(h, pid, zip_path, repo, pick, latest):
    """Swap package `pid` to a downloaded version and update every launcher that has it.
    Nothing is changed unless every launcher can be updated; a failure part-way is undone."""
    root, data = mm.package(h, pid)
    staged = root / ('update-' + uuid.uuid4().hex); staged.mkdir()
    journal, recoveries, kept = [], [], 0
    try:
        new = dict(data, **mm.unpack(zip_path, staged))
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
        was = (data.get('github') or {}).get('tag', '')
        new.update(installations=[i for _, i, _ in installs], github=record(repo, pick), source='https://github.com/' + repo if data.get('github') or not data.get('source') else data['source'],
                   latest=latest, updated=h.time.strftime('%Y-%m-%d %H:%M:%S'))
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
    message = new['name'] + ': ' + (was + ' → ' if was and was != pick['tag'] else '') + pick['tag'] + (' in ' + places if places else ' in the hub')
    if kept: message += '. Kept %d file%s you edited' % (kept, '' if kept == 1 else 's')
    h.event('Updated ' + message)
    return 'Updated ' + message
