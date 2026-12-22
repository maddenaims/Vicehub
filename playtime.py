"""Playtime & session history tracking plus side-by-side CapFrameX benchmark comparison."""
import hashlib, json, time, uuid
from pathlib import Path
import recordings

MAX_SESSIONS = 300


def _store_path(h):
    return h.DATA / 'playtime.json'


def _load(h):
    p = _store_path(h)
    if not p.is_file():
        return {'totals': {}, 'sessions': [], 'active': None}
    try:
        data = json.loads(p.read_text(encoding='utf-8'))
        if not isinstance(data, dict):
            return {'totals': {}, 'sessions': [], 'active': None}
        data.setdefault('totals', {})
        data.setdefault('sessions', [])
        data.setdefault('active', None)
        return data
    except (OSError, ValueError):
        return {'totals': {}, 'sessions': [], 'active': None}


def _save(h, data):
    p = _store_path(h)
    tmp = p.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(data, indent=2), encoding='utf-8')
    tmp.replace(p)


def start_session(h, profile, safe_mode=False):
    """Record the start of a game session for a launcher profile."""
    data = _load(h)
    now = time.time()
    # If an old active session was never closed, close it gracefully first
    if data.get('active'):
        end_session(h)
        data = _load(h)
    active = dict(
        id=uuid.uuid4().hex,
        profile=profile['id'],
        launcher=profile['name'],
        startedTs=now,
        started=time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(now)),
        safeMode=bool(safe_mode),
    )
    data['active'] = active
    _save(h, data)
    return active


def end_session(h, profile_id=''):
    """Close the active game session and update per-launcher totals."""
    data = _load(h)
    active = data.get('active')
    if not active:
        return None
    if profile_id and active.get('profile') != profile_id:
        return None
    now = time.time()
    dur = max(0, int(round(now - float(active.get('startedTs') or now))))
    rec = dict(
        id=active.get('id') or uuid.uuid4().hex,
        profile=active['profile'],
        launcher=active.get('launcher', 'Launcher'),
        started=active.get('started', ''),
        ended=time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(now)),
        durationSec=dur,
        safeMode=bool(active.get('safeMode')),
    )
    data['active'] = None
    data['sessions'].insert(0, rec)
    data['sessions'] = data['sessions'][:MAX_SESSIONS]

    tot = data['totals'].get(rec['profile']) or {'totalSec': 0, 'sessions': 0, 'lastPlayed': '', 'lastDurationSec': 0}
    tot['totalSec'] = int(tot.get('totalSec', 0)) + dur
    tot['sessions'] = int(tot.get('sessions', 0)) + 1
    tot['lastPlayed'] = rec['ended']
    tot['lastDurationSec'] = dur
    data['totals'][rec['profile']] = tot
    _save(h, data)
    return rec


def summary(h):
    data = _load(h)
    profiles = {p['id']: p['name'] for p in h.state.get('profiles', [])}
    totals = {}
    for pid, tot in (data.get('totals') or {}).items():
        totals[pid] = dict(
            profile=pid,
            launcher=profiles.get(pid, 'Launcher'),
            totalSec=int(tot.get('totalSec', 0)),
            sessions=int(tot.get('sessions', 0)),
            lastPlayed=tot.get('lastPlayed', ''),
            lastDurationSec=int(tot.get('lastDurationSec', 0)),
        )
    return dict(
        totals=totals,
        recent=(data.get('sessions') or [])[:50],
        active=data.get('active'),
    )


def clear_history(h, profile_id=''):
    data = _load(h)
    if profile_id:
        data['totals'].pop(profile_id, None)
        data['sessions'] = [s for s in data['sessions'] if s.get('profile') != profile_id]
    else:
        data['totals'] = {}
        data['sessions'] = []
    _save(h, data)
    h.event('Cleared playtime history' + (f' for {profile_id}' if profile_id else ''))


# ------------------------------------------------------------------ Side-by-Side Benchmark Compare

def benchmarks_listing(h):
    """Return CapFrameX captures formatted for side-by-side FPS benchmark comparison."""
    try:
        caps = recordings.all_captures(h)
    except Exception:
        caps = []
    out = []
    for cap in caps:
        path_str = cap.get('path', '')
        cid = cap.get('id') or hashlib.sha1(path_str.encode('utf-8')).hexdigest()[:16]
        prof_id, prof_name = '', ''
        try:
            res = recordings.launcher_for_process(h, cap.get('process', ''), cap.get('start'))
            if isinstance(res, dict):
                prof_id, prof_name = res.get('id', ''), res.get('name', '')
            elif isinstance(res, (tuple, list)) and len(res) >= 2:
                prof_id, prof_name = str(res[0] or ''), str(res[1] or '')
        except Exception:
            pass
        end_ts = float(cap.get('end') or 0)
        out.append(dict(
            id=cid,
            name=Path(path_str).stem if path_str else (cap.get('game') or cap.get('process') or 'Capture'),
            launcher=prof_name or (cap.get('process') or 'Unknown'),
            profile=prof_id,
            process=cap.get('process', ''),
            game=cap.get('game', ''),
            date=time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(end_ts)) if end_ts else '',
            endTs=end_ts,
            duration=cap.get('duration', 0),
            frames=cap.get('frames', 0),
            avg=cap.get('avg', 0),
            p1=cap.get('p1', 0),
            p01=cap.get('p01', 0),
            min=cap.get('min', 0),
            max=cap.get('max', 0),
            resolution=cap.get('resolution', ''),
            gpu=cap.get('gpu', ''),
            frameGen=bool(cap.get('frameGen')),
            series=(cap.get('series') or [])[:120],
            path=path_str,
        ))
    out.sort(key=lambda x: x['endTs'], reverse=True)
    return out


def compare_benchmarks(h, ids):
    """Compare 2 to 4 CapFrameX captures against the first selected baseline run."""
    all_runs = {r['id']: r for r in benchmarks_listing(h)}
    picked = [all_runs[i] for i in (ids or []) if i in all_runs][:4]
    if len(picked) < 2:
        raise ValueError('Select at least 2 CapFrameX captures to compare.')
    base = picked[0]

    def delta(val, ref):
        if not ref:
            return 0.0, 0.0
        diff = round(val - ref, 1)
        pct = round(((val - ref) / ref) * 100.0, 1)
        return diff, pct

    compared = []
    for idx, run in enumerate(picked):
        entry = dict(run, isBaseline=(idx == 0))
        if idx == 0:
            entry['deltas'] = {'avg': 0.0, 'avgPct': 0.0, 'p1': 0.0, 'p1Pct': 0.0, 'p01': 0.0, 'p01Pct': 0.0}
        else:
            da, pa = delta(run['avg'], base['avg'])
            d1, p1 = delta(run['p1'], base['p1'])
            d01, p01 = delta(run['p01'], base['p01'])
            entry['deltas'] = {'avg': da, 'avgPct': pa, 'p1': d1, 'p1Pct': p1, 'p01': d01, 'p01Pct': p01}
        compared.append(entry)
    return dict(baseline=base['id'], runs=compared)


def action(h, name, args):
    if name == 'playtime-clear':
        clear_history(h, args.get('profile', ''))
        return summary(h)
    raise ValueError('Unknown playtime action.')
