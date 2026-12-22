"""Vicehub's own updates: look for a newer version tag on GitHub, then hand over to its installer.

The new version is downloaded into data/app-update. Its install.ps1 waits for Vicehub to close,
replaces the app files, and opens Vicehub again. If anything fails it restores the old files.
"""
import json, os, re, shutil, subprocess, threading, time, uuid, zipfile
from pathlib import Path

import clips
import mod_manager as mm

REPO = 'maddenaims/Vicehub'
HOME = Path(__file__).resolve().parent
VERSION = re.compile(r'^v?(\d{1,4})\.(\d{1,4})\.(\d{1,4})$')
NEEDED = ('VERSION', 'install.ps1', 'server.py', 'index.html', 'Desktop.cs', 'Build Desktop.ps1')
CHECK_EVERY = 6 * 3600
MAX_DOWNLOAD = 100 * 1024 * 1024
_lock = threading.Lock()


def number(text):
    m = VERSION.match((text or '').strip())
    return tuple(map(int, m.groups())) if m else None


def current():
    try: text = (HOME / 'VERSION').read_text(encoding='utf-8').strip()
    except OSError: return '0.0.0'
    return text if number(text) else '0.0.0'


def _read(path):
    try: data = json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError, ValueError): return {}
    return data if isinstance(data, dict) else {}


def latest():
    """Newest version tag, e.g. '1.2.0'. Tags that are not plain versions (betas) are ignored."""
    tags = json.loads(mm.fetch('https://api.github.com/repos/' + REPO + '/tags?per_page=100'))
    # The published v2.7.0 tag points to the 2.6.3 archive.
    versions = [number(t.get('name')) for t in tags if t.get('name') != 'v2.7.0']
    return '.'.join(map(str, max(v for v in versions if v))) if any(versions) else ''


def blocked():
    """Why this copy cannot update itself, or ''."""
    if (HOME / '.git').exists(): return 'This is a development copy. Update it with git.'
    has_py = (HOME / 'python-path.txt').is_file() or (HOME / 'python' / 'python.exe').is_file()
    if os.name != 'nt' or not has_py: return 'This copy was not set up by the installer. Run Install.cmd from a new download instead.'
    return ''


def view(h, force=False):
    saved_file = h.DATA / 'app-update.json'
    saved, error = _read(saved_file), ''
    if force or time.time() - saved.get('checked', 0) > CHECK_EVERY:
        try:
            saved = dict(checked=time.time(), latest=latest())
            saved_file.write_text(json.dumps(saved), encoding='utf-8')
        except (OSError, ValueError) as e: error = 'Could not check for a Vicehub update: ' + str(e)
    newer = number(saved.get('latest'))
    return dict(version=current(), latest=saved.get('latest', ''), available=bool(newer and newer > number(current())), blocked=blocked(), error=error,
                result=_read(h.DATA / 'app-update-result.json'), changes='https://github.com/' + REPO + '/blob/main/CHANGELOG.md')


def dismiss(h): (h.DATA / 'app-update-result.json').unlink(missing_ok=True)


def extract(path, folder, version):
    """Unpack GitHub's ZIP of a version and return the folder holding install.ps1."""
    with zipfile.ZipFile(path) as z:
        files = [i for i in z.infolist() if not i.is_dir()]
        if len(files) > 5000 or sum(i.file_size for i in files) > 4 * MAX_DOWNLOAD: raise ValueError('The update is unexpectedly large.')
        for i in files:
            parts = mm.safe_name(i.filename).split('/')[1:]  # GitHub wraps everything in <repo>-<version>/
            if not parts: continue
            target = folder.joinpath(*parts); target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(i) as src, target.open('wb') as out: shutil.copyfileobj(src, out)
    missing = [n for n in NEEDED if not (folder / n).is_file()]
    if missing: raise ValueError('The update is incomplete: ' + ', '.join(missing) + ' is missing.')
    packaged = number((folder / 'VERSION').read_text(encoding='utf-8'))
    if not packaged or packaged != number(version):
        found = '.'.join(map(str, packaged)) if packaged else 'an invalid version'
        raise ValueError(f'Expected ViceHub {version}, but the download contains {found}. Nothing was installed. Check for updates again later.')


def install(h):
    """Download the newest version and start its installer, which waits for this app to close."""
    if blocked(): raise ValueError(blocked())
    if any(j['state'] == 'running' for j in list(clips.JOBS.values())): raise ValueError('A clip is still being saved. Wait for it to finish, then update.')
    if not _lock.acquire(blocking=False): raise ValueError('An update is already being prepared.')
    try:
        info = view(h, force=True)
        if info['error']: raise ValueError(info['error'])
        if not info['available']: raise ValueError('Vicehub is already up to date.')
        root = h.DATA / 'app-update'; shutil.rmtree(root, ignore_errors=True)
        folder = root / uuid.uuid4().hex; folder.mkdir(parents=True)
        path = mm.download('https://codeload.github.com/%s/zip/refs/tags/v%s' % (REPO, info['latest']), root, MAX_DOWNLOAD)
        try: extract(path, folder, info['latest'])
        finally: path.unlink(missing_ok=True)
        dismiss(h)
        shell = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
        subprocess.Popen([str(shell), '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(folder / 'install.ps1'), '-InstallDir', str(HOME), '-Update', '-WaitFor', str(os.getpid())],
                         cwd=str(root), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
        h.event('Updating Vicehub ' + info['version'] + ' to ' + info['latest'])
        return info['latest']
    finally: _lock.release()


def clean_up(h):
    """Delete the downloaded installer once it has finished."""
    def work():
        for _ in range(10):
            time.sleep(3)
            if not (h.DATA / 'app-update').exists(): return
            if (h.DATA / 'app-update-result.json').exists(): shutil.rmtree(h.DATA / 'app-update', ignore_errors=True)
    threading.Thread(target=work, daemon=True).start()
