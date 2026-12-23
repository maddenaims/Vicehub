"""Check GitHub and Gitea/Forgejo releases for configured launchers and extract updated ZIPs over the launcher folder."""
from contextlib import contextmanager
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
_SPLIT_ZIP_RE = re.compile(r'^(?P<base>.+\.zip)\.(?P<part>\d{3})$', re.I)
_NON_WIN_TOKENS = ('linux', 'macos', 'darwin', 'osx', 'ps5', 'android', 'arm64', 'source', 'src', 'symbols', 'pdb', 'benchmark', 'virage')


def parse_release_url(raw):
    """Parse a GitHub or Gitea/gtahub repository or releases URL into (kind, host, owner, repo, tag)."""
    text = str(raw or '').strip().strip('"\'<>')
    if not text:
        return None
    if not re.match(r'^https?://', text, re.I):
        text = 'https://' + text
    parsed = urllib.parse.urlsplit(text)
    host = (parsed.netloc or '').strip().lower()
    if not host or '.' not in host:
        raise ValueError('Enter a valid GitHub or gtahub/Gitea repository URL.')
    parts = [urllib.parse.unquote(p) for p in parsed.path.strip('/').split('/') if p]
    if host == 'api.github.com' and len(parts) >= 3 and parts[0].lower() == 'repos':
        parts = parts[1:]
    if len(parts) < 2:
        raise ValueError('URL must include owner and repository (for example, github.com/owner/repo or .../releases).')
    owner, repo = parts[0], parts[1].removesuffix('.git')
    if not owner or not repo or owner in ('.', '..') or repo in ('.', '..'):
        raise ValueError('Invalid owner or repository name in URL.')
    tag = ''
    if len(parts) >= 5 and parts[2].lower() == 'releases' and parts[3].lower() == 'tag':
        tag = '/'.join(parts[4:])
    kind = 'github' if host in ('github.com', 'www.github.com', 'mobile.github.com', 'api.github.com') else 'gitea'
    return {
        'kind': kind,
        'host': 'github.com' if kind == 'github' else host,
        'scheme': parsed.scheme or 'https',
        'owner': owner,
        'repo': repo,
        'tag': tag,
    }


def setup_updates(hub, items):
    """Save update URLs and prerelease flags for autodetected launchers and clear their prompt flag."""
    if not isinstance(items, list):
        raise ValueError('Expected a list of launcher update entries.')
    validated = []
    for entry in items:
        if not isinstance(entry, dict):
            continue
        pid = str(entry.get('id') or '').strip()
        if not pid:
            continue
        skip = bool(entry.get('skip'))
        rel_url = '' if skip else str(entry.get('releaseUrl') or '').strip()
        if rel_url:
            parse_release_url(rel_url)
        validated.append((pid, skip, rel_url, bool(entry.get('includePrerelease', False))))
    configured_ids = []
    with hub.LOCK:
        for pid, skip, rel_url, include_pre in validated:
            p = next((x for x in hub.state['profiles'] if x['id'] == pid), None)
            if not p:
                continue
            p.pop('needsReleasePrompt', None)
            if not skip:
                if p.get('releaseUrl', '') != rel_url or bool(p.get('includePrerelease')) != include_pre:
                    p.pop('releaseStatus', None)
                p['releaseUrl'] = rel_url
                p['includePrerelease'] = include_pre
                if rel_url:
                    configured_ids.append(pid)
                    hub.event('Configured update link for ' + p['name'])
        hub.persist()
    return configured_ids


def toggle_prerelease(hub, profile_id, enabled):
    """Toggle includePrerelease for a launcher and immediately re-check its updates."""
    with hub.LOCK:
        p = next((x for x in hub.state['profiles'] if x['id'] == profile_id), None)
        if not p:
            raise ValueError('Launcher not found.')
        p['includePrerelease'] = bool(enabled)
        p.pop('releaseStatus', None)
        has_url = bool((p.get('releaseUrl') or '').strip())
        hub.persist()
    if has_url:
        check_all(hub, profile_id)


def _http_json(url, timeout=15):
    headers = {
        'User-Agent': USER_AGENT,
        'Accept': 'application/json',
    }
    try:
        import mod_manager
        headers.update(mod_manager.github_auth_headers(url))
    except Exception:
        pass
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(10 * 1024 * 1024)
        return json.loads(raw.decode('utf-8', errors='replace'))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise ValueError('Repository or releases not found (404). Check the release URL.')
        if e.code in (403, 429):
            raise ValueError('Rate limited by the release host. Add an optional GitHub token in Settings â†’ Hub & API or try again shortly.')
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


def _group_split_zips(assets):
    groups = {}
    for a in (assets or []):
        name = str(a.get('name') or '').strip()
        m = _SPLIT_ZIP_RE.match(name)
        if not m:
            continue
        base = m.group('base')
        part = int(m.group('part'))
        groups.setdefault(base.lower(), []).append((part, base, a))
    out = []
    for _, items in groups.items():
        items.sort(key=lambda x: x[0])
        if [p for p, _, _ in items] != list(range(1, len(items) + 1)):
            continue
        base_name = items[0][1]
        parts = [a for _, _, a in items]
        out.append({
            'name': base_name,
            'url': parts[0]['url'],
            'size': sum(int(p.get('size') or 0) for p in parts),
            'digest': '',
            'isZip': True,
            'isSplit': True,
            'parts': parts,
        })
    return out


def _is_lmb_profile(profile, repo_info=None):
    exe_name = Path(str((profile or {}).get('exe') or '')).name.lower()
    if exe_name in ('larp-launcher.exe', 'larp.exe', 'larpmorebetter.exe') or 'larp-launcher' in exe_name or 'larpmorebetter' in exe_name:
        return True
    pname = str((profile or {}).get('name') or '').lower()
    if 'larp more better' in pname or re.search(r'(^|[^a-z0-9])lmb([^a-z0-9]|$)', pname):
        return True
    repo = str((repo_info or {}).get('repo') or '').lower()
    if 'larp-more-better' in repo or 'larpmorebetter' in repo:
        return True
    return False


def _minor_pair(ver):
    m = re.match(r'^(\d+\.\d+)', _norm_ver(ver))
    return m.group(1) if m else ''


def _is_dropin_name(name):
    low = str(name or '').lower()
    return 'dropin' in low or 'drop-in' in low


def _pick_lmb_asset(zip_assets, installed_ver='', latest_tag='', preferred_name=''):
    """Select the best LMB update archive: matching drop-in first, then hotfix drop-in, then full/split ZIP."""
    zips = list(zip_assets or [])
    if not zips:
        return None, ''
    if preferred_name:
        for a in zips:
            if a['name'].lower() == preferred_name.lower():
                mode = 'dropin' if _is_dropin_name(a['name']) else ('full_split' if a.get('isSplit') else 'full')
                return a, mode

    inst = _norm_ver(installed_ver)
    lat = _norm_ver(latest_tag)

    def _ok_win(a):
        low = a['name'].lower()
        return not any(bad in low for bad in _NON_WIN_TOKENS)

    # 1. Targeted drop-in matching installed version: *-dropin-from-<installed>.zip
    if inst:
        pat = re.compile(r'drop-?in[-_.]from[-_.]v?' + re.escape(inst) + r'(?:[^a-z0-9]|$)', re.I)
        matches = [a for a in zips if not a.get('isSplit') and _ok_win(a) and pat.search(a['name'])]
        if matches:
            matches.sort(key=lambda a: (1 if 'larpmorebetter' in a['name'].lower() else 0, a.get('size') or 0), reverse=True)
            return matches[0], 'dropin'

    # 2. Hotfix drop-in (same minor version, generic *-dropin.zip without -from-)
    if inst and lat and _minor_pair(inst) and _minor_pair(inst) == _minor_pair(lat):
        hotfixes = [
            a for a in zips
            if not a.get('isSplit') and _ok_win(a) and _is_dropin_name(a['name'])
            and not re.search(r'drop-?in[-_.]from[-_.]', a['name'], re.I)
        ]
        if hotfixes:
            hotfixes.sort(key=lambda a: (1 if 'larpmorebetter' in a['name'].lower() else 0, a.get('size') or 0), reverse=True)
            return hotfixes[0], 'dropin'

    # 3. Full standalone .zip archive
    full_singles = [
        a for a in zips
        if not a.get('isSplit') and _ok_win(a) and not _is_dropin_name(a['name'])
        and 'patch' not in a['name'].lower() and 'diff' not in a['name'].lower()
    ]
    if full_singles:
        full_singles.sort(key=lambda a: (1 if 'larpmorebetter' in a['name'].lower() else 0, a.get('size') or 0), reverse=True)
        return full_singles[0], 'full'

    # 4. Full split-ZIP archive (.zip.001 .. .zip.00N)
    full_splits = [
        a for a in zips
        if a.get('isSplit') and _ok_win(a) and not _is_dropin_name(a['name'])
    ]
    if full_splits:
        full_splits.sort(key=lambda a: (1 if 'larpmorebetter' in a['name'].lower() else 0, a.get('size') or 0), reverse=True)
        return full_splits[0], 'full_split'

    return None, ''


def _pick_zip_asset(assets, preferred_name='', hints=()):
    zips = [a for a in assets if str(a.get('name') or '').lower().endswith('.zip')]
    if not zips:
        return None
    if preferred_name:
        for a in zips:
            if a['name'].lower() == preferred_name.lower():
                return a
    zips.sort(key=lambda a: (_score_zip_asset(a['name'], hints=hints), 0 if a.get('isSplit') else 1, a.get('size') or 0), reverse=True)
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
        if info['host'] == 'git.gtahub.st' and (owner.lower(),repo.lower()) == ('skuza','vodka'):
            # Virage and its source archive are separate tools in this release.
            zip_assets = [a for a in zip_assets if a['name'].lower() == 'vodka-win64.zip']
        existing_names = {a['name'].lower() for a in zip_assets}
        for sp in _group_split_zips(assets):
            if sp['name'].lower() not in existing_names:
                zip_assets.append(sp)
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
    """Return explicitly recorded version, or infer from .vicehub-release.json, LMB bin/version.json, or folder name."""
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
        lmb_ver = folder / 'bin' / 'version.json'
        if lmb_ver.is_file():
            try:
                vdata = json.loads(lmb_ver.read_text(encoding='utf-8-sig'))
                if isinstance(vdata, dict):
                    for k in ('version', 'tag', 'tag_name', 'release'):
                        val = str(vdata.get(k) or '').strip()
                        if val:
                            return val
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
        if _is_lmb_profile(profile, info):
            best_zip, update_mode = _pick_lmb_asset(latest['zipAssets'], installed_ver=installed, latest_tag=latest['tag'])
        else:
            best_zip = _pick_zip_asset(latest['zipAssets'], hints=hints) or latest['defaultZip']
            update_mode = ('full_split' if best_zip.get('isSplit') else 'full') if best_zip else ''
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
            'updateMode': update_mode,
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


@contextmanager
def open_archive(req, timeout):
    try:
        response = urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.URLError as exc:
        if (getattr(exc.reason, 'winerror', None) != 10049 or
                not req.full_url.startswith('https://git.gtahub.st/skuza/vodka/releases/download/')):
            raise
        # Use Windows curl for this public archive only. Keep HTTPS verification enabled.
        curl = Path(os.environ['SystemRoot']) / 'System32' / 'curl.exe'
        with tempfile.TemporaryDirectory() as folder:
            archive = Path(folder) / 'vodka.zip'
            try:
                subprocess.run([str(curl), '-q', '--ipv4', '--fail', '--location',
                                '--proto', '=https', '--max-time', '180', '--silent',
                                '--max-filesize', str(MAX_ZIP_BYTES), '--user-agent', USER_AGENT,
                                '--output', str(archive), req.full_url],
                               check=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            except (OSError, subprocess.CalledProcessError) as retry:
                raise ValueError('VODKA download failed (WinError 10049). IPv4 retry failed. '
                                 'Try downloading vodka-win64.zip from git.gtahub.st in your browser.') from retry
            with archive.open('rb') as stream:
                yield stream
        return
    with response as stream:
        yield stream


def _download_asset_to_zip(asset, dest_zip):
    """Download a single ZIP or concatenate split .zip.001..00N parts into dest_zip."""
    parts = list(asset.get('parts') or []) if asset.get('isSplit') else [asset]
    if not parts:
        raise ValueError('Release archive has no downloadable parts.')
    total = 0
    with Path(dest_zip).open('wb') as out:
        for part in parts:
            req = urllib.request.Request(part['url'], headers={'User-Agent': USER_AGENT})
            h = hashlib.sha256()
            with open_archive(req, timeout=120) as resp:
                while True:
                    chunk = resp.read(1024 * 256)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > MAX_ZIP_BYTES:
                        raise ValueError('Release ZIP exceeds the 2 GB safety limit.')
                    h.update(chunk)
                    out.write(chunk)
            digest_spec = str(part.get('digest') or '')
            if digest_spec.startswith('sha256:'):
                expected = digest_spec.split(':', 1)[1].strip().lower()
                if expected and h.hexdigest().lower() != expected:
                    raise ValueError(f"Downloaded archive ({part.get('name', 'part')}) failed SHA-256 verification.")


_CONFIG_EXTS = {'.toml', '.ini', '.json', '.cfg', '.xml', '.yaml', '.yml'}
MAX_ROLLBACKS_PER_LAUNCHER = 3


def _should_preserve_lmb_path(rel, dest):
    """Preserve user config (lmb.toml), saves (data/), and mods (mods/) when updating LMB."""
    rel_low = rel.replace('\\', '/').lstrip('/').lower()
    if rel_low == 'lmb.toml' and dest.exists():
        return True
    if (rel_low.startswith('data/') or rel_low.startswith('mods/')) and dest.exists():
        return True
    return False


def _rollbacks_dir(hub, profile_id=''):
    base = hub.DATA / 'launcher-rollbacks'
    return (base / profile_id) if profile_id else base


def _preview_cache_path(hub, profile_id, tag, asset_name):
    safe = re.sub(r'[^A-Za-z0-9._-]+', '_', f'{profile_id}-{tag}-{asset_name}')[:110]
    staging = hub.DATA / 'staging'
    staging.mkdir(parents=True, exist_ok=True)
    return staging / f'preview-{safe}.zip'


def _resolve_update_target(hub, profile_id, asset_name='', check_running=False):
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
    info = parse_release_url(url) or {}
    is_lmb = _is_lmb_profile(prof_copy, info)
    if check_running:
        check_exes = [exe]
        if is_lmb:
            check_exes.extend([target_dir / 'bin' / 'larp.exe', target_dir / 'bin' / 'larp-znver5.exe'])
        for running_candidate in check_exes:
            if _is_exe_running(running_candidate):
                raise ValueError(f'{running_candidate.name} is currently running. Close the launcher/game first, then click Update.')

    releases = fetch_releases(url, include_prerelease=bool(prof_copy.get('includePrerelease')))
    if not releases:
        raise ValueError('No releases found at the configured link.')
    latest = releases[0]
    installed_ver = infer_installed_version(prof_copy)
    hints = _extract_hints(info.get('repo'), prof_copy.get('name'), exe.stem)
    if is_lmb:
        asset, update_mode = _pick_lmb_asset(
            latest['zipAssets'],
            installed_ver=installed_ver,
            latest_tag=latest['tag'],
            preferred_name=asset_name,
        )
    else:
        asset = _pick_zip_asset(latest['zipAssets'], preferred_name=asset_name, hints=hints)
        update_mode = ('full_split' if asset.get('isSplit') else 'full') if asset else ''
    if not asset:
        raise ValueError(
            f"Release {latest['tag']} has no .zip asset to extract. Check the patch notes for manual update instructions."
        )
    return prof_copy, url, exe, target_dir, is_lmb, latest, installed_ver, asset, update_mode


def _inspect_update_zip(zf, exe, target_dir, is_lmb, update_mode, asset_name):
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
    has_expected = any(r == exe_lower or r.endswith('/' + exe_lower) for r in rel_names)
    if not has_expected and is_lmb and update_mode == 'dropin':
        lmb_dropin_markers = ('bin/larp.exe', 'bin/larp-znver5.exe', 'bin/version.json', 'larp.exe', 'larp-znver5.exe')
        has_expected = any(r in lmb_dropin_markers or r.endswith('/larp.exe') or r.endswith('/larp-znver5.exe') for r in rel_names)
    if not has_expected:
        raise ValueError(
            f"Selected ZIP ({asset_name}) does not contain {exe.name}. Open Patch notes and choose the main launcher ZIP."
        )

    overwrite, add, preserve, plan_entries = [], [], [], []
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
        is_cfg = Path(rel).suffix.lower() in _CONFIG_EXTS
        if is_lmb and _should_preserve_lmb_path(rel, dest):
            preserve.append({'rel': rel, 'reason': 'Protected user config/saves/mods'})
            continue
        if dest.exists() and dest.is_file():
            try:
                old_size = dest.stat().st_size
            except OSError:
                old_size = 0
            overwrite.append({'rel': rel, 'size': i.file_size, 'existingSize': old_size, 'isConfig': is_cfg})
            plan_entries.append((i, rel, dest, True))
        else:
            add.append({'rel': rel, 'size': i.file_size, 'isConfig': is_cfg})
            plan_entries.append((i, rel, dest, False))
    return overwrite, add, preserve, plan_entries


def preview_update(hub, profile_id, asset_name=''):
    """Download (or reuse cached) release ZIP and return changelog + file-level diff preview."""
    prof_copy, url, exe, target_dir, is_lmb, latest, installed_ver, asset, update_mode = _resolve_update_target(
        hub, profile_id, asset_name=asset_name, check_running=False
    )
    cache_zip = _preview_cache_path(hub, profile_id, latest['tag'], asset['name'])
    if not (cache_zip.is_file() and zipfile.is_zipfile(cache_zip)):
        tmp = cache_zip.with_suffix('.tmp-' + uuid.uuid4().hex[:6])
        try:
            _download_asset_to_zip(asset, tmp)
            tmp.replace(cache_zip)
        finally:
            tmp.unlink(missing_ok=True)

    with zipfile.ZipFile(cache_zip, 'r') as zf:
        overwrite, add, preserve, _ = _inspect_update_zip(zf, exe, target_dir, is_lmb, update_mode, asset['name'])

    return {
        'ok': True,
        'profile': prof_copy['name'],
        'installedVersion': installed_ver,
        'tag': latest['tag'],
        'latestName': latest['name'],
        'publishedAt': latest['publishedAt'],
        'htmlUrl': latest['htmlUrl'],
        'body': latest['body'][:12000],
        'asset': asset['name'],
        'assetSize': asset.get('size') or 0,
        'updateMode': update_mode,
        'summary': {
            'overwrite': len(overwrite),
            'add': len(add),
            'preserve': len(preserve),
            'configsTouched': sum(1 for x in overwrite if x['isConfig']),
        },
        'files': {
            'overwrite': overwrite[:300],
            'add': add[:300],
            'preserve': preserve[:200],
        },
        'truncated': len(overwrite) > 300 or len(add) > 300,
    }


def _create_rollback_snapshot(hub, prof_copy, target_dir, from_ver, to_ver, overwrite_rels, add_rels):
    snap_id = time.strftime('%Y%m%d-%H%M%S') + '-' + uuid.uuid4().hex[:6]
    snap_dir = _rollbacks_dir(hub, prof_copy['id']) / snap_id
    snap_dir.mkdir(parents=True, exist_ok=True)
    zip_path = snap_dir / 'files.zip'
    saved = []
    total_bytes = 0
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED, compresslevel=4) as zf:
        for rel in overwrite_rels:
            src = (target_dir / rel).resolve()
            if src.is_file() and src.is_relative_to(target_dir):
                try:
                    total_bytes += src.stat().st_size
                    zf.write(src, rel)
                    saved.append(rel)
                except OSError:
                    pass
    manifest = {
        'id': snap_id,
        'profileId': prof_copy['id'],
        'profileName': prof_copy['name'],
        'fromVersion': from_ver or 'previous',
        'toVersion': to_ver,
        'createdAt': time.strftime('%Y-%m-%d %H:%M:%S'),
        'overwritten': saved,
        'added': list(add_rels),
        'totalBytes': total_bytes,
        'zipBytes': zip_path.stat().st_size if zip_path.is_file() else 0,
    }
    (snap_dir / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    # Prune old snapshots beyond MAX_ROLLBACKS_PER_LAUNCHER
    parent = _rollbacks_dir(hub, prof_copy['id'])
    snaps = sorted([d for d in parent.iterdir() if d.is_dir() and (d / 'manifest.json').is_file()], key=lambda d: d.name, reverse=True)
    for old in snaps[MAX_ROLLBACKS_PER_LAUNCHER:]:
        shutil.rmtree(old, ignore_errors=True)
    return manifest


def list_rollbacks(hub, profile_id=''):
    base = _rollbacks_dir(hub)
    if not base.is_dir():
        return [] if profile_id else {}
    def read_profile(pid):
        pdir = base / pid
        if not pdir.is_dir():
            return []
        out = []
        for d in sorted(pdir.iterdir(), key=lambda x: x.name, reverse=True):
            mf = d / 'manifest.json'
            if not mf.is_file():
                continue
            try:
                m = json.loads(mf.read_text(encoding='utf-8'))
                out.append({
                    'id': m.get('id', d.name),
                    'profileId': pid,
                    'profileName': m.get('profileName', ''),
                    'fromVersion': m.get('fromVersion', 'previous'),
                    'toVersion': m.get('toVersion', ''),
                    'createdAt': m.get('createdAt', ''),
                    'fileCount': len(m.get('overwritten') or []),
                    'addedCount': len(m.get('added') or []),
                    'zipBytes': m.get('zipBytes', 0),
                })
            except Exception:
                pass
        return out
    if profile_id:
        return read_profile(profile_id)
    return {p['id']: read_profile(p['id']) for p in hub.state.get('profiles', [])}


def rollback_update(hub, profile_id, snapshot_id=''):
    with hub.LOCK:
        p = next((x for x in hub.state['profiles'] if x['id'] == profile_id), None)
        if not p:
            raise ValueError('Launcher not found.')
        prof_copy = dict(p)
    exe = Path(prof_copy['exe'])
    target_dir = exe.parent.resolve()
    if target_dir == target_dir.parent or target_dir == hub.HOME or target_dir.is_relative_to(hub.DATA):
        raise ValueError('Refusing to modify a drive root or Vicehub directory.')
    check_exes = [exe]
    if _is_lmb_profile(prof_copy):
        check_exes.extend([target_dir / 'bin' / 'larp.exe', target_dir / 'bin' / 'larp-znver5.exe'])
    for running_candidate in check_exes:
        if _is_exe_running(running_candidate):
            raise ValueError(f'{running_candidate.name} is currently running. Close the launcher/game first before rolling back.')

    snaps = list_rollbacks(hub, profile_id)
    if not snaps:
        raise ValueError(f"No rollback snapshot available for {prof_copy['name']}.")
    chosen = next((s for s in snaps if s['id'] == snapshot_id), None) if snapshot_id else snaps[0]
    if not chosen:
        raise ValueError('Rollback snapshot not found.')
    snap_dir = _rollbacks_dir(hub, profile_id) / chosen['id']
    manifest = json.loads((snap_dir / 'manifest.json').read_text(encoding='utf-8'))
    zip_path = snap_dir / 'files.zip'
    if not zip_path.is_file():
        raise ValueError('Rollback archive is missing.')

    restored = 0
    removed = 0
    with zipfile.ZipFile(zip_path, 'r') as zf:
        for i in zf.infolist():
            if i.is_dir():
                continue
            rel = i.filename.replace('\\', '/').lstrip('/')
            dest = (target_dir / rel).resolve()
            if not dest.is_relative_to(target_dir):
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            part = dest.with_name(dest.name + '.vhrb-' + uuid.uuid4().hex[:6])
            try:
                with zf.open(i, 'r') as src, part.open('wb') as dst:
                    shutil.copyfileobj(src, dst, 1024 * 256)
                part.replace(dest)
                restored += 1
            finally:
                part.unlink(missing_ok=True)

    for rel in manifest.get('added') or []:
        low = str(rel).replace('\\', '/').lstrip('/').lower()
        if low == 'lmb.toml' or low.startswith('data/') or low.startswith('mods/'):
            continue
        dest = (target_dir / rel).resolve()
        if dest.is_file() and dest.is_relative_to(target_dir):
            try:
                dest.unlink()
                removed += 1
            except OSError:
                pass

    from_ver = manifest.get('fromVersion') or ''
    if from_ver and from_ver != 'previous':
        meta = {
            'tag': from_ver,
            'rolledBackFrom': manifest.get('toVersion', ''),
            'updatedAt': time.strftime('%Y-%m-%d %H:%M:%S'),
        }
        (target_dir / '.vicehub-release.json').write_text(json.dumps(meta, indent=2), encoding='utf-8')

    with hub.LOCK:
        p = next((x for x in hub.state['profiles'] if x['id'] == profile_id), None)
        if p:
            if from_ver and from_ver != 'previous':
                p['installedVersion'] = from_ver
            rs = p.get('releaseStatus')
            if isinstance(rs, dict):
                rs['installedVersion'] = from_ver
                if rs.get('latestTag') and from_ver:
                    rs['hasUpdate'] = not versions_match(from_ver, rs['latestTag'])
            hub.event(f"{p['name']}: rolled back to {from_ver or 'previous version'} ({restored} files restored, {removed} removed)")
            hub.persist()

    return {
        'ok': True,
        'profile': prof_copy['name'],
        'fromVersion': from_ver,
        'toVersion': manifest.get('toVersion', ''),
        'restored': restored,
        'removed': removed,
    }


def apply_update(hub, profile_id, asset_name=''):
    """Download the latest release ZIP (or LMB drop-in / split archive), snapshot overwritten files for rollback, and extract."""
    prof_copy, url, exe, target_dir, is_lmb, latest, installed_ver, asset, update_mode = _resolve_update_target(
        hub, profile_id, asset_name=asset_name, check_running=True
    )
    lmb_toml_path = target_dir / 'lmb.toml'
    lmb_toml_backup = lmb_toml_path.read_bytes() if (is_lmb and lmb_toml_path.is_file()) else None

    cache_zip = _preview_cache_path(hub, profile_id, latest['tag'], asset['name'])
    used_cache = cache_zip.is_file() and zipfile.is_zipfile(cache_zip)
    if used_cache:
        tmp = cache_zip
    else:
        fd, tmp_path = tempfile.mkstemp(suffix='.zip', prefix='launcher-upd-', dir=hub.DATA / 'staging')
        os.close(fd)
        tmp = Path(tmp_path)

    extracted = 0
    rollback_meta = None
    try:
        if not used_cache:
            _download_asset_to_zip(asset, tmp)

        with zipfile.ZipFile(tmp, 'r') as zf:
            overwrite, add, _preserve, plan_entries = _inspect_update_zip(zf, exe, target_dir, is_lmb, update_mode, asset['name'])
            if overwrite or add:
                rollback_meta = _create_rollback_snapshot(
                    hub, prof_copy, target_dir, installed_ver, latest['tag'],
                    [x['rel'] for x in overwrite],
                    [x['rel'] for x in add],
                )
            for i, _rel, dest, _existed in plan_entries:
                dest.parent.mkdir(parents=True, exist_ok=True)
                part = dest.with_name(dest.name + '.vhupd-' + uuid.uuid4().hex[:6])
                try:
                    with zf.open(i, 'r') as src, part.open('wb') as dst:
                        shutil.copyfileobj(src, dst, 1024 * 256)
                    part.replace(dest)
                    extracted += 1
                finally:
                    part.unlink(missing_ok=True)

        if lmb_toml_backup is not None and not lmb_toml_path.is_file():
            lmb_toml_path.write_bytes(lmb_toml_backup)

        meta = {
            'tag': latest['tag'],
            'asset': asset['name'],
            'updateMode': update_mode,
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
                    'updateMode': update_mode,
                    'hasUpdate': False,
                    'versionKnown': True,
                    'error': '',
                }
                mode_note = ' via drop-in' if update_mode == 'dropin' else (' via split archive' if update_mode == 'full_split' else '')
                hub.event(f"{p['name']}: updated to {latest['tag']}{mode_note} ({extracted} files extracted; rollback snapshot saved)")
                hub.persist()

        return {
            'ok': True,
            'tag': latest['tag'],
            'asset': asset['name'],
            'updateMode': update_mode,
            'extracted': extracted,
            'profile': prof_copy['name'],
            'rollbackId': rollback_meta['id'] if rollback_meta else '',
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
