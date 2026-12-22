"""Optional local Python & AI object-removal (inpainting) backend for Image Studio.

Zero required dependencies at import time:
- If `simple_lama_inpainting` (LaMa neural AI) is installed -> photorealistic AI object removal.
- Else if `cv2` + `numpy` (OpenCV) is installed -> fast C++ Telea / Navier-Stokes inpainting.
- Else -> frontend automatically uses its built-in multi-scale Canvas patch-fill engine.
"""
import base64
import importlib
import io
import subprocess
import sys
import threading
import time

_LOCK = threading.RLock()
_LAMA_MODEL = None
_INSTALL_JOB = {
    'running': False,
    'engine': '',
    'message': '',
    'done': False,
    'ok': False,
    'error': '',
}

_ENGINE_PACKAGES = {
    'opencv': ['opencv-python-headless', 'numpy', 'pillow'],
    'lama': ['simple-lama-inpainting', 'pillow', 'numpy'],
}


def _has_mod(name: str) -> bool:
    try:
        importlib.invalidate_caches()
        return importlib.util.find_spec(name) is not None
    except Exception:
        return False


def status() -> dict:
    has_lama = _has_mod('simple_lama_inpainting') and _has_mod('PIL')
    has_cv2 = _has_mod('cv2') and _has_mod('numpy')
    active = 'lama' if has_lama else ('opencv' if has_cv2 else 'canvas')
    with _LOCK:
        job = dict(_INSTALL_JOB)
    return {
        'active': active,
        'engines': [
            {
                'id': 'lama',
                'label': 'LaMa Neural AI',
                'available': has_lama,
                'sizeHint': '~200 MB + PyTorch',
                'description': 'Photorealistic deep-learning object removal (best for HUDs, props, people, and complex game textures).',
            },
            {
                'id': 'opencv',
                'label': 'OpenCV (Telea / NS)',
                'available': has_cv2,
                'sizeHint': '~35 MB',
                'description': 'Fast local C++ inpainting for quick HUD icons, watermarks, and clean surfaces.',
            },
            {
                'id': 'canvas',
                'label': 'Built-in Canvas Patch Fill',
                'available': True,
                'sizeHint': 'Built-in (0 MB)',
                'description': 'Zero-dependency multi-scale patch & boundary fill right in the browser.',
            },
        ],
        'installJob': job,
    }


def _strip_data_url(b64_str: str) -> bytes:
    if not isinstance(b64_str, str) or not b64_str.strip():
        raise ValueError('Missing image data.')
    if ',' in b64_str and b64_str.startswith('data:'):
        b64_str = b64_str.split(',', 1)[1]
    return base64.b64decode(b64_str)


def _get_lama():
    global _LAMA_MODEL
    with _LOCK:
        if _LAMA_MODEL is None:
            from simple_lama_inpainting import SimpleLama
            _LAMA_MODEL = SimpleLama()
        return _LAMA_MODEL


def inpaint(image_b64: str, mask_b64: str, mode: str = 'auto', radius: int = 5) -> dict:
    t0 = time.perf_counter()
    img_bytes = _strip_data_url(image_b64)
    mask_bytes = _strip_data_url(mask_b64)
    st = status()
    avail = {e['id']: e['available'] for e in st['engines']}

    chosen = mode if mode in ('lama', 'opencv', 'opencv_ns') else 'auto'
    if chosen == 'auto':
        if avail.get('lama'):
            chosen = 'lama'
        elif avail.get('opencv'):
            chosen = 'opencv'
        else:
            return {'ok': False, 'fallback': 'canvas', 'error': 'No local Python inpaint engine installed.'}

    if chosen == 'lama':
        if not avail.get('lama'):
            return {'ok': False, 'fallback': 'canvas', 'error': 'LaMa Neural AI engine is not installed.'}
        from PIL import Image
        im = Image.open(io.BytesIO(img_bytes)).convert('RGB')
        mk = Image.open(io.BytesIO(mask_bytes)).convert('L')
        if mk.size != im.size:
            mk = mk.resize(im.size, Image.NEAREST)
        lama = _get_lama()
        out = lama(im, mk)
        if out.size != im.size:
            out = out.resize(im.size, Image.LANCZOS)
        # Preserve original alpha channel if source PNG had transparency
        orig_rgba = Image.open(io.BytesIO(img_bytes)).convert('RGBA')
        out_rgba = out.convert('RGBA')
        out_rgba.putalpha(orig_rgba.split()[3])
        buf = io.BytesIO()
        out_rgba.save(buf, format='PNG')
        b64 = 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode('ascii')
        return {'ok': True, 'image': b64, 'engine': 'lama', 'ms': int((time.perf_counter() - t0) * 1000)}

    if chosen in ('opencv', 'opencv_ns'):
        if not avail.get('opencv'):
            return {'ok': False, 'fallback': 'canvas', 'error': 'OpenCV engine is not installed.'}
        import cv2
        import numpy as np
        arr = np.frombuffer(img_bytes, dtype=np.uint8)
        m_arr = np.frombuffer(mask_bytes, dtype=np.uint8)
        bgra = cv2.imdecode(arr, cv2.IMREAD_UNCHANGED)
        mask_raw = cv2.imdecode(m_arr, cv2.IMREAD_GRAYSCALE)
        if bgra is None or mask_raw is None:
            raise ValueError('Could not decode image or mask PNG.')
        has_alpha = bgra.ndim == 3 and bgra.shape[2] == 4
        bgr = bgra[:, :, :3] if has_alpha else (cv2.cvtColor(bgra, cv2.COLOR_GRAY2BGR) if bgra.ndim == 2 else bgra)
        alpha = bgra[:, :, 3] if has_alpha else None
        if mask_raw.shape[:2] != bgr.shape[:2]:
            mask_raw = cv2.resize(mask_raw, (bgr.shape[1], bgr.shape[0]), interpolation=cv2.INTER_NEAREST)
        _, mask_bin = cv2.threshold(mask_raw, 16, 255, cv2.THRESH_BINARY)
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        mask_bin = cv2.dilate(mask_bin, kernel, iterations=1)
        rad = max(2, min(25, int(radius or 5)))
        algo = cv2.INPAINT_NS if chosen == 'opencv_ns' else cv2.INPAINT_TELEA
        res_bgr = cv2.inpaint(bgr, mask_bin, rad, algo)
        if has_alpha and alpha is not None:
            res = cv2.merge([res_bgr[:, :, 0], res_bgr[:, :, 1], res_bgr[:, :, 2], alpha])
        else:
            res = res_bgr
        ok, enc = cv2.imencode('.png', res)
        if not ok:
            raise RuntimeError('Failed to encode result PNG.')
        b64 = 'data:image/png;base64,' + base64.b64encode(enc.tobytes()).decode('ascii')
        return {'ok': True, 'image': b64, 'engine': chosen, 'ms': int((time.perf_counter() - t0) * 1000)}

    return {'ok': False, 'fallback': 'canvas', 'error': f'Unknown engine: {chosen}'}


def start_install(engine: str) -> dict:
    engine = (engine or '').strip().lower()
    if engine not in _ENGINE_PACKAGES:
        raise ValueError('Choose either "opencv" or "lama".')
    with _LOCK:
        if _INSTALL_JOB['running']:
            return dict(_INSTALL_JOB)
        _INSTALL_JOB.update({
            'running': True,
            'engine': engine,
            'message': f'Installing {engine} engine via pip…',
            'done': False,
            'ok': False,
            'error': '',
        })

    pkgs = _ENGINE_PACKAGES[engine]

    def _worker():
        try:
            cmd = [sys.executable, '-m', 'pip', 'install', '--upgrade', *pkgs]
            flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding='utf-8',
                errors='replace',
                creationflags=flags,
            )
            last_line = ''
            for line in proc.stdout:
                s = line.strip()
                if s:
                    last_line = s[:140]
                    with _LOCK:
                        _INSTALL_JOB['message'] = last_line
            rc = proc.wait()
            importlib.invalidate_caches()
            with _LOCK:
                _INSTALL_JOB['running'] = False
                _INSTALL_JOB['done'] = True
                if rc == 0:
                    _INSTALL_JOB['ok'] = True
                    _INSTALL_JOB['message'] = f'{engine.upper()} engine installed and ready!'
                else:
                    _INSTALL_JOB['ok'] = False
                    _INSTALL_JOB['error'] = last_line or f'pip exited with code {rc}'
                    _INSTALL_JOB['message'] = _INSTALL_JOB['error']
        except Exception as exc:
            with _LOCK:
                _INSTALL_JOB['running'] = False
                _INSTALL_JOB['done'] = True
                _INSTALL_JOB['ok'] = False
                _INSTALL_JOB['error'] = str(exc)
                _INSTALL_JOB['message'] = str(exc)

    threading.Thread(target=_worker, daemon=True).start()
    with _LOCK:
        return dict(_INSTALL_JOB)
