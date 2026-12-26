"""The My mods screen: one on/off switch per mod per launcher, and a tick box per trainer.

A switch changes the launcher's files straight away. There is nothing to apply afterwards. The heavy lifting
(loaders, requirements, backups, rollback) is the same engine loadouts use.
"""
import json, shutil, zipfile
from pathlib import Path

import mod_manager
import mod_profiles

TRAINERS = (
    dict(id='visemenu', name='VISE Menu', file='vise-menu.asi'),
    dict(id='kerosene', name='Kerosene', file='Kerosene.asi'),
)
KEROSENE_HOTKEYS = ('clean_key', 'ghost_key', 'noclip_key', 'first_person_key', 'waypoint_key',
                    'undo_teleport_key', 'auto_drive_key', 'vehicle_jump_key', 'restore_character_key', 'spooner_key')
FRAMEWORKS = {'vise': 'VISE', 'vicehook': 'ViceHook'}


# ------------------------------------------------------------------ what is on the screen

def _is_trainer_package(pkg):
    return any(Path(f).name.lower() in ('kerosene.asi', 'vise-menu.asi') for f in pkg.get('files', [])) \
        and not _is_loader(pkg)


def _is_loader(pkg):
    return bool((pkg.get('compatibility') or {}).get('isLoader'))


def _listed(pkg):
    """Loaders and auto-added requirements are set up for the user, so they get no switch."""
    return not (_is_loader(pkg) or pkg.get('managedDependency') or pkg.get('kind') == 'installer'
                or _is_trainer_package(pkg))


def _installation(pkg, pid):
    return next((i for i in pkg['installations'] if i['profile'] == pid), None)


def _launcher_problem(h, p):
    if not Path(p.get('exe') or '').is_file():
        return 'Launcher file not found'
    try:
        mod_manager.validate_launcher(h, p)
    except (ValueError, OSError) as exc:
        return str(exc)
    return ''


def _mods_dir(p):
    return Path(p['mods']) if p.get('mods') else mod_manager.runner_root_dir(p) / 'mods'


def _trainer_path(p, trainer, framework):
    """Where the trainer's plugin sits for this launcher's loader, or None if that loader can't run it."""
    if framework == 'vise':
        return mod_manager.runner_bin_dir(p) / 'plugins' / trainer['file']
    if framework == 'vicehook' and trainer['id'] == 'kerosene':
        return _mods_dir(p) / trainer['file']
    return None


def _menu_key(p):
    runner = mod_manager.runner_bin_dir(p)
    try:
        raw = json.loads((runner / 'plugins' / 'vise-menu-settings.json').read_text(encoding='utf-8-sig'))
        code = int(raw['ui']['toggle_vk'])
    except (OSError, ValueError, KeyError, TypeError):
        code = 45
    if 112 <= code <= 123:
        return 'F%d' % (code - 111)
    return {45: 'Insert', 36: 'Home', 35: 'End', 46: 'Delete'}.get(code, 'Insert')


def view(h):
    profiles = h.state.get('profiles', [])
    if not profiles:
        return dict(launchers=[], mods=[], trainers=[])
    pkgs = mod_manager.listing(h)
    launchers, infos = [], {}
    for p in profiles:
        problem = _launcher_problem(h, p)
        info = mod_manager.detect_framework(p) if p.get('exe') else dict(framework='none')
        infos[p['id']] = info['framework']
        launchers.append(dict(id=p['id'], name=p['name'], problem=problem, framework=info['framework'],
                              label={'vise': 'VISE', 'vicehook': 'ViceHook', 'conflict': 'Needs a fix'}.get(info['framework'], 'No mods yet')))
    trainers = []
    for t in TRAINERS:
        cells = {}
        for p in profiles:
            path = _trainer_path(p, t, infos[p['id']]) if p.get('exe') else None
            key = _menu_key(p) if t['id'] == 'visemenu' and p.get('exe') else 'F4'
            # Nobody has seen VISE load under this runner yet, so say so.
            note = 'Not tested here' if Path(p.get('exe') or '').name.lower() == 'victory-suspect-launcher.exe' else ''
            cells[p['id']] = dict(on=bool(path and path.is_file()), key=key, note=note)
        trainers.append(dict(id=t['id'], name=t['name'], cells=cells))
    mods = []
    for pkg in pkgs:
        if not _listed(pkg):
            continue
        cells = {}
        for p in profiles:
            on = _installation(pkg, p['id']) is not None
            note = ''
            if not on and p.get('exe') and infos[p['id']] in FRAMEWORKS:
                check = mod_manager.check_compatibility(pkg, p)
                if not check['compatible']:
                    need = FRAMEWORKS.get(check.get('requiredFramework'))
                    note = 'Needs ' + need if need else 'Can’t be turned on'
            cells[p['id']] = dict(on=on, note=note)
        installer = mod_manager.own_installer(pkg.get('files') or [])
        if installer:  # A switch can only take back files an earlier version copied in.
            for cell in cells.values():
                cell['note'] = 'Copied only, not installed' if cell['on'] else ''
                cell['locked'] = not cell['on']
        mods.append(dict(id=pkg['id'], name=pkg['name'], cells=cells, installer=Path(installer).name,
                         uninstaller=Path(mod_manager.own_uninstaller(pkg.get('files') or [])).name))
    mods.sort(key=lambda m: m['name'].casefold())
    return dict(launchers=launchers, mods=mods, trainers=trainers)


# ------------------------------------------------------------------ shared steps

def _ready(h, pid):
    p = next((x for x in h.state['profiles'] if x['id'] == pid), None)
    if not p:
        raise ValueError('Launcher not found.')
    if not Path(p.get('exe') or '').is_file():
        raise ValueError(p['name'] + ': the launcher file is missing. Fix it on Home.')
    mod_manager.validate_launcher(h, p)
    if hasattr(h, 'save_manager') and h.save_manager.running_game().get('running'):
        raise ValueError('Close the game first, then try again.')
    if mod_manager.detect_framework(p)['framework'] == 'conflict':
        mod_manager.fix_framework_conflict(h, pid)
    return p


def _remembered(h, pid):
    return h.state.setdefault('modSwitches', {}).setdefault(pid, {})


def _entry(h, pid, pkg):
    """How this mod was (or should be) laid out on this launcher."""
    ins = _installation(pkg, pid) or _remembered(h, pid).get(pkg['id']) or {}
    return dict(mod=pkg['id'], name=pkg['name'], mode=ins.get('mode', 'mods'), prefix=ins.get('prefix', ''))


def _installed_mods(h, pid):
    return [pkg for pkg in mod_manager.listing(h)
            if _installation(pkg, pid) and not _is_loader(pkg) and pkg.get('kind') != 'installer']


def _runs_on(pkg, p, framework):
    return mod_manager.check_compatibility(pkg, p, assumed_framework=framework)['compatible']


def _switch_loader(h, p, framework, extra=()):
    """Move a launcher to the other loader. Mods that can't follow are turned off. Returns their names."""
    pid = p['id']
    mods = _installed_mods(h, pid)
    keep = [m for m in mods if _runs_on(m, p, framework)]
    dropped = [m for m in mods if m not in keep]
    names = [m['name'] for m in dropped if not _is_trainer_package(m)]
    carried = []
    for t in TRAINERS:  # Kerosene lives in a different folder under each loader.
        path = _trainer_path(p, t, mod_manager.detect_framework(p)['framework'])
        if t['id'] == 'kerosene' and path and path.is_file() and framework == 'vise':
            _set_off(path)
            carried.append(t)
    if framework == 'vicehook':  # Trainers installed through VISE go off with it.
        for t in TRAINERS:
            path = _trainer_path(p, t, mod_manager.detect_framework(p)['framework'])
            if path:
                _set_off(path)
    for pkg in dropped:
        _turn_off(h, p, pkg)
    want = [_entry(h, pid, m) for m in keep] + [_entry(h, pid, m) for m in extra]
    if want:
        mod_profiles.apply_loadout(h, dict(profile=pid, installFixes=True),
                                   data=dict(id='', name='My mods', profile=pid, framework=framework, mods=want))
    else:
        mod_manager.install_dependency(h, dict(profile=pid, dep=framework))
    for t in carried:
        _trainer_on(h, p, t)
    for pkg in extra:
        mod_profiles._restore_stashed_configs(h, pid, pkg['id'])
        _restore_edits(h, pid, pkg['id'])
    return names


def _would_drop(h, p, framework):
    return [m['name'] for m in _installed_mods(h, p['id'])
            if not _is_trainer_package(m) and not _runs_on(m, p, framework)]


# ------------------------------------------------------------------ mods

def _turn_off(h, p, pkg):
    pid = p['id']
    root, fresh = mod_manager.package(h, pkg['id'])
    ins = _installation(fresh, pid)
    if not ins:
        return
    _remembered(h, pid)[pkg['id']] = dict(mode=ins.get('mode', 'mods'), prefix=ins.get('prefix', ''))
    _keep_edits(h, pid, root, fresh, ins)
    mod_profiles._stash_edited_files_before_remove(h, pid, root, fresh, ins)
    mod_manager.remove(h, dict(mod=pkg['id'], profile=pid))


def _edits_dir(h, pid, mod):
    return h.DATA / 'edited-mod-files' / pid / mod


def _keep_edits(h, pid, root, pkg, ins):
    """Save mod files the user edited (other than settings, handled separately) so the mod can still turn off."""
    folder, kept = _edits_dir(h, pid, pkg['id']), {}
    for rec in ins['files']:
        path = Path(rec['target'])
        if rec.get('overriddenBy') or mod_profiles._is_config_file(path) or not path.is_file() or path.is_symlink():
            continue
        current = h.digest(path)
        if current == rec.get('hash'):
            continue
        saved = folder / mod_manager.safe_name(rec['relative'])
        mod_manager.remember(saved)
        saved.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, saved)
        kept[rec['relative']] = rec.get('hash')
        rec['hash'] = current
    if not kept:
        return
    mod_manager.remember(folder / 'edits.json')
    (folder / 'edits.json').write_text(json.dumps(kept), encoding='utf-8')
    mod_manager.save(root, pkg)


def _restore_edits(h, pid, mod):
    """Put edited files back, but only over the same version of the file they were made from."""
    folder = _edits_dir(h, pid, mod)
    try:
        kept = json.loads((folder / 'edits.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return
    root, data = mod_manager.package(h, mod)
    ins = _installation(data, pid)
    if not ins:
        return
    for rec in ins['files']:
        saved = folder / mod_manager.safe_name(rec['relative'])
        target = Path(rec['target'])
        if rec['relative'] in kept and rec.get('hash') == kept[rec['relative']] and saved.is_file() and target.is_file():
            mod_manager.remember(target)
            h.backup_copy(saved, target)
            rec['hash'] = h.digest(target)
    mod_manager.save(root, data)


def _needed_by(h, pid, pkg):
    """Names of switched-on mods that would break without this one."""
    keys = [k for k in mod_manager.KNOWN_DEPENDENCIES
            if k not in ('vise', 'vicehook') and mod_manager.provides(pkg, k)]
    if not keys:
        return []
    pkgs = {m['id']: m for m in mod_manager.listing(h)}
    framework = mod_manager.detect_framework(next(p for p in h.state['profiles'] if p['id'] == pid))['framework']
    return [other['name'] for other in _installed_mods(h, pid) if other['id'] != pkg['id']
            and set(keys) & set(mod_profiles._requirements(h, [dict(mod=other['id'])], pkgs, framework))]


def _clashes(h, p, pkg, framework):
    """Switched-on mods that write the same files as this one."""
    entry = _entry(h, p['id'], pkg)
    result = mod_manager.plan_with_compat(h, pkg['id'], p['id'], entry['mode'], entry['prefix'],
                                          allow_overrides=True, assumed_framework=framework)[3]
    pkgs = {m['id']: m for m in mod_manager.listing(h)}
    owners = {e['conflictOwner']['mod'] for e in result if e.get('conflictOwner')}
    return [pkgs[i] for i in owners if i in pkgs and not _is_loader(pkgs[i])]


def set_mod(h, args):
    p = _ready(h, args.get('profile'))
    pid = p['id']
    pkg = mod_manager.package(h, args.get('mod'))[1]
    if not _listed(pkg):
        raise ValueError(pkg['name'] + ' can’t be switched here.')
    name, launcher = pkg['name'], p['name']
    if not args.get('on'):
        needed = _needed_by(h, pid, pkg)
        if needed:
            raise ValueError(', '.join(needed) + ' needs ' + name + '. Turn that off first.')
        with mod_manager.reversible_switch(h):
            _turn_off(h, p, pkg)
        return dict(message=name + ' is off on ' + launcher + '.')
    if mod_manager.own_installer(pkg.get('files') or []):
        raise ValueError(name + mod_manager.OWN_INSTALLER_MESSAGE)
    if _installation(pkg, pid):
        return dict(message=name + ' is already on.')
    check = mod_manager.check_compatibility(pkg, p)
    current = mod_manager.detect_framework(p)['framework']
    if not check['compatible']:
        need = check.get('requiredFramework')
        if need not in FRAMEWORKS or current not in FRAMEWORKS:
            raise ValueError(check['reason'])
        # Changing loader is never silent, even when every mod survives it.
        if not args.get('confirm'):
            dropped = _would_drop(h, p, need)
            if need != 'vise':
                dropped += [t['name'] + ' (trainer)' for t in TRAINERS
                            if (path := _trainer_path(p, t, current)) and path.is_file()]
            return dict(choice=dict(
                title=name + ' needs ' + FRAMEWORKS[need],
                text=launcher + ' uses ' + FRAMEWORKS[current] + ' right now. Turning on ' + name + ' switches it to '
                     + FRAMEWORKS[need] + ('.' if not dropped else ', and these turn off:'),
                turnsOff=dropped, button='Switch and turn on'))
        with mod_manager.reversible_switch(h):
            off = _switch_loader(h, p, need, extra=[pkg])
        return dict(message=name + ' is on. ' + launcher + ' now uses ' + FRAMEWORKS[need] + '.'
                    + (' Turned off: ' + ', '.join(off) + '.' if off else ''))
    target = current if current in FRAMEWORKS else mod_profiles.single_plan(h, p, pkg)[0]
    clashes = _clashes(h, p, pkg, target)
    if clashes and not args.get('confirm'):
        return dict(choice=dict(
            title='Only one of these can be on',
            text=name + ' changes the same files as these mods, so they have to turn off:',
            turnsOff=[m['name'] for m in clashes], button='Turn on ' + name))
    before = {m['id'] for m in mod_manager.listing(h) if _installation(m, pid)}
    entry = _entry(h, pid, pkg)
    with mod_manager.reversible_switch(h):
        for other in clashes:
            _turn_off(h, p, other)
        mod_profiles.install_single(h, dict(profile=pid, mod=pkg['id'], mode=entry['mode'],
                                            prefix=entry['prefix'], installFixes=True))
        mod_profiles._restore_stashed_configs(h, pid, pkg['id'])
        _restore_edits(h, pid, pkg['id'])
    added = [m['name'] for m in mod_manager.listing(h)
             if _installation(m, pid) and m['id'] not in before and m['id'] != pkg['id']]
    message = name + ' is on for ' + launcher + '.'
    if added:
        message += ' Also set up: ' + ', '.join(added) + '.'
    if clashes:
        message += ' Turned off: ' + ', '.join(m['name'] for m in clashes) + '.'
    return dict(message=message)


# ------------------------------------------------------------------ trainers

def _disabled(path):
    return path.parent / '.disabled' / path.name


def _move(source, target):
    for x in (source, target, *source.parents, *target.parents):
        if x.is_symlink() or x.is_junction():
            raise ValueError('Linked folder, not changed: ' + str(x))
    mod_manager.remember(source)
    mod_manager.remember(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    source.replace(target)


def _set_off(path):
    if path.is_file():
        _move(path, _disabled(path))


def _write(path, data):
    for x in (path, *path.parents):
        if x.is_symlink() or x.is_junction():
            raise ValueError('Linked folder, not changed: ' + str(x))
    mod_manager.remember(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def _library_file(h, suffix):
    """A file that ships inside a saved VISE download."""
    for pkg in mod_manager.listing(h):
        if not mod_manager.provides(pkg, 'vise'):
            continue
        content = mod_manager.library(h) / pkg['id'] / 'content'
        for rel in pkg['files']:
            if ('/' + rel.lower()).endswith('/' + suffix):
                source = content / mod_manager.safe_name(rel)
                if source.is_file() and not source.is_symlink():
                    return source
    return None


def _kerosene_archive(h, p):
    local = mod_manager.runner_bin_dir(p) / 'optional' / 'kerosene.zip'
    return local if local.is_file() else _library_file(h, 'optional/kerosene.zip')


def _unpack_kerosene(h, p, plugins):
    archive = _kerosene_archive(h, p)
    if not archive:
        raise ValueError('This copy of VISE does not include Kerosene. Get the latest VISE, then tick it again.')
    with zipfile.ZipFile(archive) as z:
        items = [i for i in z.infolist() if not i.is_dir() and i.filename.startswith('mods/')]
        if not any(i.filename == 'mods/Kerosene.asi' for i in items):
            raise ValueError('The Kerosene download inside VISE is damaged.')
        if sum(i.file_size for i in items) > 200 * 1024 * 1024:
            raise ValueError('The Kerosene download inside VISE is too large.')
        licence = next((i for i in z.infolist() if i.filename == 'licenses/Kerosene-LICENSE.txt'), None)
        if licence:
            _write(plugins / 'Kerosene' / 'licenses' / 'Kerosene-LICENSE.txt', z.read(licence))
        # The plugin goes last: it is what makes the box show as ticked.
        for item in sorted(items, key=lambda i: i.filename == 'mods/Kerosene.asi'):
            dest = plugins / mod_manager.safe_name(item.filename[len('mods/'):])
            if dest.name.lower() == 'settings.ini' and dest.exists():
                continue
            _write(dest, z.read(item))


def _kerosene_extras(p, plugins):
    """The same safe settings VISE's own installer writes: no update pop-ups, no hotkeys that clash."""
    settings = plugins / 'Kerosene' / 'settings.ini'
    if not settings.exists():
        lines = ['menu_key=auto', 'update_check=0'] + [k + '=none' for k in KEROSENE_HOTKEYS]
        _write(settings, ('\r\n'.join(lines) + '\r\n').encode())
    runner = mod_manager.runner_bin_dir(p)
    if not (runner / 'ViceHook.ini').exists():
        _write(runner / 'ViceHook.ini', b'[keys]\r\nreload_key=145\r\n')
    ini = runner / 'vise.ini'
    if ini.is_file():
        text = ini.read_bytes()
        fixed = text.replace(b'enable_overlay = false', b'enable_overlay = true').replace(b'enable_overlay=false', b'enable_overlay=true')
        if fixed != text:
            _write(ini, fixed)


def _ensure_bridge(h, p):
    """Kerosene loads through the ViceHook.dll that ships beside VISE."""
    runner = mod_manager.runner_bin_dir(p)
    if (runner / 'ViceHook.dll').is_file() or (runner / 'plugins' / 'ViceHook.dll').is_file():
        return
    source = mod_profiles._missing_vise_bridge(h, runner) or _library_file(h, 'vicehook.dll')
    if not source:
        raise ValueError('VISE is missing ViceHook.dll, which Kerosene needs. Reinstall VISE and try again.')
    _write(runner / 'ViceHook.dll', source.read_bytes())


def _menu_key_off_insert(p):
    """Many keyboards have no Insert key, so VISE Menu opens with F8. A key the user picked stays."""
    path = mod_manager.runner_bin_dir(p) / 'plugins' / 'vise-menu-settings.json'
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding='utf-8-sig'))
            if data.setdefault('ui', {}).get('toggle_vk', 45) != 45:
                return
        except (OSError, ValueError, AttributeError):
            return  # Leave a file we can't read as it is.
    else:
        data = {'version': 1, 'ui': {}}
    data['ui']['toggle_vk'] = 119  # F8
    _write(path, json.dumps(data, indent=2).encode())


def _trainer_on(h, p, trainer):
    framework = mod_manager.detect_framework(p)['framework']
    path = _trainer_path(p, trainer, framework)
    if not path:
        raise ValueError(trainer['name'] + ' needs VISE.')
    if not path.is_file():
        if _disabled(path).is_file():
            _move(_disabled(path), path)
        elif trainer['id'] == 'visemenu':
            source = _library_file(h, 'plugins/vise-menu.asi')
            if not source:
                raise ValueError('VISE Menu is missing. Reinstall VISE and try again.')
            _write(path, source.read_bytes())
        else:
            _unpack_kerosene(h, p, path.parent)
    if trainer['id'] == 'visemenu':
        _menu_key_off_insert(p)
    if trainer['id'] == 'kerosene' and framework == 'vise':
        _ensure_bridge(h, p)
        _kerosene_extras(p, path.parent)


def set_trainer(h, args):
    trainer = next((t for t in TRAINERS if t['id'] == args.get('trainer')), None)
    if not trainer:
        raise ValueError('Unknown trainer.')
    p = _ready(h, args.get('profile'))
    pid = p['id']
    name, launcher = trainer['name'], p['name']
    current = mod_manager.detect_framework(p)['framework']
    wanted = h.state.setdefault('trainerChoices', {}).setdefault(pid, {})
    if not args.get('on'):
        with mod_manager.reversible_switch(h):
            path = _trainer_path(p, trainer, current)
            if path:
                _set_off(path)
            wanted[trainer['id']] = False
            h.event(name + ' turned off on ' + launcher)
        return dict(message=name + ' is off on ' + launcher + '.')
    switching = not _trainer_path(p, trainer, current)
    if switching and current == 'vicehook':
        dropped = _would_drop(h, p, 'vise')
        if dropped and not args.get('confirm'):
            return dict(choice=dict(
                title=name + ' needs VISE',
                text=launcher + ' uses ViceHook right now. To use ' + name + ', these have to turn off:',
                turnsOff=dropped, button='Use ' + name))
    with mod_manager.reversible_switch(h):
        off = _switch_loader(h, p, 'vise') if switching else []
        _trainer_on(h, p, trainer)
        wanted[trainer['id']] = True
        h.event(name + ' turned on for ' + launcher)
    key = _menu_key(p) if trainer['id'] == 'visemenu' else 'F4'
    message = name + ' is on for ' + launcher + '. Press ' + key + ' in game.'
    if off:
        message += ' Turned off: ' + ', '.join(off) + '.'
    return dict(message=message)


def enforce(h, pid):
    """Keep unticked trainers off after anything that reinstalls VISE. Never turns one on."""
    p = next((x for x in h.state.get('profiles', []) if x['id'] == pid), None)
    choices = h.state.get('trainerChoices', {}).get(pid, {})
    if not p or not p.get('exe') or not choices:
        return
    framework = mod_manager.detect_framework(p)['framework']
    for t in TRAINERS:
        if choices.get(t['id']) is False:
            path = _trainer_path(p, t, framework)
            if path and path.is_file():
                _set_off(path)


# ------------------------------------------------------------------ mods with their own installer

def own_installer(h, args):
    """Run a mod's own installer, or with args.uninstall its uninstaller, after asking."""
    pkg = mod_manager.package(h, args.get('mod'))[1]
    uninstall = bool(args.get('uninstall'))
    word = 'uninstaller' if uninstall else 'installer'
    find = mod_manager.own_uninstaller if uninstall else mod_manager.own_installer
    script = find(pkg.get('files') or [])
    if not script:
        raise ValueError(pkg['name'] + ' has no ' + word + ' of its own.')
    if hasattr(h, 'save_manager') and h.save_manager.running_game().get('running'):
        raise ValueError('Close the game first, then try again.')
    if not args.get('confirm'):
        return dict(choice=dict(
            title=pkg['name'] + ' has its own ' + word,
            text='It opens ' + Path(script).name + ' from the mod’s author in a new window. Follow what it asks. '
                 'It can change game files, and ViceHub can’t undo or check what it does.',
            turnsOff=[], button='Run its ' + word))
    name = mod_manager.run_own_installer(h, pkg['id'], uninstall)
    message = 'Opened the ' + word + ' for ' + name + '. Finish in its window.'
    if not uninstall:
        message += ' Its files and backups stay in ' + str(mod_manager.installer_folder(h, pkg['id'])) + '.'
    return dict(message=message)


def action(h, name, args):
    if name == 'mod-own-installer':
        return own_installer(h, args)
    if name == 'mod-toggle':
        return set_mod(h, args)
    if name == 'mod-trainer':
        return set_trainer(h, args)
    raise ValueError('Unknown switch.')
