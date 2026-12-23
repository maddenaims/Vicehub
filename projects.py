"""Named project folders, FPS-preserving clip sidecars, and multi-clip timeline editor.

Projects live under <recordings_root>\\Projects\\<ProjectName>\\. Each project folder
contains:
- project.json: extensible manifest of clips and timeline tracks
- clip video files (*.mp4, *.mkv, ...)
- sliced CapFrameX sidecars (<clip_stem>.fps.json, ...) and base FPS (<clip_stem>.basefps.json)
- exports/: rendered multi-clip timeline videos with merged .fps.json sidecars
"""
import base64, json, os, re, shutil, subprocess, threading, time, uuid
from datetime import datetime, timezone
from pathlib import Path

import recordings as R

ACTIONS = {
    'proj-create', 'proj-save-editor', 'proj-rename', 'proj-delete', 'proj-open-folder',
    'proj-add-recording', 'proj-remove-clip', 'proj-add-audio', 'proj-remove-audio',
    'proj-add-media', 'proj-remove-media', 'proj-save-image',
    'proj-timeline-save', 'proj-export', 'proj-export-cancel', 'proj-export-dismiss',
}

AUDIO_EXT = {'.mp3', '.wav', '.m4a', '.aac', '.ogg', '.flac'}
IMAGE_EXT = {'.png', '.jpg', '.jpeg', '.webp'}
TRANSITIONS = {'none', 'fade', 'fadeblack', 'wipeleft', 'wiperight'}
OVERLAY_ANIMS = {'none', 'fade', 'slide-left', 'slide-right', 'slide-up', 'slide-down', 'pop'}
OVERLAY_POSITIONS = {'top-left': 7, 'top-right': 9, 'bottom-left': 1, 'bottom-right': 3}

PROJ_LOCK = threading.RLock()
EXPORT_JOBS = {}
EXPORT_LOCK = threading.Lock()
_proj_paths = {}


# ---------------------------------------------------------------- helpers
def projects_root(h):
    with h.LOCK:
        root = Path(R.settings(h)['root'])
    return root / 'Projects'

def clean_project_name(raw):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '', str(raw or '')).strip().strip('. ')
    if not name or name.lower() in ('.', '..', 'exports', 'projects', 'audio'):
        raise ValueError('Enter a valid project folder name.')
    return name[:80]

def utc_iso(ts):
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ')

def project_dir_for(h, ident):
    root = projects_root(h)
    if not root.is_dir():
        raise ValueError('Project not found.')
    for entry in root.iterdir():
        if not entry.is_dir():
            continue
        if R.rid(entry) == ident or entry.name.lower() == str(ident or '').strip().lower():
            return entry
    raise ValueError('Project not found.')

def default_manifest(name):
    now = time.time()
    return {
        'version': 3,
        'name': name,
        'created': now,
        'updated': now,
        'clips': [],
        'audioClips': [],
        'mediaClips': [],
        'timeline': {
            'tracks': [
                {'id': 'v1', 'type': 'video', 'name': 'Video 1', 'muted': False, 'volume': 1.0, 'items': []},
                {'id': 'a1', 'type': 'audio', 'name': 'Audio 1', 'muted': False, 'volume': 1.0, 'items': []},
                {'id': 'ov1', 'type': 'overlay', 'name': 'Media 1', 'muted': False, 'volume': 1.0, 'items': []},
            ]
        },
    }

def load_manifest(folder):
    mf = folder / 'project.json'
    data = R.load_json(mf, None)
    if not isinstance(data, dict):
        data = default_manifest(folder.name)
    data.setdefault('version', 3)
    data['name'] = folder.name
    data.setdefault('created', time.time())
    data.setdefault('updated', time.time())
    data.setdefault('clips', [])
    data.setdefault('audioClips', [])
    data.setdefault('mediaClips', [])
    tl = data.setdefault('timeline', {})
    tracks = tl.setdefault('tracks', [])
    if not any(tr.get('type') == 'video' for tr in tracks):
        tracks.insert(0, {'id': 'v1', 'type': 'video', 'name': 'Video 1', 'muted': False, 'volume': 1.0, 'items': []})
    if not any(tr.get('type') == 'audio' for tr in tracks):
        tracks.append({'id': 'a1', 'type': 'audio', 'name': 'Audio 1', 'muted': False, 'volume': 1.0, 'items': []})
    if not any(tr.get('type') == 'overlay' for tr in tracks):
        tracks.append({'id': 'ov1', 'type': 'overlay', 'name': 'Media 1', 'muted': False, 'volume': 1.0, 'items': []})
    for tr in tracks:
        tr.setdefault('items', [])
        tr.setdefault('muted', False)
        tr.setdefault('volume', 1.0)
    return data

def save_manifest(folder, data):
    data['updated'] = time.time()
    folder.mkdir(parents=True, exist_ok=True)
    R.save_json(folder / 'project.json', data)

def ensure_project(h, raw_name):
    """Find an existing project folder by id or name, or create a new named project folder."""
    with PROJ_LOCK:
        root = projects_root(h)
        root.mkdir(parents=True, exist_ok=True)
        # Check if raw_name matches an existing project id or exact folder name
        if root.is_dir():
            for entry in root.iterdir():
                if entry.is_dir() and (R.rid(entry) == raw_name or entry.name.lower() == str(raw_name or '').strip().lower()):
                    if not (entry / 'project.json').exists():
                        save_manifest(entry, default_manifest(entry.name))
                    return entry
        name = clean_project_name(raw_name)
        folder = root / name
        folder.mkdir(parents=True, exist_ok=True)
        if not (folder / 'project.json').exists():
            save_manifest(folder, default_manifest(name))
        return folder


# ---------------------------------------------------------------- FPS slicing & preservation
def _extract_frametimes(cap_path):
    """Return (info_dict, frametimes_ms, cap_start_epoch, cap_end_epoch) or None."""
    try:
        d = json.loads(Path(cap_path).read_text(encoding='utf-8-sig'))
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict):
        return None
    info = d.get('Info') or {}
    times = []
    for run in d.get('Runs') or []:
        data = (run or {}).get('CaptureData') or {}
        times.extend(x for x in data.get('MsBetweenPresents') or [] if isinstance(x, (int, float)) and x > 0)
    if not times:
        return None
    total = sum(times) / 1000.0
    end = R.parse_utc(info.get('CreationDate')) or Path(cap_path).stat().st_mtime
    return info, times, end - total, end

def slice_capframex_file(src_json, cut_start, cut_end, dest_json):
    """Slice a CapFrameX JSON capture to [cut_start, cut_end] epoch seconds and write a valid sidecar."""
    extracted = _extract_frametimes(src_json)
    if not extracted:
        return False
    info, times, cap_start, cap_end = extracted
    if cut_end <= cap_start or cut_start >= cap_end:
        return False
    sliced = []
    t = cap_start
    slice_end = cap_start
    for ft in times:
        ft_s = ft / 1000.0
        t_next = t + ft_s
        if t_next > cut_start and t < cut_end:
            sliced.append(ft)
            slice_end = t_next
        t = t_next
        if t >= cut_end:
            break
    if not sliced:
        return False
    new_info = dict(info)
    new_info['Id'] = str(uuid.uuid4())
    new_info['CreationDate'] = utc_iso(slice_end)
    payload = {
        'Info': new_info,
        'Runs': [{'CaptureData': {'MsBetweenPresents': sliced}}],
    }
    dest_json = Path(dest_json)
    dest_json.parent.mkdir(parents=True, exist_ok=True)
    R.save_json(dest_json, payload)
    return True

def base_sidecar_path(video_path):
    v = Path(video_path)
    return v.with_name(v.stem + '.basefps.json')

def load_base_sidecar(video_path):
    p = base_sidecar_path(video_path)
    if not p.is_file():
        return None
    d = R.load_json(p, None)
    if not isinstance(d, dict) or not d.get('samples'):
        return None
    return d

def slice_base_fps(h, src_video, cut_start, cut_end, dest_video):
    """Preserve game-fps.json (or existing .basefps.json) samples overlapping [cut_start, cut_end]."""
    samples = []
    presenter = False
    process = ''
    launcher = ''
    existing = load_base_sidecar(src_video) if src_video else None
    if existing:
        all_s = existing.get('samples', [])
        samples = [(t, v) for t, v in all_s if cut_start <= t <= cut_end]
        if not samples:
            samples = [(t, v) for t, v in all_s if cut_start - 1 <= t <= cut_end + 1]
        presenter = bool(existing.get('presenter'))
        process = existing.get('process', '')
        launcher = existing.get('launcher', '')
    else:
        sessions = R.load_json(h.DATA / 'game-fps.json', [])
        hit = [x for x in sessions if x.get('end', 0) >= cut_start and x.get('start', 0) <= cut_end]
        samples = [(t, v) for x in hit for t, v in x.get('samples', []) if cut_start <= t <= cut_end]
        if not samples:
            samples = [(t, v) for x in hit for t, v in x.get('samples', []) if cut_start - 1 <= t <= cut_end + 1]
        presenter = any(x.get('presenter') for x in hit)
        process = next((x.get('process', '') for x in hit if x.get('process')), '')
        launcher = next((x.get('launcher', '') for x in hit if x.get('launcher')), '')
    if not samples:
        return False
    out = {
        'start': cut_start,
        'end': cut_end,
        'samples': samples,
        'presenter': presenter,
        'process': process,
        'launcher': launcher,
    }
    R.save_json(base_sidecar_path(dest_video), out)
    return True

def copy_or_slice_fps(h, rec, cut_start, cut_end, dest_video):
    """Write sliced CapFrameX .fps.json and .basefps.json sidecars next to dest_video."""
    dest_video = Path(dest_video)
    src_video = Path(rec['path']) if rec.get('path') else None
    written = 0
    for cap in rec.get('captures') or []:
        cap_path = cap.get('path')
        if not cap_path or not Path(cap_path).is_file():
            continue
        suffix = '.fps.json' if written == 0 else f'.fps-{written + 1}.json'
        target = dest_video.with_name(dest_video.stem + suffix)
        if R.norm(cap_path) == R.norm(target):
            # In-place trim on same filename: write via temp
            tmp = target.with_name(target.name + '.slice-tmp')
            if slice_capframex_file(cap_path, cut_start, cut_end, tmp):
                tmp.replace(target)
                written += 1
            else:
                tmp.unlink(missing_ok=True)
        else:
            if slice_capframex_file(cap_path, cut_start, cut_end, target):
                written += 1
    slice_base_fps(h, src_video, cut_start, cut_end, dest_video)
    return written

def copy_full_fps(h, rec, dest_video):
    """Copy full FPS sidecars (and base FPS) for a whole recording/clip copied into a project."""
    dest_video = Path(dest_video)
    src_video = Path(rec['path'])
    written = 0
    for cap in rec.get('captures') or []:
        cap_path = cap.get('path')
        if not cap_path or not Path(cap_path).is_file():
            continue
        suffix = '.fps.json' if written == 0 else f'.fps-{written + 1}.json'
        target = dest_video.with_name(dest_video.stem + suffix)
        extracted = _extract_frametimes(cap_path)
        if extracted:
            info, times, _, _ = extracted
            new_info = dict(info)
            new_info['Id'] = str(uuid.uuid4())
            R.save_json(target, {'Info': new_info, 'Runs': [{'CaptureData': {'MsBetweenPresents': times}}]})
            written += 1
        else:
            try:
                shutil.copy2(cap_path, target)
                written += 1
            except OSError:
                pass
    slice_base_fps(h, src_video, rec.get('start', 0), rec.get('stop', 0), dest_video)
    return written


# ---------------------------------------------------------------- clip registration
def register_clip(h, folder, video_path, source_name='', launcher='', start=0.0, end=0.0,
                  rec_start=0.0, rec_stop=0.0, note='', add_to_timeline=False):
    """Add a video file inside `folder` to project.json (and optionally to track v1)."""
    video_path = Path(video_path)
    duration = max(0.0, round(end - start, 3)) if end > start else max(0.0, round(rec_stop - rec_start, 3))
    with PROJ_LOCK:
        data = load_manifest(folder)
        clip_id = R.rid(video_path)
        existing = next((c for c in data['clips'] if c.get('file', '').lower() == video_path.name.lower()), None)
        entry = {
            'id': clip_id,
            'file': video_path.name,
            'name': video_path.stem,
            'source': source_name or video_path.name,
            'launcher': launcher or '',
            'start': round(start, 2),
            'end': round(end, 2),
            'duration': duration,
            'recStart': rec_start or time.time(),
            'recStop': rec_stop or (rec_start + duration if rec_start else time.time()),
            'addedAt': time.time(),
            'note': note or '',
        }
        if existing:
            existing.update(entry)
        else:
            data['clips'].append(entry)
        if add_to_timeline:
            v1 = data['timeline']['tracks'][0]
            v1['items'].append({
                'id': uuid.uuid4().hex[:10],
                'clipId': clip_id,
                'in': 0.0,
                'out': duration if duration > 0 else None,
            })
        save_manifest(folder, data)
    return clip_id


# ---------------------------------------------------------------- listing & hydration
def _probe_duration(h, video_path):
    try:
        import clips
        exe = clips.ffmpeg(h)
        return round(clips.duration(exe, video_path), 2)
    except Exception:
        return 0.0

def hydrate_project(h, folder):
    data = load_manifest(folder)
    pid = R.rid(folder)
    # Also discover any video files sitting in the project folder not yet in manifest
    known_files = {c['file'].lower() for c in data['clips'] if c.get('file')}
    dirty = False
    for entry in sorted(folder.iterdir()):
        if entry.is_file() and entry.suffix.lower() in R.VIDEO_EXT and entry.name.lower() not in known_files:
            st = entry.stat()
            dur = _probe_duration(h, entry)
            data['clips'].append({
                'id': R.rid(entry),
                'file': entry.name,
                'name': entry.stem,
                'source': entry.name,
                'launcher': '',
                'start': 0.0,
                'end': dur,
                'duration': dur,
                'recStart': R.birth(st),
                'recStop': R.birth(st) + dur,
                'addedAt': st.st_mtime,
                'note': '',
            })
            known_files.add(entry.name.lower())
            dirty = True

    # Gather all CapFrameX sidecars for clips in this project
    sidecar_paths = []
    valid_clips = []
    for c in data['clips']:
        vp = folder / c['file']
        if not vp.is_file():
            continue
        c['id'] = R.rid(vp)
        if not c.get('duration'):
            c['duration'] = _probe_duration(h, vp)
            if c['duration']:
                dirty = True
        cars = R.sidecars(vp)
        sidecar_paths.extend(cars)
        valid_clips.append((c, vp, cars))

    if dirty:
        save_manifest(folder, data)

    # Compute CapFrameX stats for sidecars
    cap_by_key = {}
    if sidecar_paths:
        for cap in R.all_captures(h, sidecar_paths):
            cap_by_key[R.norm(cap['path'])] = cap

    sessions = R.load_json(h.DATA / 'game-fps.json', [])
    clips_out = []
    clip_map = {}
    for c, vp, cars in valid_clips:
        st = vp.stat()
        caps = [cap_by_key[R.norm(sp)] for sp in cars if R.norm(sp) in cap_by_key]
        base_sc = load_base_sidecar(vp)
        if base_sc:
            base_summary = R.summarize(base_sc.get('samples', []))
        else:
            a, b = c.get('recStart', 0), c.get('recStop', 0)
            hit = [x for x in sessions if x.get('end', 0) >= a and x.get('start', 0) <= b] if a and b else []
            samples = [(t, v) for x in hit for t, v in x.get('samples', []) if a <= t <= b]
            base_summary = R.summarize(samples)
        for cap in caps:
            cap = dict(cap)
            cap['base'] = base_summary
            cap['measures'] = 'screen' if cap.get('process', '').lower() in R.PRESENTERS else 'game'
        # Rebuild caps with base attached
        caps_enriched = []
        for cap in caps:
            ce = dict(cap)
            ce['base'] = base_summary
            ce['measures'] = 'screen' if ce.get('process', '').lower() in R.PRESENTERS else 'game'
            caps_enriched.append(ce)
        primary_fps = caps_enriched[0] if caps_enriched else None
        base_series = base_summary['series'] if base_summary else []
        prim_series = primary_fps['series'] if primary_fps else []
        prim_ft = (primary_fps.get('ftSeries') if primary_fps else None) or [round(1000.0 / f, 1) for f in prim_series if f and f > 0]
        prim_base_ft = (primary_fps.get('baseFtSeries') if primary_fps else None) or []
        base_ft_from_summary = [round(1000.0 / f, 1) for f in base_series if f and f > 0]
        has_fg = False
        if primary_fps and base_ft_from_summary and (
            primary_fps.get('measures') == 'screen'
            or primary_fps.get('frameGen')
            or (base_summary.get('avg') and primary_fps.get('avg', 0) > base_summary['avg'] * 1.15)
        ):
            has_fg = True
            base_ft_series = prim_base_ft or base_ft_from_summary
            fg_ft_series = prim_ft
        elif primary_fps and primary_fps.get('frameGen') and prim_base_ft:
            has_fg = True
            base_ft_series = prim_base_ft
            fg_ft_series = prim_ft
        else:
            base_ft_series = prim_ft or base_ft_from_summary
            fg_ft_series = []
        hydrated = {
            'id': c['id'],
            'file': c['file'],
            'name': c.get('name') or vp.stem,
            'path': str(vp),
            'size': st.st_size,
            'duration': round(float(c.get('duration') or 0), 2),
            'source': c.get('source', ''),
            'launcher': c.get('launcher', ''),
            'start': c.get('start', 0.0),
            'end': c.get('end', 0.0),
            'recStart': c.get('recStart', 0.0),
            'recStop': c.get('recStop', 0.0),
            'addedAt': c.get('addedAt', st.st_mtime),
            'note': c.get('note', ''),
            'captures': caps_enriched,
            'base': base_summary,
            'fpsAvg': primary_fps['avg'] if primary_fps else (base_summary['avg'] if base_summary else None),
            'fpsP1': primary_fps['p1'] if primary_fps else None,
            'fpsP01': primary_fps['p01'] if primary_fps else None,
            'fpsSeries': prim_series or base_series,
            'ftSeries': prim_ft or base_ft_from_summary,
            'hasFg': has_fg,
            'baseFtSeries': base_ft_series,
            'fgFtSeries': fg_ft_series,
        }
        clips_out.append(hydrated)
        clip_map[hydrated['id']] = hydrated
        _proj_paths[hydrated['id']] = str(vp)

    # Discover & hydrate audio clips in folder/audio/ (or folder root)
    audio_dir = folder / 'audio'
    known_audio = {a.get('file', '').lower() for a in data.get('audioClips', []) if a.get('file')}
    audio_dirty = False
    for search_dir, prefix in ((audio_dir, 'audio/'), (folder, '')):
        if not search_dir.is_dir():
            continue
        for entry in sorted(search_dir.iterdir()):
            if entry.is_file() and entry.suffix.lower() in AUDIO_EXT:
                rel = prefix + entry.name
                if rel.lower() not in known_audio:
                    dur = _probe_duration(h, entry)
                    data['audioClips'].append({
                        'id': R.rid(entry),
                        'file': rel,
                        'name': entry.stem,
                        'duration': dur,
                        'addedAt': entry.stat().st_mtime,
                    })
                    known_audio.add(rel.lower())
                    audio_dirty = True

    audio_out = []
    audio_map = {}
    for ac in data.get('audioClips', []):
        ap = folder / ac['file']
        if not ap.is_file():
            continue
        ac['id'] = R.rid(ap)
        if not ac.get('duration'):
            ac['duration'] = _probe_duration(h, ap)
            if ac['duration']:
                audio_dirty = True
        st = ap.stat()
        ha = {
            'id': ac['id'],
            'file': ac['file'],
            'name': ac.get('name') or ap.stem,
            'path': str(ap),
            'size': st.st_size,
            'duration': round(float(ac.get('duration') or 0), 2),
            'addedAt': ac.get('addedAt', st.st_mtime),
        }
        audio_out.append(ha)
        audio_map[ha['id']] = ha
        _proj_paths[ha['id']] = str(ap)

    # Discover and hydrate image/PNG media clips in media/
    media_dir = folder / 'media'
    known_media = {m['file'].lower() for m in data.get('mediaClips', []) if 'file' in m}
    media_dirty = False
    if media_dir.is_dir():
        for entry in sorted(media_dir.iterdir(), key=lambda p: p.stat().st_mtime):
            if entry.is_file() and entry.suffix.lower() in IMAGE_EXT:
                rel = 'media/' + entry.name
                if rel.lower() not in known_media:
                    data['mediaClips'].append({
                        'id': R.rid(entry),
                        'file': rel,
                        'name': entry.stem,
                        'addedAt': entry.stat().st_mtime,
                    })
                    known_media.add(rel.lower())
                    media_dirty = True

    media_out = []
    media_map = {}
    for mc in data.get('mediaClips', []):
        mp = folder / mc['file']
        if not mp.is_file():
            continue
        mc['id'] = R.rid(mp)
        st = mp.stat()
        hm = {
            'id': mc['id'],
            'file': mc['file'],
            'name': mc.get('name') or mp.stem,
            'path': str(mp),
            'size': st.st_size,
            'ext': mp.suffix.lower(),
            'addedAt': mc.get('addedAt', st.st_mtime),
        }
        media_out.append(hm)
        media_map[hm['id']] = hm
        _proj_paths[hm['id']] = str(mp)

    if audio_dirty or media_dirty:
        save_manifest(folder, data)

    # Hydrate timeline tracks & compute aggregate timeline FPS metrics
    tracks_out = []
    total_dur = 0.0
    weighted_fps_num = 0.0
    weighted_fps_den = 0.0
    p1_vals = []
    p01_vals = []
    for tr in data['timeline']['tracks']:
        tr_type = tr.get('type', 'video')
        tr_muted = bool(tr.get('muted', False))
        tr_vol = max(0.0, min(2.0, round(float(tr.get('volume', 1.0)), 2)))
        items_out = []
        if tr_type == 'audio':
            track_end = 0.0
            for it in tr.get('items', []):
                ac = audio_map.get(it.get('audioId'))
                if not ac:
                    continue
                cin = max(0.0, float(it.get('in') or 0.0))
                cout = float(it['out']) if it.get('out') is not None else ac['duration']
                if ac['duration'] > 0:
                    cout = min(cout, ac['duration'])
                if cout <= cin:
                    cin, cout = 0.0, ac['duration']
                dur = max(0.1, round(cout - cin, 2))
                offset = max(0.0, round(float(it.get('offset') or 0.0), 2))
                vol = max(0.0, min(2.0, round(float(it.get('volume', 1.0)), 2)))
                items_out.append({
                    'id': it.get('id') or uuid.uuid4().hex[:10],
                    'audioId': ac['id'],
                    'name': ac['name'],
                    'in': round(cin, 2),
                    'out': round(cout, 2),
                    'offset': offset,
                    'duration': dur,
                    'volume': vol,
                    'muted': bool(it.get('muted', False)),
                })
                track_end = max(track_end, offset + dur)
            tracks_out.append({
                'id': tr.get('id', 'a1'),
                'type': 'audio',
                'name': tr.get('name', 'Audio 1'),
                'muted': tr_muted,
                'volume': tr_vol,
                'items': items_out,
            })
            total_dur = max(total_dur, track_end)
            continue

        if tr_type == 'overlay':
            track_end = 0.0
            for it in tr.get('items', []):
                mc = media_map.get(it.get('mediaId'))
                if not mc:
                    continue
                offset = max(0.0, round(float(it.get('offset') or 0.0), 2))
                dur = max(0.2, round(float(it.get('duration') or 4.0), 2))
                x = max(0.0, min(0.95, round(float(it.get('x') if it.get('x') is not None else 0.08), 4)))
                y = max(0.0, min(0.95, round(float(it.get('y') if it.get('y') is not None else 0.08), 4)))
                scale = max(0.05, min(1.5, round(float(it.get('scale') if it.get('scale') is not None else 0.32), 3)))
                opacity = max(0.05, min(1.0, round(float(it.get('opacity') if it.get('opacity') is not None else 1.0), 2)))
                anim_in = str(it.get('animIn') or 'fade')
                if anim_in not in OVERLAY_ANIMS:
                    anim_in = 'fade'
                anim_out = str(it.get('animOut') or 'fade')
                if anim_out not in OVERLAY_ANIMS:
                    anim_out = 'fade'
                anim_dur = max(0.1, min(2.0, round(float(it.get('animDur') or 0.4), 2)))
                pin_clip_id = str(it.get('pinClipId') or '').strip()[:32] or None
                pin_offset = None
                if pin_clip_id is not None and it.get('pinOffset') is not None:
                    pin_offset = max(0.0, round(float(it.get('pinOffset') or 0.0), 3))
                items_out.append({
                    'id': it.get('id') or uuid.uuid4().hex[:10],
                    'mediaId': mc['id'],
                    'name': mc['name'],
                    'offset': offset,
                    'duration': dur,
                    'x': x,
                    'y': y,
                    'scale': scale,
                    'opacity': opacity,
                    'animIn': anim_in,
                    'animOut': anim_out,
                    'animDur': anim_dur,
                    'hidden': bool(it.get('hidden', False)),
                    'pinClipId': pin_clip_id,
                    'pinOffset': pin_offset,
                })
                track_end = max(track_end, offset + dur)
            tracks_out.append({
                'id': tr.get('id', 'ov1'),
                'type': 'overlay',
                'name': tr.get('name', 'Media 1'),
                'muted': tr_muted,
                'volume': tr_vol,
                'items': items_out,
            })
            total_dur = max(total_dur, track_end)
            continue

        cursor = 0.0
        prev_dur = 0.0
        for idx, it in enumerate(tr.get('items', [])):
            cl = clip_map.get(it.get('clipId'))
            if not cl:
                continue
            cin = max(0.0, float(it.get('in') or 0.0))
            cout = float(it['out']) if it.get('out') is not None else cl['duration']
            if cl['duration'] > 0:
                cout = min(cout, cl['duration'])
            if cout <= cin:
                cin, cout = 0.0, cl['duration']
            dur = max(0.1, round(cout - cin, 2))
            trans = str(it.get('transition') or 'none')
            if idx == 0 or trans not in TRANSITIONS:
                trans = 'none'
            td = 0.0
            if trans != 'none':
                raw_td = float(it.get('transitionDuration') or 0.5)
                max_td = min(2.5, prev_dur * 0.45, dur * 0.45)
                if max_td >= 0.15:
                    td = round(max(0.15, min(raw_td, max_td)), 2)
                else:
                    trans = 'none'
            if td > 0:
                cursor = max(0.0, cursor - td)
            # Slice series proportionally if item is trimmed on timeline
            def _slice_series(arr):
                if arr and cl['duration'] > 0 and (cin > 0.05 or cout < cl['duration'] - 0.05):
                    n = len(arr)
                    i0 = max(0, min(n - 1, int(round(cin / cl['duration'] * n))))
                    i1 = max(i0 + 1, min(n, int(round(cout / cl['duration'] * n))))
                    return arr[i0:i1]
                return arr

            series = _slice_series(cl['fpsSeries'] or [])
            ft_series = _slice_series(cl.get('ftSeries') or [])
            base_ft_series = _slice_series(cl.get('baseFtSeries') or [])
            fg_ft_series = _slice_series(cl.get('fgFtSeries') or [])
            cvol = max(0.0, min(2.0, round(float(it.get('volume') if it.get('volume') is not None else 1.0), 2)))
            fi = max(0.0, min(10.0, round(float(it.get('fadeIn') or 0.0), 2)))
            fo = max(0.0, min(10.0, round(float(it.get('fadeOut') or 0.0), 2)))
            items_out.append({
                'id': it.get('id') or uuid.uuid4().hex[:10],
                'clipId': cl['id'],
                'in': round(cin, 2),
                'out': round(cout, 2),
                'offset': round(cursor, 2),
                'duration': dur,
                'transition': trans,
                'transitionDuration': td,
                'volume': cvol,
                'captions': _captions(it.get('captions')),
                'fadeIn': fi,
                'fadeOut': fo,
                'fpsSeries': series,
                'ftSeries': ft_series,
                'hasFg': bool(cl.get('hasFg')),
                'baseFtSeries': base_ft_series,
                'fgFtSeries': fg_ft_series,
            })
            cursor += dur
            prev_dur = dur
            if cl['fpsAvg'] is not None:
                weighted_fps_num += cl['fpsAvg'] * dur
                weighted_fps_den += dur
            if cl['fpsP1'] is not None:
                p1_vals.append(cl['fpsP1'])
            if cl['fpsP01'] is not None:
                p01_vals.append(cl['fpsP01'])
        tracks_out.append({
            'id': tr.get('id', 'v1'),
            'type': 'video',
            'name': tr.get('name', 'Video 1'),
            'muted': tr_muted,
            'volume': tr_vol,
            'items': items_out,
        })
        total_dur = max(total_dur, cursor)

    # Resolve pinned OV1 overlays relative to their pinned V1 clip's current timeline offset
    v1_offsets = {}
    for tr_o in tracks_out:
        if tr_o.get('type') == 'video':
            for vit in tr_o.get('items') or []:
                v1_offsets[vit['id']] = float(vit.get('offset') or 0.0)
    for tr_o in tracks_out:
        if tr_o.get('type') == 'overlay':
            for oit in tr_o.get('items') or []:
                pin_id = oit.get('pinClipId')
                if pin_id:
                    if pin_id in v1_offsets:
                        rel = max(0.0, float(oit.get('pinOffset') or 0.0))
                        oit['offset'] = round(v1_offsets[pin_id] + rel, 2)
                    else:
                        oit['pinClipId'] = None
                        oit['pinOffset'] = None
                total_dur = max(total_dur, float(oit.get('offset') or 0.0) + float(oit.get('duration') or 0.0))

    # List exported renders
    exports_dir = folder / 'exports'
    exports_out = []
    if exports_dir.is_dir():
        for ef in sorted(exports_dir.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
            if ef.is_file() and ef.suffix.lower() in R.VIDEO_EXT:
                eid = R.rid(ef)
                _proj_paths[eid] = str(ef)
                ecars = R.sidecars(ef)
                ecaps = [c for c in R.all_captures(h, ecars)] if ecars else []
                exports_out.append({
                    'id': eid,
                    'name': ef.name,
                    'path': str(ef),
                    'size': ef.stat().st_size,
                    'created': ef.stat().st_mtime,
                    'fpsAvg': ecaps[0]['avg'] if ecaps else None,
                    'fpsP1': ecaps[0]['p1'] if ecaps else None,
                })

    # List saved thumbnails
    thumbs_dir = folder / 'thumbnails'
    thumbs_out = []
    if thumbs_dir.is_dir():
        for tf in sorted(thumbs_dir.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
            if tf.is_file() and tf.suffix.lower() in IMAGE_EXT:
                tid = R.rid(tf)
                _proj_paths[tid] = str(tf)
                thumbs_out.append({
                    'id': tid,
                    'name': tf.name,
                    'path': str(tf),
                    'size': tf.stat().st_size,
                    'created': tf.stat().st_mtime,
                })

    return {
        'id': pid,
        'name': folder.name,
        'path': str(folder),
        'created': data.get('created', 0),
        'updated': data.get('updated', 0),
        'editor': data.get('editor', {}),
        'clips': clips_out,
        'audioClips': audio_out,
        'mediaClips': media_out,
        'thumbnails': thumbs_out,
        'timeline': {
            'tracks': tracks_out,
            'duration': round(total_dur, 2),
            'fpsAvg': round(weighted_fps_num / weighted_fps_den, 1) if weighted_fps_den > 0 else None,
            'fpsP1Min': round(min(p1_vals), 1) if p1_vals else None,
            'fpsP01Min': round(min(p01_vals), 1) if p01_vals else None,
        },
        'exports': exports_out,
    }

def listing(h):
    with PROJ_LOCK:
        root = projects_root(h)
        _proj_paths.clear()
        projects = []
        if root.is_dir():
            for entry in sorted(root.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
                if entry.is_dir():
                    try:
                        projects.append(hydrate_project(h, entry))
                    except Exception:
                        pass
        return {
            'root': str(root),
            'projects': projects,
            'exportJobs': export_jobs(),
        }

def path_for(h, ident):
    if ident not in _proj_paths:
        listing(h)
    p = _proj_paths.get(ident)
    return Path(p) if p and Path(p).is_file() else None


# ---------------------------------------------------------------- timeline export
def export_jobs():
    now = time.time()
    with EXPORT_LOCK:
        for k in [k for k, j in EXPORT_JOBS.items() if j['state'] != 'running' and now - j['ended'] > 1800]:
            EXPORT_JOBS.pop(k)
        return [{k: v for k, v in j.items() if not k.startswith('_')} for j in EXPORT_JOBS.values()]

def _merge_timeline_fps(folder, items_with_clips, dest_video):
    """Concatenate each timeline clip's CapFrameX frame times (respecting in/out) into one .fps.json."""
    merged_times = []
    base_info = None
    for it, cl in items_with_clips:
        vp = folder / cl['file']
        cars = R.sidecars(vp)
        if not cars:
            continue
        extracted = _extract_frametimes(cars[0])
        if not extracted:
            continue
        info, times, cap_start, cap_end = extracted
        if base_info is None:
            base_info = dict(info)
        cin = max(0.0, float(it.get('in') or 0.0))
        cout = float(it.get('out') or cl.get('duration') or (cap_end - cap_start))
        t = 0.0
        for ft in times:
            ft_s = ft / 1000.0
            if t + ft_s > cin and t < cout:
                merged_times.append(ft)
            t += ft_s
            if t >= cout:
                break
    if not merged_times or base_info is None:
        return False
    base_info['Id'] = str(uuid.uuid4())
    base_info['CreationDate'] = utc_iso(time.time())
    target = Path(dest_video).with_name(Path(dest_video).stem + '.fps.json')
    R.save_json(target, {'Info': base_info, 'Runs': [{'CaptureData': {'MsBetweenPresents': merged_times}}]})
    return True

def _probe_stream_info(exe, path):
    """Return (width, height, fps, has_audio) parsed from ffmpeg -i output."""
    import clips
    try:
        res = subprocess.run([exe, '-hide_banner', '-i', str(path)], capture_output=True, text=True, encoding='utf-8', errors='replace', **clips.run_flags())
        txt = res.stderr or ''
    except OSError:
        return 1920, 1080, 60.0, False
    w, h, fps = 1920, 1080, 60.0
    m = re.search(r'Video:.*?,\s*(\d{2,5})x(\d{2,5})', txt)
    if m:
        w, h = int(m.group(1)), int(m.group(2))
    mf = re.search(r'(\d+(?:\.\d+)?)\s*fps', txt)
    if mf:
        val = float(mf.group(1))
        if 10.0 <= val <= 240.0:
            fps = val
    has_audio = bool(re.search(r'Stream #\d+:\d+.*Audio:', txt))
    return w, h, fps, has_audio


def _ass_time(sec):
    sec = max(0.0, float(sec))
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60.0
    return f'{h}:{m:02d}:{s:05.2f}'


def _build_fps_overlay_ass(folder, items_with_clips, dest_ass, position='top-left', fps_x=None, fps_y=None, fps_scale=1.0):
    """Build a flicker-free 10 Hz ASS overlay with big white Base FPS, optional smaller FG FPS + badge, and scrolling frametime graph."""
    scale = max(0.5, min(2.5, float(fps_scale if fps_scale is not None else 1.0)))
    box_w = 360.0 * scale
    box_h = 132.0 * scale
    graph_w = 290.0 * scale
    graph_h = 62.0 * scale
    fps_font = max(18, int(round(56 * scale)))
    unit_font = max(10, int(round(22 * scale)))
    fg_font = max(12, int(round(30 * scale)))
    fg_tag_font = max(9, int(round(17 * scale)))
    ref_font = max(10, int(round(16 * scale)))

    if fps_x is not None and fps_y is not None:
        px = int(round(max(0.0, min(0.95, float(fps_x))) * 1920))
        py = int(round(max(0.0, min(0.95, float(fps_y))) * 1080))
    else:
        pad_x, pad_y = 36, 28
        if position == 'top-right':
            px, py = int(round(1920 - box_w - pad_x)), pad_y
        elif position == 'bottom-left':
            px, py = pad_x, int(round(1080 - box_h - pad_y))
        elif position == 'bottom-right':
            px, py = int(round(1920 - box_w - pad_x)), int(round(1080 - box_h - pad_y))
        else:
            px, py = pad_x, pad_y

    graph_top = py + 66.0 * scale
    graph_bot = graph_top + graph_h
    ref_ms = 33.3
    max_ms = 45.0
    ref_y = graph_bot - (ref_ms / max_ms) * graph_h
    cx = int(round(px + graph_w / 2.0))

    # Build coral dashed 33.3 ms reference line drawing once
    dash = max(4.0, 7.0 * scale)
    gap = max(3.0, 5.0 * scale)
    rthick = max(1.0, 1.8 * scale)
    dash_cmds = []
    dx = 0.0
    while dx < graph_w:
        x0 = int(round(px + dx))
        x1 = int(round(px + min(graph_w, dx + dash)))
        y0 = int(round(ref_y - rthick / 2.0))
        y1 = int(round(ref_y + rthick / 2.0))
        dash_cmds.append(f'm {x0} {y0} l {x1} {y0} l {x1} {y1} l {x0} {y1}')
        dx += dash + gap
    dash_draw = ' '.join(dash_cmds)
    ref_lbl_x = int(round(px + graph_w + 8.0 * scale))
    ref_lbl_y = int(round(ref_y))

    def _sample(arr, dur, sec):
        n = len(arr)
        if n == 1 or sec <= 0.0:
            return float(arr[0])
        if sec >= dur:
            return float(arr[-1])
        pos_f = (sec / dur) * (n - 1)
        i0 = int(pos_f)
        i1 = min(n - 1, i0 + 1)
        frac = pos_f - i0
        return float(arr[i0]) * (1.0 - frac) + float(arr[i1]) * frac

    events = []
    half_t = max(1.0, 1.35 * scale)
    n_pts = 48
    win_sec = 4.0
    step_cs = 10  # exact 0.10s centisecond steps so adjacent ASS frames never gap or flash

    for it, cl in items_with_clips:
        ft_series = it.get('ftSeries') or cl.get('ftSeries') or []
        if not ft_series:
            raw_fps = it.get('fpsSeries') or cl.get('fpsSeries') or []
            ft_series = [round(1000.0 / f, 1) for f in raw_fps if f and f > 0]
        base_ft_series = it.get('baseFtSeries') or cl.get('baseFtSeries') or ft_series
        fg_ft_series = it.get('fgFtSeries') or cl.get('fgFtSeries') or []
        if not base_ft_series:
            continue
        dur = max(0.1, float(it.get('duration') or 0.1))
        offset_cs = int(round(float(it.get('offset') or 0.0) * 100))
        dur_cs = max(10, int(round(dur * 100)))

        # Static coral dashed 33.3 ms reference line + label for the clip span
        c_start = _ass_time(offset_cs / 100.0)
        c_end = _ass_time((offset_cs + dur_cs) / 100.0)
        events.append(f"Dialogue: 0,{c_start},{c_end},HUDDraw,,0,0,0,,{{\\an7\\pos(0,0)\\bord0\\shad0\\1c&H004C6FE8&\\p1}}{dash_draw}{{\\p0}}")
        events.append(f"Dialogue: 0,{c_start},{c_end},HUDRef,,0,0,0,,{{\\an4\\pos({ref_lbl_x},{ref_lbl_y})}}33.3 ms")

        graph_series = ft_series or base_ft_series
        cs = 0
        while cs < dur_cs:
            cs_end = min(dur_cs, cs + step_cs)
            t = cs / 100.0
            base_ft = max(1.0, _sample(base_ft_series, dur, t))
            base_fps = 1000.0 / base_ft
            s_t = _ass_time((offset_cs + cs) / 100.0)
            e_t = _ass_time((offset_cs + cs_end) / 100.0)

            fg_part = ''
            if fg_ft_series:
                fg_ft = max(1.0, _sample(fg_ft_series, dur, t))
                fg_fps = 1000.0 / fg_ft
                fg_part = (
                    f"   {{\\fs{fg_tag_font}\\1c&H00C8D0D8&\\3c&H00384048&\\bord1.4\\b1}}[FG]"
                    f" {{\\fs{fg_font}\\1c&H00A69D94&\\3c&H00000000&\\bord1.2\\b1}}{fg_fps:.1f}"
                )

            # Live Base FPS readout (big bold white) + optional smaller darker FG FPS
            events.append(
                f"Dialogue: 2,{s_t},{e_t},HUDNum,,0,0,0,,{{\\an8\\pos({cx},{py})}}{base_fps:.1f}"
                f"{{\\fs{unit_font}\\1c&H00C8C0B8&\\b0}} FPS{fg_part}"
            )

            # Live scrolling white frametime waveform ribbon (trailing 4.0s)
            top_pts = []
            bot_pts = []
            for k in range(n_pts):
                u = k / (n_pts - 1)
                sample_t = t - win_sec * (1.0 - u)
                ft_v = _sample(graph_series, dur, max(0.0, sample_t))
                clamped = max(0.0, min(max_ms, ft_v))
                xk = int(round(px + u * graph_w))
                yk = graph_bot - (clamped / max_ms) * graph_h
                top_pts.append((xk, int(round(yk - half_t))))
                bot_pts.append((xk, int(round(yk + half_t))))
            poly = f"m {top_pts[0][0]} {top_pts[0][1]} " + ' '.join(f"l {x} {y}" for x, y in top_pts[1:])
            poly += ' ' + ' '.join(f"l {x} {y}" for x, y in reversed(bot_pts))
            events.append(f"Dialogue: 1,{s_t},{e_t},HUDDraw,,0,0,0,,{{\\an7\\pos(0,0)\\bord0\\shad1\\1c&H00FFFFFF&\\p1}}{poly}{{\\p0}}")
            cs = cs_end

    if not events:
        return False
    header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        "PlayResX: 1920\n"
        "PlayResY: 1080\n"
        "ScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: HUDNum,Segoe UI,{fps_font},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,1.6,2.2,8,0,0,0,1\n"
        f"Style: HUDRef,Segoe UI,{ref_font},&H004C6FE8,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,1.0,1.2,4,0,0,0,1\n"
        "Style: HUDDraw,Segoe UI,16,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,0,1.2,7,0,0,0,1\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    Path(dest_ass).write_text(header + '\n'.join(events) + '\n', encoding='utf-8')
    return True


def _ffmpeg_filter_path(path):
    """Escape a filesystem path for use inside an ffmpeg filter argument (e.g. ass=...)."""
    s = str(path).replace('\\', '/')
    s = s.replace(':', '\\:').replace("'", "\\'")
    return s


def _overlay_filter_chain(in_idx, ov_idx, it, target_w, target_h, v_label):
    """Return (filter_parts, next_v_label) for one animated timeline image overlay."""
    s = max(0.0, float(it.get('offset') or 0.0))
    dur = max(0.2, float(it.get('duration') or 4.0))
    e = s + dur
    ad = max(0.1, min(float(it.get('animDur') or 0.4), dur * 0.45))
    x = max(0.0, min(0.95, float(it.get('x') if it.get('x') is not None else 0.08)))
    y = max(0.0, min(0.95, float(it.get('y') if it.get('y') is not None else 0.08)))
    scale = max(0.05, min(1.5, float(it.get('scale') if it.get('scale') is not None else 0.32)))
    opacity = max(0.05, min(1.0, float(it.get('opacity') if it.get('opacity') is not None else 1.0)))
    anim_in = str(it.get('animIn') or 'fade')
    anim_out = str(it.get('animOut') or 'fade')

    ow = max(16, int(round(target_w * scale)))
    ow = ow - (ow % 2) if ow > 2 else 2
    bx = int(round(x * target_w))
    by = int(round(y * target_h))

    prep = [f'scale={ow}:-1', 'format=rgba']
    if opacity < 0.995:
        prep.append(f'colorchannelmixer=aa={opacity:.3f}')
    if anim_in in ('fade', 'pop'):
        prep.append(f'fade=t=in:st={s:.3f}:d={ad:.3f}:alpha=1')
    if anim_out in ('fade', 'pop'):
        prep.append(f'fade=t=out:st={max(s, e - ad):.3f}:d={ad:.3f}:alpha=1')

    def _axis_expr(base, mode_in, mode_out, axis):
        # Smooth linear/eased slide expressions along X or Y
        in_expr = None
        if axis == 'x':
            if mode_in == 'slide-left': in_expr = f'-w+({base}+w)*((t-{s:.3f})/{ad:.3f})'
            elif mode_in == 'slide-right': in_expr = f'W-(W-{base})*((t-{s:.3f})/{ad:.3f})'
        else:
            if mode_in == 'slide-up': in_expr = f'-h+({base}+h)*((t-{s:.3f})/{ad:.3f})'
            elif mode_in == 'slide-down': in_expr = f'H-(H-{base})*((t-{s:.3f})/{ad:.3f})'
        out_expr = None
        t_out = max(s, e - ad)
        if axis == 'x':
            if mode_out == 'slide-left': out_expr = f'{base}-({base}+w)*((t-{t_out:.3f})/{ad:.3f})'
            elif mode_out == 'slide-right': out_expr = f'{base}+(W-{base})*((t-{t_out:.3f})/{ad:.3f})'
        else:
            if mode_out == 'slide-up': out_expr = f'{base}-({base}+h)*((t-{t_out:.3f})/{ad:.3f})'
            elif mode_out == 'slide-down': out_expr = f'{base}+(H-{base})*((t-{t_out:.3f})/{ad:.3f})'
        if in_expr and out_expr:
            return f"if(lt(t,{s+ad:.3f}),{in_expr},if(gt(t,{t_out:.3f}),{out_expr},{base}))"
        if in_expr:
            return f"if(lt(t,{s+ad:.3f}),{in_expr},{base})"
        if out_expr:
            return f"if(gt(t,{t_out:.3f}),{out_expr},{base})"
        return str(base)

    x_expr = _axis_expr(bx, anim_in, anim_out, 'x')
    y_expr = _axis_expr(by, anim_in, anim_out, 'y')
    ov_lbl = f'[ovsrc{ov_idx}]'
    out_lbl = f'[vov{ov_idx}]'
    parts = [
        f"[{in_idx}:v]{','.join(prep)}{ov_lbl}",
        f"{v_label}{ov_lbl}overlay=x='{x_expr}':y='{y_expr}':enable='between(t,{s:.3f},{e:.3f})':shortest=1{out_lbl}",
    ]
    return parts, out_lbl


def start_export(h, args):
    import clips
    folder = project_dir_for(h, args.get('project'))
    with EXPORT_LOCK:
        if any(j['project'] == R.rid(folder) and j['state'] == 'running' for j in EXPORT_JOBS.values()):
            raise ValueError('This project is already exporting. Wait for it to finish.')
    exe = clips.ffmpeg(h)
    proj = hydrate_project(h, folder)
    v1_track = next((t for t in proj['timeline']['tracks'] if t['type'] == 'video'), None)
    a1_track = next((t for t in proj['timeline']['tracks'] if t['type'] == 'audio'), None)
    ov1_track = next((t for t in proj['timeline']['tracks'] if t['type'] == 'overlay'), None)
    v1_items = v1_track['items'] if v1_track else []
    if not v1_items:
        raise ValueError('Add at least one clip to the timeline before exporting.')
    clip_map = {c['id']: c for c in proj['clips']}
    items_with_clips = [(it, clip_map[it['clipId']]) for it in v1_items if it['clipId'] in clip_map]
    if not items_with_clips:
        raise ValueError('Timeline clips could not be found on disk.')
    audio_map = {a['id']: a for a in proj.get('audioClips', [])}
    a1_items = []
    if a1_track and not a1_track.get('muted'):
        tvol = float(a1_track.get('volume', 1.0))
        for ait in a1_track.get('items', []):
            if not ait.get('muted') and ait.get('audioId') in audio_map:
                a1_items.append((ait, audio_map[ait['audioId']], round(tvol * float(ait.get('volume', 1.0)), 3)))
    media_map = {m['id']: m for m in proj.get('mediaClips', [])}
    ov1_items = []
    if ov1_track and not ov1_track.get('muted'):
        for oit in ov1_track.get('items', []):
            if not oit.get('hidden') and oit.get('mediaId') in media_map:
                ov1_items.append((oit, media_map[oit['mediaId']]))
    exports_dir = folder / 'exports'
    exports_dir.mkdir(exist_ok=True)
    out_name = clips.clean_name(args.get('name'), folder.name + ' timeline') + '.mp4'
    dest = R.unique(exports_dir / out_name)
    total_dur = max(0.1, float(proj['timeline']['duration'] or sum(it['duration'] for it, _ in items_with_clips)))
    opts = {
        'v1Muted': bool(v1_track.get('muted', False)),
        'v1Volume': float(v1_track.get('volume', 1.0)),
        'a1Items': a1_items,
        'ov1Items': ov1_items,
        'burnFps': bool(args.get('burnFps', False)),
        'fpsPosition': str(args.get('fpsPosition') or 'top-left'),
        'fpsX': args.get('fpsX'),
        'fpsY': args.get('fpsY'),
        'fpsScale': args.get('fpsScale', 1.0),
    }
    job = {
        'id': uuid.uuid4().hex[:12],
        'project': proj['id'],
        'projectName': proj['name'],
        'output': dest.name,
        'duration': round(total_dur, 2),
        'progress': 0.0,
        'state': 'running',
        'error': '',
        'started': time.time(),
        'ended': 0,
    }
    with EXPORT_LOCK:
        EXPORT_JOBS[job['id']] = job
    threading.Thread(target=_export_worker, args=(h, job, exe, folder, items_with_clips, dest, total_dur, opts), daemon=True).start()


def _export_worker(h, job, exe, folder, items_with_clips, dest, total_dur, opts=None):
    import clips
    opts = opts or {}
    scratch = folder / 'exports' / ('.tmp-' + job['id'])
    scratch.mkdir(parents=True, exist_ok=True)
    log = scratch / 'export.log'
    temp_out = dest.with_name(dest.name + '.vicehub-partial')
    try:
        has_transitions = any(it.get('transition', 'none') != 'none' and it.get('transitionDuration', 0) > 0 for it, _ in items_with_clips[1:])
        a1_items = opts.get('a1Items') or []
        ov1_items = opts.get('ov1Items') or []
        v1_muted = bool(opts.get('v1Muted', False))
        v1_vol = float(opts.get('v1Volume', 1.0))
        burn_fps = bool(opts.get('burnFps', False))
        ass_path = scratch / 'fps_hud.ass'
        use_ass = burn_fps and _build_fps_overlay_ass(
            folder, items_with_clips, ass_path,
            opts.get('fpsPosition', 'top-left'),
            fps_x=opts.get('fpsX'),
            fps_y=opts.get('fpsY'),
            fps_scale=opts.get('fpsScale', 1.0),
        )
        need_complex = has_transitions or bool(a1_items) or bool(ov1_items) or v1_muted or abs(v1_vol - 1.0) > 0.01 or use_ass

        first_src = folder / items_with_clips[0][1]['file']
        target_w, target_h, target_fps, _ = _probe_stream_info(exe, first_src)
        target_w = max(2, target_w - (target_w % 2))
        target_h = max(2, target_h - (target_h % 2))

        # Step 1: normalize each timeline segment (trimming in/out) into a uniform intermediate mp4
        seg_files = []
        seg_durs = []
        n = len(items_with_clips)
        step1_weight = 0.60 if need_complex else 0.92
        for idx, (it, cl) in enumerate(items_with_clips):
            if job.get('_cancel'):
                raise InterruptedError
            src = folder / cl['file']
            seg = scratch / f'seg_{idx:03d}.mp4'
            length = max(0.1, it['out'] - it['in'])
            _, _, _, has_a = _probe_stream_info(exe, src)
            vf = f'scale={target_w}:{target_h}:force_original_aspect_ratio=decrease,pad={target_w}:{target_h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={target_fps:.3f}'
            cmd = [
                exe, '-hide_banner', '-nostdin', '-y', '-progress', 'pipe:1', '-nostats',
                '-ss', f"{it['in']:.3f}", '-i', str(src),
            ]
            subtitle = scratch / f'words_{idx}.ass'
            if _cc_ass(it, subtitle, target_w, target_h):
                vf += f",ass='{_ffmpeg_filter_path(subtitle)}'"
            if not has_a:
                cmd += ['-f', 'lavfi', '-i', 'anullsrc=channel_layout=stereo:sample_rate=48000']
            af_parts = []
            if has_a:
                cvol = max(0.0, min(2.0, float(it.get('volume') if it.get('volume') is not None else 1.0)))
                fi = max(0.0, min(length, float(it.get('fadeIn') or 0.0)))
                fo = max(0.0, min(length, float(it.get('fadeOut') or 0.0)))
                if abs(cvol - 1.0) > 0.005:
                    af_parts.append(f'volume={cvol:.3f}')
                if fi > 0.01:
                    af_parts.append(f'afade=t=in:st=0:d={fi:.3f}')
                if fo > 0.01:
                    af_parts.append(f'afade=t=out:st={max(0.0, length - fo):.3f}:d={fo:.3f}')
            cmd += [
                '-t', f'{length:.3f}',
                '-vf', vf,
            ]
            if af_parts:
                cmd += ['-af', ','.join(af_parts)]
            cmd += [
                '-map', '0:v:0', '-map', '0:a:0' if has_a else '1:a:0',
                '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p',
                '-c:a', 'aac', '-ar', '48000', '-ac', '2', '-b:a', '192k', '-shortest',
                '-f', 'mp4', str(seg),
            ]
            with log.open('a', encoding='utf-8', errors='replace') as err:
                proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=err, text=True, encoding='utf-8', errors='replace', **clips.run_flags())
                job['_proc'] = proc
                for line in proc.stdout:
                    m = re.match(r'out_time_(?:us|ms)=(\d+)', line.strip())
                    if m:
                        seg_p = min(1.0, int(m.group(1)) / 1e6 / length)
                        job['progress'] = round(min(step1_weight, (idx + seg_p) / n * step1_weight), 3)
                code = proc.wait()
            if job.get('_cancel'):
                raise InterruptedError
            if code != 0 or not seg.is_file() or seg.stat().st_size == 0:
                tail = [l.strip() for l in log.read_text(encoding='utf-8', errors='replace').splitlines() if l.strip()][-3:]
                raise RuntimeError('ffmpeg failed on clip ' + cl['name'] + '. ' + ' '.join(tail)[-260:])
            seg_files.append(seg)
            seg_durs.append(length)

        # Step 2: join segments (fast copy if plain cuts, or filter_complex for transitions / audio / burned FPS)
        if not need_complex:
            concat_list = scratch / 'concat.txt'
            concat_list.write_text(
                '\n'.join("file '" + str(s).replace("'", "'\\''") + "'" for s in seg_files),
                encoding='utf-8',
            )
            cmd_final = [
                exe, '-hide_banner', '-nostdin', '-y', '-f', 'concat', '-safe', '0',
                '-i', str(concat_list), '-c', 'copy', '-movflags', '+faststart', '-f', 'mp4', str(temp_out),
            ]
        else:
            cmd_final = [exe, '-hide_banner', '-nostdin', '-y', '-progress', 'pipe:1', '-nostats']
            for s in seg_files:
                cmd_final += ['-i', str(s)]
            for ait, ac, _ in a1_items:
                cmd_final += ['-i', str(folder / ac['file'])]
            for oit, mc in ov1_items:
                cmd_final += ['-loop', '1', '-i', str(folder / mc['file'])]

            fc = []
            # Build video + v1-audio chain
            if n == 1:
                v_label = '[0:v]'
                a_label = '[0:a]'
            elif not has_transitions:
                v_in = ''.join(f'[{i}:v]' for i in range(n))
                a_in = ''.join(f'[{i}:a]' for i in range(n))
                fc.append(f'{v_in}concat=n={n}:v=1:a=0[vcat]')
                fc.append(f'{a_in}concat=n={n}:v=0:a=1[acat]')
                v_label, a_label = '[vcat]', '[acat]'
            else:
                v_cur = '[0:v]'
                a_cur = '[0:a]'
                cum_dur = seg_durs[0]
                for i in range(1, n):
                    it = items_with_clips[i][0]
                    trans = it.get('transition', 'none')
                    td = float(it.get('transitionDuration') or 0.0)
                    v_next = f'[vxf{i}]'
                    a_next = f'[axf{i}]'
                    if trans != 'none' and td >= 0.15:
                        offset = max(0.0, cum_dur - td)
                        fc.append(f'{v_cur}[{i}:v]xfade=transition={trans}:duration={td:.3f}:offset={offset:.3f}{v_next}')
                        fc.append(f'{a_cur}[{i}:a]acrossfade=d={td:.3f}:c1=tri:c2=tri{a_next}')
                        cum_dur = offset + seg_durs[i]
                    else:
                        fc.append(f'{v_cur}[{i}:v]concat=n=2:v=1:a=0{v_next}')
                        fc.append(f'{a_cur}[{i}:a]concat=n=2:v=0:a=1{a_next}')
                        cum_dur += seg_durs[i]
                    v_cur, a_cur = v_next, a_next
                v_label, a_label = v_cur, a_cur

            # Animated media/image overlays (OV1)
            for k, (oit, _) in enumerate(ov1_items):
                in_idx = n + len(a1_items) + k
                ov_parts, v_label = _overlay_filter_chain(in_idx, k, oit, target_w, target_h, v_label)
                fc.extend(ov_parts)

            # Optional burned-in FPS HUD
            if use_ass:
                fc.append(f"{v_label}ass='{_ffmpeg_filter_path(ass_path)}'[vhud]")
                v_label = '[vhud]'

            # V1 audio volume / mute
            eff_v1_vol = 0.0 if v1_muted else max(0.0, min(2.0, v1_vol))
            fc.append(f'{a_label}volume={eff_v1_vol:.3f}[va1]')
            mix_inputs = ['[va1]']

            # A1 audio track items
            for k, (ait, _, vol) in enumerate(a1_items):
                in_idx = n + k
                ain = max(0.0, float(ait.get('in') or 0.0))
                aout = max(ain + 0.1, float(ait.get('out') or (ain + ait.get('duration', 0.1))))
                delay_ms = max(0, int(round(float(ait.get('offset') or 0.0) * 1000)))
                lbl = f'[aud{k}]'
                fc.append(f'[{in_idx}:a]atrim=start={ain:.3f}:end={aout:.3f},asetpts=PTS-STARTPTS,volume={vol:.3f},adelay={delay_ms}|{delay_ms}{lbl}')
                mix_inputs.append(lbl)

            if len(mix_inputs) > 1:
                fc.append(''.join(mix_inputs) + f'amix=inputs={len(mix_inputs)}:duration=first:dropout_transition=0:normalize=0[aout]')
                final_a = '[aout]'
            else:
                final_a = '[va1]'

            cmd_final += [
                '-filter_complex', ';'.join(fc),
                '-map', v_label, '-map', final_a,
                '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p',
                '-c:a', 'aac', '-ar', '48000', '-ac', '2', '-b:a', '192k',
                '-movflags', '+faststart', '-f', 'mp4', str(temp_out),
            ]

        with log.open('a', encoding='utf-8', errors='replace') as err:
            proc = subprocess.Popen(cmd_final, stdout=subprocess.PIPE, stderr=err, text=True, encoding='utf-8', errors='replace', **clips.run_flags())
            job['_proc'] = proc
            for line in proc.stdout:
                m = re.match(r'out_time_(?:us|ms)=(\d+)', line.strip())
                if m and need_complex:
                    p2 = min(1.0, int(m.group(1)) / 1e6 / max(0.1, total_dur))
                    job['progress'] = round(min(0.98, step1_weight + p2 * (0.98 - step1_weight)), 3)
            code = proc.wait()
        if job.get('_cancel'):
            raise InterruptedError
        if code != 0 or not temp_out.is_file() or temp_out.stat().st_size == 0:
            tail = [l.strip() for l in log.read_text(encoding='utf-8', errors='replace').splitlines() if l.strip()][-4:]
            raise RuntimeError('ffmpeg could not render the timeline. ' + ' '.join(tail)[-260:])
        temp_out.replace(dest)
        _merge_timeline_fps(folder, items_with_clips, dest)
        job['progress'], job['state'] = 1.0, 'done'
        with h.LOCK:
            h.event('Exported timeline ' + dest.name + ' (' + folder.name + ')')
            h.persist()
    except InterruptedError:
        job['state'] = 'cancelled'
    except Exception as e:
        job['state'], job['error'] = 'error', str(e)
    finally:
        job.pop('_proc', None)
        job['ended'] = time.time()
        temp_out.unlink(missing_ok=True)
        shutil.rmtree(scratch, ignore_errors=True)
        clips.bump()


# ---------------------------------------------------------------- actions
def action(h, name, args):
    if name == 'proj-save-editor':
        # Merge into the latest manifest so saving the view never replaces newer edits.
        with PROJ_LOCK:
            folder = project_dir_for(h, args.get('project'))
            if not isinstance(R.load_json(folder / 'project.json', None), dict):
                raise ValueError('Cannot read project.json. The project was not overwritten.')
            data = load_manifest(folder)
            view = args['editor']
            def number(key, default, low, high):
                return max(low, min(high, float(view.get(key, default))))
            data['editor'] = {
                'time': number('time',0,0,1e7), 'zoom': number('zoom',1,1,5),
                'scroll': number('scroll',0,0,1e7),
                'track': view.get('track') if view.get('track') in ('v1','a1','ov1') else 'v1',
                'item': str(view.get('item') or '')[:32],
                'preview': bool(view.get('preview')), 'burn': bool(view.get('burn')),
                'pos': view.get('pos') if view.get('pos') in (*OVERLAY_POSITIONS,'custom') else 'top-left',
                'x': number('x',.017,0,1), 'y': number('y',.026,0,1),
                'scale': number('scale',1,.5,2.5),
                'exportName': str(view.get('exportName') or '')[:160],
            }
            save_manifest(folder, data)
        return

    if name == 'proj-create':
        folder = ensure_project(h, args.get('name'))
        with h.LOCK:
            h.event('Created project folder: ' + folder.name)
            h.persist()
        return R.rid(folder)

    if name == 'proj-rename':
        with PROJ_LOCK:
            folder = project_dir_for(h, args.get('id'))
            new_name = clean_project_name(args.get('name'))
            target = folder.parent / new_name
            if R.norm(target) != R.norm(folder):
                if target.exists():
                    raise ValueError('A project named "' + new_name + '" already exists.')
                folder.rename(target)
                data = load_manifest(target)
                data['name'] = new_name
                save_manifest(target, data)
                with h.LOCK:
                    h.event('Renamed project to ' + new_name)
                    h.persist()
        return R.rid(target)

    if name == 'proj-delete':
        import clips
        with PROJ_LOCK:
            folder = project_dir_for(h, args.get('id'))
            pname = folder.name
            clips.recycle(folder)
        with h.LOCK:
            h.event('Moved project "' + pname + '" to Recycle Bin')
            h.persist()
        return

    if name == 'proj-open-folder':
        folder = project_dir_for(h, args.get('id'))
        os.startfile(str(folder))
        return

    if name == 'proj-add-recording':
        import clips
        rec = clips.find(h, args.get('recId'))
        if rec['live']:
            raise ValueError('This video is still recording. Wait until OBS stops.')
        folder = ensure_project(h, args.get('project'))
        src = Path(rec['path'])
        dest = R.unique(folder / src.name)
        shutil.copy2(src, dest)
        copy_full_fps(h, rec, dest)
        dur = max(0.0, rec['stop'] - rec['start'])
        if dur <= 0:
            dur = _probe_duration(h, dest)
        register_clip(
            h, folder, dest,
            source_name=src.name, launcher=rec.get('launcher', ''),
            start=0.0, end=dur,
            rec_start=rec.get('start', 0.0), rec_stop=rec.get('stop', 0.0),
            note=rec.get('note', ''),
            add_to_timeline=bool(args.get('addToTimeline', False)),
        )
        with h.LOCK:
            h.event('Added ' + dest.name + ' to project ' + folder.name)
            h.persist()
        return

    if name == 'proj-remove-clip':
        import clips
        with PROJ_LOCK:
            folder = project_dir_for(h, args.get('project'))
            data = load_manifest(folder)
            clip_id = args.get('clipId')
            target_clip = next((c for c in data['clips'] if c.get('id') == clip_id or R.rid(folder / c['file']) == clip_id), None)
            if not target_clip:
                raise ValueError('Clip not found in project.')
            data['clips'] = [c for c in data['clips'] if c is not target_clip]
            for tr in data['timeline']['tracks']:
                tr['items'] = [it for it in tr.get('items', []) if it.get('clipId') != clip_id]
            save_manifest(folder, data)
            if args.get('deleteFile', True):
                vp = folder / target_clip['file']
                for sc in R.sidecars(vp):
                    try: sc.unlink(missing_ok=True)
                    except OSError: pass
                try: base_sidecar_path(vp).unlink(missing_ok=True)
                except OSError: pass
                if vp.is_file():
                    clips.recycle(vp)
        return

    if name == 'proj-add-audio':
        raw_path = str(args.get('path') or '').strip().strip('"')
        src = Path(raw_path)
        if not raw_path or not src.is_absolute() or not src.is_file():
            raise ValueError('Choose an existing audio file.')
        if src.suffix.lower() not in AUDIO_EXT:
            raise ValueError('Unsupported audio format. Choose MP3, WAV, M4A, AAC, OGG, or FLAC.')
        with PROJ_LOCK:
            folder = project_dir_for(h, args.get('project'))
            audio_dir = folder / 'audio'
            audio_dir.mkdir(exist_ok=True)
            dest = R.unique(audio_dir / src.name)
            shutil.copy2(src, dest)
            dur = _probe_duration(h, dest)
            data = load_manifest(folder)
            aid = R.rid(dest)
            rel = 'audio/' + dest.name
            data['audioClips'].append({
                'id': aid,
                'file': rel,
                'name': dest.stem,
                'duration': dur,
                'addedAt': time.time(),
            })
            if args.get('addToTimeline', True):
                a1 = next((tr for tr in data['timeline']['tracks'] if tr.get('type') == 'audio'), None)
                if a1 is None:
                    a1 = {'id': 'a1', 'type': 'audio', 'name': 'Audio 1', 'muted': False, 'volume': 1.0, 'items': []}
                    data['timeline']['tracks'].append(a1)
                a1['items'].append({
                    'id': uuid.uuid4().hex[:10],
                    'audioId': aid,
                    'offset': max(0.0, round(float(args.get('offset') or 0.0), 3)),
                    'in': 0.0,
                    'out': dur if dur > 0 else None,
                    'volume': 1.0,
                    'muted': False,
                })
            save_manifest(folder, data)
        with h.LOCK:
            h.event('Added audio ' + dest.name + ' to project ' + folder.name)
            h.persist()
        return

    if name == 'proj-remove-audio':
        import clips
        with PROJ_LOCK:
            folder = project_dir_for(h, args.get('project'))
            data = load_manifest(folder)
            aid = args.get('audioId')
            target = next((a for a in data.get('audioClips', []) if a.get('id') == aid or R.rid(folder / a['file']) == aid), None)
            if not target:
                raise ValueError('Audio clip not found in project.')
            data['audioClips'] = [a for a in data['audioClips'] if a is not target]
            for tr in data['timeline']['tracks']:
                if tr.get('type') == 'audio':
                    tr['items'] = [it for it in tr.get('items', []) if it.get('audioId') != aid]
            save_manifest(folder, data)
            if args.get('deleteFile', True):
                ap = folder / target['file']
                if ap.is_file():
                    clips.recycle(ap)
        return

    if name == 'proj-add-media':
        raw_path = str(args.get('path') or '').strip().strip('"')
        src = Path(raw_path)
        if not raw_path or not src.is_absolute() or not src.is_file():
            raise ValueError('Choose an existing image file.')
        if src.suffix.lower() not in IMAGE_EXT:
            raise ValueError('Unsupported image format. Choose PNG, JPG, or WEBP.')
        with PROJ_LOCK:
            folder = project_dir_for(h, args.get('project'))
            media_dir = folder / 'media'
            media_dir.mkdir(exist_ok=True)
            dest = R.unique(media_dir / src.name)
            shutil.copy2(src, dest)
            data = load_manifest(folder)
            mid = R.rid(dest)
            rel = 'media/' + dest.name
            data['mediaClips'].append({
                'id': mid,
                'file': rel,
                'name': dest.stem,
                'addedAt': time.time(),
            })
            if args.get('addToTimeline', False):
                ov1 = next((tr for tr in data['timeline']['tracks'] if tr.get('type') == 'overlay'), None)
                if ov1 is None:
                    ov1 = {'id': 'ov1', 'type': 'overlay', 'name': 'Media 1', 'muted': False, 'volume': 1.0, 'items': []}
                    data['timeline']['tracks'].append(ov1)
                ov1['items'].append({
                    'id': uuid.uuid4().hex[:10],
                    'mediaId': mid,
                    'offset': max(0.0, round(float(args.get('offset') or 0.0), 3)),
                    'duration': max(0.2, round(float(args.get('duration') or 4.0), 2)),
                    'x': 0.08, 'y': 0.08, 'scale': 0.32, 'opacity': 1.0,
                    'animIn': 'fade', 'animOut': 'fade', 'animDur': 0.4, 'hidden': False,
                })
            save_manifest(folder, data)
        with h.LOCK:
            h.event('Added media ' + dest.name + ' to project ' + folder.name)
            h.persist()
        return mid

    if name == 'proj-remove-media':
        import clips
        with PROJ_LOCK:
            folder = project_dir_for(h, args.get('project'))
            data = load_manifest(folder)
            mid = args.get('mediaId')
            target = next((m for m in data.get('mediaClips', []) if m.get('id') == mid or R.rid(folder / m['file']) == mid), None)
            if not target:
                raise ValueError('Media image not found in project.')
            data['mediaClips'] = [m for m in data['mediaClips'] if m is not target]
            for tr in data['timeline']['tracks']:
                if tr.get('type') == 'overlay':
                    tr['items'] = [it for it in tr.get('items', []) if it.get('mediaId') != mid]
            save_manifest(folder, data)
            if args.get('deleteFile', True):
                mp = folder / target['file']
                if mp.is_file():
                    clips.recycle(mp)
        return

    if name == 'proj-save-image':
        import clips
        raw_url = str(args.get('dataUrl') or '')
        if not raw_url.startswith('data:image/') or ',' not in raw_url:
            raise ValueError('Invalid image data.')
        b64_part = raw_url.split(',', 1)[1]
        try:
            img_bytes = base64.b64decode(b64_part)
        except Exception:
            raise ValueError('Could not decode PNG image data.')
        if not img_bytes or len(img_bytes) > 18 * 1024 * 1024:
            raise ValueError('Image file is empty or exceeds 18 MB.')
        target_kind = str(args.get('target') or 'thumbnail')
        with PROJ_LOCK:
            folder = project_dir_for(h, args.get('project'))
            fname = clips.clean_name(args.get('name'), folder.name + (' graphic' if target_kind == 'media' else ' thumbnail')) + '.png'
            sub = 'media' if target_kind == 'media' else 'thumbnails'
            out_dir = folder / sub
            out_dir.mkdir(exist_ok=True)
            dest = R.unique(out_dir / fname)
            dest.write_bytes(img_bytes)
            mid = R.rid(dest)
            if target_kind == 'media' or args.get('alsoAddToBin'):
                data = load_manifest(folder)
                if target_kind == 'media':
                    bin_dest = dest
                else:
                    mdir = folder / 'media'
                    mdir.mkdir(exist_ok=True)
                    bin_dest = R.unique(mdir / dest.name)
                    shutil.copy2(dest, bin_dest)
                bmid = R.rid(bin_dest)
                data['mediaClips'].append({
                    'id': bmid,
                    'file': 'media/' + bin_dest.name,
                    'name': bin_dest.stem,
                    'addedAt': time.time(),
                })
                save_manifest(folder, data)
                mid = bmid
        with h.LOCK:
            h.event(f'Saved {sub[:-1] if sub.endswith("s") else sub} {dest.name} ({folder.name})')
            h.persist()
        return mid

    if name == 'proj-timeline-save':
        with PROJ_LOCK:
            folder = project_dir_for(h, args.get('project'))
            data = load_manifest(folder)
            tl = args.get('timeline')
            if not isinstance(tl, dict) or not isinstance(tl.get('tracks'), list):
                raise ValueError('Invalid timeline data.')
            # Sanitize tracks & items
            clean_tracks = []
            for tr in tl['tracks']:
                tr_type = str(tr.get('type') or 'video')[:24]
                tr_muted = bool(tr.get('muted', False))
                tr_vol = max(0.0, min(2.0, round(float(tr.get('volume', 1.0)), 2)))
                items = []
                if tr_type == 'audio':
                    for it in tr.get('items') or []:
                        items.append({
                            'id': str(it.get('id') or uuid.uuid4().hex[:10])[:32],
                            'audioId': str(it.get('audioId') or ''),
                            'offset': max(0.0, round(float(it.get('offset') or 0.0), 3)),
                            'in': max(0.0, round(float(it.get('in') or 0.0), 3)),
                            'out': round(float(it['out']), 3) if it.get('out') is not None else None,
                            'volume': max(0.0, min(2.0, round(float(it.get('volume', 1.0)), 2))),
                            'muted': bool(it.get('muted', False)),
                        })
                elif tr_type == 'overlay':
                    for it in tr.get('items') or []:
                        anim_in = str(it.get('animIn') or 'fade')
                        if anim_in not in OVERLAY_ANIMS:
                            anim_in = 'fade'
                        anim_out = str(it.get('animOut') or 'fade')
                        if anim_out not in OVERLAY_ANIMS:
                            anim_out = 'fade'
                        items.append({
                            'id': str(it.get('id') or uuid.uuid4().hex[:10])[:32],
                            'mediaId': str(it.get('mediaId') or ''),
                            'offset': max(0.0, round(float(it.get('offset') or 0.0), 3)),
                            'duration': max(0.2, round(float(it.get('duration') or 4.0), 2)),
                            'x': max(0.0, min(0.95, round(float(it.get('x') if it.get('x') is not None else 0.08), 4))),
                            'y': max(0.0, min(0.95, round(float(it.get('y') if it.get('y') is not None else 0.08), 4))),
                            'scale': max(0.05, min(1.5, round(float(it.get('scale') if it.get('scale') is not None else 0.32), 3))),
                            'opacity': max(0.05, min(1.0, round(float(it.get('opacity') if it.get('opacity') is not None else 1.0), 2))),
                            'animIn': anim_in,
                            'animOut': anim_out,
                            'animDur': max(0.1, min(2.0, round(float(it.get('animDur') or 0.4), 2))),
                            'hidden': bool(it.get('hidden', False)),
                            'pinClipId': (str(it.get('pinClipId') or '').strip()[:32] or None),
                            'pinOffset': (max(0.0, round(float(it.get('pinOffset') or 0.0), 3)) if str(it.get('pinClipId') or '').strip() else None),
                        })
                else:
                    for it in tr.get('items') or []:
                        trans = str(it.get('transition') or 'none')
                        if trans not in TRANSITIONS:
                            trans = 'none'
                        td = max(0.0, min(2.5, round(float(it.get('transitionDuration') or (0.5 if trans != 'none' else 0.0)), 2)))
                        items.append({
                            'id': str(it.get('id') or uuid.uuid4().hex[:10])[:32],
                            'clipId': str(it.get('clipId') or ''),
                            'in': max(0.0, round(float(it.get('in') or 0.0), 3)),
                            'out': round(float(it['out']), 3) if it.get('out') is not None else None,
                            'transition': trans,
                            'transitionDuration': td if trans != 'none' else 0.0,
                            'volume': max(0.0, min(2.0, round(float(it.get('volume') if it.get('volume') is not None else 1.0), 2))),
                            'captions': _captions(it.get('captions')),
                            'fadeIn': max(0.0, min(10.0, round(float(it.get('fadeIn') or 0.0), 2))),
                            'fadeOut': max(0.0, min(10.0, round(float(it.get('fadeOut') or 0.0), 2))),
                        })
                default_id = 'a1' if tr_type == 'audio' else ('ov1' if tr_type == 'overlay' else 'v1')
                default_name = 'Audio 1' if tr_type == 'audio' else ('Media 1' if tr_type == 'overlay' else 'Video 1')
                clean_tracks.append({
                    'id': str(tr.get('id') or default_id)[:24],
                    'type': tr_type,
                    'name': str(tr.get('name') or default_name)[:40],
                    'muted': tr_muted,
                    'volume': tr_vol,
                    'items': items,
                })
            if not any(t['type'] == 'video' for t in clean_tracks):
                clean_tracks.insert(0, {'id': 'v1', 'type': 'video', 'name': 'Video 1', 'muted': False, 'volume': 1.0, 'items': []})
            if not any(t['type'] == 'audio' for t in clean_tracks):
                clean_tracks.append({'id': 'a1', 'type': 'audio', 'name': 'Audio 1', 'muted': False, 'volume': 1.0, 'items': []})
            if not any(t['type'] == 'overlay' for t in clean_tracks):
                clean_tracks.append({'id': 'ov1', 'type': 'overlay', 'name': 'Media 1', 'muted': False, 'volume': 1.0, 'items': []})
            data['timeline'] = {'tracks': clean_tracks}
            save_manifest(folder, data)
        return

    if name == 'proj-export':
        return start_export(h, args)

    if name in ('proj-export-cancel', 'proj-export-dismiss'):
        with EXPORT_LOCK:
            job = EXPORT_JOBS.get(args.get('job'))
        if not job:
            return
        if name == 'proj-export-dismiss':
            if job['state'] != 'running':
                with EXPORT_LOCK:
                    EXPORT_JOBS.pop(job['id'], None)
            return
        job['_cancel'] = True
        proc = job.get('_proc')
        if proc and proc.poll() is None:
            proc.kill()
        return

    raise ValueError('Unknown project action.')
import ctypes as C
import hashlib
import urllib.request
import zipfile

_CC_LOCK = threading.Lock()
_CC_ROOT = Path(__file__).resolve().parent / 'data' / 'cc'
_CC_MODEL = 'vosk-model-small-en-us-0.15'


def _cc_install():
    _CC_ROOT.mkdir(parents=True, exist_ok=True)
    for check, url, digest in [
        ('vosk/libvosk.dll', 'https://files.pythonhosted.org/packages/c0/4c/deb0861f7da9696f8a255f1731bb73e9412cca29c4b3888a3fcb2a930a59/vosk-0.3.45-py3-none-win_amd64.whl', '6994ddc68556c7e5730c3b6f6bad13320e3519b13ce3ed2aa25a86724e7c10ac'),
        (_CC_MODEL+'/am/final.mdl', 'https://alphacephei.com/vosk/models/'+_CC_MODEL+'.zip', '30f26242c4eb449f948e42cb302dd7a686cb29a3423a8367f99ff41780942498')
    ]:
        if (_CC_ROOT/check).exists():
            continue
        import tempfile
        with tempfile.TemporaryDirectory(dir=_CC_ROOT) as tmp:
            archive = Path(tmp)/'download.zip'
            with urllib.request.urlopen(url, timeout=90) as src, archive.open('wb') as dst:
                shutil.copyfileobj(src, dst)
            if hashlib.sha256(archive.read_bytes()).hexdigest() != digest:
                raise ValueError('Caption download failed verification. Please retry.')
            with zipfile.ZipFile(archive) as z:
                z.extractall(tmp)
            (Path(tmp)/check.split('/')[0]).rename(_CC_ROOT/check.split('/')[0])


def _cc_words(exe, path, start, end):
    import clips
    _cc_install()
    lib = C.CDLL(str(_CC_ROOT/'vosk/libvosk.dll'))
    ptr, string = C.c_void_p, C.c_char_p
    def bind(name, result, *args):
        f = getattr(lib, 'vosk_'+name)
        f.restype, f.argtypes = result, args
        return f
    bind('set_log_level', None, C.c_int)(-1)
    model = bind('model_new', ptr, string)(str(_CC_ROOT/_CC_MODEL).encode())
    if not model:
        raise ValueError('English speech model could not load.')
    rec = None
    words = []
    def collect(raw):
        for w in json.loads(raw).get('result', []):
            a, b = round(start+w['start'],3), min(end,round(start+w['end'],3))
            if b > a:
                words.append([a,b,w['word']])
    try:
        rec = bind('recognizer_new', ptr, ptr, C.c_float)(model,16000)
        if not rec:
            raise ValueError('Cannot initialize speech recognition.')
        bind('recognizer_set_words',None,ptr,C.c_int)(rec,1)
        accept = bind('recognizer_accept_waveform',C.c_int,ptr,string,C.c_int)
        result = bind('recognizer_result',string,ptr)
        cmd = [exe,'-nostdin','-v','error','-ss',str(start),'-i',str(path),'-t',str(end-start),
               '-map','0:a:0','-ac','1','-ar','16000','-f','s16le','pipe:1']
        with subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,**clips.run_flags()) as proc:
            while chunk := proc.stdout.read(8000):
                status = accept(rec,chunk,len(chunk))
                if status < 0:
                    raise ValueError('Speech recognition failed.')
                if status:
                    collect(result(rec))
            if proc.wait():
                raise ValueError('Could not read the audio. Choose a clip with speech.')
        collect(bind('recognizer_final_result',string,ptr)(rec))
    finally:
        if rec:
            bind('recognizer_free',None,ptr)(rec)
        bind('model_free',None,ptr)(model)
    if not words:
        raise ValueError('No English speech detected in the selected range.')
    return words


def caption_clip(h,args):
    import clips
    folder = project_dir_for(h,args.get('project'))
    proj = hydrate_project(h,folder)
    item = next((i for t in proj['timeline']['tracks'] if t['type']=='video'
                 for i in t['items'] if i['id']==args.get('item')),None)
    if not item:
        raise ValueError('Select a video clip first.')
    clip = next(c for c in proj['clips'] if c['id']==item['clipId'])
    path = (folder/clip['file']).resolve()
    if path.parent != folder.resolve():
        raise ValueError('Invalid project clip.')
    with _CC_LOCK:
        return {'words':_cc_words(clips.ffmpeg(h),path,item['in'],item['out'])}


def _captions(raw):
    if not raw:
        return None
    fonts = ('Arial','Arial Black','Impact','Segoe UI','Verdana','Georgia','Consolas','Trebuchet MS')
    words = []
    for a,b,w in raw.get('words',[]):
        a,b = float(a),float(b)
        w = re.sub(r'[\\{}\x00-\x1f]', '', str(w))[:100].strip()
        if w and 0 <= a < b < 1e7 and (not words or a>=words[-1][0]):
            words.append([a,b,w])
    options = {}
    if raw.get('animation') in ('none','fade','pop','zoom','flash'):
        options['animation'] = raw['animation']
        options['entranceMs'] = max(50,min(500,int(raw.get('entranceMs',180))))
    if raw.get('mode') in ('single','build','whole'):
        options['mode'] = raw['mode']
        for field in ('ends','singleEnds'):
            ends = raw.get(field) or {}
            options[field] = {}
            for i,(a,b,_) in enumerate(words):
                key = str(i)
                if key in ends:
                    limit = words[i+1][0] if i+1<len(words) else 1e7
                    options[field][key] = min(limit,max(a+.001,float(ends[key])))
    return dict(**options,words=words,font=raw['font'] if raw.get('font') in fonts else fonts[0],
                size=max(2,min(14,int(raw.get('size',7)))),
                x=max(5,min(95,int(raw.get('x',50)))),y=max(8,min(92,int(raw.get('y',80)))))


def _cc_entrance(cc, seconds):
    """ASS overrides affect only the incoming text in this dialogue event."""
    effect = cc.get('animation')
    ms = max(1,min(cc.get('entranceMs',180),round(seconds*750)))
    if effect == 'fade':
        return rf'{{\alpha&HFF&\t(0,{ms},\alpha&H00&)}}'
    if effect == 'flash':
        return rf'{{\1c&H32D4FF&\t(0,{ms},\1c&HFFFFFF&)}}'
    if effect == 'zoom':
        return rf'{{\fscx140\fscy140\t(0,{ms},\fscx100\fscy100)}}'
    if effect == 'pop':
        peak = round(ms*.6)
        return rf'{{\fscx65\fscy65\t(0,{peak},\fscx112\fscy112)\t({peak},{ms},\fscx100\fscy100)}}'
    return ''


def _cc_cues(cc, start, stop, animate=False):
    def entrance(a,b):
        return _cc_entrance(cc,b-a) if animate else ''

    words = cc['words']
    ends = cc.get('ends', {})
    mode = cc.get('mode','single')
    if mode == 'single':
        ends = cc.get('singleEnds', {})
    group = []
    for i,(a,b,text) in enumerate(words):
        if a >= stop:
            break
        limit = min(stop,words[i+1][0]) if i+1<len(words) else stop
        clear = min(limit,ends.get(str(i),b))
        last = str(i) in ends or limit >= stop
        if mode == 'single':
            if clear > max(start,a):
                yield max(start,a),clear,entrance(max(start,a),clear)+text
            continue
        if (clear if last else b) > start:
            group.append((max(start,a),text))
        if last and group:
            if mode == 'whole':
                yield group[0][0],clear,entrance(group[0][0],clear)+' '.join(w for _,w in group)
            else:
                phrase = []
                for j,(at,w) in enumerate(group):
                    phrase.append(w)
                    until = group[j+1][0] if j+1<len(group) else clear
                    if until>at:
                        yield at,until,' '.join([*phrase[:-1],entrance(at,until)+w])
            group = []


def _cc_ass(item,path,width,height):
    cc = item.get('captions')
    if not cc:
        return False
    size = height*cc['size']/100
    x,y = width*cc['x']/100,height*cc['y']/100
    rows = []
    margin = round(width*min(.45,abs(.5-cc['x']/100)+.02))
    for a,b,w in _cc_cues(cc,item['in'],item['out'],animate=True):
        a,b = max(a,item['in']),min(b,item['out'])
        if b>a:
            start,end = _ass_time(round(a-item['in'],2)),_ass_time(round(b-item['in'],2))
            rows.append(f'Dialogue: 0,{start},{end},Word,,0,0,0,,{{\\pos({x:.1f},{y:.1f})}}{w}')
    if not rows:
        return False
    path.write_text(f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
ScaledBorderAndShadow: yes
WrapStyle: 1
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Word,{cc['font']},{size*1.15:.2f},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,{size*.055:.2f},0,5,{margin},{margin},0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""" + '\n'.join(rows)+'\n',encoding='utf-8')
    return True
