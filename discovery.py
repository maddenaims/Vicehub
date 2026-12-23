"""Find supported launchers on this PC, and each one's save, mod and settings locations.

Can optionally create missing save and mod folders for detected launchers so
fresh installations work right away. Every path can be changed in the hub under
Launchers > Settings.
"""
import json, os, re, time
from pathlib import Path

TITLE = '7952987A'  # data folder name the supported launchers use for the game
CONFIG_TYPES = {'.ini', '.json', '.toml', '.xml'}
SKIP = {
    'windows', '$recycle.bin', 'system volume information', 'node_modules', '__pycache__',
    'windowsapps', 'data', 'mods', 'programdata', 'perflogs', 'recovery', 'msocache',
    'config.msi', 'intel', 'amd', 'nvidia', 'onedrivetemp', 'appdata', 'program files',
    'program files (x86)', 'users', 'boot', 'efi', 'system32', 'syswow64', '.git', 'venv', '.venv',
}
MAX_DEPTH = 4
TIME_LIMIT = 20  # seconds
_EXE_ASCII = re.compile(rb'[A-Za-z]:\\[^\x00-\x1f"*<>?|]{1,260}\.exe', re.I)
_EXE_UTF16 = re.compile(rb'(?:[A-Za-z]\x00:\x00\\\x00(?:[^\x00-\x1f"*<>?|]\x00){1,260}\.\x00e\x00x\x00e\x00)', re.I)


def _env(name, fallback):
    return Path(os.environ.get(name) or Path.home() / 'AppData' / fallback)

def roaming(): return _env('APPDATA', 'Roaming')
def local(): return _env('LOCALAPPDATA', 'Local')


def _json(path):
    try: data = json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError, ValueError): return {}
    return data if isinstance(data, dict) else {}


def _safe_mkdir(path):
    """Create `path` if it is a safe absolute directory without symlink/junction ancestors."""
    if not path or not path.is_absolute() or path == path.parent:
        return False
    try:
        for ancestor in [path, *path.parents]:
            if ancestor.exists() and (ancestor.is_symlink() or ancestor.is_junction()):
                return False
        path.mkdir(parents=True, exist_ok=True)
        return path.is_dir()
    except OSError:
        return False


def _vodka(root):
    app = roaming() / 'app.skuza.vodka'
    config = app / 'launcher-config.json'
    paths = _json(config).get('paths')
    raw = paths.get('dataDir') if isinstance(paths, dict) else None
    data = (Path(raw) if raw else app / 'data') / TITLE
    return data / 'saves', root / 'mods', [config, data / 'settings.ini', root / 'bindings.ini']

def _larp(root):
    data = root / 'data' / TITLE
    names = ('lmb.toml', 'options.ini', 'env.ini', 'controls.ini', 'bindings.ini')
    return data / 'saves', root / 'mods', [root / n for n in names] + [data / 'settings.ini', data / 'storage/settings/settings.xml']

def _victory(root):
    app = local() / 'VIctorySuspect'
    data = app / 'data' / TITLE
    return data / 'saves', app / 'mods', [root / 'default-settings.ini', app / 'launcher/config.json', data / 'settings.ini']

# Launcher file name (lower case): (display name, layout)
def _amer(root):
    data = root / 'data' / TITLE
    return data / 'saves', root / 'mods', [data / 'settings.ini', data / 'storage/settings/settings.xml']


KNOWN = {
    'amerlauncher.exe': ('AMER', _amer),
    'vodka-launcher.exe': ('VODKA', _vodka),
    'larp-launcher.exe': ('Larp More Better', _larp),
    'victory-suspect-launcher.exe': ('Victory Suspect', _victory),
}

_GTAHUB_HOST = '.'.join(('git', 'gtahub', 'st'))
KNOWN_RELEASES = {
    'amerlauncher.exe': 'https://github.com/MorizBrasco/amer',
    'vodka-launcher.exe': 'https://' + _GTAHUB_HOST + '/skuza/vodka/releases',
    'vodka.exe': 'https://' + _GTAHUB_HOST + '/skuza/vodka/releases',
    'larp-launcher.exe': 'https://' + _GTAHUB_HOST + '/larp-more-better/larp-more-better',
    'larp.exe': 'https://' + _GTAHUB_HOST + '/larp-more-better/larp-more-better',
    'larpmorebetter.exe': 'https://' + _GTAHUB_HOST + '/larp-more-better/larp-more-better',
}


def known_release_url(exe):
    """Return the built-in release repository URL for a recognized launcher executable, or ''."""
    if not exe:
        return ''
    name = Path(exe).name.lower()
    if name in KNOWN_RELEASES:
        return KNOWN_RELEASES[name]
    if 'vodka' in name:
        return KNOWN_RELEASES['vodka-launcher.exe']
    if 'larpmorebetter' in name or 'larp-launcher' in name:
        return KNOWN_RELEASES['larp-launcher.exe']
    return ''


def locate(exe, mods='', create_missing=False):
    """{'saves','mods','settingsFiles'} for a launcher.

    When `create_missing` is False, saves and mods are '' unless the folder exists.
    When `create_missing` is True, expected saves and mods folders are created if missing.
    """
    exe = Path(exe)
    root = exe.parent
    known = KNOWN.get(exe.name.lower())
    if known: saves, found, configs = known[1](root)
    else:
        saves, found = root / 'saves', root / 'mods'
        try: configs = sorted(f for f in root.iterdir() if f.suffix.lower() in CONFIG_TYPES)
        except OSError: configs = []
    if create_missing:
        if saves and not saves.is_dir(): _safe_mkdir(saves)
        if found and not found.is_dir(): _safe_mkdir(found)
    configs += [root / 'ReShade.ini', root / 'ReShadePreset.ini', root / 'RTXMFG-Universal.json', root / 'bin/ReShade.ini', root / 'bin/ReShadePreset.ini']
    mod_root = Path(mods) if mods else found
    if mod_root: configs += sorted((mod_root / 'Kerosene').glob('*.ini'))
    return {'saves': str(saves) if saves and saves.is_dir() else '', 'mods': str(found) if found and found.is_dir() else '',
            'settingsFiles': list(dict.fromkeys(str(f) for f in configs if f.is_file()))}


def complete(profile, create_missing=True):
    """Fill in blank folders (creating them if missing), settings files, and known release URLs.

    Never replaces a path or URL already set (or explicitly cleared by the user).
    """
    if not profile.get('exe') or not Path(profile['exe']).is_absolute(): return
    found = locate(profile['exe'], profile.get('mods', ''), create_missing=create_missing)
    for key in ('saves', 'mods'):
        if not profile.get(key): profile[key] = found[key]
    profile['settingsFiles'] = list(dict.fromkeys([*(profile.get('settingsFiles') or []), *found['settingsFiles']]))
    if (Path(profile['exe']).name.lower() in ('vodka.exe','vodka-launcher.exe')
            and ('github.com/skuza-oss/vodka' in str(profile.get('releaseUrl','')).lower()
                 or str(profile.get('releaseUrl','')).lower().rstrip('/') == KNOWN_RELEASES['vodka.exe'].removesuffix('/releases'))):
        profile['releaseUrl'] = KNOWN_RELEASES['vodka.exe']
        profile.pop('releaseStatus', None)
    if not profile.get('releaseUrl') and not profile.get('releaseUrlCleared'):
        rel = known_release_url(profile['exe'])
        if rel:
            profile['releaseUrl'] = rel


def _valid_launcher(candidate):
    try:
        p = Path(str(candidate).strip().strip('"'))
        return p if p.is_absolute() and p.name.lower() in KNOWN and p.is_file() else None
    except OSError:
        return None


def _parse_lnk_targets(lnk_path):
    """Extract candidate .exe paths embedded in a Windows .lnk shortcut file."""
    try:
        raw = Path(lnk_path).read_bytes()
    except OSError:
        return []
    hits = []
    for m in _EXE_ASCII.findall(raw):
        try: hits.append(m.decode('utf-8', 'ignore'))
        except Exception: pass
    for m in _EXE_UTF16.findall(raw):
        try: hits.append(m.decode('utf-16-le', 'ignore'))
        except Exception: pass
    return hits


def from_shortcuts(shortcut_roots=None):
    """Find known launchers referenced by Desktop or Start Menu .lnk shortcuts."""
    if shortcut_roots is None:
        home = Path.home()
        roots = [
            home / 'Desktop',
            roaming() / 'Microsoft/Windows/Start Menu/Programs',
        ]
        if os.environ.get('PUBLIC'):
            roots.append(Path(os.environ['PUBLIC']) / 'Desktop')
        if os.environ.get('ProgramData'):
            roots.append(Path(os.environ['ProgramData']) / 'Microsoft/Windows/Start Menu/Programs')
        shortcut_roots = [r for r in roots if r.is_dir()]
    found = {}
    for top in shortcut_roots:
        try:
            for lnk in Path(top).rglob('*.lnk'):
                for raw in _parse_lnk_targets(lnk):
                    p = _valid_launcher(raw)
                    if p:
                        found.setdefault(os.path.normcase(str(p.resolve())), p)
        except OSError:
            continue
    return list(found.values())


def from_registry():
    """Find known launchers from Windows launch history (AppCompat/MuiCache) and Uninstall keys."""
    if os.name != 'nt':
        return []
    try:
        import winreg
    except ImportError:
        return []
    found = {}

    def consider(raw):
        if not raw: return
        text = str(raw).strip()
        if ',' in text and not Path(text).exists():
            text = text.split(',', 1)[0].strip()
        text = text.strip('"')
        p = _valid_launcher(text)
        if p:
            found.setdefault(os.path.normcase(str(p.resolve())), p)

    # 1. Compatibility Assistant & MuiCache record exact paths of recently run EXEs.
    value_keys = [
        (winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Compatibility Assistant\Store'),
        (winreg.HKEY_CURRENT_USER, r'Software\Classes\Local Settings\Software\Microsoft\Windows\Shell\MuiCache'),
    ]
    for hive, subkey in value_keys:
        try:
            with winreg.OpenKey(hive, subkey) as key:
                count = winreg.QueryInfoKey(key)[1]
                for i in range(count):
                    try:
                        name = winreg.EnumValue(key, i)[0]
                    except OSError:
                        continue
                    for suffix in ('.FriendlyAppName', '.ApplicationCompany'):
                        if name.endswith(suffix):
                            name = name[:-len(suffix)]
                    consider(name)
        except OSError:
            continue

    # 2. Uninstall entries (DisplayIcon / InstallLocation).
    uninstall_keys = [
        (winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Uninstall'),
        (winreg.HKEY_LOCAL_MACHINE, r'Software\Microsoft\Windows\CurrentVersion\Uninstall'),
        (winreg.HKEY_LOCAL_MACHINE, r'Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall'),
    ]
    for hive, subkey in uninstall_keys:
        try:
            with winreg.OpenKey(hive, subkey) as key:
                subcount = winreg.QueryInfoKey(key)[0]
                for i in range(subcount):
                    try:
                        child_name = winreg.EnumKey(key, i)
                        with winreg.OpenKey(key, child_name) as child:
                            for val_name in ('DisplayIcon', 'InstallLocation'):
                                try:
                                    val = winreg.QueryValueEx(child, val_name)[0]
                                except OSError:
                                    continue
                                if val_name == 'DisplayIcon':
                                    consider(val)
                                elif val:
                                    loc = Path(str(val).strip().strip('"'))
                                    if loc.is_dir():
                                        for exe_name in KNOWN:
                                            consider(loc / exe_name)
                    except OSError:
                        continue
        except OSError:
            continue

    return list(found.values())


def default_folders(hub_home):
    """Usual places for portable launchers: beside the hub, user folders, Games, and top-level drive folders."""
    home = Path.home()
    folders = [home / 'Downloads', home / 'Desktop', home / 'Documents', home / 'Games', local() / 'Programs']
    beside = Path(hub_home).parent
    if beside != beside.parent and beside not in (home, local(), roaming()): folders.insert(0, beside)
    if os.name == 'nt':
        drives = os.listdrives()
        folders += [Path(d) / 'Games' for d in drives]
        for d in drives:
            drive = Path(d)
            try:
                for child in sorted(drive.iterdir()):
                    if child.name.lower() in SKIP or child.name.startswith('.'):
                        continue
                    try:
                        if child.is_dir() and not child.is_symlink() and not child.is_junction():
                            folders.append(child)
                    except OSError:
                        continue
            except OSError:
                continue
    return [f for f in dict.fromkeys(folders) if f.is_dir()]


def scan(folders, limit=TIME_LIMIT):
    """Launcher executables with a known name under `folders`, at most MAX_DEPTH levels down."""
    found, stop = {}, time.monotonic() + limit
    for top in folders:
        top = Path(top)
        for base, dirs, names in os.walk(top):
            if time.monotonic() > stop: return list(found.values())
            here = Path(base)
            deep = len(here.relative_to(top).parts) >= MAX_DEPTH
            dirs[:] = [] if deep else [d for d in dirs if d.lower() not in SKIP and not d.startswith('.') and not (here / d).is_symlink() and not (here / d).is_junction()]
            for n in names:
                if n.lower() in KNOWN: found.setdefault(os.path.normcase(str((here / n).resolve())), here / n)
    return list(found.values())


def discover(hub_home, folder=None, limit=TIME_LIMIT):
    """Find known launchers. If `folder` is given, scan only that folder; otherwise check
    Windows launch history, shortcuts, usual locations, and top-level drive folders."""
    if folder:
        return scan([Path(folder)], limit=limit)
    found = {}
    for p in [*from_registry(), *from_shortcuts(), *scan(default_folders(hub_home), limit=limit)]:
        try:
            key = os.path.normcase(str(Path(p).resolve()))
        except OSError:
            continue
        found.setdefault(key, Path(p))
    return list(found.values())


def display_name(exe, taken):
    """The launcher's name, with its folder or a number added when that name is already used."""
    base = KNOWN[Path(exe).name.lower()][0]
    options = [base, base + ' · ' + Path(exe).parent.name[:40]]
    for name in options:
        if name not in taken: return name
    n = 2
    while f'{options[1]} ({n})' in taken: n += 1
    return f'{options[1]} ({n})'
