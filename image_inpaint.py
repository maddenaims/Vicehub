"""Optional local Python & AI object-removal and generative inpainting backend for Image Studio.

Zero required dependencies at import time and 100% prebuilt binary wheels
(never compiles Pillow from source on Python 3.13/3.14):
- SDXL Generative Inpainting (CUDA GPU): prompt-based object replacement/generation via Diffusers + PyTorch cu128.
- LaMa Neural AI (ONNX): photorealistic object removal via ONNX Runtime + `lama_fp32.onnx`.
- OpenCV C++: fast Telea / Navier-Stokes removal via `opencv-python-headless` + `numpy`.
- Built-in Canvas: zero-dependency JS multi-scale patch fill in the browser.

Optional packages install locally into `data/inpaint-deps` (and `data/sdxl-deps`),
and models cache into `data/models`.
"""
import base64
import importlib
import importlib.util
import io
import os
import random
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

HOME = Path(__file__).resolve().parent
DEPS_DIR = HOME / 'data' / 'inpaint-deps'
SDXL_DEPS_DIR = HOME / 'data' / 'sdxl-deps'
MODELS_DIR = HOME / 'data' / 'models'
LAMA_MODEL_PATH = MODELS_DIR / 'lama_fp32.onnx'
LAMA_MODEL_URL = urllib.parse.urlunparse((
    'https',
    'huggingface.co',
    '/Carve/LaMa-ONNX/resolve/main/lama_fp32.onnx',
    '',
    '',
    '',
))
PYTORCH_CU128_INDEX = urllib.parse.urlunparse((
    'https',
    'download.pytorch.org',
    '/whl/cu128',
    '',
    '',
    '',
))
SDXL_INPAINT_REPO = 'diffusers/stable-diffusion-xl-1.0-inpainting-0.1'

_LOCK = threading.RLock()
_LAMA_SESSION = None
_SDXL_PIPE = None
_INSTALL_JOB = {
    'running': False,
    'engine': '',
    'message': '',
    'done': False,
    'ok': False,
    'error': '',
}

_ENGINE_PACKAGES = {
    'opencv': ['opencv-python-headless', 'numpy'],
    'lama': ['onnxruntime', 'opencv-python-headless', 'numpy'],
    'sdxl': ['torch', 'diffusers', 'transformers', 'accelerate', 'safetensors', 'pillow', 'huggingface_hub'],
}


def _ensure_deps_path():
    for d in (SDXL_DEPS_DIR, DEPS_DIR):
        p = str(d)
        if d.is_dir() and p not in sys.path:
            sys.path.insert(0, p)


_ensure_deps_path()


def _has_mod(name: str) -> bool:
    _ensure_deps_path()
    try:
        importlib.invalidate_caches()
        return importlib.util.find_spec(name) is not None
    except Exception:
        return False


def status() -> dict:
    has_cv2 = _has_mod('cv2') and _has_mod('numpy')
    has_lama = has_cv2 and _has_mod('onnxruntime') and LAMA_MODEL_PATH.is_file() and LAMA_MODEL_PATH.stat().st_size > 10_000_000
    has_sdxl = has_cv2 and _has_mod('torch') and _has_mod('diffusers') and _has_mod('transformers') and _has_mod('PIL')
    active = 'lama' if has_lama else ('opencv' if has_cv2 else 'canvas')
    with _LOCK:
        job = dict(_INSTALL_JOB)
    return {
        'active': active,
        'sdxlAvailable': has_sdxl,
        'engines': [
            {
                'id': 'lama',
                'label': 'LaMa Neural AI (ONNX)',
                'available': has_lama,
                'sizeHint': '~250 MB (no PyTorch)',
                'description': 'Photorealistic deep-learning object removal via ONNX Runtime.',
            },
            {
                'id': 'opencv',
                'label': 'OpenCV (Telea / NS)',
                'available': has_cv2,
                'sizeHint': '~55 MB',
                'description': 'Fast local C++ inpainting for quick HUD icons, watermarks, and clean surfaces.',
            },
            {
                'id': 'canvas',
                'label': 'Built-in Canvas Patch Fill',
                'available': True,
                'sizeHint': 'Built-in (0 MB)',
                'description': 'Zero-dependency multi-scale patch & boundary fill right in the browser.',
            },
            {
                'id': 'sdxl',
                'label': 'SDXL Generative Fill (CUDA GPU)',
                'available': has_sdxl,
                'sizeHint': '~3.5 GB libs + ~6.5 GB model',
                'description': '100% local offline prompt-based generative inpainting on NVIDIA CUDA GPUs (RTX 5070 Ti / 16 GB VRAM).',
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


def _get_lama_session():
    global _LAMA_SESSION
    _ensure_deps_path()
    with _LOCK:
        if _LAMA_SESSION is None:
            import onnxruntime as ort
            sess_opts = ort.SessionOptions()
            sess_opts.intra_op_num_threads = 0
            _LAMA_SESSION = ort.InferenceSession(
                str(LAMA_MODEL_PATH),
                sess_options=sess_opts,
                providers=['CPUExecutionProvider'],
            )
        return _LAMA_SESSION


def _get_sdxl_pipe():
    global _SDXL_PIPE
    _ensure_deps_path()
    with _LOCK:
        if _SDXL_PIPE is None:
            os.environ.setdefault('HF_HOME', str(MODELS_DIR / 'hf-cache'))
            import torch
            from diffusers import AutoPipelineForInpainting

            use_cuda = torch.cuda.is_available()
            dtype = torch.float16 if use_cuda else torch.float32
            kwargs = {'torch_dtype': dtype}
            if use_cuda:
                kwargs['variant'] = 'fp16'
            pipe = AutoPipelineForInpainting.from_pretrained(SDXL_INPAINT_REPO, **kwargs)
            if use_cuda:
                pipe = pipe.to('cuda')
                pipe.enable_attention_slicing()
                if hasattr(pipe, 'vae') and hasattr(pipe.vae, 'enable_slicing'):
                    pipe.vae.enable_slicing()
            _SDXL_PIPE = (pipe, 'cuda' if use_cuda else 'cpu')
        return _SDXL_PIPE


def _run_lama_onnx(bgr, mask_bin):
    import cv2
    import numpy as np

    h, w = bgr.shape[:2]
    ys, xs = np.where(mask_bin > 0)
    if ys.size == 0:
        return bgr

    min_x, max_x = int(xs.min()), int(xs.max())
    min_y, max_y = int(ys.min()), int(ys.max())
    bw = max_x - min_x + 1
    bh = max_y - min_y + 1
    pad = max(96, int(max(bw, bh) * 0.75))
    side = max(512, max(bw, bh) + pad * 2)
    cx = (min_x + max_x) // 2
    cy = (min_y + max_y) // 2
    x0 = max(0, min(w - 1, cx - side // 2))
    y0 = max(0, min(h - 1, cy - side // 2))
    x1 = min(w, x0 + side)
    y1 = min(h, y0 + side)
    if x1 - x0 < side:
        x0 = max(0, x1 - side)
    if y1 - y0 < side:
        y0 = max(0, y1 - side)

    roi_bgr = bgr[y0:y1, x0:x1]
    roi_mask = mask_bin[y0:y1, x0:x1]
    rh, rw = roi_bgr.shape[:2]

    sess = _get_lama_session()
    inputs = sess.get_inputs()
    in_h = inputs[0].shape[2] if isinstance(inputs[0].shape[2], int) else 512
    in_w = inputs[0].shape[3] if isinstance(inputs[0].shape[3], int) else 512

    rgb_512 = cv2.resize(cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2RGB), (in_w, in_h), interpolation=cv2.INTER_AREA)
    msk_512 = cv2.resize(roi_mask, (in_w, in_h), interpolation=cv2.INTER_NEAREST)
    msk_512 = (msk_512 > 16).astype(np.float32)

    img_tensor = np.transpose(rgb_512.astype(np.float32) / 255.0, (2, 0, 1))[None, ...]
    msk_tensor = msk_512[None, None, ...]

    feed = {inputs[0].name: img_tensor, inputs[1].name: msk_tensor}
    out = sess.run(None, feed)[0][0]
    out = np.transpose(out, (1, 2, 0))
    if float(out.max()) <= 1.5:
        out = out * 255.0
    out_rgb = np.clip(out, 0, 255).astype(np.uint8)
    out_bgr_roi = cv2.resize(cv2.cvtColor(out_rgb, cv2.COLOR_RGB2BGR), (rw, rh), interpolation=cv2.INTER_CUBIC)

    feather = cv2.GaussianBlur((roi_mask > 16).astype(np.float32), (9, 9), 0)[..., None]
    feather = np.clip(feather * 1.15, 0.0, 1.0)
    blended_roi = (out_bgr_roi.astype(np.float32) * feather + roi_bgr.astype(np.float32) * (1.0 - feather)).astype(np.uint8)
    res = bgr.copy()
    res[y0:y1, x0:x1] = blended_roi
    return res


def inpaint(image_b64: str, mask_b64: str, mode: str = 'auto', radius: int = 5) -> dict:
    _ensure_deps_path()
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

    if chosen == 'lama':
        if not avail.get('lama'):
            return {'ok': False, 'fallback': 'canvas', 'error': 'LaMa Neural AI engine is not installed.'}
        res_bgr = _run_lama_onnx(bgr, mask_bin)
    elif chosen in ('opencv', 'opencv_ns'):
        rad = max(2, min(25, int(radius or 5)))
        algo = cv2.INPAINT_NS if chosen == 'opencv_ns' else cv2.INPAINT_TELEA
        res_bgr = cv2.inpaint(bgr, mask_bin, rad, algo)
    else:
        return {'ok': False, 'fallback': 'canvas', 'error': f'Unknown engine: {chosen}'}

    if has_alpha and alpha is not None:
        res = cv2.merge([res_bgr[:, :, 0], res_bgr[:, :, 1], res_bgr[:, :, 2], alpha])
    else:
        res = res_bgr
    ok, enc = cv2.imencode('.png', res)
    if not ok:
        raise RuntimeError('Failed to encode result PNG.')
    b64 = 'data:image/png;base64,' + base64.b64encode(enc.tobytes()).decode('ascii')
    return {'ok': True, 'image': b64, 'engine': chosen, 'ms': int((time.perf_counter() - t0) * 1000)}


def gen_inpaint(
    image_b64: str,
    mask_b64: str,
    prompt: str,
    negative_prompt: str = '',
    strength: float = 0.88,
    steps: int = 22,
    guidance: float = 7.5,
    seed: int = -1,
) -> dict:
    """Prompt-based generative AI inpainting using local SDXL Inpainting on CUDA GPU."""
    _ensure_deps_path()
    prompt = (prompt or '').strip()
    if not prompt:
        raise ValueError('Enter a prompt describing what to generate in the masked area.')
    st = status()
    if not st.get('sdxlAvailable'):
        return {
            'ok': False,
            'needsInstall': True,
            'error': 'SDXL GPU engine is not installed yet. Click "+ Install SDXL GPU" in the AI Gen Fill bar.',
        }

    t0 = time.perf_counter()
    import cv2
    import numpy as np
    import torch
    from PIL import Image

    img_bytes = _strip_data_url(image_b64)
    mask_bytes = _strip_data_url(mask_b64)
    bgra = cv2.imdecode(np.frombuffer(img_bytes, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
    mask_raw = cv2.imdecode(np.frombuffer(mask_bytes, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
    if bgra is None or mask_raw is None:
        raise ValueError('Could not decode image or mask PNG.')

    has_alpha = bgra.ndim == 3 and bgra.shape[2] == 4
    bgr = bgra[:, :, :3] if has_alpha else (cv2.cvtColor(bgra, cv2.COLOR_GRAY2BGR) if bgra.ndim == 2 else bgra)
    alpha = bgra[:, :, 3] if has_alpha else None
    h, w = bgr.shape[:2]
    if mask_raw.shape[:2] != (h, w):
        mask_raw = cv2.resize(mask_raw, (w, h), interpolation=cv2.INTER_NEAREST)
    _, mask_bin = cv2.threshold(mask_raw, 16, 255, cv2.THRESH_BINARY)

    ys, xs = np.where(mask_bin > 0)
    if ys.size == 0:
        raise ValueError('Paint or select an area on the canvas first.')

    # Crop a generous context square around the mask (target 1024x1024 for SDXL)
    min_x, max_x = int(xs.min()), int(xs.max())
    min_y, max_y = int(ys.min()), int(ys.max())
    bw, bh = max_x - min_x + 1, max_y - min_y + 1
    pad = max(160, int(max(bw, bh) * 0.65))
    side = max(1024, max(bw, bh) + pad * 2)
    cx, cy = (min_x + max_x) // 2, (min_y + max_y) // 2
    x0 = max(0, min(w - 1, cx - side // 2))
    y0 = max(0, min(h - 1, cy - side // 2))
    x1 = min(w, x0 + side)
    y1 = min(h, y0 + side)
    if x1 - x0 < side:
        x0 = max(0, x1 - side)
    if y1 - y0 < side:
        y0 = max(0, y1 - side)

    roi_bgr = bgr[y0:y1, x0:x1]
    roi_mask = mask_bin[y0:y1, x0:x1]
    rh, rw = roi_bgr.shape[:2]

    # Resize ROI to 1024x1024 (SDXL native)
    pil_img = Image.fromarray(cv2.cvtColor(cv2.resize(roi_bgr, (1024, 1024), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB))
    pil_msk = Image.fromarray(cv2.resize(roi_mask, (1024, 1024), interpolation=cv2.INTER_NEAREST))

    pipe, device = _get_sdxl_pipe()
    use_seed = int(seed) if (seed is not None and int(seed) >= 0) else random.randint(1, 2_147_483_647)
    gen = torch.Generator(device=device).manual_seed(use_seed)
    neg = (negative_prompt or '').strip() or 'blurry, distorted, low quality, watermark, text artifacts'
    str_val = max(0.35, min(1.0, float(strength or 0.88)))
    step_val = max(10, min(40, int(steps or 22)))
    cfg_val = max(1.0, min(15.0, float(guidance or 7.5)))

    out_pil = pipe(
        prompt=prompt,
        negative_prompt=neg,
        image=pil_img,
        mask_image=pil_msk,
        strength=str_val,
        num_inference_steps=step_val,
        guidance_scale=cfg_val,
        generator=gen,
    ).images[0]

    out_bgr_roi = cv2.resize(cv2.cvtColor(np.array(out_pil), cv2.COLOR_RGB2BGR), (rw, rh), interpolation=cv2.INTER_CUBIC)
    feather = cv2.GaussianBlur((roi_mask > 16).astype(np.float32), (15, 15), 0)[..., None]
    feather = np.clip(feather * 1.12, 0.0, 1.0)
    blended_roi = (out_bgr_roi.astype(np.float32) * feather + roi_bgr.astype(np.float32) * (1.0 - feather)).astype(np.uint8)
    res_bgr = bgr.copy()
    res_bgr[y0:y1, x0:x1] = blended_roi

    if has_alpha and alpha is not None:
        res = cv2.merge([res_bgr[:, :, 0], res_bgr[:, :, 1], res_bgr[:, :, 2], alpha])
    else:
        res = res_bgr
    ok, enc = cv2.imencode('.png', res)
    if not ok:
        raise RuntimeError('Failed to encode generated PNG.')
    b64 = 'data:image/png;base64,' + base64.b64encode(enc.tobytes()).decode('ascii')
    return {
        'ok': True,
        'image': b64,
        'engine': 'sdxl',
        'device': device,
        'seed': use_seed,
        'ms': int((time.perf_counter() - t0) * 1000),
    }


def _download_lama_model():
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    if LAMA_MODEL_PATH.is_file() and LAMA_MODEL_PATH.stat().st_size > 10_000_000:
        return
    tmp = LAMA_MODEL_PATH.with_suffix('.onnx.part')
    req = urllib.request.Request(LAMA_MODEL_URL, headers={'User-Agent': 'Vicehub/2.4'})
    with urllib.request.urlopen(req, timeout=180) as resp, open(tmp, 'wb') as out:
        total = int(resp.headers.get('Content-Length') or 0)
        got = 0
        while True:
            chunk = resp.read(256 * 1024)
            if not chunk:
                break
            out.write(chunk)
            got += len(chunk)
            mb = got / (1024 * 1024)
            if total > 0:
                pct = int(got * 100 / total)
                msg = f'Downloading LaMa AI model ({mb:.1f} / {total / (1024 * 1024):.0f} MB · {pct}%)…'
            else:
                msg = f'Downloading LaMa AI model ({mb:.1f} MB)…'
            with _LOCK:
                _INSTALL_JOB['message'] = msg
    tmp.replace(LAMA_MODEL_PATH)


def start_install(engine: str) -> dict:
    engine = (engine or '').strip().lower()
    if engine not in _ENGINE_PACKAGES:
        raise ValueError('Choose "opencv", "lama", or "sdxl".')
    with _LOCK:
        if _INSTALL_JOB['running']:
            return dict(_INSTALL_JOB)
        _INSTALL_JOB.update({
            'running': True,
            'engine': engine,
            'message': f'Installing {engine.upper()} prebuilt wheels…',
            'done': False,
            'ok': False,
            'error': '',
        })

    pkgs = _ENGINE_PACKAGES[engine]
    target_dir = SDXL_DEPS_DIR if engine == 'sdxl' else DEPS_DIR

    def _worker():
        try:
            target_dir.mkdir(parents=True, exist_ok=True)
            cmd = [
                sys.executable, '-m', 'pip', 'install',
                '--upgrade', '--only-binary=:all:',
                '--target', str(target_dir),
            ]
            if engine == 'sdxl':
                cmd += ['--extra-index-url', PYTORCH_CU128_INDEX]
            cmd += pkgs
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
            if rc != 0:
                raise RuntimeError(last_line or f'pip exited with code {rc}')

            if engine == 'lama':
                _download_lama_model()

            _ensure_deps_path()
            importlib.invalidate_caches()
            with _LOCK:
                _INSTALL_JOB['running'] = False
                _INSTALL_JOB['done'] = True
                _INSTALL_JOB['ok'] = True
                _INSTALL_JOB['message'] = (
                    'SDXL GPU engine installed! First generation will download the ~6.5 GB SDXL inpainting model.'
                    if engine == 'sdxl' else f'{engine.upper()} engine installed and ready!'
                )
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
