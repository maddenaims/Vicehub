"""Find supported launchers on this PC, and each one's save, mod and settings locations.

Nothing here writes to a launcher's files. Every path comes from the Windows
environment or from the launcher's own folder, and can be changed in the hub
under Launchers > Settings.
"""
import json, os, time
from pathlib import Path

TITLE = '7952987A'  # data folder name the supported launchers use for the game
CONFIG_TYPES = {'.ini', '.json', '.toml', '.xml'}
SKIP = {'windows', '$recycle.bin', 'system volume information', 'node_modules', '__pycache__', 'windowsapps', 'data', 'mods'}
MAX_DEPTH = 4
TIME_LIMIT = 20  # seconds


def _env(name, fallback):
    return Path(os.environ.get(name) or Path.home() / 'AppData' / fallback)

def roaming(): return _env('APPDATA', 'Roaming')
def local(): return _env('LOCALAPPDATA', 'Local')


def _json(path):
    try: data = json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError, ValueError): return {}
    return data if isinstance(data, dict) else {}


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

def _americas(root):
    # A runner manager: saves and mods belong to whichever runner is selected, so they stay unset.
    app = local() / 'AmericasLauncher'
    return None, None, [app / 'config.json', app / 'launch-options.json', root / 'Data/runners.json']

# Launcher file name (lower case): (display name, layout)
KNOWN = {
    'vodka-launcher.exe': ('VODKA', _vodka),
    'larp-launcher.exe': ('Larp More Better', _larp),
    'victory-suspect-launcher.exe': ('Victory Suspect', _victory),
    'americaslauncher.exe': ('Americas', _americas),
}


def locate(exe, mods=''):
    """{'saves','mods','settingsFiles'} for a launcher; saves and mods are '' unless the folder exists."""
    exe = Path(exe)
    root = exe.parent
    known = KNOWN.get(exe.name.lower())
    if known: saves, found, configs = known[1](root)
    else:
        saves, found = root / 'saves', root / 'mods'
        try: configs = sorted(f for f in root.iterdir() if f.suffix.lower() in CONFIG_TYPES)
        except OSError: configs = []
    configs += [root / 'ReShade.ini', root / 'ReShadePreset.ini', root / 'RTXMFG-Universal.json', root / 'bin/ReShade.ini', root / 'bin/ReShadePreset.ini']
    mod_root = Path(mods) if mods else found
    if mod_root: configs += sorted((mod_root / 'Kerosene').glob('*.ini'))
    return {'saves': str(saves) if saves and saves.is_dir() else '', 'mods': str(found) if found and found.is_dir() else '',
            'settingsFiles': list(dict.fromkeys(str(f) for f in configs if f.is_file()))}


def complete(profile):
    """Fill in blank folders and add newly found settings files. Never replaces a path already set."""
    if not profile.get('exe') or not Path(profile['exe']).is_absolute(): return
    found = locate(profile['exe'], profile.get('mods', ''))
    for key in ('saves', 'mods'):
        if not profile.get(key): profile[key] = found[key]
    profile['settingsFiles'] = list(dict.fromkeys([*(profile.get('settingsFiles') or []), *found['settingsFiles']]))


def default_folders(hub_home):
    """Usual places for portable launchers: beside the hub, Downloads, Desktop, Documents and <drive>:/Games."""
    home = Path.home()
    folders = [home / 'Downloads', home / 'Desktop', home / 'Documents', home / 'Games', local() / 'Programs']
    beside = Path(hub_home).parent
    if beside != beside.parent and beside not in (home, local(), roaming()): folders.insert(0, beside)
    if os.name == 'nt':
        folders += [Path(d) / 'Games' for d in os.listdrives()]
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


def display_name(exe, taken):
    """The launcher's name, with its folder or a number added when that name is already used."""
    base = KNOWN[Path(exe).name.lower()][0]
    options = [base, base + ' · ' + Path(exe).parent.name[:40]]
    for name in options:
        if name not in taken: return name
    n = 2
    while f'{options[1]} ({n})' in taken: n += 1
    return f'{options[1]} ({n})'
