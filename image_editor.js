/* ViceHub Image & Thumbnail Studio — Full Feature Suite */
let IMG_ED_W = 1920, IMG_ED_H = 1080;

const IE_CANVAS_PRESETS = [
  { id: '16:9', label: '16:9 YouTube (1920×1080)', w: 1920, h: 1080 },
  { id: '9:16', label: '9:16 Shorts / Reels (1080×1920)', w: 1080, h: 1920 },
  { id: '1:1',  label: '1:1 Square / Avatar (1080×1080)', w: 1080, h: 1080 },
  { id: '21:9', label: '21:9 Banner (2560×1080)', w: 2560, h: 1080 },
];

const IE_BLEND_MODES = [
  ['source-over', 'Normal'],
  ['screen', 'Screen (Glow)'],
  ['multiply', 'Multiply'],
  ['overlay', 'Overlay'],
  ['lighten', 'Lighten'],
  ['color-dodge', 'Color Dodge'],
  ['hard-light', 'Hard Light'],
];

const IE_COLOR_GRADES = {
  natural:    { label: 'Natural',       brightness: 100, contrast: 100, saturate: 100, hue: 0,   sepia: 0,  blur: 0, vignette: 0,  tintColor: '#000000', tintAlpha: 0 },
  viceneon:   { label: 'Vice Neon',     brightness: 104, contrast: 118, saturate: 148, hue: -8,  sepia: 0,  blur: 0, vignette: 28, tintColor: '#ff2e93', tintAlpha: 14 },
  tealorange: { label: 'Teal & Orange', brightness: 102, contrast: 116, saturate: 122, hue: -6,  sepia: 12, blur: 0, vignette: 32, tintColor: '#00c2d1', tintAlpha: 12 },
  hdrpop:     { label: 'Crisp HDR Pop', brightness: 105, contrast: 128, saturate: 136, hue: 0,   sepia: 0,  blur: 0, vignette: 18, tintColor: '#000000', tintAlpha: 0 },
  sunset:     { label: 'Warm Sunset',   brightness: 106, contrast: 112, saturate: 132, hue: 6,   sepia: 18, blur: 0, vignette: 24, tintColor: '#ff7b29', tintAlpha: 16 },
  cyberglow:  { label: 'Cyber Glow',    brightness: 98,  contrast: 126, saturate: 145, hue: 14,  sepia: 0,  blur: 0, vignette: 40, tintColor: '#6c2bd9', tintAlpha: 18 },
  noir:       { label: 'Noir B&W',      brightness: 102, contrast: 138, saturate: 0,   hue: 0,   sepia: 0,  blur: 0, vignette: 48, tintColor: '#000000', tintAlpha: 0 },
};

const IE_FONTS = ['Impact', 'Arial Black', 'Segoe UI', 'Trebuchet MS', 'Georgia', 'Consolas', 'Verdana', 'Tahoma'];
const IE_LAYOUTS_KEY = 'vicehub_ie_layouts_v1';

const IE_SVG_NS = 'http' + '://www.w3.org/2000/svg';
function imgEdSvgUri(vb, body) {
  return 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(`<svg xmlns="${IE_SVG_NS}" viewBox="${vb}">${body}</svg>`);
}

const IE_STICKERS = [
  // Gaming & Status Badges
  { id: 'live', label: '● LIVE', group: 'Gaming Badges', previewBg: '#e63946', previewFg: '#ffffff', make: () => ({ type: 'badge', name: 'LIVE Badge', text: '● LIVE', font: 'Segoe UI', fontSize: 54, fill: '#e63946', stroke: '#ffffff', strokeWidth: 5, textColor: '#ffffff', radius: 99, shadow: true, glowColor: '#ff4757', glowBlur: 18, x: 90, y: 75, w: 300, h: 102 }) },
  { id: 'new', label: 'NEW', group: 'Gaming Badges', previewBg: '#ff2e93', previewFg: '#ffffff', make: () => ({ type: 'badge', name: 'NEW Badge', text: 'NEW', font: 'Impact', fontSize: 64, fill: '#ff2e93', stroke: '#ffffff', strokeWidth: 5, textColor: '#ffffff', radius: 22, shadow: true, glowColor: '#ff2e93', glowBlur: 22, rotation: -6, x: 100, y: 80, w: 260, h: 108 }) },
  { id: '4k60', label: '4K · 60 FPS', group: 'Gaming Badges', previewBg: '#161b24', previewFg: '#ffd166', make: () => ({ type: 'badge', name: '4K 60 FPS', text: '4K · 60 FPS', font: 'Segoe UI', fontSize: 50, fill: '#121722', stroke: '#ffd166', strokeWidth: 6, textColor: '#ffd166', radius: 20, shadow: true, x: 110, y: 90, w: 390, h: 104 }) },
  { id: '120fps', label: '120+ FPS', group: 'Gaming Badges', previewBg: '#10261b', previewFg: '#00f5d4', make: () => ({ type: 'badge', name: '120+ FPS', text: '120+ FPS', font: 'Impact', fontSize: 60, fill: '#0d221c', stroke: '#00f5d4', strokeWidth: 6, textColor: '#00f5d4', radius: 22, shadow: true, glowColor: '#00f5d4', glowBlur: 18, x: 110, y: 90, w: 360, h: 108 }) },
  { id: 'rton', label: 'RAY TRACING ON', group: 'Gaming Badges', previewBg: '#0c2736', previewFg: '#74b9ff', make: () => ({ type: 'badge', name: 'RT ON', text: 'RAY TRACING ON', font: 'Segoe UI', fontSize: 44, fill: '#0b1e2d', stroke: '#00d2ff', strokeWidth: 5, textColor: '#74e8ff', radius: 18, shadow: true, x: 110, y: 90, w: 470, h: 98 }) },
  { id: 'mod', label: 'MUST-HAVE MOD', group: 'Gaming Badges', previewBg: '#6c2bd9', previewFg: '#ffffff', make: () => ({ type: 'badge', name: 'MOD Badge', text: 'MUST-HAVE MOD', font: 'Segoe UI', fontSize: 46, fill: '#6c2bd9', stroke: '#ffffff', strokeWidth: 5, textColor: '#ffffff', radius: 20, shadow: true, glowColor: '#a855f7', glowBlur: 20, x: 100, y: 85, w: 460, h: 102 }) },
  { id: 'broken', label: 'BROKEN?!', group: 'Creator Callouts', previewBg: '#d90429', previewFg: '#fff3b0', make: (cx, cy) => ({ type: 'badge', name: 'BROKEN?!', text: 'BROKEN?!', font: 'Impact', fontSize: 66, fill: '#d90429', stroke: '#fff3b0', strokeWidth: 6, textColor: '#fff3b0', radius: 18, shadow: true, rotation: -5, x: cx - 200, y: cy - 60, w: 400, h: 116 }) },
  { id: 'fixed', label: 'FIXED! ✓', group: 'Creator Callouts', previewBg: '#1b4332', previewFg: '#bded94', make: (cx, cy) => ({ type: 'badge', name: 'FIXED!', text: 'FIXED! ✓', font: 'Impact', fontSize: 64, fill: '#1b4332', stroke: '#bded94', strokeWidth: 6, textColor: '#bded94', radius: 18, shadow: true, rotation: 4, x: cx - 180, y: cy - 58, w: 360, h: 112 }) },
  { id: 'vs', label: '⚡ VS', group: 'Creator Callouts', previewBg: '#ff7b29', previewFg: '#ffffff', make: (cx, cy) => ({ type: 'badge', name: 'VS Emblem', text: 'VS', font: 'Impact', fontSize: 92, fill: '#ff2e93', stroke: '#ffffff', strokeWidth: 8, textColor: '#ffffff', radius: 99, shadow: true, glowColor: '#ff7b29', glowBlur: 28, x: cx - 105, y: cy - 105, w: 210, h: 210 }) },
  { id: 'stars5', label: '★★★★★', group: 'Creator Callouts', previewBg: '#231f14', previewFg: '#ffb703', make: (cx, cy) => ({ type: 'text', name: '5-Star Rating', text: '★★★★★', font: 'Segoe UI', fontSize: 96, bold: true, fill: '#ffb703', stroke: '#000000', strokeWidth: 10, shadow: true, glowColor: '#ffb703', glowBlur: 18, x: cx - 280, y: cy - 70, w: 560, h: 140 }) },
  // Vector Arrows & Vice City Stickers
  { id: 'red-arrow', label: '↗ Curved Red Arrow', group: 'Arrows & Vice Art', previewBg: '#2b1216', previewFg: '#ff4757', make: (cx, cy) => ({ type: 'image', name: 'Curved Red Arrow', src: imgEdSvgUri('0 0 260 180', '<path d="M20,150 Q110,20 218,58" fill="none" stroke="#000" stroke-width="28" stroke-linecap="round"/><path d="M20,150 Q110,20 218,58" fill="none" stroke="#ff3b30" stroke-width="18" stroke-linecap="round"/><polygon points="246,66 196,24 188,88" fill="#ff3b30" stroke="#000" stroke-width="7" stroke-linejoin="round"/>'), x: cx - 200, y: cy - 140, w: 400, h: 280, shadow: true, _sized: true }) },
  { id: 'neon-arrow', label: '➜ Neon Pink Arrow', group: 'Arrows & Vice Art', previewBg: '#2a1228', previewFg: '#ff2e93', make: (cx, cy) => ({ type: 'image', name: 'Neon Pink Arrow', src: imgEdSvgUri('0 0 260 140', '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="#ff2e93"/><stop offset="100%" stop-color="#00f5d4"/></linearGradient></defs><polygon points="14,48 166,48 166,18 248,70 166,122 166,92 14,92" fill="url(#g)" stroke="#ffffff" stroke-width="8" stroke-linejoin="round"/>'), x: cx - 200, y: cy - 105, w: 400, h: 210, shadow: true, glowColor: '#ff2e93', glowBlur: 22, _sized: true }) },
  { id: 'vice-sun', label: '☀ Vice Retro Sun', group: 'Arrows & Vice Art', previewBg: '#2d1436', previewFg: '#ff9e00', make: (cx, cy) => ({ type: 'image', name: 'Vice Retro Sun', src: imgEdSvgUri('0 0 240 240', '<defs><linearGradient id="s" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#ffe600"/><stop offset="55%" stop-color="#ff6b00"/><stop offset="100%" stop-color="#ff007f"/></linearGradient><mask id="m"><rect width="240" height="240" fill="#fff"/><rect y="132" width="240" height="8" fill="#000"/><rect y="154" width="240" height="11" fill="#000"/><rect y="178" width="240" height="14" fill="#000"/><rect y="204" width="240" height="18" fill="#000"/></mask></defs><circle cx="120" cy="120" r="102" fill="url(#s)" mask="url(#m)"/>'), x: cx - 190, y: cy - 190, w: 380, h: 380, glowColor: '#ff2e93', glowBlur: 26, _sized: true }) },
  { id: 'vice-palm', label: '🌴 Vice Palm', group: 'Arrows & Vice Art', previewBg: '#1c122b', previewFg: '#00f5d4', make: (cx, cy) => ({ type: 'image', name: 'Vice Palm', src: imgEdSvgUri('0 0 220 260', '<path d="M114,250 Q106,170 124,102 L134,104 Q122,170 134,250 Z" fill="#120824" stroke="#00f5d4" stroke-width="4"/><path d="M126,102 Q76,66 26,88 Q68,94 98,112 Z" fill="#120824" stroke="#ff2e93" stroke-width="4"/><path d="M126,102 Q90,42 52,32 Q84,60 112,96 Z" fill="#120824" stroke="#ff2e93" stroke-width="4"/><path d="M128,100 Q152,36 196,42 Q166,64 138,100 Z" fill="#120824" stroke="#00f5d4" stroke-width="4"/><path d="M130,104 Q180,76 212,110 Q174,106 138,116 Z" fill="#120824" stroke="#00f5d4" stroke-width="4"/><path d="M126,108 Q84,116 48,144 Q86,132 116,120 Z" fill="#120824" stroke="#ff2e93" stroke-width="4"/>'), x: cx - 165, y: cy - 195, w: 330, h: 390, glowColor: '#00f5d4', glowBlur: 18, _sized: true }) },
  { id: 'crosshair', label: '⌖ Target Reticle', group: 'Arrows & Vice Art', previewBg: '#141c24', previewFg: '#ff4757', make: (cx, cy) => ({ type: 'image', name: 'Target Reticle', src: imgEdSvgUri('0 0 220 220', '<circle cx="110" cy="110" r="72" fill="none" stroke="#ff3b30" stroke-width="10"/><circle cx="110" cy="110" r="16" fill="#ff3b30"/><line x1="110" y1="10" x2="110" y2="58" stroke="#ff3b30" stroke-width="10" stroke-linecap="round"/><line x1="110" y1="162" x2="110" y2="210" stroke="#ff3b30" stroke-width="10" stroke-linecap="round"/><line x1="10" y1="110" x2="58" y2="110" stroke="#ff3b30" stroke-width="10" stroke-linecap="round"/><line x1="162" y1="110" x2="210" y2="110" stroke="#ff3b30" stroke-width="10" stroke-linecap="round"/>'), x: cx - 150, y: cy - 150, w: 300, h: 300, shadow: true, _sized: true }) },
  { id: 'bolt', label: '⚡ Neon Bolt', group: 'Arrows & Vice Art', previewBg: '#262010', previewFg: '#ffe600', make: (cx, cy) => ({ type: 'image', name: 'Neon Bolt', src: imgEdSvgUri('0 0 180 240', '<polygon points="106,12 24,132 88,132 68,228 158,104 94,104" fill="#ffe600" stroke="#000000" stroke-width="10" stroke-linejoin="round"/>'), x: cx - 120, y: cy - 160, w: 240, h: 320, shadow: true, glowColor: '#ffe600', glowBlur: 20, _sized: true }) },
];

let imgEdState = {
  presetId: '16:9',
  bgMode: 'image', // 'image' | 'solid' | 'gradient' | 'radial' | 'transparent'
  bgSrc: null,
  bgImg: null,
  bgColor1: '#141821',
  bgColor2: '#2b193d',
  bgGradAngle: 135,
  bgScale: 100,
  bgPanX: 0,
  bgPanY: 0,
  bgFilter: { ...IE_COLOR_GRADES.natural },
  layers: [],
  selId: null,
  undo: [],
  redo: [],
  clipId: null,
  saveName: 'thumbnail',
  alsoAddToBin: true,
  saving: false,
  // Studio tools & overlays
  tool: 'select', // 'select' | 'brush' | 'glowbrush' | 'line' | 'magic' | 'genfill' | 'eraser' | 'clone' | 'boxsel' | 'lassosel'
  brushColor: '#ff2e93',
  brushSize: 16,
  magicSize: 48,
  genPrompt: '',
  genNeg: '',
  genSize: 64,
  genStrength: 88,
  genSteps: 22,
  genMaskCanvas: null,
  genPreviewCanvas: null,
  genTargetKey: null,
  eraserSize: 44,
  eraserSoftness: 35,
  cloneSize: 44,
  cloneSoftness: 40,
  cloneSrc: null,
  clonePicking: false,
  inpaintMode: 'auto', // 'auto' | 'lama' | 'opencv' | 'canvas'
  inpaintBusy: false,
  inpaintStatus: null,
  selection: null, // { type:'box', x, y, w, h, inverted } | { type:'lasso', points:[], inverted }
  showGrid: false,
  showYtSafe: false,
  snapCenter: true,
  exportFmt: 'image/png',
  exportQuality: 92,
  rightTab: 'layer', // 'layer' | 'bg' | 'layers' | 'templates'
  leftTab: 'media',  // 'media' | 'templates' | 'saved'
};

let imgEdDrag = null;
let imgEdSnapLines = { x: false, y: false };
let imgEdDrawStroke = null;
let imgEdPixelOp = null;
let imgEdHoverPt = null;
let imgEdInpaintPoll = null;
let imgEdNextId = 1;
const imgEdChromaCache = new Map();

const imgEdCss = document.createElement('style');
imgEdCss.textContent = `
.ie-studio-tag{display:inline-block;font-size:9px;font-weight:800;letter-spacing:.09em;padding:2px 7px;border-radius:999px;background:rgba(189,237,148,.16);border:1px solid rgba(189,237,148,.5);color:var(--accent);vertical-align:middle}
.ie-grid{display:grid;grid-template-columns:minmax(240px,285px) minmax(420px,1fr) minmax(265px,315px);gap:12px;align-items:start}
@media(max-width:1240px){.ie-grid{grid-template-columns:1fr}}
.ie-panel{background:var(--tl-glass-bg);border:1px solid var(--tl-glass-border);box-shadow:var(--tl-glass-shadow);-webkit-backdrop-filter:blur(var(--tl-glass-blur)) saturate(170%);backdrop-filter:blur(var(--tl-glass-blur)) saturate(170%);border-radius:12px;padding:12px 14px;display:flex;flex-direction:column;gap:10px;min-width:0}
.ie-panel h3{margin:0;font-size:13.5px;display:flex;justify-content:space-between;align-items:center;gap:6px}
.ie-sec{display:flex;flex-direction:column;gap:7px;padding-top:8px;border-top:1px solid var(--tl-glass-border)}
.ie-sec:first-child{padding-top:0;border-top:0}
.ie-tabs{display:flex;gap:4px;background:rgba(0,0,0,.22);padding:3px;border-radius:8px;border:1px solid var(--tl-glass-border)}
.ie-tabs button{flex:1;padding:5px 6px;font-size:11px;border-radius:6px;background:transparent;border:0;color:var(--muted);cursor:pointer;font-weight:600}
.ie-tabs button.active{background:rgba(189,237,148,.18);color:var(--accent)}
.ie-video{width:100%;aspect-ratio:16/9;background:#000;border-radius:8px;display:block}
.ie-canvas-bar{display:flex;gap:5px;flex-wrap:wrap;align-items:center}
.ie-canvas-bar button{padding:5px 8px;font-size:11.5px}
.ie-canvas-bar button.ie-active{background:rgba(189,237,148,.22);border-color:var(--accent);color:var(--accent)}
.ie-canvas-stage{display:flex;align-items:center;justify-content:center;background:#090b10;border-radius:10px;border:1px solid var(--tl-glass-border);padding:8px;min-height:280px;max-height:66vh;overflow:hidden;position:relative}
.ie-canvas-stage.ie-drop-over{border-color:var(--accent);box-shadow:inset 0 0 0 2px var(--accent)}
.ie-canvas-wrap{position:relative;max-width:100%;max-height:63vh;background:repeating-conic-gradient(rgba(255,255,255,.07) 0% 25%,rgba(0,0,0,.22) 0% 50%) 50% / 18px 18px;border-radius:8px;overflow:hidden;box-shadow:0 8px 26px rgba(0,0,0,.45);user-select:none;touch-action:none}
.ie-canvas-wrap canvas{width:100%;height:100%;display:block;cursor:default}
.ie-media-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:7px;max-height:220px;overflow-y:auto;padding-right:2px}
.ie-media-card{border:1px solid var(--tl-glass-border);border-radius:8px;background:var(--tl-glass-inner);padding:6px;display:flex;flex-direction:column;gap:5px}
.ie-media-thumb{width:100%;aspect-ratio:16/10;border-radius:5px;background:repeating-conic-gradient(rgba(255,255,255,.08) 0% 25%,rgba(0,0,0,.18) 0% 50%) 50% / 14px 14px;display:flex;align-items:center;justify-content:center;overflow:hidden}
.ie-media-thumb img{max-width:100%;max-height:100%;object-fit:contain;display:block}
.ie-media-name{font-size:11px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ie-media-btns{display:flex;gap:4px}
.ie-media-btns button{flex:1;padding:3px 5px;font-size:10px}
.ie-row{display:flex;gap:6px;align-items:center;flex-wrap:wrap}
.ie-row label{font-size:11px;color:var(--muted);margin:0;min-width:64px}
.ie-row input[type=range]{flex:1;min-width:70px;accent-color:var(--accent)}
.ie-row input[type=color]{width:32px;height:24px;padding:1px;border-radius:5px;border:1px solid var(--tl-glass-border);background:transparent;cursor:pointer}
.ie-row select,.ie-row input[type=text],.ie-row input[type=number],.ie-row textarea{flex:1;min-width:0;padding:5px 7px;font-size:12px}
.ie-val{font:11px Consolas,monospace;min-width:36px;text-align:right;color:var(--muted)}
.ie-layer-list{display:flex;flex-direction:column;gap:4px;max-height:240px;overflow-y:auto}
.ie-layer-item{display:flex;justify-content:space-between;align-items:center;gap:6px;padding:5px 8px;border-radius:7px;border:1px solid var(--tl-glass-border);background:var(--tl-glass-inner);font-size:11.5px;cursor:pointer}
.ie-layer-item.sel{border-color:var(--accent);background:rgba(189,237,148,.16)}
.ie-layer-item.hidden-lyr{opacity:.48}
.ie-layer-acts{display:flex;gap:3px;flex-shrink:0}
.ie-layer-acts button{padding:2px 5px;font-size:10.5px;line-height:1.2}
.ie-thumb-list{display:flex;flex-direction:column;gap:5px;max-height:160px;overflow-y:auto}
.ie-thumb-row{display:flex;justify-content:space-between;align-items:center;gap:6px;padding:5px 8px;border-radius:7px;border:1px solid var(--tl-glass-border);background:var(--tl-glass-inner);font-size:11px}
.ie-thumb-row button{padding:3px 6px;font-size:10px}
.ie-tpl-grid{display:grid;grid-template-columns:1fr;gap:7px}
.ie-tpl-card{border:1px solid var(--tl-glass-border);border-radius:9px;padding:9px 10px;background:var(--tl-glass-inner);display:flex;flex-direction:column;gap:4px;cursor:pointer;text-align:left;transition:border-color .15s ease,transform .15s ease}
.ie-tpl-card:hover{border-color:var(--accent);transform:translateY(-1px)}
.ie-tpl-card strong{font-size:12px;color:var(--text)}
.ie-tpl-card span{font-size:11px;color:var(--muted)}
.ie-grade-chips{display:flex;flex-wrap:wrap;gap:5px}
.ie-grade-chips button{padding:4px 8px;font-size:11px;border-radius:999px}
.ie-align-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:4px}
.ie-align-grid button{padding:4px 4px;font-size:10.5px}
.ie-brush-bar{display:flex;gap:8px;align-items:center;flex-wrap:wrap;padding:6px 10px;border-radius:8px;background:rgba(189,237,148,.08);border:1px solid rgba(189,237,148,.3)}
.ie-export-meta{font-size:11px;color:var(--muted);display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.ie-sticker-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px}
.ie-sticker-btn{border:1px solid var(--tl-glass-border);border-radius:8px;padding:7px 8px;font-size:11px;font-weight:700;cursor:pointer;text-align:center;transition:transform .12s ease,border-color .12s ease;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ie-sticker-btn:hover{transform:translateY(-1px);border-color:var(--accent)}
`;
document.head.append(imgEdCss);

// ---------------------------------------------------------------- State & Undo/Redo
function imgEdCloneLayers(layers = imgEdState.layers) {
  return layers.map(l => ({
    ...l,
    points: l.points ? l.points.map(p => ({ ...p })) : undefined,
    _img: undefined,
  }));
}

function imgEdSnapshot() {
  return {
    presetId: imgEdState.presetId,
    w: IMG_ED_W, h: IMG_ED_H,
    bgMode: imgEdState.bgMode,
    bgSrc: imgEdState.bgSrc,
    bgColor1: imgEdState.bgColor1,
    bgColor2: imgEdState.bgColor2,
    bgGradAngle: imgEdState.bgGradAngle,
    bgScale: imgEdState.bgScale,
    bgPanX: imgEdState.bgPanX,
    bgPanY: imgEdState.bgPanY,
    bgFilter: { ...imgEdState.bgFilter },
    layers: imgEdCloneLayers(),
    selId: imgEdState.selId,
  };
}

function imgEdRestoreSnapshot(snap) {
  if (!snap) return;
  if (snap.w && snap.h) { IMG_ED_W = snap.w; IMG_ED_H = snap.h; }
  imgEdState.presetId = snap.presetId || '16:9';
  imgEdState.bgMode = snap.bgMode || 'image';
  imgEdState.bgSrc = snap.bgSrc || null;
  imgEdState.bgColor1 = snap.bgColor1 || '#141821';
  imgEdState.bgColor2 = snap.bgColor2 || '#2b193d';
  imgEdState.bgGradAngle = snap.bgGradAngle ?? 135;
  imgEdState.bgScale = snap.bgScale ?? 100;
  imgEdState.bgPanX = snap.bgPanX ?? 0;
  imgEdState.bgPanY = snap.bgPanY ?? 0;
  imgEdState.bgFilter = { ...IE_COLOR_GRADES.natural, ...(snap.bgFilter || {}) };
  imgEdState.layers = imgEdCloneLayers(snap.layers || []);
  imgEdState.selId = snap.selId || null;
  imgEdState.bgImg = null;
  if (imgEdState.bgSrc) imgEdLoadImage(imgEdState.bgSrc, im => { imgEdState.bgImg = im; imgEdDraw(); });
  imgEdState.layers.forEach(l => {
    if (l.type === 'image' && l.src) imgEdLoadImage(l.src, im => { l._img = im; imgEdDraw(); });
  });
  imgEdSyncCanvasDimensions();
  renderImageEditorProps();
  imgEdDraw();
}

function imgEdPushUndo() {
  imgEdState.undo.push(imgEdSnapshot());
  if (imgEdState.undo.length > 40) imgEdState.undo.shift();
  imgEdState.redo = [];
}

function imgEdUndo() {
  const prev = imgEdState.undo.pop();
  if (!prev) { toast('Nothing to undo.'); return; }
  imgEdState.redo.push(imgEdSnapshot());
  imgEdRestoreSnapshot(prev);
}

function imgEdRedo() {
  const next = imgEdState.redo.pop();
  if (!next) { toast('Nothing to redo.'); return; }
  imgEdState.undo.push(imgEdSnapshot());
  imgEdRestoreSnapshot(next);
}

function imgEdLoadImage(src, cb) {
  const im = new Image();
  im.crossOrigin = 'anonymous';
  im.onload = () => cb(im);
  im.onerror = () => toast('Could not load image.');
  im.src = src;
}

function imgEdSetBgSrc(src) {
  imgEdPushUndo();
  imgEdState.bgMode = 'image';
  imgEdState.bgSrc = src;
  imgEdLoadImage(src, im => { imgEdState.bgImg = im; imgEdDraw(); });
}

function imgEdAddLayer(layer) {
  imgEdPushUndo();
  layer.id = 'lyr_' + (imgEdNextId++);
  if (layer.opacity == null) layer.opacity = 1;
  if (layer.rotation == null) layer.rotation = 0;
  if (layer.visible == null) layer.visible = true;
  if (layer.locked == null) layer.locked = false;
  if (!layer.blend) layer.blend = 'source-over';
  imgEdState.layers.push(layer);
  imgEdState.selId = layer.id;
  imgEdState.rightTab = 'layer';
  if (layer.type === 'image' && layer.src && !layer._img) {
    imgEdLoadImage(layer.src, im => {
      layer._img = im;
      if (!layer._sized) {
        const maxW = IMG_ED_W * 0.45, maxH = IMG_ED_H * 0.55;
        const r = Math.min(maxW / Math.max(1, im.naturalWidth), maxH / Math.max(1, im.naturalHeight), 1);
        layer.w = Math.round(im.naturalWidth * r);
        layer.h = Math.round(im.naturalHeight * r);
        layer.x = Math.round((IMG_ED_W - layer.w) / 2);
        layer.y = Math.round((IMG_ED_H - layer.h) / 2);
        layer._sized = true;
      }
      imgEdDraw();
      renderImageEditorProps();
    });
  }
  renderImageEditorProps();
  imgEdDraw();
  return layer;
}

function imgEdSelected() {
  return imgEdState.layers.find(l => l.id === imgEdState.selId) || null;
}

function imgEdSetPreset(presetId) {
  const p = IE_CANVAS_PRESETS.find(x => x.id === presetId);
  if (!p) return;
  imgEdPushUndo();
  const sx = p.w / IMG_ED_W, sy = p.h / IMG_ED_H;
  IMG_ED_W = p.w; IMG_ED_H = p.h;
  imgEdState.presetId = p.id;
  imgEdState.layers.forEach(l => {
    l.x = Math.round(l.x * sx);
    l.y = Math.round(l.y * sy);
    if (l.type === 'scrim') { l.w = Math.round(l.w * sx); l.h = Math.round(l.h * sy); }
  });
  imgEdSyncCanvasDimensions();
  renderImageEditorProps();
  imgEdDraw();
}

function imgEdSyncCanvasDimensions() {
  const cv = $('#ieCanvas');
  const wrap = $('#ieCanvasWrap');
  if (cv) { cv.width = IMG_ED_W; cv.height = IMG_ED_H; }
  if (wrap) { wrap.style.aspectRatio = `${IMG_ED_W} / ${IMG_ED_H}`; }
  const badge = $('#ieDimBadge');
  if (badge) badge.textContent = `${IMG_ED_W} × ${IMG_ED_H}`;
}

// External entry points (called by recordings.js & timeline.js)
function imgEdOpenWithFrame(projId, dataUrl) {
  if (projId) projSelectedId = projId;
  imgEdSetBgSrc(dataUrl);
  recSubTab = 'image';
  renderRecordings();
  toast('Frame loaded into Image Studio.');
}

function imgEdOpenWithMedia(projId, mediaId) {
  if (projId) projSelectedId = projId;
  const proj = (typeof projData !== 'undefined' && projData?.projects || []).find(p => p.id === projSelectedId);
  const m = proj?.mediaClips?.find(x => x.id === mediaId);
  imgEdAddLayer({ type: 'image', name: m?.name || 'Image', src: '/media/' + mediaId, x: 620, y: 280, w: 680, h: 440, radius: 0, shadow: true, flipX: false, flipY: false });
  recSubTab = 'image';
  renderRecordings();
  toast('Added image layer to Image Studio.');
}

// ---------------------------------------------------------------- Templates & Custom Layouts
function imgEdApplyTemplate(tplId) {
  imgEdPushUndo();
  const W = IMG_ED_W, H = IMG_ED_H;
  const keepBg = imgEdState.bgMode === 'image' && imgEdState.bgImg;
  const mk = (obj) => ({ id: 'lyr_' + (imgEdNextId++), opacity: 1, rotation: 0, visible: true, locked: false, blend: 'source-over', ...obj });

  if (tplId === 'vice-neon') {
    if (!keepBg) { imgEdState.bgMode = 'gradient'; imgEdState.bgColor1 = '#190b2e'; imgEdState.bgColor2 = '#ff2e93'; imgEdState.bgGradAngle = 128; }
    imgEdState.bgFilter = { ...IE_COLOR_GRADES.viceneon };
    imgEdState.layers = [
      mk({ type: 'scrim', name: 'Bottom Scrim', direction: 'bottom', fill: '#0b0618', opacity: 0.78, x: 0, y: Math.round(H * 0.45), w: W, h: Math.round(H * 0.55) }),
      mk({ type: 'badge', name: 'Top Tag', text: 'NEW MOD', font: 'Arial Black', fontSize: 48, fill: '#ff2e93', stroke: '#ffffff', strokeWidth: 4, textColor: '#ffffff', radius: 18, shadow: true, x: Math.round(W * 0.05), y: Math.round(H * 0.07), w: 340, h: 96 }),
      mk({ type: 'text', name: 'Main Headline', text: 'VICE CITY\nREBORN', font: 'Impact', fontSize: 158, bold: true, italic: true, fill: '#ffffff', gradFill: true, fill2: '#00f5d4', stroke: '#10051f', strokeWidth: 16, glowColor: '#ff2e93', glowBlur: 34, shadow: true, align: 'left', x: Math.round(W * 0.05), y: Math.round(H * 0.56), w: Math.round(W * 0.78), h: Math.round(H * 0.36) }),
    ];
  } else if (tplId === 'vs-split') {
    if (!keepBg) { imgEdState.bgMode = 'gradient'; imgEdState.bgColor1 = '#0f172a'; imgEdState.bgColor2 = '#31102f'; imgEdState.bgGradAngle = 90; }
    imgEdState.bgFilter = { ...IE_COLOR_GRADES.hdrpop };
    imgEdState.layers = [
      mk({ type: 'line', name: 'Split Divider', fill: '#ffffff', stroke: '#000000', strokeWidth: 4, shadow: true, x: Math.round(W / 2 - 6), y: 0, w: 12, h: H }),
      mk({ type: 'badge', name: 'Left Label', text: 'BEFORE', font: 'Arial Black', fontSize: 52, fill: '#222a38', stroke: '#ffffff', strokeWidth: 5, textColor: '#ffffff', radius: 18, shadow: true, x: Math.round(W * 0.06), y: Math.round(H * 0.07), w: 330, h: 100 }),
      mk({ type: 'badge', name: 'Right Label', text: 'AFTER', font: 'Arial Black', fontSize: 52, fill: '#bded94', stroke: '#10141a', strokeWidth: 5, textColor: '#10141a', radius: 18, shadow: true, x: Math.round(W * 0.76), y: Math.round(H * 0.07), w: 330, h: 100 }),
      mk({ type: 'circle', name: 'VS Circle', fill: '#ff2e55', stroke: '#ffffff', strokeWidth: 10, shadow: true, x: Math.round(W / 2 - 90), y: Math.round(H / 2 - 90), w: 180, h: 180 }),
      mk({ type: 'text', name: 'VS Text', text: 'VS', font: 'Impact', fontSize: 96, bold: true, italic: true, fill: '#ffffff', stroke: '#000000', strokeWidth: 10, shadow: true, x: Math.round(W / 2 - 90), y: Math.round(H / 2 - 62), w: 180, h: 124 }),
    ];
  } else if (tplId === 'fps-bench') {
    if (!keepBg) { imgEdState.bgMode = 'gradient'; imgEdState.bgColor1 = '#0c1118'; imgEdState.bgColor2 = '#1b2b20'; imgEdState.bgGradAngle = 145; }
    imgEdState.bgFilter = { ...IE_COLOR_GRADES.hdrpop, vignette: 35 };
    imgEdState.layers = [
      mk({ type: 'scrim', name: 'Bottom Scrim', direction: 'bottom', fill: '#080b10', opacity: 0.8, x: 0, y: Math.round(H * 0.55), w: W, h: Math.round(H * 0.45) }),
      mk({ type: 'fpscard', name: 'FPS Telemetry', title: 'LMB 0.8.1 · 4K ULTRA', avg: '142.8', p1: '98.4', p01: '74.1', fill: 'rgba(14,19,26,0.9)', stroke: '#bded94', strokeWidth: 4, textColor: '#ffffff', accentColor: '#bded94', radius: 22, shadow: true, x: Math.round(W * 0.05), y: Math.round(H * 0.07), w: 540, h: 205 }),
      mk({ type: 'text', name: 'Headline', text: 'INSANE FPS BOOST!', font: 'Impact', fontSize: 138, bold: true, italic: false, fill: '#bded94', gradFill: true, fill2: '#ffffff', stroke: '#000000', strokeWidth: 15, shadow: true, x: Math.round(W * 0.08), y: Math.round(H * 0.72), w: Math.round(W * 0.84), h: 190 }),
    ];
  } else if (tplId === 'mod-spotlight') {
    if (!keepBg) { imgEdState.bgMode = 'gradient'; imgEdState.bgColor1 = '#121826'; imgEdState.bgColor2 = '#1f2e47'; imgEdState.bgGradAngle = 135; }
    imgEdState.bgFilter = { ...IE_COLOR_GRADES.tealorange };
    imgEdState.layers = [
      mk({ type: 'scrim', name: 'Left Scrim', direction: 'left', fill: '#090d14', opacity: 0.76, x: 0, y: 0, w: Math.round(W * 0.56), h: H }),
      mk({ type: 'badge', name: 'Badge', text: 'MUST-HAVE MOD', font: 'Segoe UI', fontSize: 42, fill: '#ffb703', stroke: '#ffffff', strokeWidth: 4, textColor: '#121418', radius: 18, shadow: true, x: Math.round(W * 0.05), y: Math.round(H * 0.14), w: 430, h: 90 }),
      mk({ type: 'text', name: 'Title', text: 'THIS CHANGES\nEVERYTHING', font: 'Impact', fontSize: 132, bold: true, italic: false, fill: '#ffffff', stroke: '#000000', strokeWidth: 14, shadow: true, align: 'left', x: Math.round(W * 0.05), y: Math.round(H * 0.30), w: Math.round(W * 0.54), h: 340 }),
      mk({ type: 'arrow', name: 'Callout Arrow', fill: '#ff4757', stroke: '#ffffff', strokeWidth: 7, shadow: true, rotation: -18, x: Math.round(W * 0.52), y: Math.round(H * 0.48), w: 300, h: 125 }),
    ];
  }
  imgEdState.selId = imgEdState.layers[imgEdState.layers.length - 1]?.id || null;
  renderImageEditorProps();
  imgEdDraw();
  toast('Applied template! Double-click or edit text on the right.');
}

function imgEdSavedLayouts() {
  try { return JSON.parse(localStorage.getItem(IE_LAYOUTS_KEY) || '[]'); } catch { return []; }
}
function imgEdSaveCurrentLayout() {
  const name = prompt('Name for this reusable layout:', imgEdState.saveName || 'My Thumbnail Layout');
  if (!name || !name.trim()) return;
  const list = imgEdSavedLayouts();
  list.unshift({
    id: 'lay_' + Date.now(),
    name: name.trim(),
    created: new Date().toLocaleDateString(),
    presetId: imgEdState.presetId,
    bgFilter: { ...imgEdState.bgFilter },
    layers: imgEdCloneLayers().filter(l => l.type !== 'image' || !String(l.src || '').startsWith('data:')),
  });
  localStorage.setItem(IE_LAYOUTS_KEY, JSON.stringify(list.slice(0, 20)));
  renderImageEditorView();
  toast(`Saved layout "${name.trim()}".`);
}
function imgEdLoadSavedLayout(id) {
  const lay = imgEdSavedLayouts().find(x => x.id === id);
  if (!lay) return;
  imgEdPushUndo();
  imgEdState.bgFilter = { ...IE_COLOR_GRADES.natural, ...(lay.bgFilter || {}) };
  imgEdState.layers = imgEdCloneLayers(lay.layers || []).map(l => ({ ...l, id: 'lyr_' + (imgEdNextId++) }));
  imgEdState.layers.forEach(l => {
    if (l.type === 'image' && l.src) imgEdLoadImage(l.src, im => { l._img = im; imgEdDraw(); });
  });
  imgEdState.selId = imgEdState.layers[imgEdState.layers.length - 1]?.id || null;
  renderImageEditorProps();
  imgEdDraw();
  toast(`Loaded layout "${lay.name}".`);
}
function imgEdDeleteSavedLayout(id) {
  const list = imgEdSavedLayouts().filter(x => x.id !== id);
  localStorage.setItem(IE_LAYOUTS_KEY, JSON.stringify(list));
  renderImageEditorView();
}

// ---------------------------------------------------------------- Chroma Key / Solid BG Removal
function imgEdHexToRgb(hex) {
  const m = String(hex || '#00ff00').replace('#', '');
  const n = parseInt(m.length === 3 ? m.split('').map(c => c + c).join('') : m, 16) || 0;
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
function imgEdGetChromaImage(layer) {
  const im = layer._img;
  if (!im || !layer.chromaEnabled) return im;
  const tol = Number(layer.chromaTol || 45);
  const col = layer.chromaColor || '#00ff00';
  const key = `${layer.id}|${layer.src?.slice(0, 64)}|${col}|${tol}`;
  if (imgEdChromaCache.has(key)) return imgEdChromaCache.get(key);
  const off = document.createElement('canvas');
  const cw = Math.min(im.naturalWidth, 1280);
  const ch = Math.round(im.naturalHeight * (cw / Math.max(1, im.naturalWidth)));
  off.width = cw; off.height = ch;
  const octx = off.getContext('2d', { willReadFrequently: true });
  octx.drawImage(im, 0, 0, cw, ch);
  try {
    const imgData = octx.getImageData(0, 0, cw, ch);
    const d = imgData.data;
    const [kr, kg, kb] = imgEdHexToRgb(col);
    const maxDist = tol * 2.55;
    const soft = maxDist * 0.25;
    for (let i = 0; i < d.length; i += 4) {
      const dr = d[i] - kr, dg = d[i + 1] - kg, db = d[i + 2] - kb;
      const dist = Math.sqrt(dr * dr + dg * dg + db * db);
      if (dist < maxDist) d[i + 3] = 0;
      else if (dist < maxDist + soft) d[i + 3] = Math.round(d[i + 3] * ((dist - maxDist) / soft));
    }
    octx.putImageData(imgData, 0, 0);
  } catch { return im; }
  if (imgEdChromaCache.size > 16) imgEdChromaCache.clear();
  imgEdChromaCache.set(key, off);
  return off;
}

// ---------------------------------------------------------------- Drawing & Rendering
function imgEdRoundRectPath(ctx, x, y, w, h, r) {
  r = Math.max(0, Math.min(r, Math.min(w, h) / 2));
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}

function imgEdStarPath(ctx, spikes, outerR, innerR) {
  let rot = -Math.PI / 2;
  const step = Math.PI / spikes;
  ctx.beginPath();
  for (let i = 0; i < spikes; i++) {
    ctx.lineTo(Math.cos(rot) * outerR, Math.sin(rot) * outerR);
    rot += step;
    ctx.lineTo(Math.cos(rot) * innerR, Math.sin(rot) * innerR);
    rot += step;
  }
  ctx.closePath();
}

function imgEdDrawSpacedText(ctx, text, x, y, spacing, method) {
  if (!spacing) {
    if (method === 'stroke') ctx.strokeText(text, x, y);
    else ctx.fillText(text, x, y);
    return;
  }
  const chars = Array.from(text);
  const widths = chars.map(ch => ctx.measureText(ch).width);
  const total = widths.reduce((a, b) => a + b, 0) + spacing * Math.max(0, chars.length - 1);
  let cur = ctx.textAlign === 'center' ? x - total / 2 : (ctx.textAlign === 'right' ? x - total : x);
  const prevAlign = ctx.textAlign;
  ctx.textAlign = 'left';
  chars.forEach((ch, i) => {
    if (method === 'stroke') ctx.strokeText(ch, cur, y);
    else ctx.fillText(ch, cur, y);
    cur += widths[i] + spacing;
  });
  ctx.textAlign = prevAlign;
}

// ---------------------------------------------------------------- Pixel Removal, Clone Stamp, Eraser & Selection Engine
async function imgEdFetchInpaintStatus(autoPoll = false) {
  try {
    const r = await fetch('/api/image-inpaint-status');
    if (!r.ok) return;
    const d = await r.json();
    imgEdState.inpaintStatus = d;
    if (imgEdInpaintPoll) { clearTimeout(imgEdInpaintPoll); imgEdInpaintPoll = null; }
    if (d.installJob?.running) {
      imgEdInpaintPoll = setTimeout(() => imgEdFetchInpaintStatus(true), 2200);
    } else if (autoPoll && d.installJob?.done) {
      toast(d.installJob.ok ? d.installJob.message : ('Install failed: ' + (d.installJob.error || 'unknown error')));
    }
    if (page === 'recordings' && recSubTab === 'image' && (imgEdState.tool === 'magic' || imgEdState.tool === 'boxsel' || imgEdState.tool === 'lassosel')) {
      renderImageEditorView();
    }
  } catch {}
}

async function imgEdInstallInpaintEngine(engine) {
  try {
    const r = await fetch('/api/image-inpaint-install', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Hub-Token': state.token },
      body: JSON.stringify({ engine }),
    });
    const d = await r.json();
    if (!r.ok) throw Error(d.error || 'Could not start installer.');
    toast(`Installing ${engine.toUpperCase()} engine in the background…`);
    imgEdFetchInpaintStatus(true);
  } catch (e) {
    toast(e.message);
  }
}

function imgEdGetPixelTarget() {
  const l = imgEdSelected();
  if (l && l.type === 'image' && !l.locked && (l._img || l.src)) {
    return { kind: 'layer', layer: l, label: `Layer: ${l.name || 'Image'}` };
  }
  return { kind: 'bg', label: 'Background' };
}

function imgEdCanvasToLayerPt(pt, l) {
  const cx = l.x + l.w / 2, cy = l.y + l.h / 2;
  let dx = pt.x - cx, dy = pt.y - cy;
  if (l.rotation) {
    const rad = -l.rotation * Math.PI / 180;
    const c = Math.cos(rad), s = Math.sin(rad);
    const rx = dx * c - dy * s, ry = dx * s + dy * c;
    dx = rx; dy = ry;
  }
  if (l.flipX) dx = -dx;
  if (l.flipY) dy = -dy;
  return { x: dx + l.w / 2, y: dy + l.h / 2 };
}

function imgEdCreateTargetCanvas(target) {
  const off = document.createElement('canvas');
  if (target.kind === 'layer') {
    const l = target.layer;
    const im = l._img;
    const tw = Math.max(16, Math.round(im?.naturalWidth || l.w));
    const th = Math.max(16, Math.round(im?.naturalHeight || l.h));
    off.width = tw; off.height = th;
    const octx = off.getContext('2d');
    if (im) octx.drawImage(im, 0, 0, tw, th);
    const sx = tw / Math.max(1, l.w), sy = th / Math.max(1, l.h);
    return {
      canvas: off,
      ctx: octx,
      scaleAvg: (sx + sy) / 2,
      mapPt: pt => {
        const lp = imgEdCanvasToLayerPt(pt, l);
        return { x: lp.x * sx, y: lp.y * sy };
      },
    };
  }
  off.width = IMG_ED_W; off.height = IMG_ED_H;
  const octx = off.getContext('2d');
  if (imgEdState.bgMode === 'solid') {
    octx.fillStyle = imgEdState.bgColor1; octx.fillRect(0, 0, IMG_ED_W, IMG_ED_H);
  } else if (imgEdState.bgMode === 'gradient') {
    const rad = ((imgEdState.bgGradAngle ?? 135) - 90) * Math.PI / 180;
    const cx = IMG_ED_W / 2, cy = IMG_ED_H / 2, len = Math.hypot(IMG_ED_W, IMG_ED_H) / 2;
    const g = octx.createLinearGradient(cx - Math.cos(rad) * len, cy - Math.sin(rad) * len, cx + Math.cos(rad) * len, cy + Math.sin(rad) * len);
    g.addColorStop(0, imgEdState.bgColor1); g.addColorStop(1, imgEdState.bgColor2);
    octx.fillStyle = g; octx.fillRect(0, 0, IMG_ED_W, IMG_ED_H);
  } else if (imgEdState.bgMode === 'radial') {
    const g = octx.createRadialGradient(IMG_ED_W / 2, IMG_ED_H / 2, 40, IMG_ED_W / 2, IMG_ED_H / 2, Math.max(IMG_ED_W, IMG_ED_H) * 0.72);
    g.addColorStop(0, imgEdState.bgColor1); g.addColorStop(1, imgEdState.bgColor2);
    octx.fillStyle = g; octx.fillRect(0, 0, IMG_ED_W, IMG_ED_H);
  } else if (imgEdState.bgImg) {
    const im = imgEdState.bgImg;
    const zoom = Math.max(0.5, (imgEdState.bgScale || 100) / 100);
    const scale = Math.max(IMG_ED_W / Math.max(1, im.naturalWidth || im.width), IMG_ED_H / Math.max(1, im.naturalHeight || im.height)) * zoom;
    const dw = (im.naturalWidth || im.width) * scale, dh = (im.naturalHeight || im.height) * scale;
    const px = (imgEdState.bgPanX || 0) * (IMG_ED_W / 100);
    const py = (imgEdState.bgPanY || 0) * (IMG_ED_H / 100);
    octx.drawImage(im, (IMG_ED_W - dw) / 2 + px, (IMG_ED_H - dh) / 2 + py, dw, dh);
  }
  return {
    canvas: off,
    ctx: octx,
    scaleAvg: 1,
    mapPt: pt => ({ x: pt.x, y: pt.y }),
  };
}

function imgEdCommitTargetCanvas(target, offCanvas) {
  const dataUrl = offCanvas.toDataURL('image/png');
  if (target.kind === 'layer') {
    const l = target.layer;
    l.src = dataUrl;
    l._img = offCanvas;
    imgEdChromaCache.clear();
    imgEdLoadImage(dataUrl, im => { if (l.src === dataUrl) { l._img = im; imgEdDraw(); } });
  } else {
    imgEdState.bgMode = 'image';
    imgEdState.bgScale = 100;
    imgEdState.bgPanX = 0;
    imgEdState.bgPanY = 0;
    imgEdState.bgSrc = dataUrl;
    imgEdState.bgImg = offCanvas;
    imgEdLoadImage(dataUrl, im => { if (imgEdState.bgSrc === dataUrl) { imgEdState.bgImg = im; imgEdDraw(); } });
  }
  imgEdDraw();
}

function imgEdStampErase(ctx, x, y, radius, softness) {
  ctx.save();
  ctx.globalCompositeOperation = 'destination-out';
  const inner = radius * Math.max(0, 1 - (softness / 100) * 0.92);
  if (softness > 2) {
    const g = ctx.createRadialGradient(x, y, inner, x, y, radius);
    g.addColorStop(0, 'rgba(0,0,0,1)');
    g.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = g;
  } else {
    ctx.fillStyle = 'rgba(0,0,0,1)';
  }
  ctx.beginPath();
  ctx.arc(x, y, radius, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
}

function imgEdStampClone(ctx, srcSnapshot, sx, sy, dx, dy, radius, softness) {
  const d = Math.ceil(radius * 2) + 4;
  const tmp = document.createElement('canvas');
  tmp.width = d; tmp.height = d;
  const tc = tmp.getContext('2d');
  tc.drawImage(srcSnapshot, sx - d / 2, sy - d / 2, d, d, 0, 0, d, d);
  tc.globalCompositeOperation = 'destination-in';
  const inner = radius * Math.max(0, 1 - (softness / 100) * 0.92);
  if (softness > 2) {
    const g = tc.createRadialGradient(d / 2, d / 2, inner, d / 2, d / 2, radius);
    g.addColorStop(0, 'rgba(0,0,0,1)');
    g.addColorStop(1, 'rgba(0,0,0,0)');
    tc.fillStyle = g;
  } else {
    tc.fillStyle = 'rgba(0,0,0,1)';
  }
  tc.beginPath();
  tc.arc(d / 2, d / 2, radius, 0, Math.PI * 2);
  tc.fill();
  ctx.drawImage(tmp, dx - d / 2, dy - d / 2);
}

// Fast built-in multi-pass onion-peel + harmonic texture inpainting on Canvas
function imgEdCanvasInpaint(srcCanvas, maskCanvas) {
  const W = srcCanvas.width, H = srcCanvas.height;
  const sctx = srcCanvas.getContext('2d');
  const mctx = maskCanvas.getContext('2d');
  const mData = mctx.getImageData(0, 0, W, H).data;
  let minX = W, minY = H, maxX = -1, maxY = -1;
  for (let y = 0; y < H; y++) {
    const row = y * W;
    for (let x = 0; x < W; x++) {
      if (mData[(row + x) * 4 + 3] > 20 || mData[(row + x) * 4] > 20) {
        if (x < minX) minX = x; if (x > maxX) maxX = x;
        if (y < minY) minY = y; if (y > maxY) maxY = y;
      }
    }
  }
  if (maxX < minX) return srcCanvas;
  const pad = 16;
  const rx = Math.max(0, minX - pad), ry = Math.max(0, minY - pad);
  const rw = Math.min(W - rx, (maxX - minX + 1) + pad * 2);
  const rh = Math.min(H - ry, (maxY - minY + 1) + pad * 2);

  const imgObj = sctx.getImageData(rx, ry, rw, rh);
  const px = imgObj.data;
  const maskSub = mctx.getImageData(rx, ry, rw, rh).data;
  const state = new Uint8Array(rw * rh); // 0 = valid, 1 = hole
  const origHole = new Uint8Array(rw * rh);
  let holeCount = 0;
  for (let i = 0; i < rw * rh; i++) {
    if (maskSub[i * 4 + 3] > 20 || maskSub[i * 4] > 20) {
      state[i] = 1; origHole[i] = 1; holeCount++;
    }
  }
  if (!holeCount) return srcCanvas;

  // 1. Onion-peel inward from boundary using 8-neighbor weighted + directional ring sampling
  const dirs = [[-1,0],[1,0],[0,-1],[0,1],[-1,-1],[1,-1],[-1,1],[1,1],[-2,0],[2,0],[0,-2],[0,2]];
  const weights = [1.4,1.4,1.4,1.4,1.0,1.0,1.0,1.0,0.55,0.55,0.55,0.55];
  let remaining = holeCount;
  const frontier = [];
  let guard = 0;
  while (remaining > 0 && guard++ < 600) {
    frontier.length = 0;
    for (let y = 0; y < rh; y++) {
      const r0 = y * rw;
      for (let x = 0; x < rw; x++) {
        const idx = r0 + x;
        if (state[idx] !== 1) continue;
        if ((x > 0 && state[idx - 1] === 0) || (x + 1 < rw && state[idx + 1] === 0) ||
            (y > 0 && state[idx - rw] === 0) || (y + 1 < rh && state[idx + rw] === 0)) {
          frontier.push(idx);
        }
      }
    }
    if (!frontier.length) break;
    const nextVals = new Uint8ClampedArray(frontier.length * 4);
    for (let fi = 0; fi < frontier.length; fi++) {
      const idx = frontier[fi];
      const x = idx % rw, y = (idx / rw) | 0;
      let sr = 0, sg = 0, sb = 0, sa = 0, sw = 0;
      for (let d = 0; d < dirs.length; d++) {
        const nx = x + dirs[d][0], ny = y + dirs[d][1];
        if (nx < 0 || ny < 0 || nx >= rw || ny >= rh) continue;
        const nidx = ny * rw + nx;
        if (state[nidx] === 0) {
          const w = weights[d];
          const o = nidx * 4;
          sr += px[o] * w; sg += px[o + 1] * w; sb += px[o + 2] * w; sa += px[o + 3] * w; sw += w;
        }
      }
      if (sw > 0) {
        const fo = fi * 4;
        nextVals[fo] = sr / sw;
        nextVals[fo + 1] = sg / sw;
        nextVals[fo + 2] = sb / sw;
        nextVals[fo + 3] = sa / sw;
      }
    }
    for (let fi = 0; fi < frontier.length; fi++) {
      const idx = frontier[fi], o = idx * 4, fo = fi * 4;
      px[o] = nextVals[fo]; px[o + 1] = nextVals[fo + 1]; px[o + 2] = nextVals[fo + 2]; px[o + 3] = nextVals[fo + 3];
      state[idx] = 0;
      remaining--;
    }
  }

  // 2. Multi-pass harmonic diffusion strictly inside the mask + subtle natural micro-grain
  const tmp = new Uint8ClampedArray(px.length);
  for (let pass = 0; pass < 4; pass++) {
    tmp.set(px);
    for (let y = 1; y < rh - 1; y++) {
      const r0 = y * rw;
      for (let x = 1; x < rw - 1; x++) {
        const idx = r0 + x;
        if (!origHole[idx]) continue;
        const o = idx * 4;
        const l = (idx - 1) * 4, r = (idx + 1) * 4, u = (idx - rw) * 4, d = (idx + rw) * 4;
        px[o]     = (tmp[l]     + tmp[r]     + tmp[u]     + tmp[d]     + tmp[o] * 2) / 6;
        px[o + 1] = (tmp[l + 1] + tmp[r + 1] + tmp[u + 1] + tmp[d + 1] + tmp[o + 1] * 2) / 6;
        px[o + 2] = (tmp[l + 2] + tmp[r + 2] + tmp[u + 2] + tmp[d + 2] + tmp[o + 2] * 2) / 6;
      }
    }
  }
  sctx.putImageData(imgObj, rx, ry);
  return srcCanvas;
}

async function imgEdRunMagicRemove(target, maskCanvas) {
  if (imgEdState.inpaintBusy) return;
  imgEdPushUndo();
  const built = imgEdCreateTargetCanvas(target);
  const mode = imgEdState.inpaintMode || 'auto';
  const active = imgEdState.inpaintStatus?.active || 'canvas';
  const wantBackend = mode !== 'canvas' && (active === 'lama' || active === 'opencv');

  if (wantBackend) {
    imgEdState.inpaintBusy = true;
    renderImageEditorView();
    try {
      const r = await fetch('/api/image-inpaint', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Hub-Token': state.token },
        body: JSON.stringify({
          image: built.canvas.toDataURL('image/png'),
          mask: maskCanvas.toDataURL('image/png'),
          mode,
          radius: 6,
        }),
      });
      const d = await r.json();
      if (r.ok && d.ok && d.image) {
        await new Promise(res => {
          imgEdLoadImage(d.image, im => {
            const out = document.createElement('canvas');
            out.width = built.canvas.width; out.height = built.canvas.height;
            out.getContext('2d').drawImage(im, 0, 0, out.width, out.height);
            imgEdCommitTargetCanvas(target, out);
            res();
          });
        });
        toast(`Removed object with ${d.engine.toUpperCase()} (${d.ms}ms).`);
        return;
      }
    } catch {}
    finally {
      imgEdState.inpaintBusy = false;
      renderImageEditorView();
    }
  }
  imgEdCanvasInpaint(built.canvas, maskCanvas);
  imgEdCommitTargetCanvas(target, built.canvas);
  toast('Removed area with Built-in Patch Fill (Ctrl+Z to undo).');
}

function imgEdClearGenMask() {
  imgEdState.genMaskCanvas = null;
  imgEdState.genPreviewCanvas = null;
  imgEdState.genTargetKey = null;
}

async function imgEdRunGenFill() {
  if (imgEdState.inpaintBusy) return;
  const prompt = (imgEdState.genPrompt || '').trim();
  if (!prompt) {
    toast('Type what you want to generate in the prompt box first (e.g., "neon palm tree").');
    $('#ieGenPrompt')?.focus();
    return;
  }
  const target = imgEdGetPixelTarget();
  const built = imgEdCreateTargetCanvas(target);
  let maskCanvas = imgEdState.genMaskCanvas;
  if (!maskCanvas && imgEdState.selection) {
    maskCanvas = imgEdBuildSelectionMask(built.canvas.width, built.canvas.height, imgEdState.selection, built.mapPt);
  }
  if (!maskCanvas) {
    toast('Paint over the area you want to replace (or make a Box/Lasso selection) first.');
    return;
  }
  imgEdState.inpaintBusy = true;
  renderImageEditorView();
  try {
    const r = await fetch('/api/image-gen-inpaint', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Hub-Token': state.token },
      body: JSON.stringify({
        image: built.canvas.toDataURL('image/png'),
        mask: maskCanvas.toDataURL('image/png'),
        prompt,
        negativePrompt: imgEdState.genNeg || '',
        strength: (imgEdState.genStrength || 88) / 100,
        steps: imgEdState.genSteps || 22,
      }),
    });
    const d = await r.json();
    if (d.needsInstall) {
      toast('SDXL GPU engine is not installed yet — click "+ Install SDXL GPU" in the toolbar first.');
      return;
    }
    if (!r.ok || !d.ok || !d.image) {
      toast('AI Gen Fill failed: ' + (d.error || 'Unknown error'));
      return;
    }
    imgEdPushUndo();
    await new Promise(res => {
      imgEdLoadImage(d.image, im => {
        const out = document.createElement('canvas');
        out.width = built.canvas.width; out.height = built.canvas.height;
        out.getContext('2d').drawImage(im, 0, 0, out.width, out.height);
        imgEdCommitTargetCanvas(target, out);
        res();
      });
    });
    imgEdClearGenMask();
    imgEdState.selection = null;
    toast(`AI Gen Fill complete (${((d.ms || 0) / 1000).toFixed(1)}s on ${(d.device || 'gpu').toUpperCase()}, Ctrl+Z to undo).`);
  } catch (err) {
    toast('AI Gen Fill error: ' + (err?.message || err));
  } finally {
    imgEdState.inpaintBusy = false;
    renderImageEditorView();
  }
}

function imgEdBuildSelectionMask(w, h, sel, mapPt) {
  const m = document.createElement('canvas');
  m.width = w; m.height = h;
  const mc = m.getContext('2d');
  mc.fillStyle = '#ffffff';
  mc.beginPath();
  if (sel.inverted) mc.rect(0, 0, w, h);
  if (sel.type === 'box') {
    const p1 = mapPt({ x: sel.x, y: sel.y });
    const p2 = mapPt({ x: sel.x + sel.w, y: sel.y });
    const p3 = mapPt({ x: sel.x + sel.w, y: sel.y + sel.h });
    const p4 = mapPt({ x: sel.x, y: sel.y + sel.h });
    mc.moveTo(p1.x, p1.y); mc.lineTo(p2.x, p2.y); mc.lineTo(p3.x, p3.y); mc.lineTo(p4.x, p4.y); mc.closePath();
  } else if (sel.type === 'lasso' && sel.points.length >= 3) {
    const pts = sel.points.map(mapPt);
    mc.moveTo(pts[0].x, pts[0].y);
    for (let i = 1; i < pts.length; i++) mc.lineTo(pts[i].x, pts[i].y);
    mc.closePath();
  }
  mc.fill(sel.inverted ? 'evenodd' : 'nonzero');
  return m;
}

function imgEdDeleteSelection() {
  const sel = imgEdState.selection;
  if (!sel) return;
  const target = imgEdGetPixelTarget();
  imgEdPushUndo();
  const built = imgEdCreateTargetCanvas(target);
  const mask = imgEdBuildSelectionMask(built.canvas.width, built.canvas.height, sel, built.mapPt);
  built.ctx.save();
  built.ctx.globalCompositeOperation = 'destination-out';
  built.ctx.drawImage(mask, 0, 0);
  built.ctx.restore();
  imgEdCommitTargetCanvas(target, built.canvas);
  imgEdState.selection = null;
  renderImageEditorView();
  toast(`Deleted selected region from ${target.label}.`);
}

async function imgEdMagicFillSelection() {
  const sel = imgEdState.selection;
  if (!sel) return;
  const target = imgEdGetPixelTarget();
  const built = imgEdCreateTargetCanvas(target);
  const mask = imgEdBuildSelectionMask(built.canvas.width, built.canvas.height, sel, built.mapPt);
  imgEdState.selection = null;
  await imgEdRunMagicRemove(target, mask);
  renderImageEditorView();
}

function imgEdCropToSelection() {
  const sel = imgEdState.selection;
  if (!sel) return;
  let sx, sy, sw, sh;
  if (sel.type === 'box') {
    sx = Math.min(sel.x, sel.x + sel.w); sy = Math.min(sel.y, sel.y + sel.h);
    sw = Math.abs(sel.w); sh = Math.abs(sel.h);
  } else if (sel.type === 'lasso' && sel.points.length >= 3) {
    const xs = sel.points.map(p => p.x), ys = sel.points.map(p => p.y);
    sx = Math.min(...xs); sy = Math.min(...ys);
    sw = Math.max(...xs) - sx; sh = Math.max(...ys) - sy;
  } else return;
  if (sw < 16 || sh < 16) { toast('Selection is too small to crop.'); return; }
  const target = imgEdGetPixelTarget();
  imgEdPushUndo();
  const built = imgEdCreateTargetCanvas(target);
  if (target.kind === 'layer') {
    const l = target.layer;
    const p1 = built.mapPt({ x: sx, y: sy });
    const p2 = built.mapPt({ x: sx + sw, y: sy + sh });
    const cx = Math.max(0, Math.floor(Math.min(p1.x, p2.x)));
    const cy = Math.max(0, Math.floor(Math.min(p1.y, p2.y)));
    const cw = Math.max(8, Math.min(built.canvas.width - cx, Math.ceil(Math.abs(p2.x - p1.x))));
    const ch = Math.max(8, Math.min(built.canvas.height - cy, Math.ceil(Math.abs(p2.y - p1.y))));
    const out = document.createElement('canvas');
    out.width = cw; out.height = ch;
    out.getContext('2d').drawImage(built.canvas, cx, cy, cw, ch, 0, 0, cw, ch);
    l.x = Math.round(sx); l.y = Math.round(sy); l.w = Math.round(sw); l.h = Math.round(sh); l.rotation = 0;
    imgEdCommitTargetCanvas(target, out);
  } else {
    const cx = Math.max(0, Math.floor(sx)), cy = Math.max(0, Math.floor(sy));
    const cw = Math.max(16, Math.min(IMG_ED_W - cx, Math.ceil(sw)));
    const ch = Math.max(16, Math.min(IMG_ED_H - cy, Math.ceil(sh)));
    const out = document.createElement('canvas');
    out.width = cw; out.height = ch;
    out.getContext('2d').drawImage(built.canvas, cx, cy, cw, ch, 0, 0, cw, ch);
    imgEdCommitTargetCanvas(target, out);
  }
  imgEdState.selection = null;
  renderImageEditorView();
  toast(`Cropped ${target.label} to selection.`);
}

function imgEdRenderToContext(ctx, withHandles) {
  ctx.save();
  ctx.clearRect(0, 0, IMG_ED_W, IMG_ED_H);

  // 1. Background
  const f = imgEdState.bgFilter;
  if (imgEdState.bgMode === 'transparent') {
    // Leave fully transparent for Track OV1 PNG overlays!
  } else if (imgEdState.bgMode === 'solid') {
    ctx.fillStyle = imgEdState.bgColor1;
    ctx.fillRect(0, 0, IMG_ED_W, IMG_ED_H);
  } else if (imgEdState.bgMode === 'gradient') {
    const rad = ((imgEdState.bgGradAngle ?? 135) - 90) * Math.PI / 180;
    const cx = IMG_ED_W / 2, cy = IMG_ED_H / 2;
    const len = Math.hypot(IMG_ED_W, IMG_ED_H) / 2;
    const g = ctx.createLinearGradient(cx - Math.cos(rad) * len, cy - Math.sin(rad) * len, cx + Math.cos(rad) * len, cy + Math.sin(rad) * len);
    g.addColorStop(0, imgEdState.bgColor1);
    g.addColorStop(1, imgEdState.bgColor2);
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, IMG_ED_W, IMG_ED_H);
  } else if (imgEdState.bgMode === 'radial') {
    const g = ctx.createRadialGradient(IMG_ED_W / 2, IMG_ED_H / 2, 40, IMG_ED_W / 2, IMG_ED_H / 2, Math.max(IMG_ED_W, IMG_ED_H) * 0.72);
    g.addColorStop(0, imgEdState.bgColor1);
    g.addColorStop(1, imgEdState.bgColor2);
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, IMG_ED_W, IMG_ED_H);
  } else if (imgEdState.bgImg) {
    ctx.save();
    ctx.filter = `brightness(${f.brightness}%) contrast(${f.contrast}%) saturate(${f.saturate}%) hue-rotate(${f.hue || 0}deg) sepia(${f.sepia || 0}%) blur(${f.blur || 0}px)`;
    const im = imgEdState.bgImg;
    const zoom = Math.max(0.5, (imgEdState.bgScale || 100) / 100);
    const scale = Math.max(IMG_ED_W / Math.max(1, im.naturalWidth), IMG_ED_H / Math.max(1, im.naturalHeight)) * zoom;
    const dw = im.naturalWidth * scale, dh = im.naturalHeight * scale;
    const px = (imgEdState.bgPanX || 0) * (IMG_ED_W / 100);
    const py = (imgEdState.bgPanY || 0) * (IMG_ED_H / 100);
    ctx.drawImage(im, (IMG_ED_W - dw) / 2 + px, (IMG_ED_H - dh) / 2 + py, dw, dh);
    ctx.restore();
  } else {
    const g = ctx.createLinearGradient(0, 0, IMG_ED_W, IMG_ED_H);
    g.addColorStop(0, '#171a22');
    g.addColorStop(1, '#0d1016');
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, IMG_ED_W, IMG_ED_H);
    if (withHandles) {
      ctx.fillStyle = 'rgba(255,255,255,0.28)';
      ctx.font = '600 34px "Segoe UI",sans-serif';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText('Capture a video frame, drop a PNG, press Ctrl+V, or pick a template', IMG_ED_W / 2, IMG_ED_H / 2);
    }
  }

  // Optional color grade tint overlay
  if (imgEdState.bgMode !== 'transparent' && (f.tintAlpha || 0) > 0) {
    ctx.save();
    ctx.globalAlpha = Math.min(0.6, (f.tintAlpha || 0) / 100);
    ctx.globalCompositeOperation = 'color';
    ctx.fillStyle = f.tintColor || '#ff2e93';
    ctx.fillRect(0, 0, IMG_ED_W, IMG_ED_H);
    ctx.restore();
  }

  // Vignette
  if (imgEdState.bgMode !== 'transparent' && (f.vignette || 0) > 0) {
    const vg = ctx.createRadialGradient(IMG_ED_W / 2, IMG_ED_H / 2, IMG_ED_W * 0.22, IMG_ED_W / 2, IMG_ED_H / 2, Math.max(IMG_ED_W, IMG_ED_H) * 0.68);
    vg.addColorStop(0, 'rgba(0,0,0,0)');
    vg.addColorStop(1, `rgba(0,0,0,${(f.vignette / 100 * 0.88).toFixed(3)})`);
    ctx.fillStyle = vg;
    ctx.fillRect(0, 0, IMG_ED_W, IMG_ED_H);
  }

  // 2. Layers
  for (const l of imgEdState.layers) {
    if (l.visible === false) continue;
    ctx.save();
    ctx.globalAlpha = Math.max(0.05, Math.min(1, l.opacity ?? 1));
    ctx.globalCompositeOperation = l.blend || 'source-over';
    const cx = l.x + l.w / 2, cy = l.y + l.h / 2;
    ctx.translate(cx, cy);
    if (l.rotation) ctx.rotate(l.rotation * Math.PI / 180);
    const lx = -l.w / 2, ly = -l.h / 2;

    if (l.glowBlur > 0 && l.glowColor) {
      ctx.shadowColor = l.glowColor;
      ctx.shadowBlur = l.glowBlur;
      ctx.shadowOffsetX = 0;
      ctx.shadowOffsetY = 0;
    } else if (l.shadow) {
      ctx.shadowColor = 'rgba(0,0,0,0.68)';
      ctx.shadowBlur = 24;
      ctx.shadowOffsetX = 0;
      ctx.shadowOffsetY = 8;
    }

    if (l.type === 'image') {
      const srcImg = imgEdGetChromaImage(l);
      if (srcImg) {
        ctx.save();
        if (l.radius > 0) { imgEdRoundRectPath(ctx, lx, ly, l.w, l.h, l.radius); ctx.clip(); }
        const lf = l.filter;
        if (lf) {
          ctx.filter = `brightness(${lf.brightness ?? 100}%) contrast(${lf.contrast ?? 100}%) saturate(${lf.saturate ?? 100}%) blur(${lf.blur ?? 0}px)`;
        }
        ctx.scale(l.flipX ? -1 : 1, l.flipY ? -1 : 1);
        ctx.drawImage(srcImg, lx, ly, l.w, l.h);
        ctx.restore();
        if ((l.strokeWidth || 0) > 0) {
          ctx.shadowColor = 'transparent';
          imgEdRoundRectPath(ctx, lx, ly, l.w, l.h, l.radius || 0);
          ctx.strokeStyle = l.stroke || '#ffffff';
          ctx.lineWidth = l.strokeWidth;
          ctx.stroke();
        }
      } else {
        ctx.fillStyle = 'rgba(255,255,255,0.08)';
        ctx.fillRect(lx, ly, l.w, l.h);
      }
    } else if (l.type === 'scrim') {
      const dir = l.direction || 'bottom';
      let g;
      if (dir === 'bottom') g = ctx.createLinearGradient(0, ly, 0, ly + l.h);
      else if (dir === 'top') g = ctx.createLinearGradient(0, ly + l.h, 0, ly);
      else if (dir === 'left') g = ctx.createLinearGradient(lx + l.w, 0, lx, 0);
      else g = ctx.createLinearGradient(lx, 0, lx + l.w, 0);
      g.addColorStop(0, 'rgba(0,0,0,0)');
      g.addColorStop(1, l.fill || '#000000');
      ctx.fillStyle = g;
      ctx.fillRect(lx, ly, l.w, l.h);
    } else if (l.type === 'rect' || l.type === 'roundrect' || l.type === 'line') {
      const rad = l.type === 'roundrect' ? (l.radius ?? 24) : 0;
      imgEdRoundRectPath(ctx, lx, ly, l.w, l.h, rad);
      if (l.fill && l.fill !== 'transparent') { ctx.fillStyle = l.fill; ctx.fill(); }
      if ((l.strokeWidth || 0) > 0) { ctx.shadowColor = 'transparent'; ctx.strokeStyle = l.stroke || '#ffffff'; ctx.lineWidth = l.strokeWidth; ctx.stroke(); }
    } else if (l.type === 'circle') {
      ctx.beginPath();
      ctx.ellipse(0, 0, Math.max(4, l.w / 2), Math.max(4, l.h / 2), 0, 0, Math.PI * 2);
      if (l.fill && l.fill !== 'transparent') { ctx.fillStyle = l.fill; ctx.fill(); }
      if ((l.strokeWidth || 0) > 0) { ctx.shadowColor = 'transparent'; ctx.strokeStyle = l.stroke || '#ffffff'; ctx.lineWidth = l.strokeWidth; ctx.stroke(); }
    } else if (l.type === 'star') {
      imgEdStarPath(ctx, l.spikes || 8, Math.min(l.w, l.h) / 2, Math.min(l.w, l.h) * 0.28);
      if (l.fill && l.fill !== 'transparent') { ctx.fillStyle = l.fill; ctx.fill(); }
      if ((l.strokeWidth || 0) > 0) { ctx.shadowColor = 'transparent'; ctx.strokeStyle = l.stroke || '#ffffff'; ctx.lineWidth = l.strokeWidth; ctx.stroke(); }
    } else if (l.type === 'arrow') {
      const hw = l.w / 2, hh = l.h / 2, headW = Math.min(l.w * 0.38, l.h * 0.9), shaftH = l.h * 0.36;
      ctx.beginPath();
      ctx.moveTo(-hw, -shaftH / 2);
      ctx.lineTo(hw - headW, -shaftH / 2);
      ctx.lineTo(hw - headW, -hh);
      ctx.lineTo(hw, 0);
      ctx.lineTo(hw - headW, hh);
      ctx.lineTo(hw - headW, shaftH / 2);
      ctx.lineTo(-hw, shaftH / 2);
      ctx.closePath();
      ctx.fillStyle = l.fill || '#ff4757';
      ctx.fill();
      if ((l.strokeWidth || 0) > 0) { ctx.shadowColor = 'transparent'; ctx.strokeStyle = l.stroke || '#ffffff'; ctx.lineWidth = l.strokeWidth; ctx.stroke(); }
    } else if (l.type === 'badge') {
      const rad = l.radius ?? 22;
      imgEdRoundRectPath(ctx, lx, ly, l.w, l.h, rad);
      ctx.fillStyle = l.fill || '#e63946';
      ctx.fill();
      if ((l.strokeWidth || 0) > 0) { ctx.shadowColor = 'transparent'; ctx.strokeStyle = l.stroke || '#ffffff'; ctx.lineWidth = l.strokeWidth; ctx.stroke(); }
      ctx.shadowColor = 'transparent';
      ctx.fillStyle = l.textColor || '#ffffff';
      const fs = Math.max(18, Math.min(l.h * 0.56, l.fontSize || 56));
      ctx.font = `800 ${fs}px "${l.font || 'Segoe UI'}",sans-serif`;
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText(l.text || 'NEW', 0, 2);
    } else if (l.type === 'fpscard') {
      const rad = l.radius ?? 22;
      imgEdRoundRectPath(ctx, lx, ly, l.w, l.h, rad);
      ctx.fillStyle = l.fill || 'rgba(14,19,26,0.9)';
      ctx.fill();
      if ((l.strokeWidth || 0) > 0) { ctx.shadowColor = 'transparent'; ctx.strokeStyle = l.stroke || '#bded94'; ctx.lineWidth = l.strokeWidth; ctx.stroke(); }
      ctx.shadowColor = 'transparent';
      const pad = 24;
      ctx.fillStyle = l.accentColor || '#bded94';
      ctx.font = `800 ${Math.round(l.h * 0.14)}px "Segoe UI",sans-serif`;
      ctx.textAlign = 'left'; ctx.textBaseline = 'top';
      ctx.fillText(String(l.title || 'BENCHMARK').toUpperCase(), lx + pad, ly + 18);
      const cols = [
        { k: 'AVG FPS', v: l.avg || '120.0', accent: true },
        { k: '1% LOW',  v: l.p1  || '84.2',  accent: false },
        { k: '0.1% LOW', v: l.p01 || '62.5', accent: false },
      ];
      const cw = (l.w - pad * 2) / 3;
      cols.forEach((c, idx) => {
        const bx = lx + pad + idx * cw;
        ctx.fillStyle = 'rgba(255,255,255,0.62)';
        ctx.font = `700 ${Math.round(l.h * 0.11)}px "Segoe UI",sans-serif`;
        ctx.fillText(c.k, bx, ly + l.h * 0.36);
        ctx.fillStyle = c.accent ? (l.accentColor || '#bded94') : (l.textColor || '#ffffff');
        ctx.font = `900 ${Math.round(l.h * 0.28)}px "Impact","Segoe UI",sans-serif`;
        ctx.fillText(String(c.v), bx, ly + l.h * 0.52);
      });
    } else if (l.type === 'draw' && Array.isArray(l.points) && l.points.length > 1) {
      ctx.lineCap = 'round';
      ctx.lineJoin = 'round';
      ctx.strokeStyle = l.stroke || '#ff2e93';
      ctx.lineWidth = l.strokeWidth || 14;
      if (l.neon) { ctx.shadowColor = l.stroke || '#ff2e93'; ctx.shadowBlur = (l.strokeWidth || 14) * 1.6; }
      ctx.beginPath();
      l.points.forEach((pt, idx) => {
        const px = pt.x - cx, py = pt.y - cy;
        if (idx === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      });
      ctx.stroke();
    } else if (l.type === 'text') {
      if (l.bgPill) {
        ctx.save();
        ctx.shadowColor = 'transparent';
        imgEdRoundRectPath(ctx, lx, ly, l.w, l.h, l.radius ?? 20);
        ctx.fillStyle = l.bgPillColor || 'rgba(0,0,0,0.72)';
        ctx.fill();
        ctx.restore();
      }
      const lines = String(l.text || 'TITLE').split('\n');
      const fs = l.fontSize || 112;
      const weight = l.bold !== false ? '800' : '400';
      const italic = l.italic ? 'italic ' : '';
      ctx.font = `${italic}${weight} ${fs}px "${l.font || 'Impact'}","Segoe UI",sans-serif`;
      const align = l.align || 'center';
      ctx.textAlign = align;
      ctx.textBaseline = 'middle';
      const tx = align === 'left' ? lx + 16 : (align === 'right' ? lx + l.w - 16 : 0);
      const lh = fs * 1.12;
      const startY = -((lines.length - 1) * lh) / 2;
      let fillStyle = l.fill || '#ffffff';
      if (l.gradFill) {
        const tg = ctx.createLinearGradient(0, -l.h / 2, 0, l.h / 2);
        tg.addColorStop(0, l.fill || '#ffffff');
        tg.addColorStop(1, l.fill2 || '#00f5d4');
        fillStyle = tg;
      }
      lines.forEach((line, idx) => {
        const yy = startY + idx * lh;
        if ((l.strokeWidth || 0) > 0) {
          ctx.lineJoin = 'round';
          ctx.strokeStyle = l.stroke || '#000000';
          ctx.lineWidth = l.strokeWidth;
          imgEdDrawSpacedText(ctx, line, tx, yy, l.letterSpacing || 0, 'stroke');
        }
        ctx.fillStyle = fillStyle;
        imgEdDrawSpacedText(ctx, line, tx, yy, l.letterSpacing || 0, 'fill');
      });
    }
    ctx.restore();

    // Selection handles (preview only)
    if (withHandles && l.id === imgEdState.selId) {
      ctx.save();
      ctx.translate(cx, cy);
      if (l.rotation) ctx.rotate(l.rotation * Math.PI / 180);
      ctx.strokeStyle = l.locked ? '#ffbe76' : '#bded94';
      ctx.lineWidth = 3;
      ctx.setLineDash([10, 6]);
      ctx.strokeRect(lx, ly, l.w, l.h);
      ctx.setLineDash([]);
      if (!l.locked) {
        // Rotation lollipop handle
        ctx.beginPath();
        ctx.moveTo(0, ly);
        ctx.lineTo(0, ly - 44);
        ctx.stroke();
        ctx.beginPath();
        ctx.arc(0, ly - 48, 12, 0, Math.PI * 2);
        ctx.fillStyle = '#74b9ff';
        ctx.fill();
        ctx.strokeStyle = '#14181e';
        ctx.lineWidth = 3;
        ctx.stroke();
        // 4 corner resize handles
        const hs = 18;
        [[lx, ly], [lx + l.w, ly], [lx, ly + l.h], [lx + l.w, ly + l.h]].forEach(([hx, hy]) => {
          ctx.fillStyle = '#bded94';
          ctx.strokeStyle = '#14181e';
          ctx.lineWidth = 3;
          ctx.fillRect(hx - hs / 2, hy - hs / 2, hs, hs);
          ctx.strokeRect(hx - hs / 2, hy - hs / 2, hs, hs);
        });
      }
      ctx.restore();
    }
  }

  // 3. Preview-only Guides (Rule of Thirds, YouTube Safe Zone, Magnetic Snap Lines)
  if (withHandles) {
    if (imgEdState.showGrid) {
      ctx.save();
      ctx.strokeStyle = 'rgba(255,255,255,0.22)';
      ctx.lineWidth = 2;
      for (const f3 of [1 / 3, 2 / 3]) {
        ctx.beginPath(); ctx.moveTo(IMG_ED_W * f3, 0); ctx.lineTo(IMG_ED_W * f3, IMG_ED_H); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(0, IMG_ED_H * f3); ctx.lineTo(IMG_ED_W, IMG_ED_H * f3); ctx.stroke();
      }
      ctx.strokeStyle = 'rgba(189,237,148,0.28)';
      ctx.setLineDash([8, 8]);
      ctx.beginPath(); ctx.moveTo(IMG_ED_W / 2, 0); ctx.lineTo(IMG_ED_W / 2, IMG_ED_H); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(0, IMG_ED_H / 2); ctx.lineTo(IMG_ED_W, IMG_ED_H / 2); ctx.stroke();
      ctx.restore();
    }
    if (imgEdState.showYtSafe) {
      ctx.save();
      const sw = 240, sh = 92, mx = IMG_ED_W - sw - 28, my = IMG_ED_H - sh - 28;
      ctx.fillStyle = 'rgba(255,71,87,0.26)';
      ctx.strokeStyle = '#ff6b81';
      ctx.lineWidth = 3;
      ctx.setLineDash([8, 5]);
      imgEdRoundRectPath(ctx, mx, my, sw, sh, 14);
      ctx.fill(); ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = '#ffd4da';
      ctx.font = '700 26px "Segoe UI",sans-serif';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText('YT 12:34', mx + sw / 2, my + sh / 2);
      ctx.restore();
    }
    if (imgEdSnapLines.x || imgEdSnapLines.y) {
      ctx.save();
      ctx.strokeStyle = '#00f5d4';
      ctx.lineWidth = 2.5;
      if (imgEdSnapLines.x) { ctx.beginPath(); ctx.moveTo(IMG_ED_W / 2, 0); ctx.lineTo(IMG_ED_W / 2, IMG_ED_H); ctx.stroke(); }
      if (imgEdSnapLines.y) { ctx.beginPath(); ctx.moveTo(0, IMG_ED_H / 2); ctx.lineTo(IMG_ED_W, IMG_ED_H / 2); ctx.stroke(); }
      ctx.restore();
    }
    // Live Magic Remove mask preview
    if (imgEdPixelOp && imgEdPixelOp.kind === 'magic' && imgEdPixelOp.previewCanvas) {
      ctx.save();
      ctx.globalAlpha = 0.56;
      ctx.drawImage(imgEdPixelOp.previewCanvas, 0, 0, IMG_ED_W, IMG_ED_H);
      ctx.restore();
    }
    // Persistent AI Gen Fill mask preview
    if (imgEdState.genPreviewCanvas) {
      ctx.save();
      ctx.globalAlpha = 0.52;
      ctx.drawImage(imgEdState.genPreviewCanvas, 0, 0, IMG_ED_W, IMG_ED_H);
      ctx.restore();
    }
    // Active Box / Lasso Selection marching ants
    if (imgEdState.selection) {
      const sel = imgEdState.selection;
      ctx.save();
      ctx.beginPath();
      if (sel.type === 'box') {
        ctx.rect(sel.x, sel.y, sel.w, sel.h);
      } else if (sel.type === 'lasso' && sel.points.length >= 2) {
        ctx.moveTo(sel.points[0].x, sel.points[0].y);
        for (let i = 1; i < sel.points.length; i++) ctx.lineTo(sel.points[i].x, sel.points[i].y);
        if (!imgEdPixelOp) ctx.closePath();
      }
      ctx.lineWidth = 3;
      ctx.strokeStyle = '#000000';
      ctx.stroke();
      ctx.strokeStyle = '#ffffff';
      ctx.setLineDash([12, 8]);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.restore();
    }
    // Clone Stamp source crosshair reticle
    if (imgEdState.tool === 'clone' && imgEdState.cloneSrc) {
      let sx = imgEdState.cloneSrc.x, sy = imgEdState.cloneSrc.y;
      if (imgEdPixelOp && imgEdPixelOp.kind === 'clone' && imgEdHoverPt) {
        sx = imgEdPixelOp.srcStart.x + (imgEdHoverPt.x - imgEdPixelOp.dstStart.x);
        sy = imgEdPixelOp.srcStart.y + (imgEdHoverPt.y - imgEdPixelOp.dstStart.y);
      }
      ctx.save();
      ctx.strokeStyle = '#00f5d4';
      ctx.lineWidth = 2.5;
      ctx.beginPath(); ctx.arc(sx, sy, Math.max(10, imgEdState.cloneSize / 2), 0, Math.PI * 2); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(sx - 16, sy); ctx.lineTo(sx + 16, sy); ctx.moveTo(sx, sy - 16); ctx.lineTo(sx, sy + 16); ctx.stroke();
      ctx.restore();
    }
    // Live Brush / Eraser / Magic / GenFill / Clone size ring
    if (imgEdHoverPt && ['magic', 'genfill', 'eraser', 'clone'].includes(imgEdState.tool)) {
      const r = (imgEdState.tool === 'magic' ? imgEdState.magicSize : (imgEdState.tool === 'genfill' ? imgEdState.genSize : (imgEdState.tool === 'eraser' ? imgEdState.eraserSize : imgEdState.cloneSize))) / 2;
      ctx.save();
      ctx.strokeStyle = imgEdState.tool === 'magic' ? '#ff2e93' : (imgEdState.tool === 'genfill' ? '#00e5ff' : (imgEdState.tool === 'eraser' ? '#ff6b81' : '#bded94'));
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      ctx.arc(imgEdHoverPt.x, imgEdHoverPt.y, Math.max(4, r), 0, Math.PI * 2);
      ctx.stroke();
      ctx.restore();
    }
  }
  ctx.restore();
}

function imgEdDraw() {
  const cv = $('#ieCanvas');
  if (!cv) return;
  imgEdRenderToContext(cv.getContext('2d'), true);
}

function imgEdExportDataUrl(mime = 'image/png', quality = 0.92) {
  const off = document.createElement('canvas');
  off.width = IMG_ED_W; off.height = IMG_ED_H;
  imgEdRenderToContext(off.getContext('2d'), false);
  return off.toDataURL(mime, quality);
}

function imgEdCanvasPt(e, cv) {
  const r = cv.getBoundingClientRect();
  return { x: (e.clientX - r.left) / r.width * IMG_ED_W, y: (e.clientY - r.top) / r.height * IMG_ED_H };
}

function imgEdHitTest(pt) {
  const sel = imgEdSelected();
  if (sel && sel.visible !== false && !sel.locked) {
    const cx = sel.x + sel.w / 2, cy = sel.y + sel.h / 2;
    const ang = -(sel.rotation || 0) * Math.PI / 180;
    const dx = pt.x - cx, dy = pt.y - cy;
    const rx = dx * Math.cos(ang) - dy * Math.sin(ang);
    const ry = dx * Math.sin(ang) + dy * Math.cos(ang);
    const lx = -sel.w / 2, ly = -sel.h / 2, tol = 26;
    // Rotation lollipop handle
    if (Math.hypot(rx - 0, ry - (ly - 48)) <= 24) return { layer: sel, handle: 'rotate' };
    const corners = [['nw', lx, ly], ['ne', lx + sel.w, ly], ['sw', lx, ly + sel.h], ['se', lx + sel.w, ly + sel.h]];
    for (const [h, hx, hy] of corners) {
      if (Math.abs(rx - hx) <= tol && Math.abs(ry - hy) <= tol) return { layer: sel, handle: h };
    }
  }
  for (let i = imgEdState.layers.length - 1; i >= 0; i--) {
    const l = imgEdState.layers[i];
    if (l.visible === false || l.locked) continue;
    const cx = l.x + l.w / 2, cy = l.y + l.h / 2;
    const ang = -(l.rotation || 0) * Math.PI / 180;
    const dx = pt.x - cx, dy = pt.y - cy;
    const rx = dx * Math.cos(ang) - dy * Math.sin(ang);
    const ry = dx * Math.sin(ang) + dy * Math.cos(ang);
    if (rx >= -l.w / 2 && rx <= l.w / 2 && ry >= -l.h / 2 && ry <= l.h / 2) return { layer: l, handle: 'move' };
  }
  return null;
}

// ---------------------------------------------------------------- Right Inspector Panel
function renderImageEditorProps() {
  const box = $('#ieProps');
  if (!box) return;
  const l = imgEdSelected();
  const f = imgEdState.bgFilter;
  const rt = imgEdState.rightTab;

  const tabsHtml = `<div class="ie-tabs">
    <button type="button" data-iertab="layer" class="${rt === 'layer' ? 'active' : ''}">Inspector</button>
    <button type="button" data-iertab="bg" class="${rt === 'bg' ? 'active' : ''}">BG &amp; Grade</button>
    <button type="button" data-iertab="layers" class="${rt === 'layers' ? 'active' : ''}">Layers (${imgEdState.layers.length})</button>
  </div>`;

  let bodyHtml = '';
  if (rt === 'bg') {
    bodyHtml = `
      <div class="ie-sec">
        <h3>Color Grade Presets</h3>
        <div class="ie-grade-chips">${Object.entries(IE_COLOR_GRADES).map(([k, g]) => `<button type="button" data-iegrade="${k}">${esc(g.label)}</button>`).join('')}</div>
      </div>
      <div class="ie-sec">
        <h3>Background Mode</h3>
        <div class="ie-row">
          <label>Mode</label>
          <select data-iebgmode>
            <option value="image" ${imgEdState.bgMode === 'image' ? 'selected' : ''}>Captured Frame / Image</option>
            <option value="solid" ${imgEdState.bgMode === 'solid' ? 'selected' : ''}>Solid Color</option>
            <option value="gradient" ${imgEdState.bgMode === 'gradient' ? 'selected' : ''}>Linear Gradient</option>
            <option value="radial" ${imgEdState.bgMode === 'radial' ? 'selected' : ''}>Radial Gradient</option>
            <option value="transparent" ${imgEdState.bgMode === 'transparent' ? 'selected' : ''}>Transparent PNG (OV1)</option>
          </select>
        </div>
        ${imgEdState.bgMode === 'solid' || imgEdState.bgMode === 'gradient' || imgEdState.bgMode === 'radial'
          ? `<div class="ie-row"><label>Colors</label><input type="color" value="${imgEdState.bgColor1}" data-iebgcol="1">${imgEdState.bgMode !== 'solid' ? `<input type="color" value="${imgEdState.bgColor2}" data-iebgcol="2">` : ''}</div>` : ''}
        ${imgEdState.bgMode === 'gradient'
          ? `<div class="ie-row"><label>Angle</label><input type="range" min="0" max="360" value="${imgEdState.bgGradAngle}" data-iebgnum="bgGradAngle"><span class="ie-val">${imgEdState.bgGradAngle}°</span></div>` : ''}
        ${imgEdState.bgMode === 'image'
          ? `<div class="ie-row"><label>BG Zoom</label><input type="range" min="80" max="240" value="${imgEdState.bgScale}" data-iebgnum="bgScale"><span class="ie-val">${imgEdState.bgScale}%</span></div>
             <div class="ie-row"><label>Pan X</label><input type="range" min="-40" max="40" value="${imgEdState.bgPanX}" data-iebgnum="bgPanX"><span class="ie-val">${imgEdState.bgPanX}%</span></div>
             <div class="ie-row"><label>Pan Y</label><input type="range" min="-40" max="40" value="${imgEdState.bgPanY}" data-iebgnum="bgPanY"><span class="ie-val">${imgEdState.bgPanY}%</span></div>` : ''}
      </div>
      <div class="ie-sec">
        <h3>Adjustments</h3>
        <div class="ie-row"><label>Brightness</label><input type="range" min="40" max="180" value="${f.brightness}" data-iebgf="brightness"><span class="ie-val">${f.brightness}%</span></div>
        <div class="ie-row"><label>Contrast</label><input type="range" min="40" max="180" value="${f.contrast}" data-iebgf="contrast"><span class="ie-val">${f.contrast}%</span></div>
        <div class="ie-row"><label>Saturate</label><input type="range" min="0" max="220" value="${f.saturate}" data-iebgf="saturate"><span class="ie-val">${f.saturate}%</span></div>
        <div class="ie-row"><label>Hue</label><input type="range" min="-180" max="180" value="${f.hue || 0}" data-iebgf="hue"><span class="ie-val">${f.hue || 0}°</span></div>
        <div class="ie-row"><label>Sepia</label><input type="range" min="0" max="100" value="${f.sepia || 0}" data-iebgf="sepia"><span class="ie-val">${f.sepia || 0}%</span></div>
        <div class="ie-row"><label>Blur</label><input type="range" min="0" max="24" value="${f.blur || 0}" data-iebgf="blur"><span class="ie-val">${f.blur || 0}px</span></div>
        <div class="ie-row"><label>Vignette</label><input type="range" min="0" max="100" value="${f.vignette || 0}" data-iebgf="vignette"><span class="ie-val">${f.vignette || 0}%</span></div>
        <div class="ie-row"><label>Color Tint</label><input type="color" value="${f.tintColor || '#ff2e93'}" data-iebgf="tintColor"><input type="range" min="0" max="50" value="${f.tintAlpha || 0}" data-iebgf="tintAlpha"><span class="ie-val">${f.tintAlpha || 0}%</span></div>
        <div class="ie-row"><button type="button" data-iebgreset style="padding:4px 8px;font-size:11px">Reset BG &amp; Grade</button></div>
      </div>`;
  } else if (rt === 'layers') {
    bodyHtml = `
      <div class="ie-sec">
        <h3>Layer Stack (${imgEdState.layers.length})</h3>
        ${imgEdState.layers.length ? `<div class="ie-layer-list">${[...imgEdState.layers].reverse().map(it => {
          const title = it.type === 'text' ? (it.text || 'Text').replace(/\n/g, ' ').slice(0, 20) : (it.name || it.type);
          return `<div class="ie-layer-item ${it.id === imgEdState.selId ? 'sel' : ''} ${it.visible === false ? 'hidden-lyr' : ''}" data-iesel="${it.id}">
            <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(title)} <small style="color:var(--muted)">(${esc(it.type)})</small></span>
            <span class="ie-layer-acts">
              <button type="button" data-ievis="${it.id}" title="Toggle visibility">${it.visible === false ? '🚫' : '👁'}</button>
              <button type="button" data-ielock="${it.id}" title="Lock / unlock">${it.locked ? '🔒' : '🔓'}</button>
            </span>
          </div>`;
        }).join('')}</div>` : '<div class="small">No layers yet. Add text, shapes, FPS cards, or PNGs from the toolbar.</div>'}
      </div>`;
  } else {
    if (!l) {
      bodyHtml = `<div class="ie-sec"><div class="small">Select any layer on the canvas to edit its typography, colors, blend mode, chroma key, glow, or alignment — or switch to <b>BG &amp; Grade</b> to color-grade your screenshot.</div></div>`;
    } else {
      const lf = l.filter || { brightness: 100, contrast: 100, saturate: 100, blur: 0 };
      bodyHtml = `
        <div class="ie-sec">
          <h3>${esc(l.name || l.type)} <span style="display:flex;gap:4px"><button type="button" data-iedup style="padding:3px 6px;font-size:11px">Dup</button><button type="button" data-iedel style="padding:3px 6px;font-size:11px">Delete</button></span></h3>
          <div class="ie-align-grid">
            <button type="button" data-iealign="left" title="Align Left">⇤ L</button>
            <button type="button" data-iealign="ch" title="Center Horizontally">↔ H</button>
            <button type="button" data-iealign="right" title="Align Right">R ⇥</button>
            <button type="button" data-iealign="fit" title="Fit Canvas">⛶ Fit</button>
            <button type="button" data-iealign="top" title="Align Top">⇡ T</button>
            <button type="button" data-iealign="cv" title="Center Vertically">↕ V</button>
            <button type="button" data-iealign="bottom" title="Align Bottom">B ⇣</button>
            <button type="button" data-iealign="center" title="Center Both">◎ Ctr</button>
          </div>
          ${l.type === 'text' || l.type === 'badge' ? `<div class="ie-row"><label>Text</label><textarea rows="2" data-ieprop="text">${esc(l.text || '')}</textarea></div>` : ''}
          ${l.type === 'text' || l.type === 'badge' ? `<div class="ie-row"><label>Font</label><select data-ieprop="font">${IE_FONTS.map(fn => `<option value="${fn}" ${(l.font || 'Impact') === fn ? 'selected' : ''}>${fn}</option>`).join('')}</select></div>` : ''}
          ${l.type === 'text' || l.type === 'badge' ? `<div class="ie-row"><label>Size</label><input type="range" min="20" max="260" step="2" value="${l.fontSize || 96}" data-ieprop="fontSize"><span class="ie-val">${l.fontSize || 96}px</span></div>` : ''}
          ${l.type === 'text' ? `
            <div class="ie-row">
              <label class="check" style="margin:0"><input type="checkbox" data-ieprop="bold" ${l.bold !== false ? 'checked' : ''}> Bold</label>
              <label class="check" style="margin:0"><input type="checkbox" data-ieprop="italic" ${l.italic ? 'checked' : ''}> Italic</label>
              <select data-ieprop="align" style="max-width:96px"><option value="left" ${l.align === 'left' ? 'selected' : ''}>Left</option><option value="center" ${(l.align || 'center') === 'center' ? 'selected' : ''}>Center</option><option value="right" ${l.align === 'right' ? 'selected' : ''}>Right</option></select>
            </div>
            <div class="ie-row"><label>Spacing</label><input type="range" min="-4" max="28" step="1" value="${l.letterSpacing || 0}" data-ieprop="letterSpacing"><span class="ie-val">${l.letterSpacing || 0}px</span></div>
            <div class="ie-row"><label class="check" style="margin:0"><input type="checkbox" data-ieprop="gradFill" ${l.gradFill ? 'checked' : ''}> Gradient text</label>${l.gradFill ? `<input type="color" value="${l.fill2 || '#00f5d4'}" data-ieprop="fill2">` : ''}</div>
            <div class="ie-row"><label class="check" style="margin:0"><input type="checkbox" data-ieprop="bgPill" ${l.bgPill ? 'checked' : ''}> Text box pill</label>${l.bgPill ? `<input type="color" value="${l.bgPillColor || '#000000'}" data-ieprop="bgPillColor">` : ''}</div>
          ` : ''}
          ${l.type === 'fpscard' ? `
            <div class="ie-row"><label>Header</label><input type="text" value="${esc(l.title || '')}" data-ieprop="title"></div>
            <div class="ie-row"><label>Avg FPS</label><input type="text" value="${esc(l.avg || '')}" data-ieprop="avg"><label style="min-width:44px">1%</label><input type="text" value="${esc(l.p1 || '')}" data-ieprop="p1"></div>
            <div class="ie-row"><label>0.1% Low</label><input type="text" value="${esc(l.p01 || '')}" data-ieprop="p01"><label style="min-width:44px">Accent</label><input type="color" value="${l.accentColor || '#bded94'}" data-ieprop="accentColor"></div>
            <div class="ie-row"><button type="button" data-iepullbench style="padding:4px 8px;font-size:11px">Pull latest CapFrameX run</button></div>
          ` : ''}
          ${l.type === 'scrim' ? `<div class="ie-row"><label>Fade From</label><select data-ieprop="direction">${['bottom', 'top', 'left', 'right'].map(dr => `<option value="${dr}" ${(l.direction || 'bottom') === dr ? 'selected' : ''}>${dr}</option>`).join('')}</select><input type="color" value="${l.fill || '#000000'}" data-ieprop="fill"></div>` : ''}
          ${l.type === 'star' ? `<div class="ie-row"><label>Points</label><input type="range" min="4" max="20" step="1" value="${l.spikes || 8}" data-ieprop="spikes"><span class="ie-val">${l.spikes || 8}</span></div>` : ''}
          ${l.type !== 'image' && l.type !== 'scrim' && l.type !== 'draw' ? `
            <div class="ie-row"><label>Fill</label><input type="color" value="${l.fill && l.fill.startsWith('#') ? l.fill : '#ffffff'}" data-ieprop="fill"><label style="min-width:44px">Stroke</label><input type="color" value="${l.stroke || '#000000'}" data-ieprop="stroke"></div>
            <div class="ie-row"><label>Stroke W</label><input type="range" min="0" max="28" step="1" value="${l.strokeWidth || 0}" data-ieprop="strokeWidth"><span class="ie-val">${l.strokeWidth || 0}px</span></div>
          ` : ''}
          ${l.type === 'draw' ? `<div class="ie-row"><label>Color</label><input type="color" value="${l.stroke || '#ff2e93'}" data-ieprop="stroke"><label class="check" style="margin:0"><input type="checkbox" data-ieprop="neon" ${l.neon ? 'checked' : ''}> Neon</label></div><div class="ie-row"><label>Size</label><input type="range" min="2" max="60" value="${l.strokeWidth || 14}" data-ieprop="strokeWidth"><span class="ie-val">${l.strokeWidth || 14}px</span></div>` : ''}
          ${l.type === 'badge' ? `<div class="ie-row"><label>Text Col</label><input type="color" value="${l.textColor || '#ffffff'}" data-ieprop="textColor"></div>` : ''}
          ${['roundrect', 'badge', 'image', 'fpscard', 'text'].includes(l.type) ? `<div class="ie-row"><label>Radius</label><input type="range" min="0" max="140" step="2" value="${l.radius || 0}" data-ieprop="radius"><span class="ie-val">${l.radius || 0}px</span></div>` : ''}
          ${l.type === 'image' ? `
            <div class="ie-row"><label class="check" style="margin:0"><input type="checkbox" data-ieprop="flipX" ${l.flipX ? 'checked' : ''}> Flip H</label><label class="check" style="margin:0"><input type="checkbox" data-ieprop="flipY" ${l.flipY ? 'checked' : ''}> Flip V</label><button type="button" data-ieresetaspect style="padding:3px 7px;font-size:10.5px">Reset ratio</button></div>
            <div class="ie-row"><label>Border</label><input type="color" value="${l.stroke || '#ffffff'}" data-ieprop="stroke"><input type="range" min="0" max="24" value="${l.strokeWidth || 0}" data-ieprop="strokeWidth"><span class="ie-val">${l.strokeWidth || 0}px</span></div>
            <div class="ie-row"><label class="check" style="margin:0"><input type="checkbox" data-ieprop="chromaEnabled" ${l.chromaEnabled ? 'checked' : ''}> Remove BG Color</label>${l.chromaEnabled ? `<input type="color" value="${l.chromaColor || '#00ff00'}" data-ieprop="chromaColor">` : ''}</div>
            ${l.chromaEnabled ? `<div class="ie-row"><label>Tolerance</label><input type="range" min="5" max="100" value="${l.chromaTol || 45}" data-ieprop="chromaTol"><span class="ie-val">${l.chromaTol || 45}%</span></div>` : ''}
            <div class="ie-row"><label>Bright</label><input type="range" min="40" max="180" value="${lf.brightness}" data-ielf="brightness"><span class="ie-val">${lf.brightness}%</span></div>
            <div class="ie-row"><label>Contrast</label><input type="range" min="40" max="180" value="${lf.contrast}" data-ielf="contrast"><span class="ie-val">${lf.contrast}%</span></div>
            <div class="ie-row"><label>Saturate</label><input type="range" min="0" max="200" value="${lf.saturate}" data-ielf="saturate"><span class="ie-val">${lf.saturate}%</span></div>
          ` : ''}
          <div class="ie-row"><label>Blend</label><select data-ieprop="blend">${IE_BLEND_MODES.map(([v, lbl]) => `<option value="${v}" ${(l.blend || 'source-over') === v ? 'selected' : ''}>${lbl}</option>`).join('')}</select></div>
          <div class="ie-row"><label class="check" style="margin:0"><input type="checkbox" data-ieprop="shadow" ${l.shadow ? 'checked' : ''}> Drop shadow</label><label style="min-width:34px">Glow</label><input type="color" value="${l.glowColor || '#00f5d4'}" data-ieprop="glowColor"><input type="range" min="0" max="60" value="${l.glowBlur || 0}" data-ieprop="glowBlur"><span class="ie-val">${l.glowBlur || 0}</span></div>
          <div class="ie-row"><label>Opacity</label><input type="range" min="5" max="100" step="1" value="${Math.round((l.opacity ?? 1) * 100)}" data-ieprop="opacity"><span class="ie-val">${Math.round((l.opacity ?? 1) * 100)}%</span></div>
          <div class="ie-row"><label>Rotate</label><input type="range" min="-180" max="180" step="1" value="${Math.round(l.rotation || 0)}" data-ieprop="rotation"><span class="ie-val">${Math.round(l.rotation || 0)}°</span></div>
        </div>`;
    }
  }
  box.innerHTML = tabsHtml + bodyHtml;
}

// ---------------------------------------------------------------- Main View Render
function renderImageEditorView() {
  const box = $('#recList'); if (!box) return;
  if (!projData) { if (!projLoading) loadProjects(); box.innerHTML = '<div class="empty">Loading projects…</div>'; return; }
  const projs = projData.projects || [];
  const proj = activeProject();
  if (!proj) {
    box.innerHTML = `<div class="tl-root" id="tlRoot"><div class="tl-bar"><span class="small">Create a project in <b>Projects &amp; Timeline</b> first to grab screenshots and save thumbnails or PNGs into your Project Bin.</span><button class="primary" data-recsubtab="projects">Go to Projects &amp; Timeline</button></div></div>`;
    if (typeof tlApplyGlass === 'function') tlApplyGlass();
    return;
  }
  const clips = proj.clips || [];
  if (!imgEdState.clipId || !clips.some(c => c.id === imgEdState.clipId)) imgEdState.clipId = clips[0]?.id || null;
  const media = proj.mediaClips || [];
  const thumbs = proj.thumbnails || [];
  const savedLayouts = imgEdSavedLayouts();
  const lt = imgEdState.leftTab;

  const leftBody = lt === 'stickers' ? `
    ${['Gaming Badges', 'Creator Callouts', 'Arrows & Vice Art'].map(grp => `
      <div class="ie-sec">
        <h3>${esc(grp)}</h3>
        <div class="ie-sticker-grid">
          ${IE_STICKERS.filter(s => s.group === grp).map(s => `<button type="button" class="ie-sticker-btn" data-iesticker="${s.id}" style="background:${s.previewBg};color:${s.previewFg}">${esc(s.label)}</button>`).join('')}
        </div>
      </div>
    `).join('')}
  ` : (lt === 'templates' ? `
    <div class="ie-sec">
      <h3>One-Click Thumbnail Templates</h3>
      <div class="ie-tpl-grid">
        <button type="button" class="ie-tpl-card" data-ietpl="vice-neon"><strong>🌴 Vice City Neon</strong><span>Sunset/neon color grade, bottom scrim, angled gradient headline &amp; NEW MOD tag.</span></button>
        <button type="button" class="ie-tpl-card" data-ietpl="vs-split"><strong>⚡ VS Split Comparison</strong><span>Center divider, BEFORE / AFTER badges &amp; glowing VS emblem.</span></button>
        <button type="button" class="ie-tpl-card" data-ietpl="fps-bench"><strong>📊 FPS / Benchmark Showcase</strong><span>CapFrameX telemetry card + HDR grade + bold FPS headline.</span></button>
        <button type="button" class="ie-tpl-card" data-ietpl="mod-spotlight"><strong>✦ Mod Spotlight</strong><span>Teal &amp; orange grade, left scrim, MUST-HAVE MOD pill &amp; callout arrow.</span></button>
      </div>
    </div>
    <div class="ie-sec">
      <h3>Reusable Custom Layouts (${savedLayouts.length}) <button type="button" data-iesavelayout style="padding:3px 7px;font-size:10.5px">+ Save current</button></h3>
      ${savedLayouts.length ? `<div class="ie-thumb-list">${savedLayouts.map(ly => `<div class="ie-thumb-row"><span title="${esc(ly.name)}">${esc(ly.name)}</span><div style="display:flex;gap:4px"><button type="button" data-ieloadlayout="${ly.id}">Load</button><button type="button" data-iedellayout="${ly.id}">✕</button></div></div>`).join('')}</div>` : '<div class="small">Save your layer setup here to stamp the same branding onto future screenshots in 1 click.</div>'}
    </div>
  ` : `
    <div class="ie-sec">
      <h3>Video Frame Grabber</h3>
      ${clips.length ? `
        <select id="ieClipSel">${clips.map(c => `<option value="${c.id}" ${c.id === imgEdState.clipId ? 'selected' : ''}>${esc(c.name)} (${recClock(c.duration)})</option>`).join('')}</select>
        <video id="ieGrabVideo" class="ie-video" controls preload="metadata" crossorigin="anonymous" src="/media/${imgEdState.clipId}"></video>
        <button type="button" class="primary" data-iecapture>📸 Capture Frame as Background</button>
      ` : `<div class="small">No video clips in this project yet. Import a recording in Projects &amp; Timeline.</div>`}
    </div>
    <div class="ie-sec">
      <h3>Project Bin Images (${media.length}) <button type="button" data-ieimport style="padding:4px 8px;font-size:11px">+ Import</button></h3>
      ${media.length ? `<div class="ie-media-grid">${media.map(m => `<div class="ie-media-card">
        <div class="ie-media-thumb"><img src="/media/${m.id}" alt="${esc(m.name)}"></div>
        <div class="ie-media-name" title="${esc(m.name)}">${esc(m.name)}</div>
        <div class="ie-media-btns"><button type="button" data-ieaddimg="${m.id}">+ Layer</button><button type="button" data-iesetbg="${m.id}">Set BG</button></div>
      </div>`).join('')}</div>` : '<div class="small">No PNG/image assets yet. Click <b>+ Import</b>, drag a file onto the canvas, or press <code>Ctrl+V</code>.</div>'}
    </div>
    <div class="ie-sec">
      <h3>Saved Thumbnails (${thumbs.length})</h3>
      ${thumbs.length ? `<div class="ie-thumb-list">${thumbs.map(t => `<div class="ie-thumb-row"><span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${esc(t.name)}">${esc(t.name)}</span><div style="display:flex;gap:4px;flex-shrink:0"><button type="button" data-iesetbg="${t.id}">Load</button><button type="button" data-recopen="${t.id}">Open ↗</button><button type="button" data-recreveal="${t.id}">Show</button></div></div>`).join('')}</div>` : '<div class="small">Exported thumbnails save to <code>thumbnails/</code> in your project folder.</div>'}
    </div>
  `);

  box.innerHTML = `<div class="tl-root" id="tlRoot">
    <div class="tl-bar" style="flex-wrap:wrap;gap:8px">
      <span class="small">Project</span>
      <select id="ieProjSel">${projs.map(p => `<option value="${p.id}" ${p.id === proj.id ? 'selected' : ''}>${esc(p.name)}</option>`).join('')}</select>
      <span class="ie-studio-tag">STUDIO</span>
      <select id="iePresetSel" title="Canvas aspect ratio">${IE_CANVAS_PRESETS.map(pr => `<option value="${pr.id}" ${pr.id === imgEdState.presetId ? 'selected' : ''}>${esc(pr.label)}</option>`).join('')}</select>
      <input id="ieSaveName" value="${esc(imgEdState.saveName)}" placeholder="Output name" style="max-width:155px">
      <button type="button" class="primary" data-iesave="media" ${imgEdState.saving ? 'disabled' : ''}>Save to Bin</button>
      <button type="button" class="primary" data-iesave="thumbnail" ${imgEdState.saving ? 'disabled' : ''}>Export Thumb</button>
      <button type="button" data-iecopyclip title="Copy PNG straight to Windows clipboard">📋 Copy</button>
      <button type="button" data-iedownload title="Download PNG or JPEG locally">⬇ Download</button>
      <label class="check" style="margin:0;font-size:11.5px"><input type="checkbox" id="ieAlsoBin" ${imgEdState.alsoAddToBin ? 'checked' : ''}> Also Bin</label>
      <div class="tl-glass-ctrl">
        <div class="tl-glass-seg"><button type="button" data-tlglass="grey" class="${tlGlass.mode === 'grey' ? 'active' : ''}">Grey</button><button type="button" data-tlglass="white" class="${tlGlass.mode === 'white' ? 'active' : ''}">White</button></div>
        <label class="tl-glass-op">Opacity <input type="range" id="tlGlassOp" min="5" max="90" step="1" value="${tlGlass.opacity}"><span id="tlGlassPct">${tlGlass.opacity}%</span></label>
      </div>
    </div>

    <div class="ie-grid">
      <div class="ie-panel">
        <div class="ie-tabs">
          <button type="button" data-ieltab="media" class="${lt === 'media' ? 'active' : ''}">Media</button>
          <button type="button" data-ieltab="templates" class="${lt === 'templates' ? 'active' : ''}">Templates</button>
          <button type="button" data-ieltab="stickers" class="${lt === 'stickers' ? 'active' : ''}">Stickers</button>
        </div>
        ${leftBody}
      </div>

      <div class="ie-panel">
        <div class="ie-canvas-bar">
          <button type="button" data-ietool="select" class="${imgEdState.tool === 'select' ? 'ie-active' : ''}" title="Select & move layers">↖ Select</button>
          <button type="button" data-ietool="magic" class="${imgEdState.tool === 'magic' ? 'ie-active' : ''}" title="Magic Remove — brush over objects/HUD to remove & fill">🪄 Magic Remove</button>
          <button type="button" data-ietool="genfill" class="${imgEdState.tool === 'genfill' ? 'ie-active' : ''}" title="AI Gen Fill — paint a region and describe what to generate (local SDXL GPU)">✨ AI Gen Fill</button>
          <button type="button" data-ietool="eraser" class="${imgEdState.tool === 'eraser' ? 'ie-active' : ''}" title="Pixel Eraser — erase image/background to transparency">⌫ Eraser</button>
          <button type="button" data-ietool="clone" class="${imgEdState.tool === 'clone' ? 'ie-active' : ''}" title="Clone Stamp — Alt+Click to sample, drag to paint over">🎯 Clone</button>
          <button type="button" data-ietool="boxsel" class="${imgEdState.tool === 'boxsel' ? 'ie-active' : ''}" title="Box Select — delete, magic fill, or crop region">⬚ Box Sel</button>
          <button type="button" data-ietool="lassosel" class="${imgEdState.tool === 'lassosel' ? 'ie-active' : ''}" title="Lasso Select — freehand cutout, delete, or magic fill">⭮ Lasso</button>
          <span style="width:1px;height:18px;background:var(--tl-glass-border);margin:0 2px"></span>
          <button type="button" data-ietool="brush" class="${imgEdState.tool === 'brush' ? 'ie-active' : ''}" title="Freehand paint brush">✎ Brush</button>
          <button type="button" data-ietool="glowbrush" class="${imgEdState.tool === 'glowbrush' ? 'ie-active' : ''}" title="Neon glow brush">✨ Glow</button>
          <button type="button" data-ietool="line" class="${imgEdState.tool === 'line' ? 'ie-active' : ''}" title="Straight callout line">╱ Line</button>
          <span style="width:1px;height:18px;background:var(--tl-glass-border);margin:0 2px"></span>
          <button type="button" data-ieadd="text">+ Text</button>
          <button type="button" data-ieadd="badge">+ Badge</button>
          <button type="button" data-ieadd="fpscard">+ FPS Card</button>
          <button type="button" data-ieadd="scrim">+ Scrim</button>
          <button type="button" data-ieadd="arrow">+ Arrow</button>
          <button type="button" data-ieadd="roundrect">+ Box</button>
          <button type="button" data-ieadd="circle">+ Circle</button>
          <button type="button" data-ieadd="star">+ Star</button>
          <span style="width:1px;height:18px;background:var(--tl-glass-border);margin:0 2px"></span>
          <button type="button" data-iez="up" title="Bring forward">↑</button>
          <button type="button" data-iez="down" title="Send backward">↓</button>
          <button type="button" data-ieundo title="Undo (Ctrl+Z)">↶</button>
          <button type="button" data-ieredo title="Redo (Ctrl+Y)">↷</button>
          <button type="button" data-iegrid class="${imgEdState.showGrid ? 'ie-active' : ''}" title="Rule of thirds & center grid">⊞ Grid</button>
          <button type="button" data-ieytsafe class="${imgEdState.showYtSafe ? 'ie-active' : ''}" title="Show YouTube timestamp safe zone">YT Safe</button>
          <button type="button" data-ieclear title="Clear all layers">Clear</button>
          <span id="ieDimBadge" class="small" style="margin-left:auto">${IMG_ED_W} × ${IMG_ED_H}</span>
        </div>

        ${(() => {
          const t = imgEdState.tool;
          const tgt = imgEdGetPixelTarget();
          const st = imgEdState.inpaintStatus;
          const engMap = Object.fromEntries((st?.engines || []).map(x => [x.id, x]));
          const instJob = st?.installJob;
          if (['brush', 'glowbrush', 'line'].includes(t)) {
            return `<div class="ie-brush-bar">
              <strong style="font-size:11.5px;color:var(--accent)">Drawing (${esc(t)})</strong>
              <label style="font-size:11px">Color <input type="color" id="ieBrushCol" value="${imgEdState.brushColor}" style="vertical-align:middle"></label>
              <label style="font-size:11px;display:flex;align-items:center;gap:6px">Size <input type="range" id="ieBrushSize" min="3" max="54" value="${imgEdState.brushSize}" style="width:95px"><span>${imgEdState.brushSize}px</span></label>
              <button type="button" data-ietool="select" style="margin-left:auto;padding:3px 8px;font-size:11px">Done</button>
            </div>`;
          }
          if (t === 'magic') {
            const hasCv = !!engMap.opencv?.available;
            const hasLama = !!engMap.lama?.available;
            return `<div class="ie-brush-bar">
              <strong style="font-size:11.5px;color:#ff6bb5">🪄 Magic Remove</strong>
              <span class="small">Target: <b>${esc(tgt.label)}</b></span>
              <label style="font-size:11px;display:flex;align-items:center;gap:5px">Size <input type="range" id="ieMagicSize" min="10" max="160" value="${imgEdState.magicSize}" style="width:90px"><span>${imgEdState.magicSize}px</span></label>
              <select id="ieInpaintMode" style="padding:3px 6px;font-size:11px;max-width:155px" title="Object removal engine">
                <option value="auto" ${imgEdState.inpaintMode === 'auto' ? 'selected' : ''}>Auto (${esc((st?.active || 'canvas').toUpperCase())})</option>
                ${hasLama ? `<option value="lama" ${imgEdState.inpaintMode === 'lama' ? 'selected' : ''}>LaMa Neural AI</option>` : ''}
                ${hasCv ? `<option value="opencv" ${imgEdState.inpaintMode === 'opencv' ? 'selected' : ''}>OpenCV Telea</option><option value="opencv_ns" ${imgEdState.inpaintMode === 'opencv_ns' ? 'selected' : ''}>OpenCV Navier-Stokes</option>` : ''}
                <option value="canvas" ${imgEdState.inpaintMode === 'canvas' ? 'selected' : ''}>Built-in Patch Fill</option>
              </select>
              ${imgEdState.inpaintBusy ? `<span class="small" style="color:var(--accent)">⏳ Removing…</span>` : ''}
              ${instJob?.running ? `<span class="small" style="color:var(--accent)">⏳ ${esc(instJob.message || 'Installing…')}</span>` : `${!hasCv ? `<button type="button" data-ieinstallinpaint="opencv" style="padding:3px 7px;font-size:10.5px" title="Install lightweight OpenCV C++ inpainting (~35 MB)">+ Install OpenCV</button>` : ''}${!hasLama ? `<button type="button" data-ieinstallinpaint="lama" style="padding:3px 7px;font-size:10.5px" title="Install LaMa Neural AI for photorealistic object removal">+ Install LaMa AI</button>` : ''}`}
              <button type="button" data-ietool="select" style="margin-left:auto;padding:3px 8px;font-size:11px">Done</button>
            </div>`;
          }
          if (t === 'genfill') {
            const hasSdxl = !!(st?.sdxlAvailable || engMap.sdxl?.available);
            const hasMask = !!(imgEdState.genMaskCanvas || imgEdState.selection);
            return `<div class="ie-brush-bar" style="flex-wrap:wrap;gap:6px">
              <strong style="font-size:11.5px;color:#00e5ff">✨ AI Gen Fill</strong>
              <input type="text" id="ieGenPrompt" value="${esc(imgEdState.genPrompt)}" placeholder="Describe what to generate (e.g. neon palm tree, sports car, sunset sky)…" style="flex:1 1 240px;min-width:190px;padding:4px 8px;font-size:11.5px">
              <label style="font-size:11px;display:flex;align-items:center;gap:4px">Brush <input type="range" id="ieGenSize" min="12" max="200" value="${imgEdState.genSize}" style="width:72px"><span>${imgEdState.genSize}px</span></label>
              <label style="font-size:11px;display:flex;align-items:center;gap:4px" title="How strongly to replace original pixels">Str <input type="range" id="ieGenStrength" min="50" max="100" value="${imgEdState.genStrength}" style="width:60px"><span>${imgEdState.genStrength}%</span></label>
              <label style="font-size:11px;display:flex;align-items:center;gap:4px" title="Denoising steps (higher = more detail)">Steps <input type="range" id="ieGenSteps" min="12" max="35" value="${imgEdState.genSteps}" style="width:55px"><span>${imgEdState.genSteps}</span></label>
              <button type="button" data-iegenrun class="btn-primary" style="padding:4px 10px;font-size:11.5px" ${imgEdState.inpaintBusy ? 'disabled' : ''}>${imgEdState.inpaintBusy ? '⏳ Generating…' : '✨ Generate'}</button>
              ${hasMask ? `<button type="button" data-iegenclr style="padding:3px 8px;font-size:11px" title="Clear painted mask">Clear Mask</button>` : ''}
              ${instJob?.running ? `<span class="small" style="color:#00e5ff">⏳ ${esc(instJob.message || 'Installing SDXL…')}</span>` : (!hasSdxl ? `<button type="button" data-ieinstallinpaint="sdxl" style="padding:3px 8px;font-size:11px" title="One-time install of PyTorch CUDA + SDXL Inpainting for your RTX GPU">+ Install SDXL GPU</button>` : `<span class="small" style="color:#bded94">● SDXL GPU Ready</span>`)}
              <button type="button" data-ietool="select" style="margin-left:auto;padding:3px 8px;font-size:11px">Done</button>
            </div>`;
          }
          if (t === 'eraser') {
            return `<div class="ie-brush-bar">
              <strong style="font-size:11.5px;color:#ff8787">⌫ Pixel Eraser</strong>
              <span class="small">Target: <b>${esc(tgt.label)}</b></span>
              <label style="font-size:11px;display:flex;align-items:center;gap:5px">Size <input type="range" id="ieEraserSize" min="6" max="160" value="${imgEdState.eraserSize}" style="width:90px"><span>${imgEdState.eraserSize}px</span></label>
              <label style="font-size:11px;display:flex;align-items:center;gap:5px">Softness <input type="range" id="ieEraserSoft" min="0" max="100" value="${imgEdState.eraserSoftness}" style="width:75px"><span>${imgEdState.eraserSoftness}%</span></label>
              <button type="button" data-ietool="select" style="margin-left:auto;padding:3px 8px;font-size:11px">Done</button>
            </div>`;
          }
          if (t === 'clone') {
            return `<div class="ie-brush-bar">
              <strong style="font-size:11.5px;color:#00f5d4">🎯 Clone Stamp</strong>
              <span class="small">Target: <b>${esc(tgt.label)}</b></span>
              <button type="button" data-ieclonepick class="${imgEdState.clonePicking ? 'ie-active' : ''}" style="padding:3px 8px;font-size:11px">${imgEdState.clonePicking ? 'Click canvas to set source…' : (imgEdState.cloneSrc ? `Source (${Math.round(imgEdState.cloneSrc.x)}, ${Math.round(imgEdState.cloneSrc.y)}) · Re-pick` : 'Pick Source (or Alt+Click)')}</button>
              <label style="font-size:11px;display:flex;align-items:center;gap:5px">Size <input type="range" id="ieCloneSize" min="8" max="160" value="${imgEdState.cloneSize}" style="width:85px"><span>${imgEdState.cloneSize}px</span></label>
              <label style="font-size:11px;display:flex;align-items:center;gap:5px">Soft <input type="range" id="ieCloneSoft" min="0" max="100" value="${imgEdState.cloneSoftness}" style="width:70px"><span>${imgEdState.cloneSoftness}%</span></label>
              <button type="button" data-ietool="select" style="margin-left:auto;padding:3px 8px;font-size:11px">Done</button>
            </div>`;
          }
          if (t === 'boxsel' || t === 'lassosel' || imgEdState.selection) {
            const hasSel = !!imgEdState.selection;
            return `<div class="ie-brush-bar">
              <strong style="font-size:11.5px;color:var(--accent)">${t === 'lassosel' ? '⭮ Lasso Select' : '⬚ Box Select'}</strong>
              <span class="small">Target: <b>${esc(tgt.label)}</b>${imgEdState.selection?.inverted ? ' (Inverted)' : ''}</span>
              ${hasSel ? `
                <button type="button" data-ieseldel style="padding:3px 8px;font-size:11px" title="Erase selection to transparency (Delete)">🗑 Delete</button>
                <button type="button" data-ieselmagic style="padding:3px 8px;font-size:11px" title="Content-aware fill selected area">🪄 Magic Fill</button>
                <button type="button" data-ieselgen style="padding:3px 8px;font-size:11px" title="Replace selected area with AI prompt (SDXL GPU)">✨ AI Gen Fill</button>
                <button type="button" data-ieselcrop style="padding:3px 8px;font-size:11px" title="Crop target to selection bounds">✂ Crop</button>
                <button type="button" data-ieselinv style="padding:3px 8px;font-size:11px" title="Invert selection to delete background">⇄ Invert</button>
                <button type="button" data-ieselclr style="padding:3px 8px;font-size:11px">✕ Clear</button>
              ` : `<span class="small">Drag on the canvas to select a region, then Delete, Magic Fill, AI Gen Fill, or Crop.</span>`}
              <button type="button" data-ietool="select" style="margin-left:auto;padding:3px 8px;font-size:11px">Done</button>
            </div>`;
          }
          return '';
        })()}

        <div class="ie-canvas-stage" id="ieCanvasStage">
          <div class="ie-canvas-wrap" id="ieCanvasWrap" style="aspect-ratio:${IMG_ED_W}/${IMG_ED_H}">
            <canvas id="ieCanvas" width="${IMG_ED_W}" height="${IMG_ED_H}"></canvas>
          </div>
        </div>

        <div class="ie-export-meta">
          <span>Shortcuts: <code>Ctrl+Z/Y</code> Undo/Redo · <code>Del</code> Delete layer/selection · <code>Alt+Click</code> Clone source · <code>Esc</code> Clear selection · <code>Ctrl+V</code> Paste</span>
          <span style="margin-left:auto;display:flex;gap:6px;align-items:center">
            <select id="ieExportFmt" style="padding:3px 6px;font-size:11px">
              <option value="image/png" ${imgEdState.exportFmt === 'image/png' ? 'selected' : ''}>PNG (Lossless)</option>
              <option value="image/jpeg" ${imgEdState.exportFmt === 'image/jpeg' ? 'selected' : ''}>JPEG (&lt;2MB YT)</option>
              <option value="image/webp" ${imgEdState.exportFmt === 'image/webp' ? 'selected' : ''}>WebP</option>
            </select>
            ${imgEdState.exportFmt !== 'image/png' ? `<input type="range" id="ieExportQual" min="50" max="100" value="${imgEdState.exportQuality}" style="width:70px" title="Compression quality"><span>${imgEdState.exportQuality}%</span>` : ''}
          </span>
        </div>
      </div>

      <div class="ie-panel" id="ieProps"></div>
    </div>
  </div>`;

  if (typeof tlApplyGlass === 'function') tlApplyGlass();
  renderImageEditorProps();
  if (imgEdState.bgSrc && !imgEdState.bgImg) imgEdLoadImage(imgEdState.bgSrc, im => { imgEdState.bgImg = im; imgEdDraw(); });
  imgEdState.layers.forEach(l => {
    if (l.type === 'image' && l.src && !l._img) imgEdLoadImage(l.src, im => { l._img = im; imgEdDraw(); });
  });
  imgEdDraw();
  bindImageEditorCanvas();
}

// ---------------------------------------------------------------- Canvas Pointer + Drag/Drop
function bindImageEditorCanvas() {
  const cv = $('#ieCanvas');
  const stage = $('#ieCanvasStage');
  if (stage) {
    stage.ondragover = e => { e.preventDefault(); stage.classList.add('ie-drop-over'); };
    stage.ondragleave = () => stage.classList.remove('ie-drop-over');
    stage.ondrop = e => {
      e.preventDefault(); stage.classList.remove('ie-drop-over');
      const file = [...(e.dataTransfer?.files || [])].find(f => f.type.startsWith('image/'));
      if (!file) return;
      const rd = new FileReader();
      rd.onload = () => imgEdAddLayer({ type: 'image', name: file.name, src: rd.result, x: 400, y: 200, w: 680, h: 440, radius: 0, shadow: true, flipX: false, flipY: false });
      rd.readAsDataURL(file);
      toast(`Dropped "${file.name}" onto canvas.`);
    };
  }
  if (!cv) return;
  cv.style.cursor = imgEdState.tool === 'select' ? 'default' : 'crosshair';

  cv.onpointerleave = () => {
    if (imgEdHoverPt) { imgEdHoverPt = null; imgEdDraw(); }
  };

  cv.onpointerdown = e => {
    const pt = imgEdCanvasPt(e, cv);
    imgEdHoverPt = pt;
    const tool = imgEdState.tool;

    // 1. Magic Remove brush
    if (tool === 'magic') {
      const target = imgEdGetPixelTarget();
      const built = imgEdCreateTargetCanvas(target);
      const maskC = document.createElement('canvas');
      maskC.width = built.canvas.width; maskC.height = built.canvas.height;
      const prevC = document.createElement('canvas');
      prevC.width = IMG_ED_W; prevC.height = IMG_ED_H;
      const mctx = maskC.getContext('2d'), pctx = prevC.getContext('2d');
      const tp = built.mapPt(pt);
      const rT = Math.max(4, (imgEdState.magicSize / 2) * built.scaleAvg);
      mctx.fillStyle = '#ffffff'; mctx.beginPath(); mctx.arc(tp.x, tp.y, rT, 0, Math.PI * 2); mctx.fill();
      pctx.fillStyle = '#ff2e93'; pctx.beginPath(); pctx.arc(pt.x, pt.y, imgEdState.magicSize / 2, 0, Math.PI * 2); pctx.fill();
      imgEdPixelOp = { kind: 'magic', target, built, maskCanvas: maskC, previewCanvas: prevC, lastPt: pt, lastTPt: tp };
      cv.setPointerCapture(e.pointerId);
      imgEdDraw();
      return;
    }

    // 1b. AI Gen Fill multi-stroke mask brush
    if (tool === 'genfill') {
      const target = imgEdGetPixelTarget();
      const built = imgEdCreateTargetCanvas(target);
      const tKey = `${target.kind}:${target.layer?.id || 'bg'}:${built.canvas.width}x${built.canvas.height}`;
      if (!imgEdState.genMaskCanvas || imgEdState.genTargetKey !== tKey) {
        const mc = document.createElement('canvas');
        mc.width = built.canvas.width; mc.height = built.canvas.height;
        const pc = document.createElement('canvas');
        pc.width = IMG_ED_W; pc.height = IMG_ED_H;
        imgEdState.genMaskCanvas = mc;
        imgEdState.genPreviewCanvas = pc;
        imgEdState.genTargetKey = tKey;
      }
      const mctx = imgEdState.genMaskCanvas.getContext('2d');
      const pctx = imgEdState.genPreviewCanvas.getContext('2d');
      const tp = built.mapPt(pt);
      const rT = Math.max(4, (imgEdState.genSize / 2) * built.scaleAvg);
      mctx.fillStyle = '#ffffff'; mctx.beginPath(); mctx.arc(tp.x, tp.y, rT, 0, Math.PI * 2); mctx.fill();
      pctx.fillStyle = '#00e5ff'; pctx.beginPath(); pctx.arc(pt.x, pt.y, imgEdState.genSize / 2, 0, Math.PI * 2); pctx.fill();
      imgEdPixelOp = { kind: 'genfill', target, built, lastPt: pt, lastTPt: tp };
      cv.setPointerCapture(e.pointerId);
      imgEdDraw();
      return;
    }

    // 2. Pixel Eraser
    if (tool === 'eraser') {
      const target = imgEdGetPixelTarget();
      imgEdPushUndo();
      const built = imgEdCreateTargetCanvas(target);
      const tp = built.mapPt(pt);
      const rT = Math.max(3, (imgEdState.eraserSize / 2) * built.scaleAvg);
      imgEdStampErase(built.ctx, tp.x, tp.y, rT, imgEdState.eraserSoftness);
      imgEdCommitTargetCanvas(target, built.canvas);
      imgEdPixelOp = { kind: 'eraser', target, built, lastTPt: tp };
      cv.setPointerCapture(e.pointerId);
      return;
    }

    // 3. Clone Stamp
    if (tool === 'clone') {
      if (e.altKey || imgEdState.clonePicking || !imgEdState.cloneSrc) {
        imgEdState.cloneSrc = { x: pt.x, y: pt.y };
        imgEdState.clonePicking = false;
        renderImageEditorView();
        toast('Clone source set! Drag over the area you want to cover.');
        return;
      }
      const target = imgEdGetPixelTarget();
      imgEdPushUndo();
      const built = imgEdCreateTargetCanvas(target);
      const snap = document.createElement('canvas');
      snap.width = built.canvas.width; snap.height = built.canvas.height;
      snap.getContext('2d').drawImage(built.canvas, 0, 0);
      const srcStart = { ...imgEdState.cloneSrc };
      const dstStart = { ...pt };
      const tpDst = built.mapPt(pt);
      const tpSrc = built.mapPt(srcStart);
      const rT = Math.max(4, (imgEdState.cloneSize / 2) * built.scaleAvg);
      imgEdStampClone(built.ctx, snap, tpSrc.x, tpSrc.y, tpDst.x, tpDst.y, rT, imgEdState.cloneSoftness);
      imgEdCommitTargetCanvas(target, built.canvas);
      imgEdPixelOp = { kind: 'clone', target, built, snap, srcStart, dstStart, lastPt: pt };
      cv.setPointerCapture(e.pointerId);
      return;
    }

    // 4. Box / Lasso Select
    if (tool === 'boxsel') {
      imgEdState.selection = { type: 'box', x: pt.x, y: pt.y, w: 1, h: 1, inverted: false };
      imgEdPixelOp = { kind: 'boxsel', startPt: pt };
      cv.setPointerCapture(e.pointerId);
      imgEdDraw();
      return;
    }
    if (tool === 'lassosel') {
      imgEdState.selection = { type: 'lasso', points: [pt], inverted: false };
      imgEdPixelOp = { kind: 'lassosel' };
      cv.setPointerCapture(e.pointerId);
      imgEdDraw();
      return;
    }

    // 5. Drawing tools (Brush, Glow, Line)
    if (tool !== 'select') {
      imgEdPushUndo();
      const lyr = {
        id: 'lyr_' + (imgEdNextId++),
        type: 'draw',
        name: tool === 'glowbrush' ? 'Glow Stroke' : (tool === 'line' ? 'Line' : 'Brush Stroke'),
        stroke: imgEdState.brushColor,
        strokeWidth: imgEdState.brushSize,
        neon: tool === 'glowbrush',
        points: [pt, { x: pt.x + 1, y: pt.y + 1 }],
        x: pt.x, y: pt.y, w: 20, h: 20,
        opacity: 1, rotation: 0, visible: true, locked: false, blend: 'source-over',
      };
      imgEdState.layers.push(lyr);
      imgEdState.selId = lyr.id;
      imgEdDrawStroke = { layer: lyr, isLine: tool === 'line' };
      cv.setPointerCapture(e.pointerId);
      imgEdDraw();
      return;
    }

    const hit = imgEdHitTest(pt);
    if (!hit) {
      if (imgEdState.selId) { imgEdState.selId = null; renderImageEditorProps(); imgEdDraw(); }
      return;
    }
    imgEdState.selId = hit.layer.id;
    imgEdState.rightTab = 'layer';
    imgEdPushUndo();
    imgEdDrag = {
      id: hit.layer.id, handle: hit.handle,
      startX: pt.x, startY: pt.y,
      origX: hit.layer.x, origY: hit.layer.y, origW: hit.layer.w, origH: hit.layer.h,
      origRot: hit.layer.rotation || 0,
      origPts: hit.layer.points ? hit.layer.points.map(p => ({ ...p })) : null,
    };
    cv.setPointerCapture(e.pointerId);
    renderImageEditorProps();
    imgEdDraw();
  };

  cv.onpointermove = e => {
    const pt = imgEdCanvasPt(e, cv);
    imgEdHoverPt = pt;
    if (imgEdPixelOp) {
      const op = imgEdPixelOp;
      if (op.kind === 'magic') {
        const tp = op.built.mapPt(pt);
        const mctx = op.maskCanvas.getContext('2d'), pctx = op.previewCanvas.getContext('2d');
        mctx.strokeStyle = '#ffffff'; mctx.lineWidth = Math.max(8, imgEdState.magicSize * op.built.scaleAvg); mctx.lineCap = 'round'; mctx.lineJoin = 'round';
        mctx.beginPath(); mctx.moveTo(op.lastTPt.x, op.lastTPt.y); mctx.lineTo(tp.x, tp.y); mctx.stroke();
        pctx.strokeStyle = '#ff2e93'; pctx.lineWidth = imgEdState.magicSize; pctx.lineCap = 'round'; pctx.lineJoin = 'round';
        pctx.beginPath(); pctx.moveTo(op.lastPt.x, op.lastPt.y); pctx.lineTo(pt.x, pt.y); pctx.stroke();
        op.lastPt = pt; op.lastTPt = tp;
        imgEdDraw();
        return;
      }
      if (op.kind === 'genfill' && imgEdState.genMaskCanvas && imgEdState.genPreviewCanvas) {
        const tp = op.built.mapPt(pt);
        const mctx = imgEdState.genMaskCanvas.getContext('2d'), pctx = imgEdState.genPreviewCanvas.getContext('2d');
        mctx.strokeStyle = '#ffffff'; mctx.lineWidth = Math.max(8, imgEdState.genSize * op.built.scaleAvg); mctx.lineCap = 'round'; mctx.lineJoin = 'round';
        mctx.beginPath(); mctx.moveTo(op.lastTPt.x, op.lastTPt.y); mctx.lineTo(tp.x, tp.y); mctx.stroke();
        pctx.strokeStyle = '#00e5ff'; pctx.lineWidth = imgEdState.genSize; pctx.lineCap = 'round'; pctx.lineJoin = 'round';
        pctx.beginPath(); pctx.moveTo(op.lastPt.x, op.lastPt.y); pctx.lineTo(pt.x, pt.y); pctx.stroke();
        op.lastPt = pt; op.lastTPt = tp;
        imgEdDraw();
        return;
      }
      if (op.kind === 'eraser') {
        const tp = op.built.mapPt(pt);
        const rT = Math.max(3, (imgEdState.eraserSize / 2) * op.built.scaleAvg);
        const dist = Math.hypot(tp.x - op.lastTPt.x, tp.y - op.lastTPt.y);
        const steps = Math.max(1, Math.ceil(dist / Math.max(2, rT * 0.25)));
        for (let i = 1; i <= steps; i++) {
          const k = i / steps;
          imgEdStampErase(op.built.ctx, op.lastTPt.x + (tp.x - op.lastTPt.x) * k, op.lastTPt.y + (tp.y - op.lastTPt.y) * k, rT, imgEdState.eraserSoftness);
        }
        op.lastTPt = tp;
        if (op.target.kind === 'layer') op.target.layer._img = op.built.canvas;
        else imgEdState.bgImg = op.built.canvas;
        imgEdDraw();
        return;
      }
      if (op.kind === 'clone') {
        const rT = Math.max(4, (imgEdState.cloneSize / 2) * op.built.scaleAvg);
        const dist = Math.hypot(pt.x - op.lastPt.x, pt.y - op.lastPt.y);
        const steps = Math.max(1, Math.ceil(dist / Math.max(2, imgEdState.cloneSize * 0.14)));
        for (let i = 1; i <= steps; i++) {
          const k = i / steps;
          const cx = op.lastPt.x + (pt.x - op.lastPt.x) * k;
          const cy = op.lastPt.y + (pt.y - op.lastPt.y) * k;
          const sx = op.srcStart.x + (cx - op.dstStart.x);
          const sy = op.srcStart.y + (cy - op.dstStart.y);
          const tpD = op.built.mapPt({ x: cx, y: cy });
          const tpS = op.built.mapPt({ x: sx, y: sy });
          imgEdStampClone(op.built.ctx, op.snap, tpS.x, tpS.y, tpD.x, tpD.y, rT, imgEdState.cloneSoftness);
        }
        op.lastPt = pt;
        if (op.target.kind === 'layer') op.target.layer._img = op.built.canvas;
        else imgEdState.bgImg = op.built.canvas;
        imgEdDraw();
        return;
      }
      if (op.kind === 'boxsel' && imgEdState.selection) {
        imgEdState.selection.x = Math.min(op.startPt.x, pt.x);
        imgEdState.selection.y = Math.min(op.startPt.y, pt.y);
        imgEdState.selection.w = Math.abs(pt.x - op.startPt.x);
        imgEdState.selection.h = Math.abs(pt.y - op.startPt.y);
        imgEdDraw();
        return;
      }
      if (op.kind === 'lassosel' && imgEdState.selection) {
        const pts = imgEdState.selection.points;
        const last = pts[pts.length - 1];
        if (!last || Math.hypot(pt.x - last.x, pt.y - last.y) >= 6) pts.push(pt);
        imgEdDraw();
        return;
      }
    }
    if (imgEdDrawStroke) {
      const l = imgEdDrawStroke.layer;
      if (imgEdDrawStroke.isLine) l.points[1] = pt;
      else l.points.push(pt);
      const xs = l.points.map(p => p.x), ys = l.points.map(p => p.y);
      const pad = Math.max(12, l.strokeWidth);
      l.x = Math.min(...xs) - pad; l.y = Math.min(...ys) - pad;
      l.w = Math.max(24, Math.max(...xs) - Math.min(...xs) + pad * 2);
      l.h = Math.max(24, Math.max(...ys) - Math.min(...ys) + pad * 2);
      imgEdDraw();
      return;
    }
    if (!imgEdDrag) {
      if (['magic', 'genfill', 'eraser', 'clone'].includes(imgEdState.tool)) imgEdDraw();
      return;
    }
    const l = imgEdState.layers.find(x => x.id === imgEdDrag.id);
    if (!l) return;
    const dx = pt.x - imgEdDrag.startX, dy = pt.y - imgEdDrag.startY;
    imgEdSnapLines = { x: false, y: false };

    if (imgEdDrag.handle === 'rotate') {
      const cx = l.x + l.w / 2, cy = l.y + l.h / 2;
      let deg = Math.atan2(pt.y - cy, pt.x - cx) * 180 / Math.PI + 90;
      if (e.shiftKey) deg = Math.round(deg / 15) * 15;
      l.rotation = Math.round(((deg + 180) % 360 + 360) % 360 - 180);
    } else if (imgEdDrag.handle === 'move') {
      let nx = Math.round(imgEdDrag.origX + dx);
      let ny = Math.round(imgEdDrag.origY + dy);
      if (imgEdState.snapCenter && !e.altKey) {
        const cx = nx + l.w / 2, cy = ny + l.h / 2;
        if (Math.abs(cx - IMG_ED_W / 2) <= 18) { nx = Math.round(IMG_ED_W / 2 - l.w / 2); imgEdSnapLines.x = true; }
        if (Math.abs(cy - IMG_ED_H / 2) <= 18) { ny = Math.round(IMG_ED_H / 2 - l.h / 2); imgEdSnapLines.y = true; }
      }
      if (imgEdDrag.origPts) {
        const ddx = nx - imgEdDrag.origX, ddy = ny - imgEdDrag.origY;
        l.points = imgEdDrag.origPts.map(p => ({ x: p.x + ddx, y: p.y + ddy }));
      }
      l.x = nx; l.y = ny;
    } else {
      let nx = imgEdDrag.origX, ny = imgEdDrag.origY, nw = imgEdDrag.origW, nh = imgEdDrag.origH;
      if (imgEdDrag.handle.includes('e')) nw = Math.max(32, imgEdDrag.origW + dx);
      if (imgEdDrag.handle.includes('s')) nh = Math.max(32, imgEdDrag.origH + dy);
      if (imgEdDrag.handle.includes('w')) { nw = Math.max(32, imgEdDrag.origW - dx); nx = imgEdDrag.origX + (imgEdDrag.origW - nw); }
      if (imgEdDrag.handle.includes('n')) { nh = Math.max(32, imgEdDrag.origH - dy); ny = imgEdDrag.origY + (imgEdDrag.origH - nh); }
      if (e.shiftKey && imgEdDrag.origH > 0) {
        const ratio = imgEdDrag.origW / imgEdDrag.origH;
        nh = Math.max(32, Math.round(nw / ratio));
      }
      l.x = Math.round(nx); l.y = Math.round(ny); l.w = Math.round(nw); l.h = Math.round(nh);
    }
    imgEdDraw();
  };

  const endPointer = () => {
    if (imgEdPixelOp) {
      const op = imgEdPixelOp;
      imgEdPixelOp = null;
      if (op.kind === 'magic') {
        imgEdRunMagicRemove(op.target, op.maskCanvas);
      } else if (op.kind === 'genfill') {
        renderImageEditorView();
      } else if (op.kind === 'eraser' || op.kind === 'clone') {
        imgEdCommitTargetCanvas(op.target, op.built.canvas);
      } else if (op.kind === 'boxsel' || op.kind === 'lassosel') {
        if (imgEdState.selection?.type === 'box' && (imgEdState.selection.w < 8 || imgEdState.selection.h < 8)) {
          imgEdState.selection = null;
        } else if (imgEdState.selection?.type === 'lasso' && imgEdState.selection.points.length < 3) {
          imgEdState.selection = null;
        }
        renderImageEditorView();
      }
      imgEdDraw();
      return;
    }
    if (imgEdDrawStroke) { imgEdDrawStroke = null; renderImageEditorProps(); }
    imgEdDrag = null;
    imgEdSnapLines = { x: false, y: false };
    imgEdDraw();
  };
  cv.onpointerup = endPointer;
  cv.onpointercancel = endPointer;
}

// ---------------------------------------------------------------- Event Listeners
document.addEventListener('paste', e => {
  if (page !== 'recordings' || recSubTab !== 'image') return;
  const tag = (document.activeElement?.tagName || '').toLowerCase();
  if (tag === 'input' || tag === 'textarea') return;
  const item = [...(e.clipboardData?.items || [])].find(i => i.type.startsWith('image/'));
  if (!item) return;
  const blob = item.getAsFile();
  if (!blob) return;
  const rd = new FileReader();
  rd.onload = () => imgEdAddLayer({ type: 'image', name: 'Pasted Image', src: rd.result, x: 400, y: 200, w: 680, h: 440, radius: 0, shadow: true, flipX: false, flipY: false });
  rd.readAsDataURL(blob);
  toast('Pasted image from clipboard as new layer.');
});

document.addEventListener('keydown', e => {
  if (page !== 'recordings' || recSubTab !== 'image') return;
  if (document.activeElement?.id === 'ieGenPrompt' && e.key === 'Enter') {
    e.preventDefault();
    imgEdRunGenFill();
    return;
  }
  const tag = (document.activeElement?.tagName || '').toLowerCase();
  if (tag === 'input' || tag === 'textarea' || tag === 'select') return;
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') {
    e.preventDefault();
    if (e.shiftKey) imgEdRedo(); else imgEdUndo();
    return;
  }
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'y') { e.preventDefault(); imgEdRedo(); return; }
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'd') {
    const l = imgEdSelected(); if (!l) return;
    e.preventDefault();
    imgEdAddLayer({ ...l, x: l.x + 36, y: l.y + 36, _sized: true, points: l.points ? l.points.map(p => ({ x: p.x + 36, y: p.y + 36 })) : undefined });
    return;
  }
  if (e.key === 'Escape') {
    if (imgEdState.genMaskCanvas) { imgEdClearGenMask(); renderImageEditorView(); return; }
    if (imgEdState.selection) { imgEdState.selection = null; renderImageEditorView(); return; }
    if (imgEdState.tool !== 'select') { imgEdState.tool = 'select'; renderImageEditorView(); return; }
  }
  if (e.key === 'Delete' || e.key === 'Backspace') {
    if (imgEdState.selection) {
      e.preventDefault();
      imgEdDeleteSelection();
      return;
    }
    const l = imgEdSelected();
    if (!l || l.locked) return;
    e.preventDefault();
    imgEdPushUndo();
    imgEdState.layers = imgEdState.layers.filter(x => x.id !== l.id);
    imgEdState.selId = null;
    renderImageEditorProps(); imgEdDraw();
    return;
  }
  const l = imgEdSelected();
  if (!l || l.locked) return;
  const step = e.shiftKey ? 20 : 2;
  if (['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].includes(e.key)) {
    e.preventDefault();
    const dx = e.key === 'ArrowLeft' ? -step : (e.key === 'ArrowRight' ? step : 0);
    const dy = e.key === 'ArrowUp' ? -step : (e.key === 'ArrowDown' ? step : 0);
    l.x += dx; l.y += dy;
    if (l.points) l.points = l.points.map(p => ({ x: p.x + dx, y: p.y + dy }));
    imgEdDraw();
  }
});

document.addEventListener('click', async e => {
  if (page !== 'recordings' || recSubTab !== 'image') return;
  const b = e.target.closest('button');
  const d = b?.dataset || {};

  if (d.ievis) {
    e.stopPropagation();
    const l = imgEdState.layers.find(x => x.id === d.ievis);
    if (l) { l.visible = l.visible === false ? true : false; renderImageEditorProps(); imgEdDraw(); }
    return;
  }
  if (d.ielock) {
    e.stopPropagation();
    const l = imgEdState.layers.find(x => x.id === d.ielock);
    if (l) { l.locked = !l.locked; renderImageEditorProps(); imgEdDraw(); }
    return;
  }

  const selItem = e.target.closest('[data-iesel]');
  if (selItem && !b) {
    imgEdState.selId = selItem.dataset.iesel;
    renderImageEditorProps(); imgEdDraw();
    return;
  }
  if (!b) return;
  const proj = activeProject();

  if (d.iertab) { imgEdState.rightTab = d.iertab; renderImageEditorProps(); return; }
  if (d.ieltab) { imgEdState.leftTab = d.ieltab; renderImageEditorView(); return; }
  if (d.ietool) {
    imgEdState.tool = d.ietool;
    imgEdState.clonePicking = false;
    if (['magic', 'genfill', 'boxsel', 'lassosel'].includes(d.ietool) && !imgEdState.inpaintStatus) imgEdFetchInpaintStatus();
    renderImageEditorView();
    return;
  }
  if (d.ieclonepick !== undefined) { imgEdState.clonePicking = !imgEdState.clonePicking; renderImageEditorView(); return; }
  if (d.ieinstallinpaint) { imgEdInstallInpaintEngine(d.ieinstallinpaint); return; }
  if (d.iegenrun !== undefined) { imgEdRunGenFill(); return; }
  if (d.iegenclr !== undefined) { imgEdClearGenMask(); renderImageEditorView(); return; }
  if (d.ieseldel !== undefined) { imgEdDeleteSelection(); return; }
  if (d.ieselmagic !== undefined) { imgEdMagicFillSelection(); return; }
  if (d.ieselgen !== undefined) {
    imgEdState.tool = 'genfill';
    if (!imgEdState.inpaintStatus) imgEdFetchInpaintStatus();
    renderImageEditorView();
    setTimeout(() => $('#ieGenPrompt')?.focus(), 20);
    return;
  }
  if (d.ieselcrop !== undefined) { imgEdCropToSelection(); return; }
  if (d.ieselinv !== undefined) { if (imgEdState.selection) { imgEdState.selection.inverted = !imgEdState.selection.inverted; renderImageEditorView(); } return; }
  if (d.ieselclr !== undefined) { imgEdState.selection = null; renderImageEditorView(); return; }
  if (d.iegrid !== undefined) { imgEdState.showGrid = !imgEdState.showGrid; renderImageEditorView(); return; }
  if (d.ieytsafe !== undefined) { imgEdState.showYtSafe = !imgEdState.showYtSafe; renderImageEditorView(); return; }
  if (d.ietpl) { imgEdApplyTemplate(d.ietpl); return; }
  if (d.iesticker) {
    const st = IE_STICKERS.find(x => x.id === d.iesticker);
    if (st) {
      imgEdAddLayer(st.make(Math.round(IMG_ED_W / 2), Math.round(IMG_ED_H / 2)));
      toast(`Added ${st.label} sticker.`);
    }
    return;
  }
  if (d.iesavelayout !== undefined) { imgEdSaveCurrentLayout(); return; }
  if (d.ieloadlayout) { imgEdLoadSavedLayout(d.ieloadlayout); return; }
  if (d.iedellayout) { imgEdDeleteSavedLayout(d.iedellayout); return; }
  if (d.iegrade && IE_COLOR_GRADES[d.iegrade]) {
    imgEdPushUndo();
    imgEdState.bgFilter = { ...IE_COLOR_GRADES[d.iegrade] };
    renderImageEditorProps(); imgEdDraw();
    return;
  }
  if (d.iealign) {
    const l = imgEdSelected(); if (!l || l.locked) return;
    imgEdPushUndo();
    const a = d.iealign;
    if (a === 'left') l.x = 40;
    else if (a === 'right') l.x = IMG_ED_W - l.w - 40;
    else if (a === 'ch') l.x = Math.round((IMG_ED_W - l.w) / 2);
    else if (a === 'top') l.y = 40;
    else if (a === 'bottom') l.y = IMG_ED_H - l.h - 40;
    else if (a === 'cv') l.y = Math.round((IMG_ED_H - l.h) / 2);
    else if (a === 'center') { l.x = Math.round((IMG_ED_W - l.w) / 2); l.y = Math.round((IMG_ED_H - l.h) / 2); }
    else if (a === 'fit') { l.x = 0; l.y = 0; l.w = IMG_ED_W; l.h = IMG_ED_H; }
    imgEdDraw();
    return;
  }
  if (d.iepullbench !== undefined) {
    const l = imgEdSelected(); if (!l || l.type !== 'fpscard') return;
    try {
      const r = await fetch('/api/benchmarks');
      const data = await r.json();
      const latest = (data.runs || [])[0];
      if (!latest) { toast('No CapFrameX captures found yet.'); return; }
      imgEdPushUndo();
      l.title = `${latest.launcher || 'BENCHMARK'} · ${latest.resolution || latest.name}`.slice(0, 32);
      l.avg = String(latest.avg);
      l.p1 = String(latest.p1);
      l.p01 = String(latest.p01);
      renderImageEditorProps(); imgEdDraw();
      toast(`Loaded stats from ${latest.name}.`);
    } catch { toast('Could not load CapFrameX runs.'); }
    return;
  }
  if (d.iecapture !== undefined) {
    const v = $('#ieGrabVideo');
    if (!v || !v.videoWidth) { toast('Play or seek the video clip until a frame loads first.'); return; }
    const off = document.createElement('canvas');
    off.width = v.videoWidth; off.height = v.videoHeight;
    off.getContext('2d').drawImage(v, 0, 0, off.width, off.height);
    imgEdSetBgSrc(off.toDataURL('image/png'));
    toast('Captured video frame as canvas background.');
    return;
  }
  if (d.ieimport !== undefined && proj) {
    const chosen = await pickPath({ kind: 'file', title: 'Choose PNG or image for Project Bin', filter: 'Image files (*.png;*.jpg;*.jpeg;*.webp)|*.png;*.jpg;*.jpeg;*.webp|All files (*.*)|*.*' });
    if (!chosen) return;
    if (await projPost('proj-add-media', { project: proj.id, path: chosen, addToTimeline: false })) {
      renderImageEditorView();
      toast('Imported image into Project Bin.');
    }
    return;
  }
  if (d.ieaddimg && proj) {
    const m = (proj.mediaClips || []).find(x => x.id === d.ieaddimg);
    imgEdAddLayer({ type: 'image', name: m?.name || 'Image', src: '/media/' + d.ieaddimg, x: 620, y: 280, w: 680, h: 440, radius: 0, shadow: true, flipX: false, flipY: false });
    return;
  }
  if (d.iesetbg) {
    imgEdSetBgSrc('/media/' + d.iesetbg);
    toast('Loaded image as canvas background.');
    return;
  }
  if (d.ieadd) {
    const t = d.ieadd;
    const cx = Math.round(IMG_ED_W / 2), cy = Math.round(IMG_ED_H / 2);
    if (t === 'text') imgEdAddLayer({ type: 'text', name: 'Text', text: 'INSANE FPS!', font: 'Impact', fontSize: 132, bold: true, italic: false, align: 'center', fill: '#ffffff', fill2: '#00f5d4', gradFill: false, stroke: '#000000', strokeWidth: 14, shadow: true, x: cx - 500, y: 120, w: 1000, h: 210 });
    else if (t === 'roundrect') imgEdAddLayer({ type: 'roundrect', name: 'Rounded Box', fill: '#12161e', stroke: '#ffffff', strokeWidth: 5, radius: 28, shadow: true, opacity: 0.88, x: 140, y: IMG_ED_H - 300, w: 620, h: 190 });
    else if (t === 'circle') imgEdAddLayer({ type: 'circle', name: 'Circle', fill: 'transparent', stroke: '#ff4757', strokeWidth: 12, shadow: true, x: cx - 190, y: cy - 190, w: 380, h: 380 });
    else if (t === 'star') imgEdAddLayer({ type: 'star', name: 'Starburst', spikes: 10, fill: '#ffb703', stroke: '#ffffff', strokeWidth: 6, shadow: true, x: cx - 170, y: cy - 170, w: 340, h: 340 });
    else if (t === 'arrow') imgEdAddLayer({ type: 'arrow', name: 'Arrow', fill: '#ff4757', stroke: '#ffffff', strokeWidth: 6, shadow: true, x: cx - 180, y: cy - 75, w: 360, h: 150 });
    else if (t === 'badge') imgEdAddLayer({ type: 'badge', name: 'Badge', text: 'RTX 5090', font: 'Segoe UI', fontSize: 56, fill: '#e63946', stroke: '#ffffff', strokeWidth: 5, textColor: '#ffffff', radius: 24, shadow: true, x: 110, y: 85, w: 420, h: 112 });
    else if (t === 'scrim') imgEdAddLayer({ type: 'scrim', name: 'Gradient Scrim', direction: 'bottom', fill: '#000000', opacity: 0.78, x: 0, y: Math.round(IMG_ED_H * 0.5), w: IMG_ED_W, h: Math.round(IMG_ED_H * 0.5) });
    else if (t === 'fpscard') imgEdAddLayer({ type: 'fpscard', name: 'FPS Telemetry', title: 'BENCHMARK · 4K', avg: '124.5', p1: '89.2', p01: '68.0', fill: 'rgba(14,19,26,0.9)', stroke: '#bded94', strokeWidth: 4, textColor: '#ffffff', accentColor: '#bded94', radius: 22, shadow: true, x: 100, y: 90, w: 540, h: 205 });
    return;
  }
  if (d.iez) {
    const idx = imgEdState.layers.findIndex(l => l.id === imgEdState.selId);
    if (idx < 0) return;
    const target = d.iez === 'up' ? idx + 1 : idx - 1;
    if (target < 0 || target >= imgEdState.layers.length) return;
    imgEdPushUndo();
    const [it] = imgEdState.layers.splice(idx, 1);
    imgEdState.layers.splice(target, 0, it);
    renderImageEditorProps(); imgEdDraw();
    return;
  }
  if (d.iedup !== undefined) {
    const l = imgEdSelected(); if (!l) return;
    imgEdAddLayer({ ...l, x: l.x + 36, y: l.y + 36, _sized: true, points: l.points ? l.points.map(p => ({ x: p.x + 36, y: p.y + 36 })) : undefined });
    return;
  }
  if (d.iedel !== undefined) {
    if (!imgEdState.selId) return;
    imgEdPushUndo();
    imgEdState.layers = imgEdState.layers.filter(l => l.id !== imgEdState.selId);
    imgEdState.selId = null;
    renderImageEditorProps(); imgEdDraw();
    return;
  }
  if (d.ieundo !== undefined) { imgEdUndo(); return; }
  if (d.ieredo !== undefined) { imgEdRedo(); return; }
  if (d.ieclear !== undefined) {
    if (!imgEdState.layers.length) return;
    if (!confirm('Clear all layers from the canvas? (Undoable with Ctrl+Z)')) return;
    imgEdPushUndo();
    imgEdState.layers = []; imgEdState.selId = null;
    renderImageEditorProps(); imgEdDraw();
    return;
  }
  if (d.iebgreset !== undefined) {
    imgEdPushUndo();
    imgEdState.bgFilter = { ...IE_COLOR_GRADES.natural };
    imgEdState.bgScale = 100; imgEdState.bgPanX = 0; imgEdState.bgPanY = 0;
    renderImageEditorProps(); imgEdDraw();
    return;
  }
  if (d.ieresetaspect !== undefined) {
    const l = imgEdSelected();
    if (l && l.type === 'image' && l._img && l._img.naturalHeight > 0) {
      l.h = Math.round(l.w * (l._img.naturalHeight / l._img.naturalWidth));
      imgEdDraw();
    }
    return;
  }
  if (d.iecopyclip !== undefined) {
    try {
      const off = document.createElement('canvas');
      off.width = IMG_ED_W; off.height = IMG_ED_H;
      imgEdRenderToContext(off.getContext('2d'), false);
      const blob = await new Promise(res => off.toBlob(res, 'image/png'));
      await navigator.clipboard.write([new ClipboardItem({ 'image/png': blob })]);
      toast('Copied full-res PNG to clipboard!');
    } catch { toast('Clipboard image copy unavailable — use Download or Save instead.'); }
    return;
  }
  if (d.iedownload !== undefined) {
    const mime = imgEdState.exportFmt || 'image/png';
    const ext = mime === 'image/jpeg' ? 'jpg' : (mime === 'image/webp' ? 'webp' : 'png');
    const dataUrl = imgEdExportDataUrl(mime, (imgEdState.exportQuality || 92) / 100);
    const approxKb = Math.round((dataUrl.length * 3 / 4) / 1024);
    const a = document.createElement('a');
    a.href = dataUrl;
    a.download = `${(imgEdState.saveName || 'thumbnail').replace(/[^A-Za-z0-9._-]+/g, '_')}.${ext}`;
    a.click();
    toast(`Downloaded ${a.download} (~${approxKb >= 1024 ? (approxKb / 1024).toFixed(2) + ' MB' : approxKb + ' KB'}).`);
    return;
  }
  if (d.iesave && proj) {
    imgEdState.saving = true;
    const name = ($('#ieSaveName')?.value || imgEdState.saveName || 'thumbnail').trim();
    imgEdState.saveName = name;
    const alsoBin = !!$('#ieAlsoBin')?.checked;
    imgEdState.alsoAddToBin = alsoBin;
    try {
      const dataUrl = imgEdExportDataUrl('image/png');
      const ok = await projPost('proj-save-image', {
        project: proj.id, name, dataUrl, target: d.iesave,
        alsoAddToBin: d.iesave === 'thumbnail' ? alsoBin : false,
      });
      if (ok) toast(d.iesave === 'thumbnail' ? 'Exported thumbnail PNG!' : 'Saved PNG into Project Bin!');
    } finally {
      imgEdState.saving = false;
      renderImageEditorView();
    }
    return;
  }
});

document.addEventListener('change', e => {
  if (page !== 'recordings' || recSubTab !== 'image') return;
  if (e.target.id === 'ieProjSel') { projSelectedId = e.target.value; imgEdState.clipId = null; renderImageEditorView(); return; }
  if (e.target.id === 'iePresetSel') { imgEdSetPreset(e.target.value); return; }
  if (e.target.id === 'ieExportFmt') { imgEdState.exportFmt = e.target.value; renderImageEditorView(); return; }
  if (e.target.id === 'ieInpaintMode') { imgEdState.inpaintMode = e.target.value; return; }
  if (e.target.id === 'ieClipSel') {
    imgEdState.clipId = e.target.value;
    const v = $('#ieGrabVideo');
    if (v) { v.src = '/media/' + imgEdState.clipId; v.load(); }
    return;
  }
  if (e.target.id === 'ieAlsoBin') { imgEdState.alsoAddToBin = e.target.checked; return; }
  if (e.target.matches('[data-iebgmode]')) { imgEdState.bgMode = e.target.value; renderImageEditorProps(); imgEdDraw(); return; }
  const prop = e.target.dataset?.ieprop;
  if (prop) {
    const l = imgEdSelected(); if (!l) return;
    if (e.target.type === 'checkbox') {
      l[prop] = e.target.checked;
      if (['gradFill', 'bgPill', 'chromaEnabled'].includes(prop)) renderImageEditorProps();
    } else {
      l[prop] = e.target.value;
    }
    imgEdDraw();
  }
});

document.addEventListener('input', e => {
  if (page !== 'recordings' || recSubTab !== 'image') return;
  if (e.target.id === 'ieSaveName') { imgEdState.saveName = e.target.value; return; }
  if (e.target.id === 'ieBrushCol') { imgEdState.brushColor = e.target.value; return; }
  if (e.target.id === 'ieBrushSize') {
    imgEdState.brushSize = parseInt(e.target.value, 10) || 14;
    if (e.target.nextElementSibling) e.target.nextElementSibling.textContent = imgEdState.brushSize + 'px';
    return;
  }
  if (e.target.id === 'ieMagicSize') {
    imgEdState.magicSize = parseInt(e.target.value, 10) || 48;
    if (e.target.nextElementSibling) e.target.nextElementSibling.textContent = imgEdState.magicSize + 'px';
    return;
  }
  if (e.target.id === 'ieGenPrompt') { imgEdState.genPrompt = e.target.value; return; }
  if (e.target.id === 'ieGenSize') {
    imgEdState.genSize = parseInt(e.target.value, 10) || 64;
    if (e.target.nextElementSibling) e.target.nextElementSibling.textContent = imgEdState.genSize + 'px';
    return;
  }
  if (e.target.id === 'ieGenStrength') {
    imgEdState.genStrength = parseInt(e.target.value, 10) || 88;
    if (e.target.nextElementSibling) e.target.nextElementSibling.textContent = imgEdState.genStrength + '%';
    return;
  }
  if (e.target.id === 'ieGenSteps') {
    imgEdState.genSteps = parseInt(e.target.value, 10) || 22;
    if (e.target.nextElementSibling) e.target.nextElementSibling.textContent = String(imgEdState.genSteps);
    return;
  }
  if (e.target.id === 'ieEraserSize') {
    imgEdState.eraserSize = parseInt(e.target.value, 10) || 44;
    if (e.target.nextElementSibling) e.target.nextElementSibling.textContent = imgEdState.eraserSize + 'px';
    return;
  }
  if (e.target.id === 'ieEraserSoft') {
    imgEdState.eraserSoftness = parseInt(e.target.value, 10) || 0;
    if (e.target.nextElementSibling) e.target.nextElementSibling.textContent = imgEdState.eraserSoftness + '%';
    return;
  }
  if (e.target.id === 'ieCloneSize') {
    imgEdState.cloneSize = parseInt(e.target.value, 10) || 44;
    if (e.target.nextElementSibling) e.target.nextElementSibling.textContent = imgEdState.cloneSize + 'px';
    return;
  }
  if (e.target.id === 'ieCloneSoft') {
    imgEdState.cloneSoftness = parseInt(e.target.value, 10) || 0;
    if (e.target.nextElementSibling) e.target.nextElementSibling.textContent = imgEdState.cloneSoftness + '%';
    return;
  }
  if (e.target.id === 'ieExportQual') {
    imgEdState.exportQuality = parseInt(e.target.value, 10) || 92;
    if (e.target.nextElementSibling) e.target.nextElementSibling.textContent = imgEdState.exportQuality + '%';
    return;
  }
  if (e.target.matches('[data-iebgcol]')) {
    if (e.target.dataset.iebgcol === '1') imgEdState.bgColor1 = e.target.value;
    else imgEdState.bgColor2 = e.target.value;
    imgEdDraw(); return;
  }
  if (e.target.matches('[data-iebgnum]')) {
    const k = e.target.dataset.iebgnum;
    imgEdState[k] = parseFloat(e.target.value) || 0;
    if (e.target.nextElementSibling) e.target.nextElementSibling.textContent = imgEdState[k] + (k === 'bgGradAngle' ? '°' : '%');
    imgEdDraw(); return;
  }
  if (e.target.matches('[data-iebgf]')) {
    const k = e.target.dataset.iebgf;
    if (k === 'tintColor') { imgEdState.bgFilter.tintColor = e.target.value; imgEdDraw(); return; }
    imgEdState.bgFilter[k] = parseFloat(e.target.value) || 0;
    const suf = k === 'blur' ? 'px' : (k === 'hue' ? '°' : '%');
    if (e.target.nextElementSibling) e.target.nextElementSibling.textContent = imgEdState.bgFilter[k] + suf;
    imgEdDraw(); return;
  }
  if (e.target.matches('[data-ielf]')) {
    const l = imgEdSelected(); if (!l) return;
    if (!l.filter) l.filter = { brightness: 100, contrast: 100, saturate: 100, blur: 0 };
    const k = e.target.dataset.ielf;
    l.filter[k] = parseFloat(e.target.value) || 100;
    if (e.target.nextElementSibling) e.target.nextElementSibling.textContent = l.filter[k] + '%';
    imgEdDraw(); return;
  }
  const prop = e.target.dataset?.ieprop;
  if (prop) {
    const l = imgEdSelected(); if (!l) return;
    if (prop === 'opacity') {
      const v = parseFloat(e.target.value) || 100;
      l.opacity = v / 100;
      if (e.target.nextElementSibling) e.target.nextElementSibling.textContent = Math.round(v) + '%';
    } else if (prop === 'rotation') {
      l.rotation = parseFloat(e.target.value) || 0;
      if (e.target.nextElementSibling) e.target.nextElementSibling.textContent = Math.round(l.rotation) + '°';
    } else if (['fontSize', 'strokeWidth', 'radius', 'letterSpacing', 'glowBlur', 'spikes', 'chromaTol'].includes(prop)) {
      l[prop] = parseFloat(e.target.value) || 0;
      const suf = prop === 'chromaTol' ? '%' : (prop === 'spikes' || prop === 'glowBlur' ? '' : 'px');
      if (e.target.nextElementSibling) e.target.nextElementSibling.textContent = Math.round(l[prop]) + suf;
    } else if (e.target.type !== 'checkbox') {
      l[prop] = e.target.value;
    }
    imgEdDraw();
  }
});
