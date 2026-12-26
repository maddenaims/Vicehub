"""One-time repair of mods that older versions of Vicehub installed wrongly. Runs at start after an update.

Only files Vicehub put there, and that are still exactly as it left them, are moved or removed. Every file is
copied to data/repair-backups first. A mod with anything changed by the user is left alone and named instead.
No mod installer is ever run.
"""
import json, shutil, time
from pathlib import Path

import mod_manager
import mod_switches

VERSION = 1


def _marker(h):
    return h.DATA / 'mod-repair.json'


def _load(path, default):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return default


def _save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.tmp')
    temp.write_text(json.dumps(data, indent=2), encoding='utf-8')
    temp.replace(path)


# ------------------------------------------------------------------ what was broken

def _old_prefix(files):
    """The folder Vicehub 2.9.0 and earlier left out when copying a ZIP. Only used to spot what it got wrong."""
    for rel in files:
        parts = rel.split('/')
        low = [x.lower() for x in parts]
        if not low[-1].endswith(('.asi', '.luau', '.vmod', '.lua')):
            continue
        if len(parts) >= 3 and low[-3:-1] in (['bin', 'plugins'], ['bin', 'scripts']):
            return '/'.join(parts[:-2])
        if len(parts) in (2, 3) and low[-2] == 'mods':
            return '/'.join(parts[:-1])
    first = files[0].split('/')[0] if files else ''
    if first.lower() in ('scripts', 'plugins', 'mods', 'bin'):
        return ''
    if files and all(f.startswith(first + '/') for f in files) and any(
            len(f.split('/')) == 2 and f.lower().endswith('.asi') for f in files):
        return first
    return ''


def _kind(data, ins):
    """'installer', 'layout' or '' for an installation the older code cannot have got wrong."""
    files = data.get('files') or []
    if data.get('kind') == 'installer' or ins.get('managedBy') == 'installer' or mod_switches._is_loader(data):
        return ''
    if mod_manager.own_installer(files):
        return 'installer'
    if ins.get('mode', 'mods') != 'mods' or ins.get('prefix'):
        return ''  # The user chose where these go.
    if mod_manager.has_vise_package(files) or mod_manager.launcher_layout(files) is not None:
        return 'layout'
    if not _old_prefix(files) and mod_manager.wrapper_prefix(files):
        return 'layout'
    return ''


def _key(path):
    return str(Path(path).resolve()).casefold()


def _changed_files(h, ins):
    changed = []
    for rec in ins['files']:
        path = Path(rec['target'])
        if not path.is_file() or path.is_symlink() or h.digest(path) != rec.get('hash'):
            changed.append(rec)
    return changed


def _shared(h, data, ins):
    """True when another mod's files are layered over or under this one's."""
    if any(r.get('overriddenBy') or r.get('previousOwner') for r in ins['files']):
        return True
    return any(r.get('overriddenBy') == data['id'] for other in mod_manager.listing(h)
               for i in other['installations'] if i['profile'] == ins['profile'] for r in i['files'])


def _names(records):
    shown = ', '.join(r['relative'] for r in records[:3])
    return shown + (' and %d more' % (len(records) - 3) if len(records) > 3 else '')


# ------------------------------------------------------------------ safe changes

def _backup(h, root, data, ins, new_files):
    """Copy everything that is about to change, and note how to put it back if Vicehub is closed half way."""
    folder = h.DATA / 'repair-backups' / (time.strftime('%Y%m%d-%H%M%S') + '-' + data['id'][:8] + '-' + ins['profile'][:8])
    folder.mkdir(parents=True, exist_ok=True)
    wanted = {}
    for rec in ins['files']:
        wanted[rec['target']] = [rec.get('hash')]
        if rec.get('previous') and Path(rec['previous']).is_file():
            wanted[rec['target']].append(h.digest(Path(rec['previous'])))
    for target, source in new_files.items():
        wanted.setdefault(target, []).append(h.digest(source))
    files = []
    for index, (target, ours) in enumerate(wanted.items()):
        path, saved = Path(target), None
        if path.is_file():
            saved = str(folder / str(index))
            shutil.copy2(path, saved)
        files.append(dict(target=target, saved=saved, ours=ours))
    shutil.copy2(root / 'package.json', folder / 'package.json')
    _save(folder / 'journal.json', dict(package=str(root / 'package.json'), files=files))
    return folder


def _recover(h, attention):
    """Undo a repair that was interrupted, so it can start again from a known state."""
    for journal in sorted((h.DATA / 'repair-backups').glob('*/journal.json')):
        data = _load(journal, None)
        if not data:
            continue
        for item in data['files']:
            path = Path(item['target'])
            current = h.digest(path) if path.is_file() else None
            before = h.digest(Path(item['saved'])) if item['saved'] else None
            if current == before:
                continue
            if current is not None and current not in item['ours']:
                attention.append(str(path) + ' changed after an interrupted repair and was left as it is.')
            elif item['saved']:
                path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item['saved'], path)
            else:
                path.unlink(missing_ok=True)
        package = Path(data['package'])
        if package.parent.is_dir():
            shutil.copy2(journal.parent / 'package.json', package)
        journal.replace(journal.with_name('recovered.json'))


def _prune(paths, stop):
    """Remove folders the old layout leaves empty, never the mods or bin folder itself."""
    for path in paths:
        for folder in Path(path).parents:
            if _key(folder) in stop or not any(_key(folder).startswith(s + '\\') or _key(folder).startswith(s + '/') for s in stop):
                break
            try:
                folder.rmdir()
            except OSError:
                break


def _repair_one(h, pid, mod, apply):
    """Returns ('fixed' or 'attention', text), or None when nothing is wrong."""
    root, data = mod_manager.package(h, mod)
    ins = mod_switches._installation(data, pid)
    kind = ins and _kind(data, ins)
    if not kind:
        return None
    p = next(x for x in h.state['profiles'] if x['id'] == pid)
    name, launcher = data['name'], p['name']
    label = name + ' (' + launcher + ')'
    if not Path(p.get('exe') or '').is_file():
        return 'attention', label + ': the launcher file is missing, so it was not checked.'
    changed = _changed_files(h, ins)
    content = root / 'content'
    new_files = {}
    if kind == 'layout':
        if not all((content / mod_manager.safe_name(f)).is_file() for f in data['files']):
            return 'attention', label + ': the saved download is incomplete. Get this mod again to fix it.'
        try:
            entries = mod_manager.plan_with_compat(h, mod, pid, 'mods', '', replacing=ins['id'], allow_overrides=True)[3]
        except (ValueError, OSError) as exc:
            return 'attention', label + ': not fixed. ' + str(exc)
        if {_key(e['target']) for e in entries} == {_key(r['target']) for r in ins['files']}:
            return None
        if changed:
            return 'attention', label + ': not fixed, because you changed or removed ' + _names(changed) + \
                '. Turn it off and on in My mods to set it up again.'
        kept = {h.digest(content / e['source']) for e in entries}
        if any(r.get('hash') not in kept and not r['relative'].lower().endswith(mod_manager._EXTRAS)
               for r in ins['files']):
            return 'attention', label + ': not fixed automatically. Turn it off and on in My mods.'
        old = {_key(r['target']) for r in ins['files']}
        for e in entries:
            target, source = Path(e['target']), content / e['source']
            if _key(target) not in old and target.exists() and h.digest(target) != h.digest(source):
                return 'attention', label + ': not fixed, because a different file is already at ' + str(target) + '.'
            new_files[str(target)] = source
    if _shared(h, data, ins):
        return 'attention', label + ': not fixed, because it shares files with another mod. Turn it off and on in My mods.'
    if kind == 'installer':
        text = label + ': was only copied, never installed, so it now shows as off. Press Run its installer in My mods.'
        if changed:
            text += ' Files you changed were left in place: ' + _names(changed) + '.'
    else:
        text = label + ': put its files where the game looks for them.'
    if not apply:
        return 'fixed', text
    old_targets = [r['target'] for r in ins['files']]
    folder = _backup(h, root, data, ins, new_files)
    try:
        with mod_manager.reversible_switch(h):
            if kind == 'installer':
                gone = {r['target'] for r in changed}
                mod_manager.remember(root / 'package.json')
                ins['files'] = [r for r in ins['files'] if r['target'] not in gone]
                mod_manager.save(root, data)
            mod_manager.remove(h, dict(mod=mod, profile=pid))
            if kind == 'layout':
                mod_manager.install(h, dict(mod=mod, profile=pid, mode='mods', prefix=''))
    except (ValueError, OSError) as exc:
        (folder / 'journal.json').replace(folder / 'failed.json')
        return 'attention', label + ': not fixed. ' + str(exc)
    stop = {_key(d) for d in (mod_switches._mods_dir(p), mod_manager.runner_bin_dir(p), mod_manager.runner_root_dir(p))}
    _prune(old_targets, stop)
    (folder / 'journal.json').replace(folder / 'done.json')
    return 'fixed', text


def run(h, apply=True):
    """Check every switched-on mod. With apply=False nothing at all is written."""
    state = _load(_marker(h), {})
    if apply and state.get('done') and state.get('version') == VERSION:
        return state
    fixed, attention, deferred = [], [], False
    if apply:
        _recover(h, attention)
    pairs = [(i['profile'], pkg['id'], pkg['name']) for pkg in mod_manager.listing(h) for i in pkg['installations']
             if any(p['id'] == i['profile'] for p in h.state.get('profiles', [])) and _kind(pkg, i)]
    for pid, mod, name in pairs:
        if apply and h.save_manager.running_game().get('running'):
            attention.append('A game is open, so some mods were not checked. Close it and restart ViceHub.')
            deferred = True
            break
        try:
            result = _repair_one(h, pid, mod, apply)
        except Exception as exc:  # A repair must never stop the app from starting.
            result = 'attention', name + ': could not be checked. ' + str(exc)
        if result:
            (fixed if result[0] == 'fixed' else attention).append(result[1])
    if not apply:
        return dict(fixed=fixed, attention=attention)
    fixed = list(dict.fromkeys(state.get('fixed', []) + fixed)) if not state.get('done') else fixed
    result = dict(version=VERSION, done=not deferred, fixed=fixed, attention=attention)
    result['seen'] = not (fixed or attention) or (
        bool(state.get('seen')) and (state.get('fixed'), state.get('attention')) == (fixed, attention))
    for line in fixed:
        h.event('Repaired: ' + line)
    _save(_marker(h), result)
    h.persist()
    return result


def summary(h):
    """What to tell the user once, or None."""
    state = _load(_marker(h), {})
    if state.get('seen', True):
        return None
    return dict(fixed=state.get('fixed', []), attention=state.get('attention', []))


def dismiss(h):
    state = _load(_marker(h), {})
    if state:
        state['seen'] = True
        _save(_marker(h), state)
