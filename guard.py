"""Server-side protection against duplicate or clashing actions (spam clicks, two windows, double drops).

Every POST action takes a few named keys before it runs and gives them back when it ends:
  - a "same request" key, so an identical request already running is refused instead of run twice;
  - for actions that start the game or change a launcher's files, a "launcher files" key, so two clashing
    changes to one launcher can't run together, and a "game" key, so only one game start happens at a time.
A refused request gets HTTP 409 with a plain-language message; the dashboard shows it as a toast.
"""
import hashlib, json, threading, time

class Busy(Exception):
    """Raised when an action is already running or clashes with one that is."""

_mutex = threading.Lock()
_active = {}   # key -> label of what holds it
_recent = {}   # key -> time.monotonic() of the last successful run
LAUNCH_COOLDOWN = 8.0  # seconds a launcher ignores a second start after a successful one

LABELS = {
    'launch': 'starting the game', 'save-launch': 'starting the game', 'stop-game': 'closing the game',
    'restore': 'restoring a save', 'snapshot': 'capturing a save',
    'mod-install': 'installing a mod', 'mod-remove': 'removing a mod', 'mod-delete': 'deleting a mod',
    'mod-switch-framework': 'switching mod framework', 'mod-fix-conflict': 'fixing a framework conflict',
    'mod-loadout-apply': 'applying a loadout', 'mod-repair-files': 'repairing mod files',
    'mod-install-dep': 'installing a mod requirement', 'mod-run-installer': 'running a mod installer',
    'mod-finish-installer': 'finishing a mod installer', 'mod-github-update': 'updating a mod',
    'mod-update': 'updating mods', 'launcher-update': 'updating a launcher', 'launcher-rollback': 'rolling back a launcher',
    'profile-delete': 'removing a launcher', 'profile-remove': 'removing a launcher', 'profile': 'saving launcher settings',
    'mod-config-save': 'saving a mod config', 'mod-config-reset': 'resetting a mod config',
    'mod-conflict-resolve': 'resolving a mod conflict',
    'mod-toggle': 'turning a mod on or off', 'mod-trainer': 'setting up a trainer',
}
# Actions that start the game (one at a time, and never twice in a row for the same launcher).
GAME = {'launch', 'save-launch'}
# Actions that change one launcher's files. Launching counts too, because a launch must not run mid-change.
FILES = GAME | {
    'stop-game', 'restore', 'mod-install', 'mod-remove', 'mod-switch-framework', 'mod-fix-conflict',
    'mod-loadout-apply', 'mod-repair-files', 'mod-install-dep', 'mod-run-installer', 'mod-finish-installer',
    'mod-github-update', 'mod-update', 'launcher-update', 'launcher-rollback', 'profile-delete',
    'mod-config-save', 'mod-config-reset', 'mod-conflict-resolve', 'mod-toggle', 'mod-trainer',
}

def _label(action):
    return LABELS.get(action) or action.replace('-', ' ')

def _same_key(action, args):
    try: body = json.dumps(args, sort_keys=True, default=str)
    except Exception: body = repr(args)
    return 'same:' + action + ':' + hashlib.sha1(body.encode('utf-8', 'replace')).hexdigest()

def keys_for(action, args):
    """The keys an action must hold, as (key, kind) pairs in a fixed order."""
    args = args if isinstance(args, dict) else {}
    keys = [(_same_key(action, args), 'same')]
    if action in FILES:
        pid = str(args.get('id') or args.get('profile') or '*')
        keys.append(('files:' + pid, 'files'))
    if action in GAME or action == 'stop-game':
        keys.append(('game', 'game'))
    return keys

def acquire(action, args):
    """Take every key the action needs, or raise Busy. Returns a ticket for release()."""
    keys = keys_for(action, args)
    now = time.monotonic()
    with _mutex:
        for key, kind in keys:
            holder = _active.get(key)
            if holder is not None:
                if kind == 'same':
                    raise Busy('That is already running. Give it a moment to finish.')
                if holder == action or kind == 'game':
                    raise Busy('Vicehub is already ' + _label(holder) + '. Wait for it to finish first.')
                raise Busy('Vicehub is busy ' + _label(holder) + ' for this launcher. Wait for it to finish first.')
        if action in GAME:
            pid = str((args or {}).get('id') or '*')
            last = _recent.get('launched:' + pid)
            if last is not None and now - last < LAUNCH_COOLDOWN:
                raise Busy('That launcher was only just started. Give it a few seconds to open.')
        for key, _ in keys:
            _active[key] = action
    return (action, args if isinstance(args, dict) else {}, [k for k, _ in keys])

def release(ticket, ok=False):
    action, args, keys = ticket
    with _mutex:
        for key in keys:
            _active.pop(key, None)
        if ok and action in GAME:
            _recent['launched:' + str(args.get('id') or '*')] = time.monotonic()

def active():
    """What is running right now (for tests and the status line)."""
    with _mutex:
        return dict(_active)
