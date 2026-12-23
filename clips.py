"""Trim recordings, save clips from them, and keep a note on each recording.

Used by the Recordings page through recordings.action(). Cutting is done by
ffmpeg in a background job; progress shows up in /api/capture-status as
clipJobs. A trimmed original goes to the Recycle Bin, never deleted outright.
"""
import glob, os, re, shutil, subprocess, threading, time, uuid
from pathlib import Path

import recordings as R

ACTIONS = {'rec-note', 'rec-clip', 'rec-trim', 'rec-job-cancel', 'rec-job-dismiss'}
MUXER = {'.mp4': 'mp4', '.mkv': 'matroska', '.mov': 'mov', '.ts': 'mpegts', '.flv': 'flv'}
NO_WINDOW = 0x08000000 | 0x00004000  # CREATE_NO_WINDOW | BELOW_NORMAL_PRIORITY_CLASS (keeps games smooth)
JOBS = {}
JOBS_LOCK = threading.Lock()
FFMPEG = None  # overridable in tests


# ---------------------------------------------------------------- ffmpeg
def ffmpeg_candidates(h):
    with h.LOCK: saved = R.settings(h).get('ffmpegPath') or ''
    local = os.environ.get('LOCALAPPDATA') or str(Path.home() / 'AppData' / 'Local')
    found = [saved, shutil.which('ffmpeg') or '',
             str(Path(__file__).with_name('ffmpeg') / 'ffmpeg.exe'), str(Path(__file__).with_name('ffmpeg') / 'bin' / 'ffmpeg.exe'),
             os.path.join(local, 'Microsoft', 'WinGet', 'Links', 'ffmpeg.exe')]
    found += sorted(glob.glob(os.path.join(local, 'Microsoft', 'WinGet', 'Packages', '*FFmpeg*', '*', 'bin', 'ffmpeg.exe')), reverse=True)
    for base in (os.environ.get('ProgramFiles') or r'C:\Program Files', 'C:\\'):
        found.append(os.path.join(base, 'ffmpeg', 'bin', 'ffmpeg.exe'))
    found += [os.path.join(os.environ.get('ProgramData') or r'C:\ProgramData', 'chocolatey', 'bin', 'ffmpeg.exe'),
              str(Path.home() / 'scoop' / 'shims' / 'ffmpeg.exe')]
    return [f for f in found if f]

def ffmpeg(h):
    if FFMPEG: return FFMPEG
    exe = next((f for f in ffmpeg_candidates(h) if Path(f).is_file()), None)
    if not exe:
        raise ValueError('Trimming needs ffmpeg, which was not found. Install it with "winget install Gyan.FFmpeg", '
                         'or put ffmpeg.exe in the Vicehub\\ffmpeg folder, then try again.')
    with h.LOCK:
        s = R.settings(h)
        if s.get('ffmpegPath') != exe: s['ffmpegPath'] = exe; h.persist()
    return exe

def run_flags():
    return {'creationflags': NO_WINDOW} if os.name == 'nt' else {}

def duration(exe, path):
    """Length in seconds, read from ffmpeg's own report of the file."""
    out = subprocess.run([exe, '-hide_banner', '-nostdin', '-i', str(path)], capture_output=True, text=True,
                         encoding='utf-8', errors='replace', timeout=60, **run_flags()).stderr
    m = re.search(r'Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)', out)
    if not m: raise ValueError('ffmpeg could not read this video, so it cannot be trimmed.')
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))

def command(exe, src, temp, start, length, exact, muxer):
    cmd = [exe, '-hide_banner', '-nostdin', '-y', '-progress', 'pipe:1', '-nostats', '-ss', f'{start:.3f}', '-i', str(src),
           '-t', f'{length:.3f}', '-map', '0:v:0', '-map', '0:a?']
    if exact: cmd += ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k']
    else: cmd += ['-c', 'copy', '-avoid_negative_ts', 'make_zero']
    if muxer in ('mp4', 'mov'): cmd += ['-movflags', '+faststart']
    return cmd + ['-f', muxer, str(temp)]


# ---------------------------------------------------------------- helpers
def find(h, ident):
    """The listing entry for a recording id, refreshed from disk."""
    R.path_for(h, ident)
    data = R.listing(h, R.live_status(h))
    rec = next((r for g in data['groups'] for r in g['recordings'] if r['id'] == ident), None)
    if not rec: raise ValueError('Recording is no longer available. Refresh the list.')
    return rec

def seconds(value, label):
    try: v = float(value)
    except (TypeError, ValueError): raise ValueError(label + ' must be a time in the video.')
    if v != v or v < 0: raise ValueError(label + ' must be a time in the video.')
    return v

def clean_name(raw, fallback):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '', str(raw or '')).strip().rstrip('. ')
    if name.lower().endswith(tuple(R.VIDEO_EXT)): name = name.rsplit('.', 1)[0]
    return name[:120] or fallback

def recycle(path, extra_flags=0):
    """Send a file to the Recycle Bin (Windows). Elsewhere it is kept in a trash folder."""
    path = Path(path)
    if os.name != 'nt':
        trash = path.parent / '.trash'; trash.mkdir(exist_ok=True)
        os.replace(path, R.unique(trash / path.name)); return
    import ctypes
    from ctypes import wintypes
    class OP(ctypes.Structure):
        _fields_ = [('hwnd', wintypes.HWND), ('wFunc', wintypes.UINT), ('pFrom', wintypes.LPCWSTR), ('pTo', wintypes.LPCWSTR),
                    ('fFlags', ctypes.c_ushort), ('fAnyOperationsAborted', wintypes.BOOL), ('hNameMappings', ctypes.c_void_p),
                    ('lpszProgressTitle', wintypes.LPCWSTR)]
    for attempt in range(6):  # the hub's own player can hold the file for a moment
        op = OP(None, 3, str(path.resolve()) + '\0', None, 0x40 | 0x10 | 0x04 | 0x400 | extra_flags, False, None, None)
        if ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) == 0 and not op.fAnyOperationsAborted and not path.exists(): return
        time.sleep(0.5)
    raise OSError('Windows would not move the original to the Recycle Bin (is it open in another app?).')

def clock(s):
    s = int(round(s)); return (f'{s // 3600}:{s % 3600 // 60:02d}' if s >= 3600 else str(s // 60)) + f':{s % 60:02d}'

def bump():
    m = R.MONITOR
    if m:
        with m.lock: m.changed += 1

def jobs():
    now = time.time()
    with JOBS_LOCK:
        for k in [k for k, j in JOBS.items() if j['state'] != 'running' and now - j['ended'] > 1800]: JOBS.pop(k)
        return [{k: v for k, v in j.items() if not k.startswith('_')} for j in JOBS.values()]


# ---------------------------------------------------------------- actions
def action(h, name, args):
    if name == 'rec-note': return set_note(h, args)
    if name in ('rec-job-cancel', 'rec-job-dismiss'):
        with JOBS_LOCK: job = JOBS.get(args.get('job'))
        if not job: return
        if name == 'rec-job-dismiss':
            if job['state'] != 'running':
                with JOBS_LOCK: JOBS.pop(job['id'], None)
            return
        job['_cancel'] = True
        proc = job.get('_proc')
        if proc and proc.poll() is None: proc.kill()
        return
    return start_cut(h, name, args)

def set_note(h, args):
    path = R.path_for(h, args.get('id'))
    note = str(args.get('note') or '').replace('\r\n', '\n').strip()
    if len(note) > 4000: raise ValueError('Keep notes under 4,000 characters.')
    with R.INDEX_LOCK:
        index = R.load_index(h)
        rec = index['records'].setdefault(R.norm(path), dict(path=str(path)))
        if note: rec['note'] = note
        else: rec.pop('note', None)
        R.save_index(h, index)

def start_cut(h, name, args):
    import projects
    rec = find(h, args.get('id'))
    if rec['live']: raise ValueError('This video is still recording. Trim it after OBS stops.')
    with JOBS_LOCK:
        if any(j['rec'] == rec['id'] and j['state'] == 'running' for j in JOBS.values()):
            raise ValueError('This recording is already being cut. Wait for it to finish.')
    exe = ffmpeg(h)
    src = Path(rec['path'])
    total = duration(exe, src)
    start, end = seconds(args.get('start'), 'Start'), seconds(args.get('end'), 'End')
    end = min(end, total)
    if start >= end - 0.2: raise ValueError('The end has to be after the start (at least a fraction of a second).')
    project_arg = str(args.get('project') or '').strip()
    if name == 'rec-trim' and not project_arg and start < 0.05 and end > total - 0.05:
        raise ValueError('That keeps the whole video, so there is nothing to trim.')
    exact = bool(args.get('exact', True))
    ext = src.suffix.lower() if src.suffix.lower() in MUXER else '.mp4'
    proj_dir = projects.ensure_project(h, project_arg) if project_arg else None
    if proj_dir is not None:
        fallback = src.stem + (' clip' if name == 'rec-clip' else '')
        dest = R.unique(proj_dir / (clean_name(args.get('name'), fallback) + ext))
    elif name == 'rec-clip':
        dest = R.unique(src.with_name(clean_name(args.get('name'), src.stem + ' clip') + ext))
    else:
        dest = src.with_suffix(ext)
        if dest != src and dest.exists(): raise ValueError(dest.name + ' already exists next to this video.')
    temp = dest.with_name(dest.name + '.vicehub-partial')
    job = dict(id=uuid.uuid4().hex[:12], rec=rec['id'], kind='clip' if name == 'rec-clip' else 'trim', source=src.name, output=dest.name,
               project=proj_dir.name if proj_dir else '', _proj_dir=proj_dir, _add_to_timeline=bool(args.get('addToTimeline', False)),
               start=start, end=end, exact=exact, progress=0.0, state='running', error='', started=time.time(), ended=0)
    with JOBS_LOCK: JOBS[job['id']] = job
    threading.Thread(target=work, args=(h, job, exe, rec, src, dest, temp, command(exe, src, temp, start, end - start, exact, MUXER[ext])), daemon=True).start()

def work(h, job, exe, rec, src, dest, temp, cmd):
    length = job['end'] - job['start']
    log = Path(str(temp) + '.log')
    try:
        with log.open('w', encoding='utf-8', errors='replace') as err:
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=err, text=True, encoding='utf-8', errors='replace', **run_flags())
            job['_proc'] = proc
            for line in proc.stdout:
                m = re.match(r'out_time_(?:us|ms)=(\d+)', line.strip())
                if m: job['progress'] = round(min(0.99, int(m.group(1)) / 1e6 / length), 3)
            code = proc.wait()
        if job.get('_cancel'): raise InterruptedError
        if code != 0 or not temp.is_file() or temp.stat().st_size == 0:
            tail = [l.strip() for l in log.read_text(encoding='utf-8', errors='replace').splitlines() if l.strip()][-3:]
            raise RuntimeError('ffmpeg could not cut this video. ' + ' '.join(tail)[-300:])
        finish(h, job, rec, src, dest, temp)
        job['progress'], job['state'] = 1.0, 'done'
    except InterruptedError:
        job['state'] = 'cancelled'
    except Exception as e:
        job['state'], job['error'] = 'error', str(e)
    finally:
        job.pop('_proc', None); job['ended'] = time.time()
        for p in (temp, log):
            try: p.unlink(missing_ok=True)
            except OSError: pass
        bump()

def finish(h, job, rec, src, dest, temp):
    import projects
    start, end = job['start'], job['end']
    cut_start, cut_end = rec['start'] + start, rec['start'] + end
    proj_dir = job.get('_proj_dir')
    if proj_dir is not None:
        if job['kind'] == 'trim':
            recycle(src)
            with R.INDEX_LOCK:
                index = R.load_index(h)
                index['records'].pop(R.norm(src), None)
                R.save_index(h, index)
        temp.replace(dest)
        projects.copy_or_slice_fps(h, rec, cut_start, cut_end, dest)
        projects.register_clip(
            h, proj_dir, dest,
            source_name=src.name, launcher=rec['launcher'] or '',
            start=start, end=end, rec_start=cut_start, rec_stop=cut_end,
            note=rec.get('note', ''),
            add_to_timeline=bool(job.get('_add_to_timeline')),
        )
        if job['kind'] == 'clip':
            message = 'Saved clip ' + dest.name + ' into project ' + proj_dir.name
        else:
            message = 'Trimmed ' + src.name + ' into project ' + proj_dir.name + ' (original in the Recycle Bin)'
        with h.LOCK: h.event(message); h.persist()
        return

    with R.INDEX_LOCK:
        index = R.load_index(h)
        old = index['records'].get(R.norm(src), {})
        base = dict(launcher=rec['launcher'] or '', source=old.get('source') or ('clip' if job['kind'] == 'clip' else 'manual'))
        if job['kind'] == 'clip':
            temp.replace(dest)
            projects.copy_or_slice_fps(h, rec, cut_start, cut_end, dest)
            index['records'][R.norm(dest)] = dict(base, path=str(dest), source='clip', start=cut_start, stop=cut_end,
                                                  clip=dict(of=src.name, start=round(start, 2), end=round(end, 2)))
            message = 'Saved clip ' + dest.name + ' from ' + src.name
        else:
            recycle(src)
            try: temp.replace(dest)
            except OSError:  # never lose the cut once the original is in the Recycle Bin
                dest = R.unique(dest.with_name(dest.stem + ' trimmed' + dest.suffix)); temp.replace(dest); job['output'] = dest.name
            projects.copy_or_slice_fps(h, rec, cut_start, cut_end, dest)
            entry = index['records'].pop(R.norm(src), None) or {}
            trims = entry.get('trims', []) + [dict(start=round(start, 2), end=round(end, 2), at=time.time())]
            index['records'][R.norm(dest)] = dict(base, **{k: v for k, v in entry.items() if k not in ('path', 'start', 'stop', 'trims')},
                                                  path=str(dest), start=cut_start, stop=cut_end, trims=trims)
            message = 'Trimmed ' + src.name + ' to ' + clock(end - start) + ' (original in the Recycle Bin)'
        R.save_index(h, index)
    with h.LOCK: h.event(message); h.persist()
