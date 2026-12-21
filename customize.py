"""Hub settings: look-and-feel preferences and launcher photos.

Stored in data/hub-customize.json and data/launcher-art/. Kept separate from
workspace-v2.json so the other hub modules never need to know about it.
"""
import json, re, threading, time, uuid
from pathlib import Path

_LOCK = threading.Lock()
MAX_PHOTO = 15 * 1024 * 1024
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
THEMES = ('classic', 'glass', 'vice', 'sunset', 'ocean', 'midnight', 'jungle', 'mono')
COLOR_KEYS = ('accent', 'bg', 'panel', 'side', 'text', 'muted', 'line')
CHOICES = {
    'photoStyle': ('thumb', 'banner', 'off'),
    'photoFit': ('cover', 'contain'),
    'density': ('compact', 'comfortable'),
    'font': ('sf', 'segoe'),
}
NUMBERS = {  # key: (min, max, default)
    'fontScale': (85, 130, 100),
    'radius': (0, 24, 12),
    'wallDim': (0, 95, 70),
    'wallBlur': (0, 20, 0),
    'photoDim': (0, 90, 45),
    'clarity': (0, 100, 100),
}
TEXTS = {'brand': 24, 'tagline': 40}
ART_PRESETS = (
    ('default', 'splash/Jason_and_Lucia_01_landscape.jpg'),
    ('jason-lucia-02', 'splash/Jason_and_Lucia_02_landscape.jpg'),
    ('jason-lucia-beach', 'splash/Jason_and_Lucia_Beach_landscape.jpg'),
    ('jason-lucia-motel', 'splash/Jason_and_Lucia_Motel_landscape.jpg'),
    ('jason-lucia-robbery', 'splash/Jason_and_Lucia_Robbery_landscape.jpg'),
    ('jason-lucia-lock-and-load', 'splash/Jason_Lucia_Lock_And_Load_landscape.jpg'),
    ('jason-lucia-rooftop', 'splash/Jason_Lucia_Rooftop_landscape.jpg'),
    ('boobie-ike', 'splash/Boobie_Ike_landscape.jpg'),
    ('brian-heder', 'splash/Brian_Heder_landscape.jpg'),
    ('cal-hampton', 'splash/Cal_Hampton_landscape.jpg'),
    ('drequan-priest', 'splash/DreQuan_Priest_landscape.jpg'),
    ('raul-bautista', 'splash/Raul_Bautista_landscape.jpg'),
    ('real-dimez', 'splash/Real_Dimez_landscape.jpg'),
)
ART_PRESET_FILES = dict(ART_PRESETS)
DEFAULTS = dict(theme='glass', font='sf', colors={}, photoStyle='thumb', photoFit='cover', density='compact',
                brand='', tagline='', wallpaperRemoved=False, artPreset='default', welcomeVersion='',
                **{k: v[2] for k, v in NUMBERS.items()})
MIME = {'png': 'image/png', 'jpg': 'image/jpeg', 'webp': 'image/webp', 'gif': 'image/gif'}
DEFAULT_ART_DIR = Path(__file__).resolve().parent / 'default-art'
DEFAULT_WALLPAPER = DEFAULT_ART_DIR / ART_PRESET_FILES['default']


def _paths(hub):
    art = hub.DATA / 'launcher-art'
    return hub.DATA / 'hub-customize.json', art


def _app_version(hub):
    home = getattr(hub, 'HOME', None) or Path(__file__).resolve().parent
    try:
        return (Path(home) / 'VERSION').read_text(encoding='utf-8').strip()
    except OSError:
        return ''


def _kind(raw):
    if raw.startswith(b'\x89PNG\r\n\x1a\n'): return 'png'
    if raw.startswith(b'\xff\xd8\xff'): return 'jpg'
    if raw[:4] == b'RIFF' and raw[8:12] == b'WEBP': return 'webp'
    if raw[:6] in (b'GIF87a', b'GIF89a'): return 'gif'
    return None


def _load(hub):
    path, _ = _paths(hub)
    try:
        saved = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(saved, dict): saved = {}
    except (OSError, ValueError):
        saved = {}
    return clean({**DEFAULTS, **saved})


def clean(values):
    """Return a validated copy; anything unknown or malformed falls back to defaults."""
    out = dict(DEFAULTS)
    theme = values.get('theme')
    if theme in THEMES: out['theme'] = theme
    colors = values.get('colors') if isinstance(values.get('colors'), dict) else {}
    out['colors'] = {k: colors[k].lower() for k in COLOR_KEYS if isinstance(colors.get(k), str) and HEX.match(colors[k])}
    for key, allowed in CHOICES.items():
        if values.get(key) in allowed: out[key] = values[key]
    for key, (lo, hi, default) in NUMBERS.items():
        try: out[key] = max(lo, min(hi, int(round(float(values.get(key, default))))))
        except (TypeError, ValueError): out[key] = default
    for key, limit in TEXTS.items():
        text = values.get(key, '')
        out[key] = ' '.join(str(text).split())[:limit] if isinstance(text, str) else ''
    out['wallpaperRemoved'] = bool(values.get('wallpaperRemoved', False))
    art_preset = values.get('artPreset')
    out['artPreset'] = art_preset if art_preset in ART_PRESET_FILES else 'default'
    wver = values.get('welcomeVersion', '')
    out['welcomeVersion'] = ' '.join(str(wver).split())[:24] if isinstance(wver, str) else ''
    return out


def _art_url(preset_id):
    fname = ART_PRESET_FILES.get(preset_id)
    if not fname:
        return ''
    path = DEFAULT_ART_DIR / fname
    if not path.is_file():
        return ''
    ext = path.suffix.lstrip('.').lower()
    if ext not in MIME:
        return ''
    slug = 'wallpaper' if preset_id == 'default' else preset_id
    return f'/hub-art/default-{slug}.{ext}?v={int(path.stat().st_mtime)}'


def _art_presets():
    items = []
    for pid, _ in ART_PRESETS:
        url = _art_url(pid)
        if url:
            items.append({'id': pid, 'url': url})
    return items


def _photos(hub, data=None):
    _, art = _paths(hub)
    result = {}
    if art.is_dir():
        for f in art.iterdir():
            stem, _, ext = f.name.rpartition('.')
            if f.is_file() and ext in MIME and stem:
                result[stem] = f'/hub-art/{f.name}?v={int(f.stat().st_mtime)}'
    if 'wallpaper' not in result and not (data or {}).get('wallpaperRemoved'):
        preset = (data or {}).get('artPreset', 'default')
        url = _art_url(preset) or _art_url('default')
        if url:
            result['wallpaper'] = url
    return result


def view(hub):
    with _LOCK:
        path, _ = _paths(hub)
        is_first_run = not path.is_file()
        data = _load(hub)
        data['photos'] = _photos(hub, data)
    app_ver = _app_version(hub)
    data['themes'] = list(THEMES)
    data['artPresets'] = _art_presets()
    data['appVersion'] = app_ver
    data['isFirstRun'] = is_first_run
    data['needsThemePrompt'] = bool(app_ver and data.get('welcomeVersion') != app_ver)
    return data


def _target(hub, key):
    """Photo owner: an existing launcher id, or 'wallpaper'."""
    if key == 'wallpaper': return key
    with hub.LOCK:
        if any(p.get('id') == key for p in hub.state['profiles']): return key
    raise ValueError('That launcher no longer exists. Reload the hub.')


def _remove(art, key):
    for ext in MIME:
        (art / f'{key}.{ext}').unlink(missing_ok=True)


def _write_settings(hub, data):
    path, _ = _paths(hub)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(data, indent=2), encoding='utf-8')
    tmp.replace(path)


def save(hub, args):
    _, art = _paths(hub)
    with _LOCK:
        prev = _load(hub)
        incoming = dict(args) if isinstance(args, dict) else {}
        if incoming.pop('clearCustomWallpaper', False):
            _remove(art, 'wallpaper')
            incoming['wallpaperRemoved'] = False
        if 'wallpaperRemoved' not in incoming:
            incoming['wallpaperRemoved'] = prev.get('wallpaperRemoved', False)
        if 'artPreset' not in incoming:
            incoming['artPreset'] = prev.get('artPreset', 'default')
        if 'welcomeVersion' not in incoming:
            incoming['welcomeVersion'] = prev.get('welcomeVersion', '')
        data = clean(incoming)
        _write_settings(hub, data)


def set_photo(hub, key, raw):
    key = _target(hub, key)
    if not raw or len(raw) > MAX_PHOTO: raise ValueError('Choose an image smaller than 15 MB.')
    ext = _kind(raw)
    if not ext: raise ValueError('Use a PNG, JPG, WEBP or GIF image.')
    _, art = _paths(hub)
    with _LOCK:
        art.mkdir(parents=True, exist_ok=True)
        tmp = art / f'.{uuid.uuid4().hex}.tmp'
        tmp.write_bytes(raw)
        _remove(art, key)
        tmp.replace(art / f'{key}.{ext}')
        if key == 'wallpaper':
            data = _load(hub)
            if data.get('wallpaperRemoved'):
                data['wallpaperRemoved'] = False
                _write_settings(hub, data)


def clear_photo(hub, key):
    if key != 'wallpaper' and not re.fullmatch(r'[0-9a-f]{32}', key or ''): raise ValueError('Unknown photo.')
    _, art = _paths(hub)
    with _LOCK:
        _remove(art, key)
        if key == 'wallpaper':
            data = _load(hub)
            data['wallpaperRemoved'] = True
            _write_settings(hub, data)


def handle_post(handler, hub, length):
    """Routes POST /api/hub-*. Returns the updated hub settings."""
    route = hub.urlsplit(handler.path)
    query = hub.parse_qs(route.query)
    action = route.path.removeprefix('/api/')
    if action == 'hub-photo':
        if length <= 0 or length > MAX_PHOTO: raise ValueError('Choose an image smaller than 15 MB.')
        set_photo(hub, query.get('id', [''])[0], handler.rfile.read(length))
    else:
        if length > 1024 * 1024: raise ValueError('Request too large.')
        args = json.loads(handler.rfile.read(length) or b'{}')
        if action == 'hub-custom-save': save(hub, args)
        elif action == 'hub-photo-remove': clear_photo(hub, str(args.get('id', '')))
        else: raise ValueError('Unknown action.')
    return handler.respond(view(hub))


def serve_art(handler, hub):
    name = hub.urlsplit(handler.path).path.split('/')[-1]
    if name == 'inter.woff2':  # bundled Apple-style fallback font (Inter, SIL OFL)
        font = Path(__file__).resolve().parent / 'fonts' / 'inter-latin.woff2'
        if not font.is_file(): return handler.respond({'error': 'Not found'}, 404)
        return _send(handler, font.read_bytes(), 'font/woff2')
    if name.startswith('default-'):
        rest, _, ext = name[len('default-'):].rpartition('.')
        if ext in MIME and rest:
            slug = 'default' if rest == 'wallpaper' else rest
            fname = ART_PRESET_FILES.get(slug)
            if fname:
                path = DEFAULT_ART_DIR / fname
                if path.is_file() and path.suffix.lstrip('.').lower() == ext:
                    return _send(handler, path.read_bytes(), MIME[ext])
        return handler.respond({'error': 'Not found'}, 404)
    stem, _, ext = name.rpartition('.')
    if ext not in MIME or not re.fullmatch(r'[0-9a-f]{32}|wallpaper', stem):
        return handler.respond({'error': 'Not found'}, 404)
    _, art = _paths(hub)
    path = art / name
    if not path.is_file(): return handler.respond({'error': 'Not found'}, 404)
    return _send(handler, path.read_bytes(), MIME[ext])


def _send(handler, data, mime):
    handler.send_response(200)
    handler.send_header('Content-Type', mime)
    handler.send_header('Content-Length', str(len(data)))
    handler.send_header('Cache-Control', 'private, max-age=31536000, immutable')
    handler.end_headers()
    handler.wfile.write(data)
