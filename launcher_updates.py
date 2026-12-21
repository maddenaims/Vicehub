"""Check GitHub and Gitea/Forgejo releases for configured launchers and extract updated ZIPs over the launcher folder."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile
from pathlib import Path

USER_AGENT = 'Vicehub-LauncherUpdater/1.0'
MAX_ZIP_BYTES = 2 * 1024 * 1024 * 1024  # 2 GB
VER_RE = re.compile(r'v?(\d+\.\d+(?:\.\d+)*(?:[-._a-zA-Z0-9]*)?)')


def parse_release_url(raw):
    """Parse a GitHub or Gitea/Forgejo repository/release URL into (kind, host, owner, repo, tag)."""
    text = str(raw or '').strip()
    if not text:
        return None
    if not re.match(r'^https?://', text, re.I):
        text = 'https://' + text
    parsed = urllib.parse.urlsplit(text)
    host = (parsed.netloc or '').strip().lower()
    if not host or '.' not in host:
        raise ValueError('Enter a valid GitHub or Gitea/gtahub repository URL.')
    parts = [urllib.parse.unquote(p) for p in parsed.path.strip('/').split('/') if p]
    if len(parts) < 2:
        raise ValueError('URL must include owner and repository (for example, /owner/repo).')
    owner, repo = parts[0], parts[1].removesuffix('.git')
    if not owner or not repo or owner in ('.', '..') or repo in ('.', '..'):
        raise ValueError('Invalid owner or repository name in URL.')
    tag = ''
    if len(parts) >= 4 and parts[2].lower() == 'releases' and parts[3].lower() == 'tag' and len(parts) >= 5:
        tag = '/'.join(parts[4:])
    kind = 'github' if host in ('github.com', 'www.github.com') else 'gitea'
    return {
        'kind': kind,
        'host': 'github.com' if kind == 'github' else host,
        'scheme': parsed.scheme or 'https',
        'owner': owner,
        'repo': repo,
        'tag': tag,
    }


def _http_json(url, timeout=15):
    req = urllib.request.Request(
        url,
        headers={
            'User-Agent': USER_AGENT,
            'Accept': 'application/json',
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(10 * 1024 * 1024)
        return json.loads(raw.decode('utf-8', errors='replace'))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise ValueError('Repository or releases not found (404). Check the release URL.')
        if e.code in (403, 429):
            raise ValueError('Rate limited by the release host. Try again shortly.')
        raise ValueError(f'Release host returned HTTP {e.code}.')
    except OSError as e:
        raise ValueError(f'Could not reach release host: {getattr(e, "reason", e)}')


def _extract_hints(*values):
    stop = {'launcher', 'runner', 'client', 'app', 'win', 'win64', 'x64', 'exe', 'bin', 'gta', 'the'}
    hints = []
    for val in values:
        for tok in re.split(r'[^a-z0-9]+', str(val or '').lower()):
            if len(tok) >= 3 and tok not in stop and tok not in hints:
                hints.append(tok)
    return hints


def _score_zip_asset(name, hints=()):
    low = name.lower()
    if not low.endswith('.zip'):
        return -1000
    score = 10
    hint_list = [h.lower() for h in (hints or ()) if h]
    if any(h in low for h in hint_list):
        score += 60
    for bad in ('linux', 'macos', 'darwin', 'osx', 'ps5', 'android', 'arm64', 'source', 'src', 'symbols', 'pdb'):
        if bad in low and bad not in hint_list:
            score -= 50
    for sidecar in ('benchmark', 'virage', 'sdk', 'docs', 'debug'):
        if sidecar in low and sidecar not in hint_list:
            score -= 40
    if 'win' in low or 'windows' in low:
        score += 15
    if any(a in low for a in ('win64', 'x64', 'amd64', 'x86_64')):
        score += 15
    if 'portable' in low or 'release' in low:
        score += 10
    return score


def _pick_zip_asset(assets, preferred_name='', hints=()):
    zips = [a for a in assets if str(a.get('name') or '').lower().endswith('.zip')]
    if not zips:
        return None
    if preferred_name:
        for a in zips:
            if a['name'].lower() == preferred_name.lower():
                return a
    zips.sort(key=lambda a: (_score_zip_asset(a['name'], hints=hints), a.get('size') or 0), reverse=True)
    return zips[0]


def fetch_releases(raw_url, include_prerelease=False):
    """Fetch normalized releases list (newest first) from GitHub or Gitea/Forgejo."""
    info = parse_release_url(raw_url)
    if not info:
        raise ValueError('No release URL configured for this launcher.')
    owner = urllib.parse.quote(info['owner'], safe='')
    repo = urllib.parse.quote(info['repo'], safe='')
    if info['kind'] == 'github':
        api_url = urllib.parse.urlunparse(('https', 'api.github.com', f'/repos/{owner}/{repo}/releases', '', 'per_page=15', ''))
    else:
        api_url = urllib.parse.urlunparse((info['scheme'], info['host'], f'/api/v1/repos/{owner}/{repo}/releases', '', 'limit=15', ''))

    rows = _http_json(api_url)
    if not isinstance(rows, list):
        rows = []

    out = []
    for r in rows:
        if not isinstance(r, dict) or r.get('draft'):
            continue
        is_pre = bool(r.get('prerelease'))
        if is_pre and not include_prerelease:
            continue
        tag = str(r.get('tag_name') or '').strip()
        if not tag:
            continue
        raw_assets = r.get('assets') if isinstance(r.get('assets'), list) else []
        assets = []
        for a in raw_assets:
            if not isinstance(a, dict):
                continue
            aname = str(a.get('name') or '').strip()
            aurl = str(a.get('browser_download_url') or '').strip()
            if not aname or not aurl:
                continue
            assets.append({
                'name': aname,
                'url': aurl,
                'size': int(a.get('size') or 0),
                'digest': str(a.get('digest') or ''),
                'isZip': aname.lower().endswith('.zip'),
            })
        zip_assets = [a for a in assets if a['isZip']]
        best_zip = _pick_zip_asset(zip_assets, hints=_extract_hints(info['repo']))
        out.append({
            'tag': tag,
            'name': str(r.get('name') or tag).strip(),
            'body': str(r.get('body') or '').strip(),
            'publishedAt': str(r.get('published_at') or r.get('created_at') or ''),
            'prerelease': is_pre,
            'htmlUrl': str(r.get('html_url') or ''),
            'assets': assets,
            'zipAssets': zip_assets,
            'defaultZip': best_zip,
        })

    # If user didn't enable prereleases and there are only prereleases, fall back to showing them.
    if not out and not include_prerelease and rows:
        return fetch_releases(raw_url, include_prerelease=True)

    out.sort(key=lambda r: r.get('publishedAt') or '', reverse=True)
    return out


def infer_installed_version(profile):
    """Return explicitly recorded version, or infer from .vicehub-release.json or launcher folder name."""
    explicit = str(profile.get('installedVersion') or '').strip()
    if explicit:
        return explicit
    exe_str = str(profile.get('exe') or '').strip()
    if exe_str:
        folder = Path(exe_str).parent
        meta_file = folder / '.vicehub-release.json'
        if meta_file.is_file():
            try:
                meta = json.loads(meta_file.read_text(encoding='utf-8'))
                if meta.get('tag'):
                    return str(meta['tag']).strip()
            except Exception:
                pass
        m = VER_RE.search(folder.name)
        if m:
            return m.group(1)
    return ''


def _norm_ver(v):
    return re.sub(r'^v(?=\d)', '', str(v or '').strip(), flags=re.I).lower()


def versions_match(installed, latest):
    a, b = _norm_ver(installed), _norm_ver(latest)
    if not a or not b:
        return False
    return a == b


def check_profile(profile):
    """Fetch latest release for a single profile and return its releaseStatus dict."""
    url = str(profile.get('releaseUrl') or '').strip()
    if not url:
        return None
    include_pre = bool(profile.get('includePrerelease'))
    installed = infer_installed_version(profile)
    checked_at = time.strftime('%Y-%m-%d %H:%M:%S')
    try:
        releases = fetch_releases(url, include_prerelease=include_pre)
        if not releases:
            return {
                'checkedAt': checked_at,
                'installedVersion': installed,
                'hasUpdate': False,
                'error': 'No published releases found at this link.',
            }
        latest = releases[0]
        info = parse_release_url(url) or {}
        exe_stem = Path(profile['exe']).stem if profile.get('exe') else ''
        hints = _extract_hints(info.get('repo'), profile.get('name'), exe_stem)
        best_zip = _pick_zip_asset(latest['zipAssets'], hints=hints) or latest['defaultZip']
        has_update = not versions_match(installed, latest['tag']) if installed else True
        return {
            'checkedAt': checked_at,
            'installedVersion': installed,
            'latestTag': latest['tag'],
            'latestName': latest['name'],
            'publishedAt': latest['publishedAt'],
            'prerelease': latest['prerelease'],
            'htmlUrl': latest['htmlUrl'],
            'body': latest['body'][:12000],
            'zipAssets': latest['zipAssets'],
            'defaultZip': best_zip,
            'hasUpdate': has_update,
            'versionKnown': bool(installed),
            'error': '',
        }
    except Exception as e:
        return {
            'checkedAt': checked_at,
            'installedVersion': installed,
            'hasUpdate': False,
            'error': str(e),
        }


def check_all(hub, profile_id=''):
    """Check one or all profiles that have releaseUrl configured. Runs network calls outside LOCK."""
    with hub.LOCK:
        targets = [
            dict(p)
            for p in hub.state['profiles']
            if p.get('releaseUrl') and (not profile_id or p['id'] == profile_id)
        ]
    results = {}
    for prof in targets:
        results[prof['id']] = check_profile(prof)
    with hub.LOCK:
        for p in hub.state['profiles']:
            if p['id'] in results and results[p['id']] is not None:
                p['releaseStatus'] = results[p['id']]
        hub.persist()
    return results


def mark_current(hub, profile_id, tag=''):
    with hub.LOCK:
        p = next((x for x in hub.state['profiles'] if x['id'] == profile_id), None)
        if not p:
            raise ValueError('Launcher not found.')
        st = p.get('releaseStatus') or {}
        chosen = str(tag or st.get('latestTag') or '').strip()
        if not chosen:
            raise ValueError('No release version available to mark as current.')
        p['installedVersion'] = chosen
        if isinstance(st, dict) and st.get('latestTag'):
            st['installedVersion'] = chosen
            st['versionKnown'] = True
            st['hasUpdate'] = not versions_match(chosen, st['latestTag'])
            p['releaseStatus'] = st
        hub.event(f"{p['name']}: marked installed version as {chosen}")
        hub.persist()
        return p['releaseStatus']


def _is_exe_running(exe_path):
    if os.name != 'nt':
        return False
    target = Path(exe_path).name.lower()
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
        for line in (res.stdout or '').splitlines():
            parts = line.split(',')
            if parts and parts[0].strip().strip('"').lower() == target:
                return True
    except Exception:
        pass
    return False


def _detect_strip_prefix(infos, exe_name):
    """If the ZIP wraps everything in a single top-level folder (e.g. vodka-0.9.0/vodka.exe), return that prefix."""
    file_paths = [i.filename.replace('\\', '/').lstrip('/') for i in infos if not i.is_dir()]
    if not file_paths:
        return ''
    top_parts = {p.split('/', 1)[0] for p in file_paths if '/' in p}
    root_files = [p for p in file_paths if '/' not in p]
    if not root_files and len(top_parts) == 1:
        prefix = next(iter(top_parts)) + '/'
        return prefix
    return ''


def _sha256_file(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def apply_update(hub, profile_id, asset_name=''):
    """Download the latest release ZIP and extract it over the launcher's folder."""
    with hub.LOCK:
        p = next((x for x in hub.state['profiles'] if x['id'] == profile_id), None)
        if not p:
            raise ValueError('Launcher not found.')
        prof_copy = dict(p)

    url = str(prof_copy.get('releaseUrl') or '').strip()
    if not url:
        raise ValueError('Set a GitHub or Gitea/gtahub release link in Launcher settings first.')
    exe = Path(prof_copy['exe'])
    if not exe.is_file():
        raise ValueError(f"Launcher executable not found: {exe}")
    target_dir = exe.parent.resolve()
    if target_dir == target_dir.parent or target_dir == hub.HOME or target_dir.is_relative_to(hub.DATA):
        raise ValueError('Refusing to extract into a drive root or Vicehub directory.')
    if _is_exe_running(exe):
        raise ValueError(f'{exe.name} is currently running. Close the launcher/game first, then click Update.')

    releases = fetch_releases(url, include_prerelease=bool(prof_copy.get('includePrerelease')))
    if not releases:
        raise ValueError('No releases found at the configured link.')
    latest = releases[0]
    info = parse_release_url(url) or {}
    hints = _extract_hints(info.get('repo'), prof_copy.get('name'), exe.stem)
    asset = _pick_zip_asset(latest['zipAssets'], preferred_name=asset_name, hints=hints)
    if not asset:
        raise ValueError(
            f"Release {latest['tag']} has no .zip asset to extract. Check the patch notes for manual update instructions."
        )

    fd, tmp_path = tempfile.mkstemp(suffix='.zip', prefix='launcher-upd-', dir=hub.DATA / 'staging')
    os.close(fd)
    tmp = Path(tmp_path)
    extracted = 0
    try:
        req = urllib.request.Request(asset['url'], headers={'User-Agent': USER_AGENT})
        with urllib.request.urlopen(req, timeout=120) as resp, tmp.open('wb') as out:
            total = 0
            while True:
                chunk = resp.read(1024 * 256)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_ZIP_BYTES:
                    raise ValueError('Release ZIP exceeds the 2 GB safety limit.')
                out.write(chunk)

        digest_spec = str(asset.get('digest') or '')
        if digest_spec.startswith('sha256:'):
            expected = digest_spec.split(':', 1)[1].strip().lower()
            actual = _sha256_file(tmp).lower()
            if expected and actual != expected:
                raise ValueError('Downloaded ZIP failed SHA-256 verification.')

        with zipfile.ZipFile(tmp, 'r') as zf:
            infos = zf.infolist()
            if not infos:
                raise ValueError('Release ZIP is empty.')
            if zf.testzip():
                raise ValueError('Release ZIP is corrupted.')
            for i in infos:
                norm = i.filename.replace('\\', '/')
                if norm.startswith('/') or ':' in norm or '..' in norm.split('/') or ((i.external_attr >> 16) & 0o170000) == 0o120000:
                    raise ValueError('Release ZIP contains an unsafe path or symlink.')

            prefix = _detect_strip_prefix(infos, exe.name)
            exe_lower = exe.name.lower()
            rel_names = []
            for i in infos:
                if i.is_dir():
                    continue
                rel = i.filename.replace('\\', '/').lstrip('/')
                if prefix and rel.startswith(prefix):
                    rel = rel[len(prefix):]
                if rel:
                    rel_names.append(rel.lower())
            if not any(r == exe_lower or r.endswith('/' + exe_lower) for r in rel_names):
                raise ValueError(
                    f"Selected ZIP ({asset['name']}) does not contain {exe.name}. Open Patch notes and choose the main launcher ZIP."
                )
            for i in infos:
                if i.is_dir():
                    continue
                rel = i.filename.replace('\\', '/').lstrip('/')
                if prefix and rel.startswith(prefix):
                    rel = rel[len(prefix):]
                if not rel:
                    continue
                dest = (target_dir / rel).resolve()
                if not dest.is_relative_to(target_dir):
                    raise ValueError('Release ZIP attempted to write outside the launcher folder.')
                dest.parent.mkdir(parents=True, exist_ok=True)
                part = dest.with_name(dest.name + '.vhupd-' + uuid.uuid4().hex[:6])
                try:
                    with zf.open(i, 'r') as src, part.open('wb') as dst:
                        shutil.copyfileobj(src, dst, 1024 * 256)
                    part.replace(dest)
                    extracted += 1
                finally:
                    part.unlink(missing_ok=True)

        meta = {
            'tag': latest['tag'],
            'asset': asset['name'],
            'updatedAt': time.strftime('%Y-%m-%d %H:%M:%S'),
            'releaseUrl': url,
        }
        (target_dir / '.vicehub-release.json').write_text(json.dumps(meta, indent=2), encoding='utf-8')

        with hub.LOCK:
            p = next((x for x in hub.state['profiles'] if x['id'] == profile_id), None)
            if p:
                p['installedVersion'] = latest['tag']
                p['releaseStatus'] = {
                    'checkedAt': time.strftime('%Y-%m-%d %H:%M:%S'),
                    'installedVersion': latest['tag'],
                    'latestTag': latest['tag'],
                    'latestName': latest['name'],
                    'publishedAt': latest['publishedAt'],
                    'prerelease': latest['prerelease'],
                    'htmlUrl': latest['htmlUrl'],
                    'body': latest['body'][:12000],
                    'zipAssets': latest['zipAssets'],
                    'defaultZip': asset,
                    'hasUpdate': False,
                    'versionKnown': True,
                    'error': '',
                }
                hub.event(f"{p['name']}: updated to {latest['tag']} ({extracted} files extracted)")
                hub.persist()

        return {
            'ok': True,
            'tag': latest['tag'],
            'asset': asset['name'],
            'extracted': extracted,
            'profile': prof_copy['name'],
        }
    finally:
        tmp.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Launcher Options Menu: Shader Cache Clear, Log Clear, Quick Folder Open
# ---------------------------------------------------------------------------

def _roaming():
    raw = os.environ.get('APPDATA') or ''
    return Path(raw) if raw else Path.home() / 'AppData' / 'Roaming'


def _local():
    raw = os.environ.get('LOCALAPPDATA') or ''
    return Path(raw) if raw else Path.home() / 'AppData' / 'Local'


def _safe_dir_list(candidates, hub):
    out = []
    seen = set()
    for c in candidates:
        if not c:
            continue
        try:
            p = Path(c)
            if not p.is_absolute() or not p.is_dir():
                continue
            if any(a.exists() and (a.is_symlink() or a.is_junction()) for a in [p, *p.parents]):
                continue
            rp = p.resolve()
            if rp == rp.parent or rp == hub.HOME or rp.is_relative_to(hub.DATA):
                continue
            key = os.path.normcase(str(rp))
            if key not in seen:
                seen.add(key)
                out.append(rp)
        except OSError:
            pass
    return out


def shader_cache_dirs(hub, profile):
    """Discover shader/pipeline cache folders belonging to this launcher."""
    exe_str = str(profile.get('exe') or '').strip()
    if not exe_str:
        return []
    exe = Path(exe_str)
    root = exe.parent
    name = exe.name.lower()
    cands = [
        root / 'cache',
        root / 'shader_cache',
        root / 'shaders_cache',
        root / 'pipeline_cache',
        root / 'data' / '7952987A' / 'cache',
        root / 'data' / 'cache',
    ]
    if name == 'vodka-launcher.exe' or 'vodka' in name:
        app = _roaming() / 'app.skuza.vodka'
        cfg = app / 'launcher-config.json'
        if cfg.is_file():
            try:
                data = json.loads(cfg.read_text(encoding='utf-8-sig'))
                paths = data.get('paths') if isinstance(data, dict) else None
                if isinstance(paths, dict) and paths.get('cacheDir'):
                    cands.insert(0, Path(paths['cacheDir']))
            except Exception:
                pass
        cands.extend([app / 'cache', app / 'data' / '7952987A' / 'cache'])
    elif name == 'larp-launcher.exe' or 'larp' in name:
        cands.extend([_local() / 'larp' / 'cache', _local() / 'larp' / 'shader_cache'])
    elif name == 'victory-suspect-launcher.exe' or 'victory' in name:
        cands.extend([_local() / 'VIctorySuspect' / 'cache', _local() / 'VIctorySuspect' / 'data' / '7952987A' / 'cache'])
    elif name == 'americaslauncher.exe' or 'americas' in name:
        cands.extend([_local() / 'AmericasLauncher' / 'cache'])
    return _safe_dir_list(cands, hub)


def log_dirs(hub, profile):
    """Discover log folders belonging to this launcher."""
    exe_str = str(profile.get('exe') or '').strip()
    if not exe_str:
        return []
    exe = Path(exe_str)
    root = exe.parent
    name = exe.name.lower()
    cands = [root / 'logs', root / 'log']
    if name == 'vodka-launcher.exe' or 'vodka' in name:
        cands.append(_roaming() / 'app.skuza.vodka' / 'logs')
    elif name == 'larp-launcher.exe' or 'larp' in name:
        cands.append(_local() / 'larp' / 'logs')
    elif name == 'victory-suspect-launcher.exe' or 'victory' in name:
        cands.append(_local() / 'VIctorySuspect' / 'logs')
    elif name == 'americaslauncher.exe' or 'americas' in name:
        cands.append(_local() / 'AmericasLauncher' / 'logs')
    return _safe_dir_list(cands, hub)


def clear_shader_cache(hub, profile_id):
    with hub.LOCK:
        p = next((x for x in hub.state['profiles'] if x['id'] == profile_id), None)
        if not p:
            raise ValueError('Launcher not found.')
        prof = dict(p)

    if prof.get('exe') and _is_exe_running(prof['exe']):
        raise ValueError(f"{Path(prof['exe']).name} is running. Close the game/launcher first before clearing shader cache.")

    dirs = shader_cache_dirs(hub, prof)
    if not dirs:
        return {'ok': True, 'files': 0, 'bytes': 0, 'dirs': [], 'message': f"No shader cache folder found for {prof['name']}."}

    removed_files = 0
    freed_bytes = 0
    for d in dirs:
        for child in list(d.iterdir()):
            try:
                if child.is_symlink() or child.is_junction():
                    continue
                if child.is_file():
                    freed_bytes += child.stat().st_size
                    child.unlink()
                    removed_files += 1
                elif child.is_dir():
                    for f in child.rglob('*'):
                        if f.is_file() and not f.is_symlink():
                            freed_bytes += f.stat().st_size
                            removed_files += 1
                    shutil.rmtree(child)
            except OSError:
                pass

    mb = freed_bytes / (1024 * 1024)
    msg = (
        f"Cleared {removed_files} shader cache file{'s' if removed_files != 1 else ''} ({mb:.1f} MB) for {prof['name']}."
        if removed_files
        else f"Shader cache for {prof['name']} is already empty."
    )
    with hub.LOCK:
        hub.event(msg)
        hub.persist()
    return {'ok': True, 'files': removed_files, 'bytes': freed_bytes, 'dirs': [str(d) for d in dirs], 'message': msg}


def clear_logs(hub, profile_id):
    with hub.LOCK:
        p = next((x for x in hub.state['profiles'] if x['id'] == profile_id), None)
        if not p:
            raise ValueError('Launcher not found.')
        prof = dict(p)

    dirs = log_dirs(hub, prof)
    if not dirs:
        return {'ok': True, 'files': 0, 'bytes': 0, 'message': f"No log folder found for {prof['name']}."}

    removed_files = 0
    freed_bytes = 0
    for d in dirs:
        for f in list(d.glob('*.log*')) + list(d.glob('*.txt')):
            if not f.is_file() or f.is_symlink():
                continue
            try:
                freed_bytes += f.stat().st_size
                f.unlink()
                removed_files += 1
            except OSError:
                pass

    mb = freed_bytes / (1024 * 1024)
    msg = (
        f"Cleared {removed_files} log file{'s' if removed_files != 1 else ''} ({mb:.2f} MB) for {prof['name']}."
        if removed_files
        else f"No log files to clear for {prof['name']}."
    )
    with hub.LOCK:
        hub.event(msg)
        hub.persist()
    return {'ok': True, 'files': removed_files, 'bytes': freed_bytes, 'message': msg}


def open_launcher_folder(hub, profile_id, kind='root'):
    if os.name != 'nt':
        raise ValueError('Opening folders is only supported on Windows.')
    with hub.LOCK:
        p = next((x for x in hub.state['profiles'] if x['id'] == profile_id), None)
        if not p:
            raise ValueError('Launcher not found.')
        prof = dict(p)

    if kind == 'root':
        target = Path(prof['exe']).parent
    elif kind == 'mods':
        if not prof.get('mods'):
            raise ValueError('No mods folder is configured for this launcher.')
        target = Path(prof['mods'])
    elif kind == 'saves':
        if not prof.get('saves'):
            raise ValueError('No saves folder is configured for this launcher.')
        target = Path(prof['saves'])
    elif kind == 'cache':
        dirs = shader_cache_dirs(hub, prof)
        if not dirs:
            raise ValueError('No shader cache folder was found for this launcher yet.')
        target = dirs[0]
    else:
        raise ValueError('Unknown folder kind.')

    if not target.is_dir():
        raise ValueError(f'Folder does not exist: {target}')
    os.startfile(str(target))
    return {'ok': True, 'path': str(target)}
