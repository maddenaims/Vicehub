"""Hub side of clip sharing: starts share_worker.py processes and keeps their status for the page.

One send and one receive can run at a time. Before sending, the clip is re-encoded to a smaller copy
with metadata removed (when ffmpeg is available). Received clips go to <recordings library>/Received.
"""
import atexit, hashlib, json, os, shutil, subprocess, sys, tempfile, threading, urllib.request
from pathlib import Path

import clips
import recordings

WORKER = Path(__file__).with_name('share_worker.py')
PACKAGE = 'magic-wormhole==0.25.0'
LOCK = threading.RLock()
STATE = {'install': None, 'send': None, 'receive': None}
PROCS = {}


def flags():
    return {'creationflags': 0x08000000} if os.name == 'nt' else {}


def deps_dir(h): return h.DATA / f'share-deps-py{sys.version_info[0]}{sys.version_info[1]}'


def installed(h): return (deps_dir(h) / '.ready').is_file()


def status(h):
    with LOCK:
        return dict(installed=installed(h), install=STATE['install'],
                    send=dict(STATE['send']) if STATE['send'] else None,
                    receive=dict(STATE['receive']) if STATE['receive'] else None)


def busy(kind):
    job = STATE.get(kind)
    return bool(job and job['phase'] not in ('done', 'error'))


def update(kind, job, **kw):
    with LOCK:
        if STATE.get(kind) is job: job.update(kw)


# ---------------------------------------------------------------- one-time install of magic-wormhole
def pip_command():
    """This Python's pip, or (embedded Python has none) pip's own wheel downloaded from PyPI and checked."""
    if subprocess.run([sys.executable, '-m', 'pip', '--version'], capture_output=True, **flags()).returncode == 0:
        return [sys.executable, '-m', 'pip'], None
    with urllib.request.urlopen('https://pypi.org/pypi/pip/json', timeout=60) as r: meta = json.load(r)
    wheel = next(u for u in meta['urls'] if u['filename'].endswith('.whl'))
    if not wheel['url'].startswith('https://files.pythonhosted.org/'): raise ValueError('Unexpected pip download address.')
    with urllib.request.urlopen(wheel['url'], timeout=120) as r: data = r.read()
    if hashlib.sha256(data).hexdigest() != wheel['digests']['sha256']: raise ValueError('The pip download was damaged.')
    tmp = tempfile.mkdtemp(); path = os.path.join(tmp, wheel['filename']); Path(path).write_bytes(data)
    return [sys.executable, os.path.join(path, 'pip')], tmp


def install(h):
    target = deps_dir(h)
    def work():
        tmp = None
        try:
            cmd, tmp = pip_command()
            shutil.rmtree(target, ignore_errors=True)
            run = subprocess.run(cmd + ['install', '--only-binary=:all:', '--target', str(target), PACKAGE],
                                 capture_output=True, text=True, errors='replace', timeout=600, **flags())
            if run.returncode: raise ValueError((run.stderr or run.stdout).strip().splitlines()[-1][-300:])
            (target / '.ready').touch()
            with LOCK: STATE['install'] = None
        except Exception as e:
            with LOCK: STATE['install'] = {'phase': 'error', 'message': 'Could not set up sharing: ' + str(e)}
        finally:
            if tmp: shutil.rmtree(tmp, ignore_errors=True)
    with LOCK:
        if STATE['install'] and STATE['install']['phase'] == 'working': return
        STATE['install'] = {'phase': 'working'}
    threading.Thread(target=work, daemon=True).start()


# ---------------------------------------------------------------- worker processes
def spawn(h, args):
    log = h.DATA / 'share-worker.log'
    if log.is_file() and log.stat().st_size > 1024 ** 2: log.unlink(missing_ok=True)
    with open(log, 'ab') as err:  # the worker keeps its own handle
        start = err.tell()
        proc = subprocess.Popen([sys.executable, str(WORKER), *args, '--deps', str(deps_dir(h))],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, text=True, **flags())
    proc.log = (log, start)
    return proc


def last_error(proc):
    """The last line this worker wrote to the log, for the error shown on the page."""
    try:
        path, start = proc.log
        with open(path, 'rb') as f:
            f.seek(start); lines = f.read().decode('utf-8', 'replace').strip().splitlines()
        return ' ' + lines[-1][-300:] if lines else ''
    except Exception:
        return ''


def follow(h, kind, job, proc, on_done=None, cleanup=None):
    try:
        for line in proc.stdout:
            try: e = json.loads(line)
            except ValueError: continue
            ev = e.pop('event', None)
            if ev == 'code': update(kind, job, phase='waiting', code=e['code'])
            elif ev == 'joined': update(kind, job, phase='asking')
            elif ev == 'offer': update(kind, job, phase='offer', name=e['name'], size=e['size'])
            elif ev == 'connecting': update(kind, job, phase='connecting')
            elif ev == 'progress': update(kind, job, phase='transferring', done=e['done'], size=e['total'])
            elif ev == 'done':
                extra = on_done(e) if on_done else {}
                update(kind, job, **dict({'phase': 'done'}, **extra))
            elif ev == 'error': update(kind, job, phase='error', message=e['message'])
        proc.wait()
        with LOCK:
            if job['phase'] not in ('done', 'error'): job.update(phase='error', message='Sharing stopped unexpectedly.' + last_error(proc))
    except Exception as e:
        update(kind, job, phase='error', message=str(e)); proc.kill()
    finally:
        with LOCK:
            if PROCS.get(kind) is proc: del PROCS[kind]
        if cleanup: cleanup()


def small_copy(h, src, folder):
    """A smaller 1080p copy with all metadata stripped. Returns None when ffmpeg is not installed."""
    try: exe = clips.ffmpeg(h)
    except ValueError: return None
    out = Path(folder) / (src.stem + '.mp4')
    run = subprocess.run([exe, '-hide_banner', '-nostdin', '-y', '-i', str(src), '-map', '0:v:0', '-map', '0:a:0?',
                          '-map_metadata', '-1', '-map_chapters', '-1',
                          '-vf', "scale=-2:'min(1080,ih)'", '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '25',
                          '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', str(out)],
                         capture_output=True, timeout=3600, **flags())
    if run.returncode or not out.is_file(): raise ValueError('ffmpeg could not prepare this clip for sending.')
    return out


def start_send(h, ident):
    src = recordings.path_for(h, ident)
    with LOCK:
        if busy('send'): raise ValueError('A clip is already being sent. Cancel it first.')
        job = STATE['send'] = {'phase': 'preparing', 'name': src.name}
    def run():
        folder = tempfile.mkdtemp(prefix='vicehub-send-')
        clean = lambda: shutil.rmtree(folder, ignore_errors=True)
        try:
            out = small_copy(h, src, folder)
            with LOCK:
                if STATE['send'] is not job or job['phase'] != 'preparing': clean(); return  # cancelled
                proc = PROCS['send'] = spawn(h, ['send', str(out or src), '--name=' + src.stem + (out or src).suffix])
                job['original'] = out is None
            follow(h, 'send', job, proc, cleanup=clean)
        except Exception as e:
            update('send', job, phase='error', message=str(e)); clean()
    threading.Thread(target=run, daemon=True).start()


def received_folder(h):
    with h.LOCK: raw = recordings.settings(h)['root']
    return recordings.check_root(raw) / 'Received'


def verify_received(h, e):
    """ffmpeg must be able to read what arrived; otherwise delete it."""
    path = Path(e['path'])
    try: exe = clips.ffmpeg(h)
    except ValueError: return {'file': e['name']}
    try: clips.duration(exe, path)
    except Exception:
        path.unlink(missing_ok=True)
        return {'phase': 'error', 'message': 'The file was not a playable video, so it was deleted.'}
    return {'file': e['name']}


def start_receive(h, code):
    code = str(code or '').strip().lower().replace(' ', '-')
    head, _, words = code.partition('-')
    if not (head.isdigit() and words and len(code) < 80 and all(c.isalnum() or c == '-' for c in code)):
        raise ValueError('That does not look like a share code. It looks like 7-crossover-clockwork.')
    with LOCK:
        if busy('receive'): raise ValueError('A clip is already being received. Cancel it first.')
        job = STATE['receive'] = {'phase': 'connecting'}
        proc = PROCS['receive'] = spawn(h, ['receive', '--code', code, '--dest', str(received_folder(h))])
    threading.Thread(target=follow, args=(h, 'receive', job, proc), kwargs={'on_done': lambda e: verify_received(h, e)}, daemon=True).start()


def answer(accept):
    with LOCK:
        proc, job = PROCS.get('receive'), STATE['receive']
        if not proc or not job or job['phase'] != 'offer': raise ValueError('There is no clip waiting for an answer.')
        job['phase'] = 'connecting' if accept else 'declining'
        proc.stdin.write('accept\n' if accept else 'reject\n'); proc.stdin.flush()


def cancel(h, kind):
    if kind not in ('send', 'receive'): raise ValueError('Unknown transfer.')
    with LOCK:
        STATE[kind] = None
        proc = PROCS.pop(kind, None)
    if proc:
        proc.kill()
        if kind == 'receive':  # remove half-received files
            proc.wait()
            for part in received_folder(h).glob('*.part'): part.unlink(missing_ok=True)


@atexit.register
def _stop_all():
    for proc in list(PROCS.values()): proc.kill()


def action(h, name, args):
    if name == 'share-install': install(h)
    elif name == 'share-cancel': cancel(h, args.get('kind'))
    else:
        if not installed(h): raise ValueError('Set up sharing first.')
        if name == 'share-send': start_send(h, args['id'])
        elif name == 'share-receive': start_receive(h, args.get('code'))
        elif name == 'share-answer': answer(bool(args.get('accept')))
        else: raise ValueError('Unknown action.')
