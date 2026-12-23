/* Projects & Multi-Clip Timeline Editor for ViceHub (backed by projects.py) */
let projData=null,projLoading=false,projSelectedId=null,tlSelItemId=null,tlSelTrack='v1',tlZoom=1,tlShowClipFx=false;
let tlPlay={playing:false,time:0,itemIdx:0,clipId:null,audioId:null,audioItemId:null};
let tlDrag={kind:null,itemIdx:-1,clipId:null};
let tlExportSeen={},tlDockJobs=[];
let tlBurnFps=false,tlPreviewFps=false,tlFpsPos='top-left';
let tlFpsBox=(()=>{try{const s=JSON.parse(localStorage.getItem('vh_fps_box')||'null');if(s&&typeof s.x==='number'&&typeof s.y==='number'&&typeof s.scale==='number')return s}catch(e){}return {x:0.017,y:0.026,scale:1}})();
let tlFpsDrag=null;
function tlSaveFpsBox(){try{localStorage.setItem('vh_fps_box',JSON.stringify(tlFpsBox))}catch(e){}}
let tlLayout=(()=>{try{const s=JSON.parse(localStorage.getItem('vh_tl_layout')||'null');if(s&&typeof s.binPct==='number'&&typeof s.topH==='number')return {binPct:Math.max(18,Math.min(68,s.binPct)),topH:Math.max(260,Math.min(780,s.topH))}}catch(e){}return {binPct:36,topH:440}})();
function tlSaveLayout(){try{localStorage.setItem('vh_tl_layout',JSON.stringify(tlLayout))}catch(e){}}
let tlGlass=(()=>{try{const s=JSON.parse(localStorage.getItem('vh_tl_glass')||'null');if(s&&(s.mode==='grey'||s.mode==='white')&&typeof s.opacity==='number')return {mode:s.mode,opacity:Math.max(5,Math.min(90,s.opacity))}}catch(e){}return {mode:'grey',opacity:36}})();
function tlSaveGlass(){try{localStorage.setItem('vh_tl_glass',JSON.stringify(tlGlass))}catch(e){}}
function tlGlassStyleVars(){
  const a=tlGlass.opacity/100,blur=Math.round(12+(1-a)*14);
  if(tlGlass.mode==='white'){
    return {
      bg:`linear-gradient(135deg,rgba(255,255,255,${Math.min(0.95,a+0.10).toFixed(3)}),rgba(244,246,249,${a.toFixed(3)}))`,
      inner:`rgba(255,255,255,${Math.min(0.84,a*0.85+0.08).toFixed(3)})`,
      border:`rgba(255,255,255,${Math.min(0.78,0.24+a*0.48).toFixed(3)})`,
      shadow:`inset 0 1px 0 rgba(255,255,255,0.52),0 8px 28px rgba(0,0,0,0.22)`,
      blur:`${blur}px`,
      ink:tlGlass.opacity>=40?'dark':'light',
    };
  }
  return {
    bg:`linear-gradient(135deg,rgba(62,64,70,${Math.min(0.95,a+0.08).toFixed(3)}),rgba(32,34,38,${a.toFixed(3)}))`,
    inner:`rgba(20,21,25,${Math.min(0.86,a*0.88+0.14).toFixed(3)})`,
    border:`rgba(255,255,255,${Math.min(0.28,0.10+a*0.14).toFixed(3)})`,
    shadow:`inset 0 1px 0 rgba(255,255,255,0.14),0 10px 30px rgba(0,0,0,0.32)`,
    blur:`${blur}px`,
    ink:'light',
  };
}
function tlApplyGlass(){
  const root=$('#tlRoot');
  if(!root)return;
  const v=tlGlassStyleVars();
  root.dataset.glassMode=tlGlass.mode;
  root.dataset.glassInk=v.ink;
  root.style.setProperty('--tl-glass-bg',v.bg);
  root.style.setProperty('--tl-glass-inner',v.inner);
  root.style.setProperty('--tl-glass-border',v.border);
  root.style.setProperty('--tl-glass-shadow',v.shadow);
  root.style.setProperty('--tl-glass-blur',v.blur);
  document.querySelectorAll('[data-tlglass]').forEach(btn=>btn.classList.toggle('active',btn.dataset.tlglass===tlGlass.mode));
  const pct=$('#tlGlassPct');if(pct)pct.textContent=tlGlass.opacity+'%';
}

const tlCss=document.createElement('style');
tlCss.textContent=`
.rec-subnav{display:flex;gap:8px;align-items:center;margin:0 0 18px;border-bottom:1px solid var(--line);padding-bottom:12px}
.rec-subnav button{padding:9px 16px;font-size:13px;border-radius:9px}
.rec-subnav button.active{background:#293326;color:var(--accent);border-color:#405038;font-weight:650}
.tl-root{--tl-glass-bg:rgba(42,44,49,.42);--tl-glass-inner:rgba(20,21,25,.52);--tl-glass-border:rgba(255,255,255,.15);--tl-glass-shadow:inset 0 1px 0 rgba(255,255,255,.14),0 10px 30px rgba(0,0,0,.32);--tl-glass-blur:18px}
.tl-root .tl-bar,.tl-root .tl-bin-panel,.tl-root .tl-monitor,.tl-root .tl-tools-strip,.tl-root .tl-panel{background:var(--tl-glass-bg);border:1px solid var(--tl-glass-border);box-shadow:var(--tl-glass-shadow);-webkit-backdrop-filter:blur(var(--tl-glass-blur)) saturate(170%);backdrop-filter:blur(var(--tl-glass-blur)) saturate(170%)}
.tl-root[data-glass-ink="dark"]{--text:#15181e;--muted:#3c434e;--line:rgba(20,24,32,.20);color:#15181e}
.tl-root[data-glass-ink="dark"] .small{color:#3c434e}
.tl-root[data-glass-ink="dark"] button:not(.primary):not(.active):not(.tl-track-mute){background:rgba(255,255,255,.56);color:#15181e;border-color:rgba(20,24,32,.20)}
.tl-root[data-glass-ink="dark"] button:not(.primary):not(.active):not(.tl-track-mute):hover{background:rgba(255,255,255,.78)}
.tl-root[data-glass-ink="dark"] input:not([type=checkbox]):not([type=range]),.tl-root[data-glass-ink="dark"] select{background:rgba(255,255,255,.72);color:#15181e;border-color:rgba(20,24,32,.22)}
.tl-root[data-glass-ink="dark"] .tl-timecode,.tl-root[data-glass-ink="dark"] .tl-hud-stat b.acc{color:#215b1c}
.tl-root[data-glass-ink="dark"] .tl-fps-pill{background:rgba(33,91,28,.12);border-color:rgba(33,91,28,.35);color:#1c4d18}
.tl-root[data-glass-ink="dark"] .tl-fps-pill.none{background:rgba(20,24,32,.08);border-color:rgba(20,24,32,.18);color:#4a525e}
.tl-root[data-glass-ink="dark"] .tl-scroll{color:#edf0ed}
.tl-root[data-glass-ink="dark"] .tl-scroll .small{color:#a8b0ba}
.tl-bar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;padding:11px 16px;border-radius:12px;margin-bottom:12px}
.tl-bar select{width:auto;min-width:190px;padding:7px 10px}
.tl-bar input:not([type=range]){width:190px;padding:7px 10px}
.tl-bar button{padding:7px 11px;font-size:13px}
.tl-glass-ctrl{margin-left:auto;display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.tl-glass-seg{display:inline-flex;border:1px solid var(--tl-glass-border);border-radius:8px;overflow:hidden;background:rgba(0,0,0,.16)}
.tl-glass-seg button{border:0;border-radius:0;padding:5px 10px;font-size:12px;background:transparent}
.tl-glass-seg button.active{background:var(--accent);color:var(--accent-ink,#14171c);font-weight:650}
.tl-glass-op{display:inline-flex;align-items:center;gap:7px;font-size:12px;color:var(--muted);margin:0}
.tl-glass-op input[type=range]{width:86px;padding:0;accent-color:var(--accent)}
.tl-glass-op #tlGlassPct{font:11px Consolas,monospace;min-width:30px;text-align:right}
.tl-workspace{display:grid;gap:12px}
.tl-top-split{display:grid;grid-template-columns:minmax(220px,var(--tl-bin-w,36%)) 12px minmax(280px,1fr);gap:0;align-items:stretch;height:var(--tl-top-h,440px)}
.tl-splitter-x{cursor:col-resize;display:flex;align-items:center;justify-content:center;user-select:none;touch-action:none}
.tl-splitter-x::after{content:'';width:4px;height:46px;border-radius:999px;background:rgba(255,255,255,.22);transition:background .15s,height .15s}
.tl-splitter-x:hover::after,.tl-splitter-x.active::after{background:var(--accent);height:72px}
.tl-splitter-y{height:14px;margin:-7px 0;cursor:row-resize;display:flex;align-items:center;justify-content:center;user-select:none;touch-action:none}
.tl-splitter-y::after{content:'';width:60px;height:4px;border-radius:999px;background:rgba(255,255,255,.22);transition:background .15s,width .15s}
.tl-splitter-y:hover::after,.tl-splitter-y.active::after{background:var(--accent);width:96px}
.tl-bin-panel{border-radius:12px;padding:12px 14px;display:flex;flex-direction:column;min-height:0;min-width:0;overflow:hidden;gap:10px}
.tl-bin-head{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;flex-shrink:0}
.tl-bin-head h3{margin:0;font-size:15px}
.tl-bin-import{display:flex;gap:6px;align-items:center;flex-shrink:0}
.tl-bin-import select{flex:1;min-width:0;padding:6px 8px;font-size:12px}
.tl-bin-import button{padding:6px 10px;font-size:12px;white-space:nowrap}
.tl-bin-scroll{flex:1;min-height:0;overflow-y:auto;display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:8px;align-content:start;padding-right:4px}
.tl-bin-subhead{grid-column:1 / -1;display:flex;justify-content:space-between;align-items:center;padding-top:6px;margin-top:4px;border-top:1px solid var(--tl-glass-border);font-size:12px;font-weight:650;color:var(--muted)}
.tl-monitor{border-radius:12px;padding:12px 14px;display:flex;flex-direction:column;min-height:0;min-width:0;gap:10px}
.tl-video-wrap{position:relative;flex:1;min-height:0;background:rgba(8,9,11,.88);border-radius:9px;overflow:hidden;display:flex;justify-content:center;align-items:center;container-type:size}
.tl-video-stage{position:relative;display:inline-flex;align-items:center;justify-content:center;max-width:100%;max-height:100%;line-height:0;user-select:none}
.tl-video-wrap video{width:auto;height:auto;max-width:100cqw;max-height:100cqh;background:#000;display:block;transition:opacity .08s linear}
.tl-video-empty{color:#a8b0ba;font-size:13px;padding:40px 20px;text-align:center}
.tl-fps-overlay{position:absolute;z-index:5;font-family:'Segoe UI',system-ui,sans-serif;color:#fff;background:transparent;border:1px dashed transparent;border-radius:6px;line-height:1;cursor:grab;user-select:none;touch-action:none;padding:2px 4px;box-sizing:border-box;transition:border-color .15s,background .15s;will-change:transform}
.tl-fps-overlay:hover,.tl-fps-overlay.active{border-color:rgba(189,237,148,0.65);background:rgba(10,14,19,0.28)}
.tl-fps-overlay.active{cursor:grabbing}
.tl-fps-readout{display:flex;align-items:baseline;justify-content:center;gap:0.32em;width:80.5%;text-shadow:0 2px 6px rgba(0,0,0,.92),0 0 2px rgba(0,0,0,.85);margin-bottom:4%;white-space:nowrap}
.tl-fps-main{display:inline-flex;align-items:baseline;gap:0.18em}
.tl-fps-val{font-weight:800;letter-spacing:-0.02em;color:#fff;font-variant-numeric:tabular-nums}
.tl-fps-unit{font-size:0.38em;font-weight:600;color:#b8c0c8;letter-spacing:0.03em}
.tl-fps-fg{display:inline-flex;align-items:center;gap:0.16em;font-size:0.54em;font-weight:700;color:#949fa9;font-variant-numeric:tabular-nums}
.tl-fps-fg[hidden]{display:none}
.tl-fg-badge{display:inline-flex;align-items:center;justify-content:center;font-size:0.56em;font-weight:800;letter-spacing:0.06em;color:#c2ccd6;background:rgba(148,159,169,0.18);border:1px solid rgba(176,188,200,0.55);border-radius:3px;padding:0.12em 0.28em;line-height:1;text-shadow:none}
.tl-fps-graph-row{position:relative;display:flex;align-items:center;width:100%}
.tl-fps-graph-row canvas{width:80.5%;height:100%;display:block}
.tl-fps-ref{position:absolute;right:0;top:26%;transform:translateY(-50%);font-weight:700;color:#e86f4c;white-space:nowrap;text-shadow:0 1px 4px rgba(0,0,0,.95);letter-spacing:0.01em}
.tl-fps-resize{position:absolute;right:-5px;bottom:-5px;width:12px;height:12px;border-radius:3px;background:#bded94;border:2px solid #12161b;cursor:nwse-resize;box-shadow:0 1px 4px rgba(0,0,0,.6);opacity:0;transition:opacity .15s}
.tl-fps-overlay:hover .tl-fps-resize,.tl-fps-overlay.active .tl-fps-resize{opacity:1}
.tl-hud{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:8px;padding:8px 12px;border:1px solid var(--tl-glass-border);border-radius:9px;background:var(--tl-glass-inner);flex-shrink:0}
.tl-hud-stat b{display:block;font-size:15px;color:var(--text)}
.tl-hud-stat b.acc{color:var(--accent)}
.tl-hud-stat span{font-size:10px;color:var(--muted);display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tl-transport{display:flex;gap:6px;align-items:center;flex-wrap:wrap;flex-shrink:0}
.tl-transport button{padding:6px 10px;font-size:12px}
.tl-transport button.active{background:#293326;color:var(--accent);border-color:#405038;font-weight:650}
.tl-timecode{font:12px Consolas,monospace;color:var(--accent);margin-left:auto}
.tl-tools-strip{border-radius:12px;padding:10px 14px;display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.tl-tools-group{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.tl-tools-sep{width:1px;height:22px;background:var(--line);flex-shrink:0}
.tl-tools-strip button{padding:6px 10px;font-size:12px}
.tl-tools-strip button.active{background:#293326;color:var(--accent);border-color:#405038;font-weight:650}
.tl-tools-strip select{width:auto;padding:6px 8px;font-size:12px}
.tl-tools-strip input[type=text],.tl-tools-strip input:not([type]){width:180px;padding:6px 9px;font-size:12px}
.tl-tools-strip label.check{margin:0;font-size:12px;color:var(--text);gap:6px}
@media(max-width:1060px){
  .tl-top-split{grid-template-columns:1fr !important;height:auto !important;gap:12px}
  .tl-splitter-x,.tl-splitter-y{display:none}
  .tl-bin-panel{max-height:320px}
  .tl-video-wrap{min-height:240px;height:320px}
  .tl-hud{grid-template-columns:repeat(3,minmax(0,1fr))}
  .tl-tools-sep{display:none}
}
#tlExportDock{position:fixed;right:20px;bottom:20px;z-index:55;width:340px;max-width:calc(100vw - 40px);display:flex;flex-direction:column;gap:8px;pointer-events:none}
.tl-dock-card{pointer-events:auto;background:rgba(19,24,31,.93);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);border:1px solid var(--line);border-radius:12px;padding:12px 14px;box-shadow:0 10px 28px rgba(0,0,0,.5);display:grid;gap:8px}
.tl-dock-card.ok{border-color:#405038}
.tl-dock-card.err{border-color:#7a3b3b}
.tl-dock-top{display:flex;justify-content:space-between;align-items:center;gap:8px}
.tl-dock-title{font-size:13px;font-weight:650;color:var(--text);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tl-dock-pct{font:12px Consolas,monospace;color:var(--accent);flex-shrink:0}
.tl-dock-sub{font-size:11px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tl-dock-bar{height:6px;border-radius:999px;background:#252d36;overflow:hidden}
.tl-dock-bar>div{height:100%;background:linear-gradient(90deg,#8ac964,#bded94);border-radius:999px;transition:width .25s ease}
.tl-dock-actions{display:flex;gap:6px;justify-content:flex-end;align-items:center}
.tl-dock-actions button{padding:4px 9px;font-size:11px;border-radius:6px}
body.has-export-dock #toast{bottom:auto;top:24px;z-index:70}
.tl-panel{border-radius:12px;padding:14px 16px}
.tl-head{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:12px}
.tl-head h3{margin:0;font-size:16px}
.tl-head-tools{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.tl-head-tools button{padding:6px 10px;font-size:12px}
.tl-zoom{display:flex;align-items:center;gap:8px;font-size:12px;color:var(--muted)}
.tl-zoom input{width:110px;padding:0;accent-color:var(--accent)}
.tl-scroll{overflow-x:auto;border:1px solid var(--tl-glass-border);border-radius:9px;background:rgba(16,17,20,.82);position:relative;padding-bottom:6px}
.tl-canvas{position:relative;min-width:100%}
.tl-ruler{flex:1;height:24px;border-bottom:1px solid rgba(255,255,255,.10);position:relative;cursor:pointer;user-select:none;background:rgba(28,29,33,.90);overflow:hidden}
.tl-tick{position:absolute;top:0;bottom:0;border-left:1px solid rgba(255,255,255,.14);font:10px Consolas,monospace;color:#a8b0ba;padding:3px 4px;pointer-events:none;white-space:nowrap}
.tl-track-row{display:flex;align-items:stretch;border-bottom:1px solid rgba(255,255,255,.08);min-height:66px;position:relative}
.tl-track-row.audio-row{min-height:54px;background:rgba(18,19,22,.65)}
.tl-track-row.fps-row{min-height:62px;border-bottom:0;background:rgba(13,14,17,.75)}
.tl-track-label{width:76px;flex:0 0 76px;border-right:1px solid rgba(255,255,255,.10);padding:6px;font-size:11px;color:#b2b8c0;display:flex;flex-direction:column;justify-content:center;align-items:center;gap:2px;background:rgba(28,29,33,.94);position:sticky;left:0;z-index:3}
.tl-track-mute{padding:2px 6px;font-size:11px;border-radius:5px;border:1px solid rgba(255,255,255,.15);background:rgba(42,44,50,.9);color:#b2b8c0}
.tl-track-mute.muted{color:#ff8f8f;border-color:#7a3b3b;background:#2b191b}
.tl-track-lane{position:relative;flex:1;min-height:66px;display:block;padding:6px 0}
.tl-track-lane.audio-lane{min-height:54px;display:block;padding:6px 0}
.tl-track-lane.drag-over{background:#1b281c}
.tl-block{position:absolute;top:6px;height:54px;box-sizing:border-box;border:1px solid #405038;border-radius:7px;background:linear-gradient(180deg,#233022,#1a241b);padding:6px 8px;overflow:hidden;cursor:grab;user-select:none;display:flex;flex-direction:column;justify-content:space-between;min-width:6px;transition:border-color .12s}
.tl-block:hover{border-color:var(--accent)}
.tl-block.sel{border-color:var(--accent);box-shadow:0 0 0 1px var(--accent);background:linear-gradient(180deg,#2c3d2a,#1f2c20)}
.tl-block.dragging{opacity:.45}
.tl-block-title{font-size:12px;font-weight:650;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tl-block-sub{font-size:10px;color:#b8d4a7;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tl-trans-tag{display:inline-block;font-size:9px;padding:1px 5px;border-radius:4px;background:#192836;border:1px solid #3c658a;color:#9cd1ff;margin-right:4px;vertical-align:middle}
.tl-ablock{position:absolute;top:6px;height:40px;box-sizing:border-box;border:1px solid #375772;border-radius:7px;background:linear-gradient(180deg,#1d3144,#152331);padding:4px 8px;overflow:hidden;cursor:pointer;user-select:none;display:flex;flex-direction:column;justify-content:center;min-width:6px}
.tl-ablock:hover{border-color:#7bc3ff}
.tl-ablock.sel{border-color:#7bc3ff;box-shadow:0 0 0 1px #7bc3ff;background:linear-gradient(180deg,#244059,#1a2e41)}
.tl-ablock.muted{opacity:.45}
.tl-ablock-title{font-size:11px;font-weight:650;color:#d6ecff;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tl-ablock-sub{font-size:10px;color:#8cb8dc;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tl-fps-lane{position:relative;flex:1;height:60px;cursor:pointer;overflow:hidden}
.tl-fps-lane svg{width:100%;height:100%;display:block}
.tl-fps-label{position:absolute;left:6px;font:10px Consolas,monospace;color:#9ca9ad;pointer-events:none;z-index:1}
.tl-playhead-wrap{position:absolute;top:0;bottom:0;left:76px;right:0;pointer-events:none;z-index:4}
.tl-playhead{position:absolute;top:0;bottom:0;width:2px;margin-left:-1px;background:#ff6b6b;pointer-events:none}
.tl-playhead:before{content:'';position:absolute;top:0;left:-5px;border-left:6px solid transparent;border-right:6px solid transparent;border-top:8px solid #ff6b6b}
.tl-inspector{margin-top:12px;padding:12px 14px;border:1px solid var(--tl-glass-border);border-radius:9px;background:var(--tl-glass-inner);display:grid;gap:10px}
.tl-inspector-row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.tl-inspector-row input,.tl-inspector-row select{width:auto;min-width:85px;padding:6px 8px}
.tl-inspector-row button{padding:6px 10px;font-size:12px}
.tl-bin-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:10px}
.tl-clip-card{border:1px solid var(--tl-glass-border);border-radius:10px;background:var(--tl-glass-inner);padding:12px 14px;display:flex;flex-direction:column;gap:8px;cursor:grab}
.tl-clip-card:hover{border-color:#4b5d47}
.tl-clip-head{display:flex;justify-content:space-between;align-items:flex-start;gap:8px}
.tl-clip-name{font-weight:650;font-size:13px;word-break:break-word}
.tl-fps-pill{display:inline-block;font-size:11px;padding:3px 7px;border-radius:5px;background:#1d281b;border:1px solid #405038;color:var(--accent);white-space:nowrap}
.tl-fps-pill.none{background:#1b1f26;border-color:var(--line);color:var(--muted)}
.tl-clip-actions{display:flex;gap:6px;flex-wrap:wrap}
.tl-clip-actions button{padding:5px 9px;font-size:12px}
.tl-export-row{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:10px;padding-top:10px;border-top:1px solid var(--line)}
.tl-export-row input[type=text],.tl-export-row input:not([type]){width:220px;padding:7px 10px}
.tl-export-row select{width:auto;padding:7px 9px;font-size:13px}
.tl-export-row button{padding:7px 12px;font-size:13px}
.tl-export-row label.check{margin:0;font-size:13px;color:var(--text)}
.tl-quick-proj{margin-top:8px;padding:9px 11px;border:1px solid #405038;border-radius:8px;background:#141b16;display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.tl-quick-proj select,.tl-quick-proj input{width:auto;min-width:170px;padding:6px 9px;font-size:13px}
.tl-quick-proj button{padding:6px 10px;font-size:12px}
.rec-exp-tag{display:inline-block;font-size:9px;font-weight:800;letter-spacing:.06em;padding:2px 6px;border-radius:999px;background:rgba(255,168,76,.18);border:1px solid rgba(255,168,76,.5);color:#ffc478;margin-left:5px;vertical-align:middle}
.tl-media-thumb{width:100%;height:72px;object-fit:contain;border-radius:6px;background:repeating-conic-gradient(#26282e 0% 25%,#1b1d22 0% 50%) 50% / 12px 12px;border:1px solid rgba(255,255,255,.1)}
.tl-track-row.ov-row{min-height:48px;background:rgba(24,20,30,.68)}
.tl-track-lane.ov-lane{min-height:48px;display:block;padding:6px 0}
.tl-ovblock{position:absolute;top:6px;height:36px;box-sizing:border-box;border:1px solid #8a5cc2;border-radius:7px;background:linear-gradient(180deg,#3d2959,#2b1d3f);padding:3px 10px;overflow:hidden;cursor:grab;user-select:none;display:flex;flex-direction:column;justify-content:center;min-width:14px;touch-action:none}
.tl-ovblock:hover{border-color:#c9a6ff}
.tl-ovblock.sel{border-color:#d8bfff;box-shadow:0 0 0 1px #d8bfff;background:linear-gradient(180deg,#4d3470,#35244d)}
.tl-ovblock.pinned{border-color:#f5c16c;box-shadow:inset 0 0 0 1px rgba(245,193,108,.45);cursor:default}
.tl-ovblock.pinned.sel{border-color:#ffd78a;box-shadow:0 0 0 1px #ffd78a,inset 0 0 0 1px rgba(255,215,138,.45)}
.tl-ovblock.hidden-item{opacity:.42}
.tl-ovblock-top{display:flex;align-items:center;justify-content:space-between;gap:4px;min-width:0}
.tl-ovblock-title{font-size:11px;font-weight:650;color:#efe4ff;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;pointer-events:none}
.tl-ovblock-sub{font-size:9px;color:#c3a9e8;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;pointer-events:none}
.tl-ov-pin-btn{position:relative;z-index:3;padding:0 4px!important;font-size:10px!important;line-height:1.35;border-radius:4px!important;background:rgba(18,14,24,.55)!important;border:1px solid rgba(255,255,255,.22)!important;color:#d6c7ee!important;cursor:pointer;flex-shrink:0}
.tl-ov-pin-btn:hover{border-color:#ffd78a!important;color:#fff!important}
.tl-ov-pin-btn.pinned{background:rgba(245,193,108,.24)!important;border-color:#f5c16c!important;color:#ffe0a3!important}
.tl-ov-handle{position:absolute;top:0;bottom:0;width:8px;cursor:ew-resize;z-index:2;background:transparent}
.tl-ov-handle.left{left:0;border-radius:6px 0 0 6px}
.tl-ov-handle.right{right:0;border-radius:0 6px 6px 0}
.tl-ov-handle:hover,.tl-ovblock.sel .tl-ov-handle{background:rgba(216,191,255,.32)}
.tl-track-lane.ov-lane.drag-over{background:rgba(164,114,245,.18);outline:1px dashed #c9a6ff;outline-offset:-2px}
.tl-track-lane.audio-lane.drag-over{background:rgba(92,190,224,.16);outline:1px dashed #8ad9f5;outline-offset:-2px}
.tl-drop-line{position:absolute;top:2px;bottom:2px;width:3px;margin-left:-1px;background:#bded94;box-shadow:0 0 10px rgba(189,237,148,.95);border-radius:2px;pointer-events:none;z-index:9}
.tl-drop-line.ov{background:#d8bfff;box-shadow:0 0 10px rgba(216,191,255,.95)}
.tl-drop-line.audio{background:#8ad9f5;box-shadow:0 0 10px rgba(138,217,245,.95)}
.tl-drop-tag{position:absolute;top:2px;left:6px;padding:1px 6px;border-radius:4px;font:600 10px 'Segoe UI',sans-serif;white-space:nowrap;background:rgba(15,19,24,.92);color:#edf2ed;border:1px solid rgba(255,255,255,.22);pointer-events:none}
.tl-stage-overlays{position:absolute;inset:0;pointer-events:none;overflow:hidden;z-index:4}
.tl-stage-ov{position:absolute;pointer-events:auto;cursor:grab;user-select:none;touch-action:none;border:1px dashed transparent;border-radius:4px;transform-origin:center center;will-change:transform,opacity}
.tl-stage-ov:hover,.tl-stage-ov.sel{border-color:rgba(216,191,255,.85)}
.tl-stage-ov img{display:block;width:100%;height:auto;pointer-events:none}
.tl-stage-ov-resize{position:absolute;right:-5px;bottom:-5px;width:12px;height:12px;border-radius:3px;background:#d8bfff;border:2px solid #16131c;cursor:nwse-resize;opacity:0;transition:opacity .12s}
.tl-stage-ov:hover .tl-stage-ov-resize,.tl-stage-ov.sel .tl-stage-ov-resize{opacity:1}
.tl-block-top{position:relative;z-index:2;display:flex;align-items:center;justify-content:space-between;gap:6px;min-width:0}
.tl-block-title,.tl-block-sub{position:relative;z-index:2;text-shadow:0 1px 3px rgba(0,0,0,.92)}
.tl-block-strip{position:absolute;inset:0;z-index:0;background-size:auto 100%;background-repeat:repeat-x;background-position:left center;opacity:.52;pointer-events:none;transition:opacity .2s ease}
.tl-block-strip:after{content:'';position:absolute;inset:0;background:linear-gradient(180deg,rgba(12,16,13,.76) 0%,rgba(12,16,13,.38) 48%,rgba(12,16,13,.82) 100%)}
.tl-block:hover .tl-block-strip{opacity:.76}
.tl-block.sel .tl-block-strip{opacity:.72}
.tl-bin-thumb{position:relative;aspect-ratio:16/9;border-radius:7px;overflow:hidden;background:linear-gradient(135deg,#171c24,#0d1016);border:1px solid rgba(255,255,255,.10);display:flex;align-items:center;justify-content:center;user-select:none}
.tl-bin-thumb img{width:100%;height:100%;object-fit:cover;display:block;pointer-events:none;transition:transform .25s ease}
.tl-clip-card:hover .tl-bin-thumb img{transform:scale(1.03)}
.tl-bin-thumb-ph{position:absolute;font-size:20px;opacity:.22;pointer-events:none}
.tl-bin-thumb-dur{position:absolute;right:5px;bottom:5px;z-index:3;padding:1px 5px;border-radius:4px;background:rgba(8,10,14,.84);color:#f3f6f8;font:600 10px Consolas,monospace;pointer-events:none}
.strip-preview{position:absolute;inset:0;z-index:2;background-size:1600% 100%;background-repeat:no-repeat;background-position:0% 0%;opacity:0;transition:opacity .12s ease;pointer-events:none}
.scrubbing .strip-preview{opacity:1}
.strip-cursor{position:absolute;top:0;bottom:0;width:2px;margin-left:-1px;z-index:4;background:rgba(189,237,148,.92);box-shadow:0 0 6px rgba(189,237,148,.85);opacity:0;pointer-events:none;transition:opacity .12s ease}
.scrubbing .strip-cursor{opacity:1}
.strip-time{position:absolute;bottom:8px;left:50%;transform:translateX(-50%);z-index:5;padding:1px 6px;border-radius:4px;background:rgba(8,10,14,.9);border:1px solid rgba(189,237,148,.45);color:#e9fad8;font:600 10px Consolas,monospace;white-space:nowrap;opacity:0;pointer-events:none;transition:opacity .12s ease}
.scrubbing .strip-time.show{opacity:1}
.strip-bar{position:absolute;left:0;right:0;bottom:0;height:3px;z-index:4;background:rgba(0,0,0,.5);opacity:0;transition:opacity .12s ease;pointer-events:none}
.scrubbing .strip-bar{opacity:1}
.strip-bar>span{display:block;height:100%;width:0%;background:var(--accent,#bded94);box-shadow:0 0 8px rgba(189,237,148,.75)}
.tl-hover-scrub{position:absolute;top:0;bottom:0;width:2px;margin-left:-1px;background:rgba(123,216,255,.95);box-shadow:0 0 8px rgba(123,216,255,.85);pointer-events:none;z-index:6;display:none}
.tl-hover-scrub-tag{position:absolute;top:-20px;left:50%;transform:translateX(-50%);padding:1px 6px;border-radius:4px;background:rgba(11,16,22,.94);border:1px solid rgba(123,216,255,.55);color:#d8f4ff;font:600 10px Consolas,monospace;white-space:nowrap;pointer-events:none}
.tl-fx-btn{padding:1px 6px!important;font-size:10px!important;line-height:1.4;border-radius:4px!important;background:rgba(15,20,16,.78)!important;border:1px solid rgba(189,237,148,.38)!important;color:#d6f2be!important;white-space:nowrap;flex-shrink:0}
.tl-fx-btn:hover,.tl-fx-btn.has-fx{background:rgba(189,237,148,.24)!important;border-color:var(--accent)!important;color:#fff!important}
.tl-fx-drawer{padding:10px 12px;border-radius:8px;border:1px solid var(--tl-glass-border);background:rgba(0,0,0,.22);display:grid;gap:9px}
.tl-fx-slider-row{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.tl-fx-slider-row input[type=range]{width:140px;padding:0;accent-color:var(--accent)}
.tl-fx-val{font:11px Consolas,monospace;min-width:42px;color:var(--accent)}
`;
document.head.append(tlCss);

const TL_TRANS_LABELS={none:'Cut',fade:'Crossfade',fadeblack:'Dip to black',wipeleft:'Wipe left',wiperight:'Wipe right'};
const TL_OV_ANIMS={none:'Cut (None)',fade:'Fade','slide-left':'Slide Left','slide-right':'Slide Right','slide-up':'Slide Up','slide-down':'Slide Down',pop:'Pop / Zoom'};

async function loadProjects(silent=false){
  if(projLoading)return;
  projLoading=true;
  try{
    const r=await fetch('/api/projects');
    const d=await r.json();
    if(!r.ok)throw Error(d.error);
    projData=d;
    if(!projSelectedId){try{projSelectedId=localStorage.getItem('vh_last_project')}catch{}}
    if(!projSelectedId||!d.projects.some(p=>p.id===projSelectedId)){
      projSelectedId=d.projects[0]?.id||null;
    }
  }catch(e){
    if(!silent)toast(e.message);
  }finally{
    projLoading=false;
    if(page==='recordings'){
      updateRecSubnavCount();
      if(typeof recSubTab!=='undefined'&&recSubTab==='projects')renderProjectsView();
      else if(typeof recSubTab!=='undefined'&&recSubTab==='image'&&typeof renderImageEditorView==='function')renderImageEditorView();
      else if(typeof recEdit!=='undefined'&&recEdit)renderRecList();
    }
  }
}

async function projPost(action,args={}){
  try{
    const r=await fetch('/api/'+action,{method:'POST',headers:{'Content-Type':'application/json','X-Hub-Token':state.token},body:JSON.stringify(args)});
    const d=await r.json();
    if(!r.ok)throw Error(d.error);
    projData=d;
    if(d.exportJobs)tlExportJobsTick(d.exportJobs);
    if(d.createdId&&['proj-create','proj-rename'].includes(action))projSelectedId=d.createdId;
    else if(!projSelectedId||!d.projects.some(p=>p.id===projSelectedId))projSelectedId=d.projects[0]?.id||null;
    if(page==='recordings'){
      updateRecSubnavCount();
      if(typeof recSubTab!=='undefined'&&recSubTab==='projects')renderProjectsView();
      else if(typeof recSubTab!=='undefined'&&recSubTab==='image'&&typeof renderImageEditorView==='function')renderImageEditorView();
    }
    return d.createdId||true;
  }catch(e){
    toast(e.message);
    return false;
  }
}

function updateRecSubnavCount(){
  const b=document.querySelector('[data-recsubtab="projects"]');
  if(b&&projData)b.textContent=`▤ Projects & Timeline (${projData.projects.length})`;
}

function activeProject(){
  if(!projData)return null;
  return projData.projects.find(p=>p.id===projSelectedId)||projData.projects[0]||null;
}

function tlTrack(proj,type){
  const defId=type==='audio'?'a1':type==='overlay'?'ov1':'v1';
  const defName=type==='audio'?'Audio 1':type==='overlay'?'Media 1':'Video 1';
  return proj?.timeline?.tracks?.find(t=>t.type===type)||{id:defId,type,name:defName,muted:false,volume:1,items:[]};
}
function tlClipById(proj,clipId){return proj.clips.find(c=>c.id===clipId)||null}
function tlAudioById(proj,audioId){return (proj.audioClips||[]).find(a=>a.id===audioId)||null}
function tlMediaById(proj,mediaId){return (proj.mediaClips||[]).find(m=>m.id===mediaId)||null}
function tlItems(proj){return tlTrack(proj,'video').items||[]}
function tlAudioItems(proj){return tlTrack(proj,'audio').items||[]}
function tlOvItems(proj){return tlTrack(proj,'overlay').items||[]}
function tlTotalDur(proj){
  const vEnd=tlItems(proj).reduce((m,it)=>Math.max(m,(it.offset||0)+(it.duration||0)),0);
  const aEnd=tlAudioItems(proj).reduce((m,it)=>Math.max(m,(it.offset||0)+(it.duration||0)),0);
  const oEnd=tlOvItems(proj).reduce((m,it)=>Math.max(m,(it.offset||0)+(it.duration||0)),0);
  return Math.max(vEnd,aEnd,oEnd,proj?.timeline?.duration||0);
}

function tlItemAtTime(proj,t){
  const items=tlItems(proj);
  for(let i=items.length-1;i>=0;i--){
    const it=items[i];
    if(t>=it.offset&&t<it.offset+it.duration)return {idx:i,item:it,local:it.in+(t-it.offset)};
  }
  if(items.length){
    const last=items[items.length-1];
    return {idx:items.length-1,item:last,local:last.out};
  }
  return null;
}

function tlAudioAtTime(proj,t){
  const tr=tlTrack(proj,'audio');
  if(tr.muted)return null;
  for(const it of tr.items||[]){
    if(it.muted)continue;
    if(t>=it.offset&&t<it.offset+it.duration)return {item:it,local:it.in+(t-it.offset),volume:Math.min(1,Math.max(0,(tr.volume??1)*(it.volume??1)))};
  }
  return null;
}

function tlFpsAtTime(proj,t){
  const hit=tlItemAtTime(proj,t);
  if(!hit)return null;
  const s=hit.item.fpsSeries||[];
  if(!s.length)return null;
  const frac=hit.item.duration>0?Math.max(0,Math.min(1,(t-hit.item.offset)/hit.item.duration)):0;
  const i=Math.min(s.length-1,Math.floor(frac*s.length));
  return s[i];
}

function tlBuildFpsSvg(proj){
  const items=tlItems(proj),total=tlTotalDur(proj);
  if(!items.length||total<=0)return '';
  const allVals=items.flatMap(it=>it.fpsSeries||[]);
  if(!allVals.length){
    return `<div class="small" style="padding:20px 14px;color:var(--muted)">No FPS data on timeline clips yet.</div>`;
  }
  const minV=Math.max(0,Math.floor(Math.min(...allVals)*0.9));
  const maxV=Math.max(minV+10,Math.ceil(Math.max(...allVals)*1.05));
  const W=1000,h=60,padY=6;
  const yFor=v=>h-padY-((v-minV)/(maxV-minV))*(h-padY*2);
  let polylines='',fills='',dividers='';
  for(const it of items){
    const x0=(it.offset/total)*W;
    const w=(it.duration/total)*W;
    dividers+=`<line x1="${x0.toFixed(2)}" y1="0" x2="${x0.toFixed(2)}" y2="${h}" stroke="#263038" stroke-width="1" vector-effect="non-scaling-stroke"/>`;
    const s=it.fpsSeries||[];
    if(s.length>=2){
      const pts=s.map((v,i)=>`${(x0+(i/(s.length-1))*w).toFixed(2)},${yFor(v).toFixed(1)}`).join(' ');
      const firstX=x0.toFixed(2),lastX=(x0+w).toFixed(2);
      fills+=`<polygon points="${firstX},${h-padY} ${pts} ${lastX},${h-padY}" fill="rgba(189,237,148,0.12)"/>`;
      polylines+=`<polyline points="${pts}" fill="none" stroke="#bded94" stroke-width="1.6" vector-effect="non-scaling-stroke"/>`;
    }else if(s.length===1){
      const y=yFor(s[0]).toFixed(1);
      polylines+=`<line x1="${x0.toFixed(2)}" y1="${y}" x2="${(x0+w).toFixed(2)}" y2="${y}" stroke="#bded94" stroke-width="1.6" vector-effect="non-scaling-stroke"/>`;
    }
  }
  return `<svg viewBox="0 0 ${W} ${h}" preserveAspectRatio="none">${dividers}${fills}${polylines}</svg><span class="tl-fps-label" style="top:3px">${maxV} FPS</span><span class="tl-fps-label" style="bottom:3px">${minV} FPS</span>`;
}

function tlBuildRuler(total){
  if(total<=0)return '';
  const targetTicks=Math.max(6,Math.round(10*tlZoom));
  const rawStep=total/targetTicks;
  const steps=[1,2,5,10,15,30,60,120,300,600];
  const step=steps.find(s=>s>=rawStep)||600;
  let html='';
  for(let t=0;t<=total+0.01;t+=step){
    const pct=(t/total)*100;
    if(pct>99.5)break;
    html+=`<div class="tl-tick" style="left:${pct.toFixed(4)}%">${recDur(t)}</div>`;
  }
  return html;
}

function tlExportJobsHtml(proj){
  const jobs=(recLive?.exportJobs||projData?.exportJobs||[]).filter(j=>j.project===proj.id);
  return jobs.map(j=>{
    if(j.state==='running')return `<div class="rec-job" data-tlexportjob="${j.id}"><span>Exporting ${esc(j.output)}…</span><progress max="1" value="${j.progress}"></progress><span data-tlexportpct>${Math.round(j.progress*100)}%</span><button data-tlexportcancel="${j.id}">Cancel</button></div>`;
    if(j.state==='done')return `<div class="rec-job ok"><span>✓ Exported ${esc(j.output)} (${recClock(j.duration)}) with merged FPS data</span><button data-tlexportdismiss="${j.id}">OK</button></div>`;
    return `<div class="rec-job ${j.state==='error'?'err':''}"><span>${j.state==='error'?'⚠ '+esc(j.error):'Export cancelled.'}</span><button data-tlexportdismiss="${j.id}">Dismiss</button></div>`;
  }).join('');
}

function tlRenderExportDock(jobs){
  const list=Array.isArray(jobs)?jobs:[];
  tlDockJobs=list;
  let dock=$('#tlExportDock');
  if(!list.length){
    if(dock)dock.remove();
    document.body.classList.remove('has-export-dock');
    return;
  }
  if(!dock){
    dock=document.createElement('div');
    dock.id='tlExportDock';
    document.body.append(dock);
  }
  document.body.classList.add('has-export-dock');
  const onTl=page==='recordings'&&typeof recSubTab!=='undefined'&&recSubTab==='projects';
  dock.innerHTML=list.map(j=>{
    const pct=Math.max(0,Math.min(100,Math.round((j.progress||0)*100)));
    const projLabel=j.projectName?esc(j.projectName):'Timeline';
    const jumpBtn=!onTl?`<button data-tlexportjump="${esc(j.project)}">Timeline ↗</button>`:'';
    if(j.state==='running'){
      return `<div class="tl-dock-card" data-tldockjob="${j.id}">
        <div class="tl-dock-top"><span class="tl-dock-title" title="${esc(j.output)}">Exporting ${esc(j.output)}</span><span class="tl-dock-pct" data-tldockpct>${pct}%</span></div>
        <div class="tl-dock-sub">${projLabel} · ${recClock(j.duration)}</div>
        <div class="tl-dock-bar"><div data-tldockbar style="width:${pct}%"></div></div>
        <div class="tl-dock-actions">${jumpBtn}<button data-tlexportcancel="${j.id}">Cancel</button></div>
      </div>`;
    }
    if(j.state==='done'){
      return `<div class="tl-dock-card ok" data-tldockjob="${j.id}">
        <div class="tl-dock-top"><span class="tl-dock-title" title="${esc(j.output)}">✓ Exported ${esc(j.output)}</span><span class="tl-dock-pct">100%</span></div>
        <div class="tl-dock-sub">${projLabel} · ${recClock(j.duration)} with merged FPS</div>
        <div class="tl-dock-bar"><div style="width:100%"></div></div>
        <div class="tl-dock-actions">${jumpBtn}<button class="primary" data-tlexportdismiss="${j.id}">OK</button></div>
      </div>`;
    }
    return `<div class="tl-dock-card ${j.state==='error'?'err':''}" data-tldockjob="${j.id}">
      <div class="tl-dock-top"><span class="tl-dock-title">${j.state==='error'?'⚠ Export failed':'Export cancelled'}</span></div>
      <div class="tl-dock-sub" title="${esc(j.error||j.output)}">${esc(j.state==='error'?j.error:j.output)}</div>
      <div class="tl-dock-actions">${jumpBtn}<button data-tlexportdismiss="${j.id}">Dismiss</button></div>
    </div>`;
  }).join('');
}

function tlExportJobsTick(jobs){
  let reload=false;
  for(const j of jobs||[]){
    if(tlExportSeen[j.id]==='running'&&j.state!=='running')reload=true;
    tlExportSeen[j.id]=j.state;
    const row=document.querySelector(`[data-tlexportjob="${j.id}"]`);
    if(row&&j.state==='running'){
      row.querySelector('progress').value=j.progress;
      row.querySelector('[data-tlexportpct]').textContent=Math.round(j.progress*100)+'%';
    }
  }
  tlRenderExportDock(jobs||[]);
  if(reload)loadProjects(true);
}

async function tlPollExportDock(){
  try{
    const r=await fetch('/api/capture-status');
    if(!r.ok)return;
    const st=await r.json();
    if(typeof recLive!=='undefined')recLive=st;
    tlExportJobsTick(st.exportJobs||[]);
  }catch(e){}
}
setTimeout(tlPollExportDock,500);
setInterval(()=>{
  if(document.hidden||page==='recordings')return;
  if(tlDockJobs.some(j=>j.state==='running'))tlPollExportDock();
},1500);

let tlFpsLastTextMs=0;
function tlSeriesBundleFor(proj,hit){
  if(!hit)return null;
  const it=hit.item,cl=tlClipById(proj,it.clipId);
  const rawFt=(it.ftSeries&&it.ftSeries.length)?it.ftSeries:(cl&&cl.ftSeries&&cl.ftSeries.length?cl.ftSeries:null);
  const fallbackFps=it.fpsSeries||cl?.fpsSeries||[];
  const ft=rawFt||(fallbackFps.length?fallbackFps.map(f=>f>0?1000/f:33.3):null);
  const baseFt=(it.baseFtSeries&&it.baseFtSeries.length)?it.baseFtSeries:(cl&&cl.baseFtSeries&&cl.baseFtSeries.length?cl.baseFtSeries:ft);
  const fgFt=(it.fgFtSeries&&it.fgFtSeries.length)?it.fgFtSeries:(cl&&cl.fgFtSeries&&cl.fgFtSeries.length?cl.fgFtSeries:[]);
  return {ft:ft||baseFt,baseFt,fgFt};
}

function tlSampleFt(ftSeries,dur,sec){
  const n=ftSeries.length;
  if(!n)return 16.7;
  if(n===1||dur<=0)return ftSeries[0];
  const clamped=Math.max(0,Math.min(dur,sec));
  const pos=(clamped/dur)*(n-1);
  const i0=Math.floor(pos),i1=Math.min(n-1,i0+1),f=pos-i0;
  return ftSeries[i0]*(1-f)+ftSeries[i1]*f;
}

function tlApplyPresetBox(pos){
  const stage=$('#tlVideoStage'),ov=$('#tlFpsOverlay');
  const sw=stage?.clientWidth||640,sh=stage?.clientHeight||360;
  const ow=ov?.offsetWidth||160,oh=ov?.offsetHeight||58;
  const padX=0.019,padY=0.026;
  const maxX=Math.max(0,1-(ow/sw)-padX);
  const maxY=Math.max(0,1-(oh/sh)-padY);
  if(pos==='top-left'){tlFpsBox.x=padX;tlFpsBox.y=padY}
  else if(pos==='top-right'){tlFpsBox.x=maxX;tlFpsBox.y=padY}
  else if(pos==='bottom-left'){tlFpsBox.x=padX;tlFpsBox.y=maxY}
  else if(pos==='bottom-right'){tlFpsBox.x=maxX;tlFpsBox.y=maxY}
  tlSaveFpsBox();
}

function tlLayoutFpsOverlay(){
  const ov=$('#tlFpsOverlay'),stage=$('#tlVideoStage');
  const scaleEl=$('#tlFpsScaleReadout');
  if(scaleEl)scaleEl.textContent=`Size ${Math.round(tlFpsBox.scale*100)}%`;
  if(!ov||!stage)return;
  const sh=stage.clientHeight||360;
  const sw=stage.clientWidth||640;
  const wPx=Math.max(100,sw*(360/1920)*tlFpsBox.scale);
  const fpsPx=Math.max(12,sh*(56/1080)*tlFpsBox.scale);
  const refPx=Math.max(7,sh*(16/1080)*tlFpsBox.scale);
  const gH=Math.max(20,sh*(62/1080)*tlFpsBox.scale);
  ov.style.width=wPx.toFixed(1)+'px';
  const rd=ov.querySelector('.tl-fps-readout');if(rd)rd.style.fontSize=fpsPx.toFixed(1)+'px';
  const gr=ov.querySelector('.tl-fps-graph-row');if(gr)gr.style.height=gH.toFixed(1)+'px';
  const rf=ov.querySelector('.tl-fps-ref');if(rf)rf.style.fontSize=refPx.toFixed(1)+'px';
  const maxX=Math.max(0,1-(ov.offsetWidth/sw));
  const maxY=Math.max(0,1-(ov.offsetHeight/sh));
  tlFpsBox.x=Math.max(0,Math.min(maxX,tlFpsBox.x));
  tlFpsBox.y=Math.max(0,Math.min(maxY,tlFpsBox.y));
  ov.style.left=(tlFpsBox.x*100).toFixed(3)+'%';
  ov.style.top=(tlFpsBox.y*100).toFixed(3)+'%';
}

function tlDrawFpsOverlay(proj,forceText=false){
  const ov=$('#tlFpsOverlay');
  if(!ov)return;
  const hit=proj?tlItemAtTime(proj,tlPlay.time):null;
  const bundle=tlSeriesBundleFor(proj,hit);
  const maxMs=45,winSec=4.0,nPts=64;
  let baseFps=50.4,fgFps=null;
  const vals=new Array(nPts);
  if(hit&&bundle&&bundle.baseFt&&bundle.baseFt.length){
    const localT=Math.max(0,tlPlay.time-hit.item.offset);
    const dur=Math.max(0.1,hit.item.duration||0.1);
    const curBaseFt=Math.max(1,tlSampleFt(bundle.baseFt,dur,localT));
    baseFps=1000/curBaseFt;
    if(bundle.fgFt&&bundle.fgFt.length){
      const curFgFt=Math.max(1,tlSampleFt(bundle.fgFt,dur,localT));
      fgFps=1000/curFgFt;
    }
    const gSeries=bundle.ft||bundle.baseFt;
    for(let k=0;k<nPts;k++){
      const u=k/(nPts-1);
      const st=Math.max(0,localT-winSec*(1-u));
      vals[k]=Math.max(0,Math.min(maxMs,tlSampleFt(gSeries,dur,st)));
    }
  }else{
    for(let k=0;k<nPts;k++){
      vals[k]=Math.min(maxMs,19.8+Math.sin(k*0.7)*2.6+Math.cos(k*1.7)*1.4+(k%21===0?7.5:0));
    }
  }
  const nowMs=performance.now();
  if(forceText||!tlPlay.playing||nowMs-tlFpsLastTextMs>=90){
    tlFpsLastTextMs=nowMs;
    const valEl=$('#tlFpsVal');if(valEl)valEl.textContent=baseFps.toFixed(1);
    const fgWrap=$('#tlFpsFg'),fgEl=$('#tlFpsFgVal');
    if(fgWrap&&fgEl){
      if(fgFps!=null){fgWrap.hidden=false;fgEl.textContent=fgFps.toFixed(1)}
      else{fgWrap.hidden=true}
    }
  }
  const cv=$('#tlFpsCanvas');
  if(!cv)return;
  const cw=Math.max(60,Math.round(cv.clientWidth||220));
  const ch=Math.max(18,Math.round(cv.clientHeight||44));
  const dpr=Math.min(2,window.devicePixelRatio||1);
  if(cv.width!==cw*dpr||cv.height!==ch*dpr){cv.width=cw*dpr;cv.height=ch*dpr}
  const ctx=cv.getContext('2d');
  if(!ctx)return;
  ctx.setTransform(dpr,0,0,dpr,0,0);
  ctx.clearRect(0,0,cw,ch);
  // Coral dashed 33.3 ms reference line
  const refY=ch-(33.3/maxMs)*ch;
  ctx.save();
  ctx.strokeStyle='#e86f4c';
  ctx.lineWidth=1.5;
  ctx.setLineDash([5,4]);
  ctx.beginPath();
  ctx.moveTo(0,refY);
  ctx.lineTo(cw,refY);
  ctx.stroke();
  ctx.restore();
  // Crisp white frametime waveform with subtle dark shadow
  ctx.save();
  ctx.strokeStyle='#ffffff';
  ctx.lineWidth=1.8;
  ctx.lineJoin='round';
  ctx.lineCap='round';
  ctx.shadowColor='rgba(0,0,0,0.88)';
  ctx.shadowBlur=3;
  ctx.shadowOffsetY=1;
  ctx.beginPath();
  for(let k=0;k<nPts;k++){
    const x=(k/(nPts-1))*cw;
    const y=ch-(vals[k]/maxMs)*ch;
    if(k===0)ctx.moveTo(x,y);else ctx.lineTo(x,y);
  }
  ctx.stroke();
  ctx.restore();
}

function tlUpdateFpsOverlay(proj){
  tlLayoutFpsOverlay();
  tlDrawFpsOverlay(proj,true);
}

function renderProjectsView(){
  const box=$('#recList');
  if(!box)return;
  if(!projData){
    if(!projLoading)loadProjects();
    box.innerHTML='<div class="empty">Loading your project folders…</div>';
    return;
  }
  const proj=activeProject();
  tlRestoreProject(proj);
  const projectOpts=projData.projects.map(p=>`<option value="${p.id}" ${proj&&p.id===proj.id?'selected':''}>${esc(p.name)} (${p.clips.length} clips)</option>`).join('');
  let html=`<div class="tl-root" id="tlRoot"><div class="tl-bar">
    <strong style="font-size:14px">Project</strong>
    ${projData.projects.length?`<select id="tlProjSelect">${projectOpts}</select>`:'<span class="small">No projects yet</span>'}
    <input id="tlNewProjName" placeholder="New project folder name…">
    <button class="primary" data-tlcreateproj>+ New project</button>
    ${proj?`<button data-tlsaveproject title="Save timeline and editor position (Ctrl+S)">Save project</button><button data-tlopenfolder="${proj.id}">Open folder ↗</button><button data-tlrenameproj="${proj.id}">Rename</button><button data-tldelproj="${proj.id}">Delete</button>`:''}
    <div class="tl-glass-ctrl" title="Switch panel surface between Grey Glass and White Glass, and adjust opacity">
      <div class="tl-glass-seg">
        <button class="${tlGlass.mode==='grey'?'active':''}" data-tlglass="grey">Grey Glass</button>
        <button class="${tlGlass.mode==='white'?'active':''}" data-tlglass="white">White Glass</button>
      </div>
      <label class="tl-glass-op"><span>Opacity</span><input type="range" id="tlGlassOpacity" min="5" max="90" step="1" value="${tlGlass.opacity}"><span id="tlGlassPct">${tlGlass.opacity}%</span></label>
    </div>
  </div>`;

  if(!proj){
    html+=`<div class="empty">Create your first named project folder above, or trim/clip any recording in the <b>Recordings</b> tab and send it straight to a project.<br><span class="small">Projects are stored in ${esc(projData.root)}</span></div></div>`;
    box.innerHTML=html;
    tlApplyGlass();
    return;
  }

  const vTrack=tlTrack(proj,'video'),aTrack=tlTrack(proj,'audio'),ovTrack=tlTrack(proj,'overlay');
  const items=vTrack.items||[],aItems=aTrack.items||[],ovItems=ovTrack.items||[];
  const total=tlTotalDur(proj);
  const hit=tlItemAtTime(proj,tlPlay.time);
  const curClip=hit?tlClipById(proj,hit.item.clipId):null;
  const curFps=tlFpsAtTime(proj,tlPlay.time);
  const selV=tlSelTrack==='v1'?items.find(it=>it.id===tlSelItemId)||null:null;
  const selVClip=selV?tlClipById(proj,selV.clipId):null;
  const selA=tlSelTrack==='a1'?aItems.find(it=>it.id===tlSelItemId)||null:null;
  const selAClip=selA?tlAudioById(proj,selA.audioId):null;
  const selOv=tlSelTrack==='ov1'?ovItems.find(it=>it.id===tlSelItemId)||null:null;
  const selOvMedia=selOv?tlMediaById(proj,selOv.mediaId):null;
  const canvasPct=Math.max(100,Math.round(tlZoom*100));
  const phPct=total>0?Math.max(0,Math.min(100,(tlPlay.time/total)*100)):0;

  const allRecs=(recData?.groups||[]).flatMap(g=>g.recordings).filter(r=>!r.live);
  const exporting=(recLive?.exportJobs||projData?.exportJobs||[]).some(j=>j.project===proj.id&&j.state==='running');
  const fpsActive=tlBurnFps||tlPreviewFps;

  // NLE Workspace: Upper Split (Project Bin | Timeline Preview) -> Middle Toolbar -> Bottom Editing TL
  html+=`<div class="tl-workspace">
    <div class="tl-top-split" id="tlTopSplit" style="--tl-bin-w:${tlLayout.binPct.toFixed(1)}%;--tl-top-h:${Math.round(tlLayout.topH)}px">
      <!-- Left: Project Bin -->
      <div class="tl-bin-panel">
        <div class="tl-bin-head">
          <div><h3>Project Bin (${proj.clips.length})</h3><div class="small" title="${esc(proj.path)}">Drag clips onto V1 or click + Timeline</div></div>
        </div>
        ${allRecs.length?`<div class="tl-bin-import">
          <select id="tlImportRec">
            <option value="">Import recording into project…</option>
            ${allRecs.map(r=>`<option value="${r.id}">${esc(r.name)} (${recDur(r.stop-r.start)})</option>`).join('')}
          </select>
          <button data-tlimportrec>+ Import</button>
        </div>`:''}
        <div class="tl-bin-scroll">
          ${proj.clips.length?proj.clips.map(c=>`
            <div class="tl-clip-card" draggable="true" data-binclip="${c.id}">
              <div class="tl-bin-thumb" data-strip="/strip/${c.id}" data-dur="${(c.duration||0).toFixed(2)}" title="Move mouse across thumbnail to scrub frames">
                <span class="tl-bin-thumb-ph">🎬</span>
                <img loading="lazy" draggable="false" src="/thumb/${c.id}" alt="" onerror="this.style.display='none'">
                <div class="strip-preview"></div>
                <div class="strip-cursor"></div>
                <div class="strip-time"></div>
                <div class="strip-bar"><span></span></div>
                <span class="tl-bin-thumb-dur">${recClock(c.duration)}</span>
              </div>
              <div class="tl-clip-head">
                <div class="tl-clip-name">${esc(c.name)}</div>
                <span class="tl-fps-pill ${c.fpsAvg==null?'none':''}">${c.fpsAvg!=null?`${c.fpsAvg} FPS${c.fpsP1!=null?' · 1% '+c.fpsP1:''}`:'No FPS'}</span>
              </div>
              <div class="small">${recSize(c.size)}${c.base?` · Base ${c.base.avg} FPS`:''}</div>
              ${c.fpsSeries&&c.fpsSeries.length>=2?`<div style="height:24px">${recSpark(c.fpsSeries)}</div>`:''}
              <div class="tl-clip-actions">
                <button class="primary" data-tladdclip="${c.id}">+ Timeline</button>
                <button data-recreveal="${c.id}">Show file</button>
                <button data-tlrmclip="${c.id}">Remove</button>
              </div>
            </div>`).join(''):`<div class="empty" style="grid-column:1 / -1;padding:24px">No clips in this project yet.<br>Trim/clip a recording in <b>Recordings</b> or import one above.</div>`}
          ${proj.audioClips&&proj.audioClips.length?`
            <div class="tl-bin-subhead"><span>Audio Clips (${proj.audioClips.length})</span><button data-tladdaudio style="padding:3px 8px;font-size:11px">+ Add audio</button></div>
            ${proj.audioClips.map(a=>`
              <div class="tl-clip-card" draggable="true" data-binaudio="${a.id}" title="Drag onto the timeline to place on Track A1">
                <div class="tl-clip-head"><div class="tl-clip-name">♪ ${esc(a.name)}</div><span class="small">${recClock(a.duration)}</span></div>
                <div class="small">${recSize(a.size)}</div>
                <div class="tl-clip-actions">
                  <button class="primary" data-tladdaudiobin="${a.id}">+ Track A1</button>
                  <button data-tlrmaudio="${a.id}">Remove</button>
                </div>
              </div>`).join('')}`:''}
          <div class="tl-bin-subhead"><span>Images &amp; Overlays (${(proj.mediaClips||[]).length})</span><button data-tladdmedia style="padding:3px 8px;font-size:11px">+ Import PNG</button></div>
          ${(proj.mediaClips&&proj.mediaClips.length)?proj.mediaClips.map(m=>`
            <div class="tl-clip-card" draggable="true" data-binmedia="${m.id}" title="Drag onto the timeline to place on Track OV1">
              <img class="tl-media-thumb" src="/media/${m.id}" alt="${esc(m.name)}" draggable="false">
              <div class="tl-clip-head"><div class="tl-clip-name">🖼 ${esc(m.name)}</div><span class="small">${recSize(m.size)}</span></div>
              <div class="tl-clip-actions">
                <button class="primary" data-tladdmediabin="${m.id}">+ Track OV1</button>
                <button data-tleditmedia="${m.id}" title="Open in Image Edit / Screenshot tab">Edit</button>
                <button data-tlrmmedia="${m.id}">Remove</button>
              </div>
            </div>`).join(''):`<div class="small" style="grid-column:1 / -1;padding:6px 2px">Import PNGs, logos, or graphics to overlay on the timeline or use in Image Edit.</div>`}
        </div>
      </div>

      <div class="tl-splitter-x" id="tlSplitX" title="Drag to resize Project Bin / Preview · Double-click to reset"></div>

      <!-- Right: Timeline Preview -->
      <div class="tl-monitor">
        <div class="tl-video-wrap">
          ${items.length?`<div class="tl-video-stage" id="tlVideoStage">
            <video id="tlVideo" preload="metadata" playsinline></video>
            <div id="tlWord" style="position:absolute;pointer-events:none;z-index:6;transform:translate(-50%,-50%);white-space:nowrap;line-height:1;font-weight:700;color:white;paint-order:stroke fill"></div><div class="tl-stage-overlays" id="tlStageOverlays"></div>
            ${tlPreviewFps?`<div class="tl-fps-overlay" id="tlFpsOverlay" title="Drag to move · Drag bottom-right corner to resize">
              <div class="tl-fps-readout">
                <span class="tl-fps-main"><span class="tl-fps-val" id="tlFpsVal">50.4</span><span class="tl-fps-unit">FPS</span></span>
                <span class="tl-fps-fg" id="tlFpsFg" hidden><span class="tl-fg-badge">FG</span><span id="tlFpsFgVal">0.0</span></span>
              </div>
              <div class="tl-fps-graph-row">
                <canvas id="tlFpsCanvas"></canvas>
                <span class="tl-fps-ref">33.3 ms</span>
              </div>
              <div class="tl-fps-resize" id="tlFpsResize" title="Drag to resize"></div>
            </div>`:''}
          </div>`:`<div class="tl-video-empty">Timeline is empty.<br>Drag clips from the Project Bin on the left onto Track V1 below.</div>`}
          <audio id="tlAudio" preload="metadata" hidden></audio>
        </div>
        <div class="tl-transport">
          <button data-tlstart ${items.length?'':'disabled'} title="Jump to start">⏮</button>
          <button data-tlprev ${items.length?'':'disabled'} title="Previous clip">◀</button>
          <button class="primary" data-tltoggle ${items.length?'':'disabled'}>${tlPlay.playing?'⏸ Pause':'▶ Play'}</button>
          <button data-tlnext ${items.length?'':'disabled'} title="Next clip">▶</button>
          <button data-tlgrabframe ${items.length?'':'disabled'} title="Capture current frame and open Image Edit / Screenshot">📸 Grab Frame</button>
          <span class="small" id="tlNowClip" style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:220px">${curClip?esc(curClip.name):''}</span>
          <span class="tl-timecode" id="tlTimecode">${recClock(tlPlay.time)} / ${recClock(total)}</span>
        </div>
        <div class="tl-hud" id="tlHud">
          <div class="tl-hud-stat"><b class="acc" id="tlHudLive">${curFps!=null?curFps:'—'}</b><span>Live FPS</span></div>
          <div class="tl-hud-stat"><b id="tlHudClipAvg">${curClip&&curClip.fpsAvg!=null?curClip.fpsAvg:'—'}</b><span>Clip avg</span></div>
          <div class="tl-hud-stat"><b id="tlHudClipP1">${curClip&&curClip.fpsP1!=null?curClip.fpsP1:'—'}</b><span>Clip 1% low</span></div>
          <div class="tl-hud-stat"><b id="tlHudClipBase">${curClip&&curClip.base?curClip.base.avg:'—'}</b><span>Base FPS</span></div>
          <div class="tl-hud-stat"><b>${proj.timeline.fpsAvg!=null?proj.timeline.fpsAvg:'—'}</b><span>TL avg</span></div>
          <div class="tl-hud-stat"><b>${proj.timeline.fpsP1Min!=null?proj.timeline.fpsP1Min:'—'}</b><span>Lowest 1%</span></div>
        </div>
      </div>
    </div>
    <div class="tl-splitter-y" id="tlSplitY" title="Drag to resize preview height · Double-click to reset"></div>

    <!-- Middle Strip: Overlay Options, Editing Tools & Export -->
    <div class="tl-tools-strip">
      <div class="tl-tools-group">
        <button data-tlsplit ${items.length||aItems.length?'':'disabled'} title="Split clip at playhead (S)">✂ Split (S)</button>
        <button data-tladdaudio>+ Audio</button>
        <button data-tladdmedia>+ Media / PNG</button>
        <div class="tl-zoom"><span>Zoom</span><input type="range" id="tlZoomRange" min="1" max="5" step="0.5" value="${tlZoom}"><span>${tlZoom}x</span></div>
      </div>
      <div class="tl-tools-sep"></div>
      <div class="tl-tools-group">
        <button class="${tlPreviewFps?'active':''}" data-tlpreviewfps ${items.length?'':'disabled'} title="Show live FPS overlay on video so you can drag & resize it">◫ FPS Overlay</button>
        <label class="check"><input type="checkbox" id="tlBurnFps" ${tlBurnFps?'checked':''}> Burn on export</label>
        <select id="tlFpsPos" ${fpsActive?'':'disabled'} title="FPS overlay position preset">
          <option value="top-left" ${tlFpsPos==='top-left'?'selected':''}>Top-Left</option>
          <option value="top-right" ${tlFpsPos==='top-right'?'selected':''}>Top-Right</option>
          <option value="bottom-left" ${tlFpsPos==='bottom-left'?'selected':''}>Bottom-Left</option>
          <option value="bottom-right" ${tlFpsPos==='bottom-right'?'selected':''}>Bottom-Right</option>
          <option value="custom" ${tlFpsPos==='custom'?'selected':''}>Custom</option>
        </select>
        ${fpsActive?`<span class="small" id="tlFpsScaleReadout">Size ${Math.round(tlFpsBox.scale*100)}%</span><button data-tlfpsreset title="Reset overlay position and size">Reset</button>`:''}
      </div>
      <div class="tl-tools-sep"></div>
      <div class="tl-tools-group" style="margin-left:auto">
        <input id="tlExportName" value="${esc(proj.name+' edit')}" placeholder="Export filename">
        <button class="primary" data-tlexport ${items.length&&!exporting?'':'disabled'}>Export MP4 + FPS</button>
      </div>
    </div>`;

  // Bottom: Full-Width Editing Timeline
  html+=`<div class="tl-panel">
      <div class="tl-head" style="margin-bottom:8px">
        <div><h3>Editing Timeline · ${esc(proj.name)}</h3><div class="small">${items.length} video · ${ovItems.length} media · ${aItems.length} audio · ${recClock(total)} total · Press <b>S</b> to split at playhead</div></div>
        <span class="small">Exports save to ${esc(proj.name)}\\exports\\</span>
      </div>
      <div class="tl-scroll" id="tlScroll">
        <div class="tl-canvas" style="width:${canvasPct}%">
          <div style="display:flex">
            <div class="tl-track-label" style="height:24px;padding:0;font-size:10px">TIME</div>
            <div class="tl-ruler" id="tlRuler">${tlBuildRuler(total)}</div>
          </div>
          <div class="tl-track-row ov-row">
            <div class="tl-track-label">
              <strong>OV1</strong>
              <button class="tl-track-mute ${ovTrack.muted?'muted':''}" data-tltrackmute="overlay" title="Show/hide media overlay track">${ovTrack.muted?'🚫':'👁'}</button>
            </div>
            <div class="tl-track-lane ov-lane" id="tlOvLane">
              ${ovItems.length?ovItems.map(it=>{
                const leftPct=total>0?(it.offset/total)*100:0;
                const wPct=total>0?Math.max(1.5,(it.duration/total)*100):20;
                const pinV1=it.pinClipId?items.find(v=>v.id===it.pinClipId):null;
                const pinCl=pinV1?tlClipById(proj,pinV1.clipId):null;
                const pinTip=pinCl?`Pinned to ${pinCl.name} (+${recClock(it.pinOffset||0)}) — click 📌 to unpin`:'Drag body to slide, drag edges to resize';
                return `<div class="tl-ovblock ${tlSelTrack==='ov1'&&tlSelItemId===it.id?'sel':''} ${it.hidden?'hidden-item':''} ${it.pinClipId?'pinned':''}" data-tlovitem="${it.id}" style="left:${leftPct.toFixed(4)}%;width:calc(${wPct.toFixed(4)}% - 2px)" title="${esc(it.name)} · ${recClock(it.duration)} @ ${recClock(it.offset)} · ${esc(pinTip)}">
                  <div class="tl-ov-handle left" data-tlovresize="left" data-tlovresizeid="${it.id}"></div>
                  <div class="tl-ovblock-top">
                    <div class="tl-ovblock-title">${it.pinClipId?'📌 ':'🖼 '}${esc(it.name)}</div>
                    <button type="button" class="tl-ov-pin-btn ${it.pinClipId?'pinned':''}" data-tlovpin="${it.id}" title="${it.pinClipId?'Unpin overlay to move freely':'Pin overlay to the V1 clip underneath'}">${it.pinClipId?'Pinned':'Pin'}</button>
                  </div>
                  <div class="tl-ovblock-sub">${recClock(it.duration)} · ${esc(it.animIn||'fade')}→${esc(it.animOut||'fade')}${pinCl?' · 🔒 '+esc(pinCl.name):''}</div>
                  <div class="tl-ov-handle right" data-tlovresize="right" data-tlovresizeid="${it.id}"></div>
                </div>`;
              }).join(''):`<div class="small" style="padding:10px 14px;color:var(--muted)">Drag any PNG/image from the Project Bin onto the timeline or click <b>+ Track OV1</b> to layer graphics here.</div>`}
            </div>
          </div>
          <div class="tl-track-row">
            <div class="tl-track-label">
              <strong>V1</strong>
              <button class="tl-track-mute ${vTrack.muted?'muted':''}" data-tltrackmute="video" title="Mute/unmute video track audio">${vTrack.muted?'🔇':'🔊'}</button>
            </div>
            <div class="tl-track-lane" id="tlVideoLane">
              ${items.length?items.map((it,idx)=>{
                const cl=tlClipById(proj,it.clipId);
                const leftPct=total>0?(it.offset/total)*100:0;
                const wPct=total>0?(it.duration/total)*100:100;
                const fpsTag=cl&&cl.fpsAvg!=null?`${cl.fpsAvg} FPS${cl.fpsP1!=null?' · 1% '+cl.fpsP1:''}`:'No FPS';
                const transBadge=(idx>0&&it.transition&&it.transition!=='none')?`<span class="tl-trans-tag">${esc(TL_TRANS_LABELS[it.transition]||it.transition)} ${it.transitionDuration}s</span>`:'';
                const hasFx=(it.volume!=null&&Math.abs(it.volume-1)>0.01)||(it.fadeIn||0)>0||(it.fadeOut||0)>0;
                return `<div class="tl-block ${tlSelTrack==='v1'&&tlSelItemId===it.id?'sel':''}" draggable="true" data-tlitem="${it.id}" data-tlidx="${idx}" style="left:${leftPct.toFixed(4)}%;width:calc(${wPct.toFixed(4)}% - 2px)" title="${esc(cl?.name||'Clip')} (${recClock(it.duration)}) · ${fpsTag}">
                  <div class="tl-block-strip" style="background-image:url('/strip/${it.clipId}')"></div>
                  <div class="tl-block-top">
                    <div class="tl-block-title">${transBadge}${idx+1}. ${esc(cl?.name||'Clip')}</div>
                    <button type="button" class="tl-fx-btn ${hasFx?'has-fx':''}" data-tlclipfx="${it.id}" title="Volume &amp; audio fade in/out">✦ Clip effects</button>
                  </div>
                  <div class="tl-block-sub">${recClock(it.duration)} · ${fpsTag}${hasFx?` · Vol ${Math.round((it.volume??1)*100)}%${it.fadeIn?` · In ${it.fadeIn}s`:''}${it.fadeOut?` · Out ${it.fadeOut}s`:''}`:''}</div>
                </div>`;
              }).join(''):`<div class="small" style="padding:18px 14px;color:var(--muted)">Drop clips here or click <b>+ Timeline</b> in the Project Bin above.</div>`}
            </div>
          </div>
          <div class="tl-track-row audio-row">
            <div class="tl-track-label">
              <strong>A1</strong>
              <button class="tl-track-mute ${aTrack.muted?'muted':''}" data-tltrackmute="audio" title="Mute/unmute audio track">${aTrack.muted?'🔇':'🔊'}</button>
            </div>
            <div class="tl-track-lane audio-lane" id="tlAudioLane">
              ${aItems.length?aItems.map(it=>{
                const leftPct=total>0?(it.offset/total)*100:0;
                const wPct=total>0?(it.duration/total)*100:25;
                return `<div class="tl-ablock ${tlSelTrack==='a1'&&tlSelItemId===it.id?'sel':''} ${it.muted?'muted':''}" data-tlaudioitem="${it.id}" style="left:${leftPct.toFixed(4)}%;width:calc(${wPct.toFixed(4)}% - 2px)" title="${esc(it.name)} · ${recClock(it.duration)} @ ${recClock(it.offset)}">
                  <div class="tl-ablock-title">♪ ${esc(it.name)}</div>
                  <div class="tl-ablock-sub">${recClock(it.duration)} · ${Math.round((it.volume??1)*100)}%</div>
                </div>`;
              }).join(''):`<div class="small" style="padding:12px 14px;color:var(--muted)">No audio clips yet. Click <b>+ Audio</b> in the toolbar above to layer music or voiceover.</div>`}
            </div>
          </div>
          <div class="tl-track-row fps-row">
            <div class="tl-track-label"><strong>FPS</strong><span>Data</span></div>
            <div class="tl-fps-lane" id="tlFpsLane">${tlBuildFpsSvg(proj)}</div>
          </div>
          ${items.length||aItems.length||ovItems.length?`<div class="tl-playhead-wrap"><div class="tl-playhead" id="tlPlayhead" style="left:${phPct.toFixed(4)}%"></div></div>`:''}
        </div>
      </div>`;

  // Selected V1 video clip inspector
  if(selV&&selVClip){
    const idx=items.findIndex(it=>it.id===selV.id);
    const vPct=Math.round((selV.volume??1)*100);
    const fiVal=Number(selV.fadeIn||0),foVal=Number(selV.fadeOut||0);
    const hasFx=vPct!==100||fiVal>0||foVal>0;
    html+=`<div class="tl-inspector">
      <div class="tl-inspector-row">
        <strong>Video clip: ${esc(selVClip.name)}</strong>
        <span class="tl-fps-pill ${selVClip.fpsAvg==null?'none':''}">${selVClip.fpsAvg!=null?`Avg ${selVClip.fpsAvg} FPS${selVClip.fpsP1!=null?' · 1% '+selVClip.fpsP1:''}${selVClip.fpsP01!=null?' · 0.1% '+selVClip.fpsP01:''}`:'No CapFrameX FPS'}</span>
        ${selVClip.base?`<span class="tl-fps-pill">Base ${selVClip.base.avg} FPS</span>`:''}
        <span style="margin-left:auto;display:flex;gap:6px;flex-wrap:wrap">
          <button class="${tlShowClipFx||hasFx?'active':''}" data-tlclipfx="${selV.id}">✦ Clip effects${hasFx?' ●':''}</button>
          <button data-tlmove="-1" ${idx<=0?'disabled':''}>◀ Move left</button>
          <button data-tlmove="1" ${idx>=items.length-1?'disabled':''}>Move right ▶</button>
          <button data-tlsplit>✂ Split</button>
          <button data-tldup>⧉ Duplicate</button>
          <button data-tlremove>✕ Remove</button>
        </span>
      </div>
      ${tlCaptionPanel(selV)}
      ${tlShowClipFx?`<div class="tl-fx-drawer">
        <div class="tl-fx-slider-row">
          <strong style="font-size:12px;min-width:96px">Clip Volume</strong>
          <input type="range" id="tlFxVol" min="0" max="200" step="1" value="${vPct}">
          <span class="tl-fx-val" id="tlFxVolVal">${vPct}%</span>
          <button type="button" data-tlfxreset style="padding:4px 8px;font-size:11px">Reset</button>
          <button type="button" class="primary" data-tlfxapply style="padding:4px 10px;font-size:11px;margin-left:auto">Apply clip effects</button>
        </div>
        <div class="tl-fx-slider-row">
          <label class="check" style="margin:0;font-size:12px;min-width:130px"><input type="checkbox" id="tlFxFadeInOn" ${fiVal>0?'checked':''}> Audio Fade In</label>
          <input type="range" id="tlFxFadeIn" min="0.1" max="5" step="0.1" value="${fiVal>0?fiVal.toFixed(1):'1.0'}" ${fiVal>0?'':'disabled'}>
          <span class="tl-fx-val" id="tlFxFadeInVal">${fiVal>0?fiVal.toFixed(1)+'s':'Off'}</span>
          <label class="check" style="margin:0 0 0 12px;font-size:12px;min-width:136px"><input type="checkbox" id="tlFxFadeOutOn" ${foVal>0?'checked':''}> Audio Fade Out</label>
          <input type="range" id="tlFxFadeOut" min="0.1" max="5" step="0.1" value="${foVal>0?foVal.toFixed(1):'1.0'}" ${foVal>0?'':'disabled'}>
          <span class="tl-fx-val" id="tlFxFadeOutVal">${foVal>0?foVal.toFixed(1)+'s':'Off'}</span>
        </div>
      </div>`:''}
      <div class="tl-inspector-row">
        <span class="small">Clip In</span><input data-tlin value="${recClock(selV.in)}" style="width:92px">
        <button data-tlsetin>Set to playhead</button>
        <span class="small">Clip Out</span><input data-tlout value="${recClock(selV.out)}" style="width:92px">
        <button data-tlsetout>Set to playhead</button>
        <button data-tlresettrim>Reset (${recClock(selVClip.duration)})</button>
        <button class="primary" data-tlapplytrim>Apply trim</button>
      </div>
      <div class="tl-inspector-row">
        <span class="small">Transition in</span>
        <select data-tltrans ${idx===0?'disabled':''}>
          ${Object.entries(TL_TRANS_LABELS).map(([k,v])=>`<option value="${k}" ${(selV.transition||'none')===k?'selected':''}>${v}</option>`).join('')}
        </select>
        <span class="small">Duration (s)</span>
        <input type="number" step="0.1" min="0.2" max="2.5" data-tltransdur value="${selV.transitionDuration||0.5}" style="width:76px" ${idx===0||(selV.transition||'none')==='none'?'disabled':''}>
        <button data-tlapplytrans ${idx===0?'disabled':''}>Apply transition</button>
        ${idx===0?'<span class="small">Transitions apply between a clip and the clip before it.</span>':''}
      </div>
    </div>`;
  }

  // Selected OV1 media overlay inspector
  if(selOv&&selOvMedia){
    const pinV1=selOv.pinClipId?items.find(v=>v.id===selOv.pinClipId):null;
    const pinCl=pinV1?tlClipById(proj,pinV1.clipId):null;
    html+=`<div class="tl-inspector">
      <div class="tl-inspector-row">
        <strong>Media overlay (OV1): ${esc(selOvMedia.name)}</strong>
        <span class="small">${pinCl?`📌 Pinned to <b>${esc(pinCl.name)}</b> (+${recClock(selOv.pinOffset||0)}) — moves automatically with this clip`:'Drag block on OV1 to slide · Drag edges to resize · Drag on video preview to position'}</span>
        <span style="margin-left:auto;display:flex;gap:6px;flex-wrap:wrap">
          <button class="${selOv.pinClipId?'active':''}" data-tlovpin="${selOv.id}" title="${selOv.pinClipId?'Unpin so you can move this overlay freely anywhere on the timeline':'Lock this overlay to the V1 clip underneath so inserting clips before it keeps it aligned'}">${selOv.pinClipId?'📌 Unpin from clip':'📌 Pin to clip underneath'}</button>
          <button data-tlovdup>⧉ Duplicate</button>
          <button data-tlremove>✕ Remove</button>
        </span>
      </div>
      <div class="tl-inspector-row">
        <span class="small">Start</span><input data-tlovoffset value="${recClock(selOv.offset)}" style="width:80px" ${selOv.pinClipId?'disabled title="Unpin to change start time"':''}>
        <button data-tlovsetoffset ${selOv.pinClipId?'disabled title="Unpin to move start time"':''}>At playhead</button>
        <span class="small">Duration (s)</span><input type="number" step="0.1" min="0.2" max="300" data-tlovdur value="${selOv.duration}" style="width:72px">
        <span class="small">X %</span><input type="number" min="0" max="95" step="1" data-tlovx value="${Math.round((selOv.x??0.08)*100)}" style="width:64px">
        <span class="small">Y %</span><input type="number" min="0" max="95" step="1" data-tlovy value="${Math.round((selOv.y??0.08)*100)}" style="width:64px">
        <span class="small">Scale %</span><input type="number" min="5" max="150" step="2" data-tlovscale value="${Math.round((selOv.scale??0.32)*100)}" style="width:68px">
        <span class="small">Opacity %</span><input type="number" min="5" max="100" step="5" data-tlovop value="${Math.round((selOv.opacity??1)*100)}" style="width:68px">
      </div>
      <div class="tl-inspector-row">
        <span class="small">Appear (In)</span>
        <select data-tlovanimin>${Object.entries(TL_OV_ANIMS).map(([k,v])=>`<option value="${k}" ${(selOv.animIn||'fade')===k?'selected':''}>${v}</option>`).join('')}</select>
        <span class="small">Disappear (Out)</span>
        <select data-tlovanimout>${Object.entries(TL_OV_ANIMS).map(([k,v])=>`<option value="${k}" ${(selOv.animOut||'fade')===k?'selected':''}>${v}</option>`).join('')}</select>
        <span class="small">Anim (s)</span>
        <input type="number" step="0.05" min="0.1" max="2.0" data-tlovanimdur value="${selOv.animDur||0.4}" style="width:68px">
        <label class="check" style="margin:0;font-size:12px"><input type="checkbox" data-tlovhide ${selOv.hidden?'checked':''}> Hidden</label>
        <button class="primary" data-tlovapply style="margin-left:auto">Apply overlay</button>
      </div>
    </div>`;
  }

  // Selected A1 audio clip inspector
  if(selA&&selAClip){
    html+=`<div class="tl-inspector">
      <div class="tl-inspector-row">
        <strong>Audio clip (A1): ${esc(selAClip.name)}</strong>
        <span class="small">Full length ${recClock(selAClip.duration)}</span>
        <span style="margin-left:auto;display:flex;gap:6px;flex-wrap:wrap">
          <button data-tlsplit>✂ Split</button>
          <button data-tlremove>✕ Remove</button>
        </span>
      </div>
      <div class="tl-inspector-row">
        <span class="small">Start at</span><input data-tlaoffset value="${recClock(selA.offset)}" style="width:86px">
        <button data-tlasetoffset>At playhead</button>
        <span class="small">In</span><input data-tlain value="${recClock(selA.in)}" style="width:80px">
        <span class="small">Out</span><input data-tlaout value="${recClock(selA.out)}" style="width:80px">
        <span class="small">Volume %</span><input type="number" min="0" max="200" step="5" data-tlavol value="${Math.round((selA.volume??1)*100)}" style="width:74px">
        <label class="check" style="margin:0;font-size:12px"><input type="checkbox" data-tlamute ${selA.muted?'checked':''}> Mute</label>
        <button class="primary" data-tlaapply>Apply audio</button>
      </div>
    </div>`;
  }

  html+=`${tlExportJobsHtml(proj)}</div>`;

  // Exports list
  if(proj.exports&&proj.exports.length){
    html+=`<div class="tl-panel">
      <div class="tl-head"><h3>Exported Timelines (${proj.exports.length})</h3></div>
      ${proj.exports.map(ex=>`<div class="row" style="margin:6px 0;padding:12px 14px">
        <div><strong>${esc(ex.name)}</strong><span class="small">${recSize(ex.size)} · ${recTime(ex.created)}${ex.fpsAvg!=null?` · Merged FPS: ${ex.fpsAvg} avg${ex.fpsP1!=null?' / 1% '+ex.fpsP1:''}`:''}</span></div>
        <div class="actions"><button data-recopen="${ex.id}">Open ↗</button><button data-recreveal="${ex.id}">Show in folder</button></div>
      </div>`).join('')}
    </div>`;
  }

  html+=`</div></div>`;
  box.innerHTML=html;
  tlApplyGlass();
  tlWireSplitters(proj);
  tlWireOverlays(proj);
  tlWireMonitor(proj);
  tlWireWords(proj,selV);
  if($('#tlScroll'))$('#tlScroll').scrollLeft=tlScrollDraft;
  if(tlExportDraft&&$('#tlExportName'))$('#tlExportName').value=tlExportDraft;
}

function tlWireSplitters(proj){
  const top=$('#tlTopSplit'),sx=$('#tlSplitX'),sy=$('#tlSplitY');
  if(!top)return;
  const apply=()=>{top.style.setProperty('--tl-bin-w',tlLayout.binPct.toFixed(1)+'%');top.style.setProperty('--tl-top-h',Math.round(tlLayout.topH)+'px');tlUpdateFpsOverlay(proj)};
  if(sx){
    sx.addEventListener('pointerdown',e=>{
      e.preventDefault();
      sx.setPointerCapture(e.pointerId);
      sx.classList.add('active');
      document.body.style.cursor='col-resize';
      const rect=top.getBoundingClientRect();
      const onMove=ev=>{
        if(rect.width<=0)return;
        const pct=((ev.clientX-rect.left)/rect.width)*100;
        tlLayout.binPct=Math.max(18,Math.min(68,pct));
        apply();
      };
      const onUp=ev=>{
        sx.classList.remove('active');
        document.body.style.cursor='';
        sx.removeEventListener('pointermove',onMove);
        sx.removeEventListener('pointerup',onUp);
        sx.removeEventListener('pointercancel',onUp);
        try{sx.releasePointerCapture(ev.pointerId)}catch(err){}
        tlSaveLayout();
      };
      sx.addEventListener('pointermove',onMove);
      sx.addEventListener('pointerup',onUp);
      sx.addEventListener('pointercancel',onUp);
    });
    sx.addEventListener('dblclick',()=>{tlLayout.binPct=36;apply();tlSaveLayout()});
  }
  if(sy){
    sy.addEventListener('pointerdown',e=>{
      e.preventDefault();
      sy.setPointerCapture(e.pointerId);
      sy.classList.add('active');
      document.body.style.cursor='row-resize';
      const startY=e.clientY,startH=top.getBoundingClientRect().height;
      const maxH=Math.max(520,Math.min(820,window.innerHeight-160));
      const onMove=ev=>{
        tlLayout.topH=Math.max(260,Math.min(maxH,startH+(ev.clientY-startY)));
        apply();
      };
      const onUp=ev=>{
        sy.classList.remove('active');
        document.body.style.cursor='';
        sy.removeEventListener('pointermove',onMove);
        sy.removeEventListener('pointerup',onUp);
        sy.removeEventListener('pointercancel',onUp);
        try{sy.releasePointerCapture(ev.pointerId)}catch(err){}
        tlSaveLayout();
      };
      sy.addEventListener('pointermove',onMove);
      sy.addEventListener('pointerup',onUp);
      sy.addEventListener('pointercancel',onUp);
    });
    sy.addEventListener('dblclick',()=>{tlLayout.topH=440;apply();tlSaveLayout()});
  }
}

function tlUpdateStageOverlays(proj){
  const host=$('#tlStageOverlays');
  if(!host)return;
  const ovTrack=tlTrack(proj,'overlay');
  const t=tlPlay.time;
  if(ovTrack.muted){host.innerHTML='';return}
  const items=(ovTrack.items||[]).filter(it=>!it.hidden&&tlMediaById(proj,it.mediaId));
  // Ensure DOM elements match items
  const existing=new Map([...host.querySelectorAll('.tl-stage-ov')].map(el=>[el.dataset.stageov,el]));
  const wanted=new Set(items.map(it=>it.id));
  for(const [id,el] of existing){if(!wanted.has(id))el.remove()}
  for(const it of items){
    let el=existing.get(it.id);
    if(!el){
      el=document.createElement('div');
      el.className='tl-stage-ov';
      el.dataset.stageov=it.id;
      el.innerHTML=`<img src="/media/${it.mediaId}" alt="${esc(it.name)}"><div class="tl-stage-ov-resize" data-stageovresize="${it.id}"></div>`;
      host.appendChild(el);
    }
    el.classList.toggle('sel',tlSelTrack==='ov1'&&tlSelItemId===it.id);
    const s=it.offset||0,dur=Math.max(0.2,it.duration||4),e=s+dur;
    if(t<s||t>e){el.style.display='none';continue}
    el.style.display='block';
    const ad=Math.max(0.1,Math.min(it.animDur||0.4,dur*0.45));
    const pIn=Math.max(0,Math.min(1,(t-s)/ad));
    const pOut=Math.max(0,Math.min(1,(e-t)/ad));
    const easeIn=1-Math.pow(1-pIn,3),easeOut=1-Math.pow(1-pOut,3);
    let op=it.opacity??1,tx=0,ty=0,sc=1;
    const aIn=it.animIn||'fade',aOut=it.animOut||'fade';
    if(t-s<ad){
      if(aIn==='fade')op*=easeIn;
      else if(aIn==='pop'){op*=easeIn;sc*=0.4+0.6*easeIn}
      else if(aIn==='slide-left')tx-=((1-easeIn)*120);
      else if(aIn==='slide-right')tx+=((1-easeIn)*120);
      else if(aIn==='slide-up')ty-=((1-easeIn)*120);
      else if(aIn==='slide-down')ty+=((1-easeIn)*120);
    }
    if(e-t<ad){
      if(aOut==='fade')op*=easeOut;
      else if(aOut==='pop'){op*=easeOut;sc*=0.4+0.6*easeOut}
      else if(aOut==='slide-left')tx-=((1-easeOut)*120);
      else if(aOut==='slide-right')tx+=((1-easeOut)*120);
      else if(aOut==='slide-up')ty-=((1-easeOut)*120);
      else if(aOut==='slide-down')ty+=((1-easeOut)*120);
    }
    el.style.left=((it.x??0.08)*100).toFixed(2)+'%';
    el.style.top=((it.y??0.08)*100).toFixed(2)+'%';
    el.style.width=((it.scale??0.32)*100).toFixed(2)+'%';
    el.style.opacity=Math.max(0,Math.min(1,op)).toFixed(3);
    el.style.transform=`translate(${tx.toFixed(1)}%,${ty.toFixed(1)}%) scale(${sc.toFixed(3)})`;
  }
}

function tlWireOverlays(proj){
  const lane=$('#tlOvLane');
  const total=Math.max(1,tlTotalDur(proj));
  if(lane){
    lane.querySelectorAll('.tl-ovblock').forEach(blk=>{
      blk.addEventListener('pointerdown',e=>{
        if(e.target.closest('[data-tlovpin]'))return;
        const id=blk.dataset.tlovitem;
        const items=tlOvItems(proj).map(x=>({...x}));
        const it=items.find(x=>x.id===id);
        if(!it)return;
        tlSelTrack='ov1';tlSelItemId=id;
        const handle=e.target.closest('[data-tlovresize]');
        const mode=handle?handle.dataset.tlovresize:'move';
        const rect=lane.getBoundingClientRect();
        if(rect.width<=0)return;
        e.preventDefault();e.stopPropagation();
        blk.setPointerCapture(e.pointerId);
        const startX=e.clientX,origOff=it.offset||0,origDur=it.duration||4;
        const pinnedLocked=!!it.pinClipId&&(mode==='move'||mode==='left');
        let moved=false,triedLockedMove=false;
        const onMove=ev=>{
          const dx=ev.clientX-startX;
          if(pinnedLocked){
            if(Math.abs(dx)>6)triedLockedMove=true;
            return;
          }
          if(Math.abs(dx)>2)moved=true;
          const dt=(dx/rect.width)*total;
          if(mode==='move'){
            it.offset=Math.max(0,Math.round((origOff+dt)*10)/10);
          }else if(mode==='right'){
            it.duration=Math.max(0.2,Math.round((origDur+dt)*10)/10);
          }else if(mode==='left'){
            const endT=origOff+origDur;
            const newOff=Math.max(0,Math.min(endT-0.2,Math.round((origOff+dt)*10)/10));
            it.offset=newOff;
            it.duration=Math.max(0.2,Math.round((endT-newOff)*10)/10);
          }
          blk.style.left=((it.offset/total)*100).toFixed(4)+'%';
          blk.style.width=`calc(${Math.max(1.5,(it.duration/total)*100).toFixed(4)}% - 2px)`;
          const sub=blk.querySelector('.tl-ovblock-sub');
          if(sub)sub.textContent=`${recClock(it.duration)} · ${it.animIn||'fade'}→${it.animOut||'fade'}`;
        };
        const onUp=async ev=>{
          blk.removeEventListener('pointermove',onMove);
          blk.removeEventListener('pointerup',onUp);
          blk.removeEventListener('pointercancel',onUp);
          try{blk.releasePointerCapture(ev.pointerId)}catch(err){}
          if(triedLockedMove){toast('Overlay is pinned to its clip — click Unpin to move it freely.');renderProjectsView();}
          else if(moved)await tlSaveTracks(proj,null,null,{ovItems:items});
          else renderProjectsView();
        };
        blk.addEventListener('pointermove',onMove);
        blk.addEventListener('pointerup',onUp);
        blk.addEventListener('pointercancel',onUp);
      });
    });
  }
  // Drag & resize live overlay right on the video monitor
  const host=$('#tlStageOverlays');
  if(host){
    host.addEventListener('pointerdown',e=>{
      const ovEl=e.target.closest('.tl-stage-ov');
      if(!ovEl)return;
      const id=ovEl.dataset.stageov;
      const items=tlOvItems(proj).map(x=>({...x}));
      const it=items.find(x=>x.id===id);
      if(!it)return;
      tlSelTrack='ov1';tlSelItemId=id;
      const isResize=!!e.target.closest('.tl-stage-ov-resize');
      const rect=host.getBoundingClientRect();
      if(rect.width<=0||rect.height<=0)return;
      e.preventDefault();e.stopPropagation();
      ovEl.setPointerCapture(e.pointerId);
      const startX=e.clientX,startY=e.clientY,origX=it.x??0.08,origY=it.y??0.08,origS=it.scale??0.32;
      let moved=false;
      const onMove=ev=>{
        const dx=ev.clientX-startX,dy=ev.clientY-startY;
        if(Math.abs(dx)>2||Math.abs(dy)>2)moved=true;
        if(isResize){
          it.scale=Math.max(0.05,Math.min(1.5,Math.round((origS+dx/rect.width)*1000)/1000));
          ovEl.style.width=(it.scale*100).toFixed(2)+'%';
        }else{
          it.x=Math.max(0,Math.min(0.95,Math.round((origX+dx/rect.width)*10000)/10000));
          it.y=Math.max(0,Math.min(0.95,Math.round((origY+dy/rect.height)*10000)/10000));
          ovEl.style.left=(it.x*100).toFixed(2)+'%';
          ovEl.style.top=(it.y*100).toFixed(2)+'%';
        }
      };
      const onUp=async ev=>{
        ovEl.removeEventListener('pointermove',onMove);
        ovEl.removeEventListener('pointerup',onUp);
        ovEl.removeEventListener('pointercancel',onUp);
        try{ovEl.releasePointerCapture(ev.pointerId)}catch(err){}
        if(moved)await tlSaveTracks(proj,null,null,{ovItems:items});
        else renderProjectsView();
      };
      ovEl.addEventListener('pointermove',onMove);
      ovEl.addEventListener('pointerup',onUp);
      ovEl.addEventListener('pointercancel',onUp);
    });
  }
}

function tlSyncAudio(proj,t,playing){
  const au=$('#tlAudio');
  if(!au)return;
  const hit=tlAudioAtTime(proj,t);
  if(!hit){
    if(!au.paused)au.pause();
    tlPlay.audioItemId=null;
    return;
  }
  au.volume=hit.volume;
  const needSrc=tlPlay.audioId!==hit.item.audioId||!au.getAttribute('src');
  if(needSrc){
    tlPlay.audioId=hit.item.audioId;
    tlPlay.audioItemId=hit.item.id;
    au.src='/media/'+hit.item.audioId;
    au.addEventListener('loadedmetadata',function onMeta(){
      au.removeEventListener('loadedmetadata',onMeta);
      try{au.currentTime=hit.local}catch(e){}
      if(playing)au.play().catch(()=>{});
    });
  }else{
    if(tlPlay.audioItemId!==hit.item.id||Math.abs((au.currentTime||0)-hit.local)>0.35){
      tlPlay.audioItemId=hit.item.id;
      try{au.currentTime=hit.local}catch(e){}
    }
    if(playing&&au.paused)au.play().catch(()=>{});
    if(!playing&&!au.paused)au.pause();
  }
}

function tlApplyPreviewTransition(proj,v){
  const items=tlItems(proj);
  const cur=items[tlPlay.itemIdx];
  if(!cur||!v)return;
  let op=1;
  const elapsed=Math.max(0,tlPlay.time-cur.offset);
  const left=Math.max(0,(cur.offset+cur.duration)-tlPlay.time);
  if(tlPlay.itemIdx>0&&cur.transition&&cur.transition!=='none'&&cur.transitionDuration>0&&elapsed<cur.transitionDuration){
    op=Math.max(0.1,Math.min(1,elapsed/cur.transitionDuration));
  }
  const next=items[tlPlay.itemIdx+1];
  if(next&&next.transition&&next.transition!=='none'&&next.transitionDuration>0&&left<next.transitionDuration){
    op=Math.min(op,Math.max(0.1,left/next.transitionDuration));
  }
  v.style.opacity=op.toFixed(2);
  // Real-time per-clip audio volume & fade-in / fade-out preview
  const vTrack=tlTrack(proj,'video');
  if(!vTrack.muted){
    let gain=(vTrack.volume??1)*(cur.volume??1);
    const fi=Number(cur.fadeIn||0),fo=Number(cur.fadeOut||0);
    if(fi>0.01&&elapsed<fi)gain*=Math.max(0,Math.min(1,elapsed/fi));
    if(fo>0.01&&left<fo)gain*=Math.max(0,Math.min(1,left/fo));
    v.volume=Math.max(0,Math.min(1,gain));
  }
}

function tlWireMonitor(proj){
  if(window._tlStageRO){try{window._tlStageRO.disconnect()}catch(e){}window._tlStageRO=null}
  const v=$('#tlVideo');
  const stage=$('#tlVideoStage');
  const items=tlItems(proj);
  if(!v||!items.length)return;
  const vTrack=tlTrack(proj,'video');
  v.muted=!!vTrack.muted;
  v.volume=Math.min(1,Math.max(0,vTrack.volume??1));
  v.addEventListener('loadedmetadata',()=>tlUpdateFpsOverlay(proj));
  if(stage&&typeof ResizeObserver!=='undefined'){
    const ro=new ResizeObserver(()=>{tlUpdateFpsOverlay(proj);tlPaintWord(proj)});
    ro.observe(stage);
    window._tlStageRO=ro;
  }
  tlLoadPlayhead(proj,tlPlay.time,false);
  requestAnimationFrame(()=>tlUpdateFpsOverlay(proj));

  let rafId=0;
  function tickFrame(){
    if(!tlPlay.playing||v.paused||!document.body.contains(v)){rafId=0;return}
    const cur=tlItems(proj)[tlPlay.itemIdx];
    if(cur){
      const local=v.currentTime;
      if(local<cur.out-0.04){
        tlPlay.time=Math.max(cur.offset,Math.min(cur.offset+cur.duration,cur.offset+(local-cur.in)));
        tlApplyPreviewTransition(proj,v);
        tlUpdatePlayheadUI(proj);
      }
    }
    rafId=requestAnimationFrame(tickFrame);
  }
  v.addEventListener('play',()=>{if(!rafId)rafId=requestAnimationFrame(tickFrame)});
  v.addEventListener('pause',()=>{if(rafId){cancelAnimationFrame(rafId);rafId=0}});

  v.addEventListener('timeupdate',()=>{
    const cur=tlItems(proj)[tlPlay.itemIdx];
    if(!cur)return;
    const local=v.currentTime;
    if(local>=cur.out-0.04){
      if(tlPlay.itemIdx+1<tlItems(proj).length){
        tlPlay.itemIdx++;
        const nxt=tlItems(proj)[tlPlay.itemIdx];
        tlPlay.time=nxt.offset;
        tlLoadPlayhead(proj,tlPlay.time,tlPlay.playing);
      }else{
        v.pause();
        const au=$('#tlAudio');if(au)au.pause();
        tlPlay.playing=false;
        tlPlay.time=tlTotalDur(proj);
        tlUpdatePlayheadUI(proj);
      }
      return;
    }
    tlPlay.time=Math.max(cur.offset,Math.min(cur.offset+cur.duration,cur.offset+(local-cur.in)));
    tlApplyPreviewTransition(proj,v);
    tlSyncAudio(proj,tlPlay.time,tlPlay.playing);
    tlUpdatePlayheadUI(proj);
  });
  v.addEventListener('ended',()=>{
    if(tlPlay.itemIdx+1<tlItems(proj).length){
      tlPlay.itemIdx++;
      const nxt=tlItems(proj)[tlPlay.itemIdx];
      tlPlay.time=nxt.offset;
      tlLoadPlayhead(proj,tlPlay.time,tlPlay.playing);
    }else{
      const au=$('#tlAudio');if(au)au.pause();
      tlPlay.playing=false;
      tlUpdatePlayheadUI(proj);
    }
  });
}

function tlLoadPlayhead(proj,t,autoPlay){
  const v=$('#tlVideo');
  const total=tlTotalDur(proj);
  t=Math.max(0,Math.min(total,t));
  tlPlay.time=t;
  if(v){
    const hit=tlItemAtTime(proj,t);
    if(hit){
      tlPlay.itemIdx=hit.idx;
      const src='/media/'+hit.item.clipId;
      const needSrc=tlPlay.clipId!==hit.item.clipId||!v.getAttribute('src');
      if(needSrc){
        tlPlay.clipId=hit.item.clipId;
        v.src=src;
        v.addEventListener('loadedmetadata',function onMeta(){
          v.removeEventListener('loadedmetadata',onMeta);
          try{v.currentTime=hit.local}catch(e){}
          if(autoPlay)v.play().catch(()=>{});
        });
      }else{
        try{v.currentTime=hit.local}catch(e){}
        if(autoPlay)v.play().catch(()=>{});
      }
      tlApplyPreviewTransition(proj,v);
    }
  }
  tlSyncAudio(proj,t,autoPlay);
  tlUpdatePlayheadUI(proj);
}

function tlUpdatePlayheadUI(proj){
  const total=tlTotalDur(proj);
  const ph=$('#tlPlayhead');
  if(ph&&total>0)ph.style.left=Math.max(0,Math.min(100,(tlPlay.time/total)*100)).toFixed(4)+'%';
  const tc=$('#tlTimecode');
  if(tc)tc.textContent=`${recClock(tlPlay.time)} / ${recClock(total)}`;
  const btn=document.querySelector('[data-tltoggle]');
  if(btn)btn.textContent=tlPlay.playing?'⏸ Pause':'▶ Play timeline';
  const hit=tlItemAtTime(proj,tlPlay.time);
  const cl=hit?tlClipById(proj,hit.item.clipId):null;
  const nowEl=$('#tlNowClip');
  if(nowEl)nowEl.textContent=cl?'Clip: '+cl.name:'';
  const liveFps=tlFpsAtTime(proj,tlPlay.time);
  const liveEl=$('#tlHudLive');if(liveEl)liveEl.textContent=liveFps!=null?liveFps:'—';
  const avgEl=$('#tlHudClipAvg');if(avgEl)avgEl.textContent=cl&&cl.fpsAvg!=null?cl.fpsAvg:'—';
  const p1El=$('#tlHudClipP1');if(p1El)p1El.textContent=cl&&cl.fpsP1!=null?cl.fpsP1:'—';
  const baseEl=$('#tlHudClipBase');if(baseEl)baseEl.textContent=cl&&cl.base?cl.base.avg:'—';
  tlPaintWord(proj);
  tlUpdateStageOverlays(proj);
  tlDrawFpsOverlay(proj,!tlPlay.playing);
}

async function tlSaveTracks(proj,vItems,aItems,opts={}){
  const vTr=tlTrack(proj,'video'),aTr=tlTrack(proj,'audio'),ovTr=tlTrack(proj,'overlay');
  const tl={tracks:[
    {
      id:vTr.id||'v1',type:'video',name:vTr.name||'Video 1',
      muted:opts.vMuted!==undefined?opts.vMuted:!!vTr.muted,
      volume:opts.vVolume!==undefined?opts.vVolume:(vTr.volume??1),
      items:(vItems||vTr.items||[]).map(it=>({
        id:it.id,clipId:it.clipId,captions:it.captions,in:it.in,out:it.out,
        transition:it.transition||'none',transitionDuration:it.transitionDuration||0,
        volume:it.volume??1,fadeIn:it.fadeIn||0,fadeOut:it.fadeOut||0,
      })),
    },
    {
      id:aTr.id||'a1',type:'audio',name:aTr.name||'Audio 1',
      muted:opts.aMuted!==undefined?opts.aMuted:!!aTr.muted,
      volume:opts.aVolume!==undefined?opts.aVolume:(aTr.volume??1),
      items:(aItems||aTr.items||[]).map(it=>({
        id:it.id,audioId:it.audioId,offset:it.offset||0,in:it.in||0,out:it.out,
        volume:it.volume??1,muted:!!it.muted,
      })),
    },
    {
      id:ovTr.id||'ov1',type:'overlay',name:ovTr.name||'Media 1',
      muted:opts.ovMuted!==undefined?opts.ovMuted:!!ovTr.muted,
      volume:1,
      items:(opts.ovItems||ovTr.items||[]).map(it=>({
        id:it.id,mediaId:it.mediaId,offset:it.offset||0,duration:it.duration||4,
        x:it.x??0.08,y:it.y??0.08,scale:it.scale??0.32,opacity:it.opacity??1,
        animIn:it.animIn||'fade',animOut:it.animOut||'fade',animDur:it.animDur||0.4,hidden:!!it.hidden,
        pinClipId:it.pinClipId||null,pinOffset:it.pinClipId?(it.pinOffset??0):null,
      })),
    },
  ]};
  const pending=projPost('proj-timeline-save',{project:proj.id,timeline:tl});
  tlPendingWrites.add(pending);
  try{return await pending}finally{tlPendingWrites.delete(pending)}
}

async function tlSplitAtPlayhead(proj){
  if(!proj)return;
  const t=tlPlay.time;
  if(tlSelTrack==='a1'&&tlSelItemId){
    const aItems=tlAudioItems(proj).slice();
    const idx=aItems.findIndex(x=>x.id===tlSelItemId);
    if(idx>=0){
      const it=aItems[idx];
      const splitLocal=it.in+(t-it.offset);
      if(splitLocal<=it.in+0.2||splitLocal>=it.out-0.2){toast('Move the playhead inside the selected audio clip (at least 0.2s from edges) to split.');return}
      const right={...it,id:Math.random().toString(36).slice(2,12),offset:Math.round(t*100)/100,in:Math.round(splitLocal*100)/100};
      it.out=Math.round(splitLocal*100)/100;
      aItems.splice(idx+1,0,right);
      tlSelItemId=right.id;
      if(await tlSaveTracks(proj,null,aItems))toast('Split audio clip at '+recClock(t)+'.');
      return;
    }
  }
  const vItems=tlItems(proj).slice();
  const hit=tlItemAtTime(proj,t);
  if(!hit){toast('No clip under the playhead to split.');return}
  const it=vItems[hit.idx];
  const splitLocal=hit.local;
  if(splitLocal<=it.in+0.2||splitLocal>=it.out-0.2){toast('Move the playhead inside a clip (at least 0.2s from its edges) to split.');return}
  const right={id:Math.random().toString(36).slice(2,12),clipId:it.clipId,captions:it.captions,in:Math.round(splitLocal*100)/100,out:it.out,transition:'none',transitionDuration:0};
  it.out=Math.round(splitLocal*100)/100;
  vItems.splice(hit.idx+1,0,right);
  tlSelTrack='v1';tlSelItemId=right.id;
  if(await tlSaveTracks(proj,vItems,null))toast('Split video clip at '+recClock(t)+'.');
}

// Keyboard shortcut: S to split at playhead
document.addEventListener('keydown',async e=>{
  if(page!=='recordings'||typeof recSubTab==='undefined'||recSubTab!=='projects')return;
  if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='s'){
    e.preventDefault();await tlSaveProject();return;
  }
  if(e.ctrlKey||e.metaKey||e.altKey)return;
  const tag=(e.target?.tagName||'').toUpperCase();
  if(tag==='INPUT'||tag==='TEXTAREA'||tag==='SELECT')return;
  if(e.key==='s'||e.key==='S'){
    e.preventDefault();
    await tlSplitAtPlayhead(activeProject());
  }
});

// Click handlers for Projects & Timeline (plus global bottom-right export dock)
document.addEventListener('click',async e=>{
  const b=e.target.closest('button');
  if(b){
    const d=b.dataset;
    if(d.tlexportcancel){await projPost('proj-export-cancel',{job:d.tlexportcancel});return}
    if(d.tlexportdismiss){await projPost('proj-export-dismiss',{job:d.tlexportdismiss});return}
    if(d.tlexportjump){
      if($('#tlRoot')&&!await tlSaveProject(false))return;
      projSelectedId=d.tlexportjump;
      if(typeof recSubTab!=='undefined')recSubTab='projects';
      if(page!=='recordings'){
        const navBtn=document.querySelector('nav button[data-page="recordings"]');
        if(navBtn)navBtn.click();
      }else if(typeof renderRecordings==='function'){
        renderRecordings();
      }
      return;
    }
  }
  if(page!=='recordings')return;
  if(b){
    const d=b.dataset;
    if(d.tlglass==='grey'||d.tlglass==='white'){
      tlGlass.mode=d.tlglass;
      tlApplyGlass();
      tlSaveGlass();
      return;
    }
    const proj=activeProject();
    if(d.tlsaveproject!==undefined){await tlSaveProject();return}
    if(d.tlcreateproj!==undefined){
      const inp=$('#tlNewProjName'),name=(inp?.value||'').trim();
      if(!name){toast('Enter a project folder name.');inp?.focus();return}
      if(projData.projects.some(p=>p.name.toLowerCase()===name.toLowerCase())){toast('That project already exists. Select it from the project list.');return}
      if(proj&&!await tlSaveProject(false))return;
      if(await projPost('proj-create',{name})){if(inp)inp.value='';toast('Created project "'+name+'".')}
      return;
    }
    if(d.tlopenfolder){await projPost('proj-open-folder',{id:d.tlopenfolder});return}
    if(d.tlrenameproj&&proj){
      const nn=prompt('Rename project folder:',proj.name);
      if(nn&&nn.trim()&&nn.trim()!==proj.name){
        if(!await tlSaveProject(false))return;
        if(await projPost('proj-rename',{id:proj.id,name:nn.trim()}))toast('Project renamed.');
      }
      return;
    }
    if(d.tldelproj&&proj){
      if(confirm(`Move project folder "${proj.name}" (and its clips) to the Recycle Bin?`)){
        tlPlay={playing:false,time:0,itemIdx:0,clipId:null,audioId:null,audioItemId:null};tlSelItemId=null;
        if(await projPost('proj-delete',{id:proj.id}))toast('Project moved to Recycle Bin.');
      }
      return;
    }
    if(d.tladdclip&&proj){
      const cl=tlClipById(proj,d.tladdclip);
      if(!cl)return;
      const items=tlItems(proj).slice();
      const newId=Math.random().toString(36).slice(2,12);
      items.push({id:newId,clipId:cl.id,in:0,out:cl.duration,transition:'none',transitionDuration:0});
      tlSelTrack='v1';tlSelItemId=newId;
      if(await tlSaveTracks(proj,items,null))toast('Added "'+cl.name+'" to timeline.');
      return;
    }
    if(d.tlrmclip&&proj){
      const cl=tlClipById(proj,d.tlrmclip);
      if(!cl||!confirm(`Remove "${cl.name}" from project "${proj.name}"? The clip file will be moved to the Recycle Bin.`))return;
      if(await projPost('proj-remove-clip',{project:proj.id,clipId:cl.id,deleteFile:true}))toast('Clip removed from project.');
      return;
    }
    if(d.tladdaudio!==undefined&&proj){
      b.disabled=true;
      try{
        const chosen=await pickPath({kind:'file',title:'Choose audio file for Track A1',filter:'Audio files (*.mp3;*.wav;*.m4a;*.aac;*.ogg;*.flac)|*.mp3;*.wav;*.m4a;*.aac;*.ogg;*.flac|All files (*.*)|*.*'});
        if(chosen&&await projPost('proj-add-audio',{project:proj.id,path:chosen,addToTimeline:true,offset:tlPlay.time||0}))toast('Added audio clip to Track A1.');
      }catch(err){toast(err.message)}finally{b.disabled=false}
      return;
    }
    if(d.tladdaudiobin&&proj){
      const ac=tlAudioById(proj,d.tladdaudiobin);
      if(!ac)return;
      const aItems=tlAudioItems(proj).slice();
      const newId=Math.random().toString(36).slice(2,12);
      aItems.push({id:newId,audioId:ac.id,offset:Math.round((tlPlay.time||0)*100)/100,in:0,out:ac.duration,volume:1,muted:false});
      tlSelTrack='a1';tlSelItemId=newId;
      if(await tlSaveTracks(proj,null,aItems))toast('Added "'+ac.name+'" to Track A1.');
      return;
    }
    if(d.tlrmaudio&&proj){
      const ac=tlAudioById(proj,d.tlrmaudio);
      if(!ac||!confirm(`Remove audio "${ac.name}" from project "${proj.name}"?`))return;
      if(await projPost('proj-remove-audio',{project:proj.id,audioId:ac.id,deleteFile:true}))toast('Audio removed from project.');
      return;
    }
    if(d.tladdmedia!==undefined&&proj){
      b.disabled=true;
      try{
        const chosen=await pickPath({kind:'file',title:'Choose image / PNG for Project Bin & Track OV1',filter:'Image files (*.png;*.jpg;*.jpeg;*.webp)|*.png;*.jpg;*.jpeg;*.webp|All files (*.*)|*.*'});
        if(chosen&&await projPost('proj-add-media',{project:proj.id,path:chosen,addToTimeline:true,offset:tlPlay.time||0,duration:4}))toast('Added media overlay to Project Bin & Track OV1.');
      }catch(err){toast(err.message)}finally{b.disabled=false}
      return;
    }
    if(d.tladdmediabin&&proj){
      const mc=tlMediaById(proj,d.tladdmediabin);
      if(!mc)return;
      const ovItems=tlOvItems(proj).slice();
      const newId=Math.random().toString(36).slice(2,12);
      ovItems.push({id:newId,mediaId:mc.id,offset:Math.round((tlPlay.time||0)*100)/100,duration:4,x:0.08,y:0.08,scale:0.32,opacity:1,animIn:'fade',animOut:'fade',animDur:0.4,hidden:false});
      tlSelTrack='ov1';tlSelItemId=newId;
      if(await tlSaveTracks(proj,null,null,{ovItems}))toast(`Added ${mc.name} to Track OV1.`);
      return;
    }
    if(d.tlrmmedia&&proj){
      const mc=tlMediaById(proj,d.tlrmmedia);
      if(!mc||!confirm(`Remove media ${mc.name} from project ${proj.name}?`))return;
      if(await projPost('proj-remove-media',{project:proj.id,mediaId:mc.id,deleteFile:true}))toast('Media removed from project.');
      return;
    }
    if(d.tleditmedia&&proj){
      if(typeof imgEdOpenWithMedia==='function'){imgEdOpenWithMedia(proj.id,d.tleditmedia);return}
      return;
    }
    if(d.tlgrabframe!==undefined&&proj){
      const v=$('#tlVideo');
      if(!v||!v.videoWidth||!v.videoHeight){toast('Wait for the video preview frame to load first.');return}
      const c=document.createElement('canvas');c.width=v.videoWidth;c.height=v.videoHeight;
      c.getContext('2d').drawImage(v,0,0,c.width,c.height);
      const dataUrl=c.toDataURL('image/png');
      if(typeof imgEdOpenWithFrame==='function'){imgEdOpenWithFrame(proj.id,dataUrl);return}
      return;
    }
    if(d.tlclipfx&&proj){
      const id=d.tlclipfx;
      if(tlSelTrack==='v1'&&tlSelItemId===id)tlShowClipFx=!tlShowClipFx;
      else{tlSelTrack='v1';tlSelItemId=id;tlShowClipFx=true}
      renderProjectsView();
      return;
    }
    if(d.tlfxapply!==undefined&&proj&&tlSelTrack==='v1'&&tlSelItemId){
      const items=tlItems(proj).slice(),it=items.find(x=>x.id===tlSelItemId);
      if(!it)return;
      const volPct=parseFloat($('#tlFxVol')?.value??'100');
      const fiOn=!!$('#tlFxFadeInOn')?.checked;
      const foOn=!!$('#tlFxFadeOutOn')?.checked;
      const fi=fiOn?Math.max(0.1,Math.min(10,parseFloat($('#tlFxFadeIn')?.value||'1')||1)):0;
      const fo=foOn?Math.max(0.1,Math.min(10,parseFloat($('#tlFxFadeOut')?.value||'1')||1)):0;
      it.volume=Math.max(0,Math.min(2,(isNaN(volPct)?100:volPct)/100));
      it.fadeIn=Math.round(fi*10)/10;
      it.fadeOut=Math.round(fo*10)/10;
      await tlSaveTracks(proj,items,null);toast('Applied clip volume & audio fade effects.');return;
    }
    if(d.tlfxreset!==undefined&&proj&&tlSelTrack==='v1'&&tlSelItemId){
      const items=tlItems(proj).slice(),it=items.find(x=>x.id===tlSelItemId);
      if(!it)return;
      it.volume=1;it.fadeIn=0;it.fadeOut=0;
      await tlSaveTracks(proj,items,null);toast('Reset clip effects to default.');return;
    }
    if(d.tltrackmute&&proj){
      if(d.tltrackmute==='video'){
        const cur=!!tlTrack(proj,'video').muted;
        await tlSaveTracks(proj,null,null,{vMuted:!cur});
      }else if(d.tltrackmute==='overlay'){
        const cur=!!tlTrack(proj,'overlay').muted;
        await tlSaveTracks(proj,null,null,{ovMuted:!cur});
      }else{
        const cur=!!tlTrack(proj,'audio').muted;
        await tlSaveTracks(proj,null,null,{aMuted:!cur});
      }
      return;
    }
    if(d.tlimportrec!==undefined&&proj){
      const sel=$('#tlImportRec'),recId=sel?.value;
      if(!recId){toast('Pick a recording to import first.');return}
      if(await projPost('proj-add-recording',{project:proj.id,recId,addToTimeline:true}))toast('Imported recording + FPS data into project.');
      return;
    }
    if(d.tltoggle!==undefined&&proj){
      const v=$('#tlVideo');if(!v||!tlItems(proj).length)return;
      if(tlPlay.playing){v.pause();const au=$('#tlAudio');if(au)au.pause();tlPlay.playing=false;tlUpdatePlayheadUI(proj)}
      else{
        if(tlPlay.time>=tlTotalDur(proj)-0.08)tlPlay.time=0;
        tlPlay.playing=true;
        tlLoadPlayhead(proj,tlPlay.time,true);
      }
      return;
    }
    if(d.tlstart!==undefined&&proj){tlPlay.playing=false;const v=$('#tlVideo');if(v)v.pause();const au=$('#tlAudio');if(au)au.pause();tlLoadPlayhead(proj,0,false);return}
    if(d.tlprev!==undefined&&proj){
      const items=tlItems(proj);if(!items.length)return;
      const targetIdx=Math.max(0,tlPlay.itemIdx-1);
      tlLoadPlayhead(proj,items[targetIdx].offset,tlPlay.playing);return;
    }
    if(d.tlnext!==undefined&&proj){
      const items=tlItems(proj);if(!items.length)return;
      const targetIdx=Math.min(items.length-1,tlPlay.itemIdx+1);
      tlLoadPlayhead(proj,items[targetIdx].offset,tlPlay.playing);return;
    }
    if(d.tlsplit!==undefined&&proj){await tlSplitAtPlayhead(proj);return}
    if(d.tlmove!==undefined&&proj&&tlSelTrack==='v1'&&tlSelItemId){
      const delta=parseInt(d.tlmove,10),items=tlItems(proj).slice();
      const idx=items.findIndex(it=>it.id===tlSelItemId);
      if(idx<0||idx+delta<0||idx+delta>=items.length)return;
      const [moved]=items.splice(idx,1);items.splice(idx+delta,0,moved);
      await tlSaveTracks(proj,items,null);return;
    }
    if(d.tldup!==undefined&&proj&&tlSelTrack==='v1'&&tlSelItemId){
      const items=tlItems(proj).slice(),idx=items.findIndex(it=>it.id===tlSelItemId);
      if(idx<0)return;
      const copy={...items[idx],id:Math.random().toString(36).slice(2,12),transition:'none',transitionDuration:0};
      items.splice(idx+1,0,copy);tlSelItemId=copy.id;
      await tlSaveTracks(proj,items,null);return;
    }
    if(d.tlremove!==undefined&&proj&&tlSelItemId){
      if(tlSelTrack==='a1'){
        const aItems=tlAudioItems(proj).filter(it=>it.id!==tlSelItemId);
        tlSelItemId=null;
        await tlSaveTracks(proj,null,aItems);return;
      }
      const items=tlItems(proj).filter(it=>it.id!==tlSelItemId);
      if(tlSelTrack==='ov1'){
        const ovItems=tlOvItems(proj).filter(x=>x.id!==tlSelItemId);
        tlSelItemId=null;
        await tlSaveTracks(proj,null,null,{ovItems});return;
      }
      tlSelItemId=null;tlPlay={playing:false,time:0,itemIdx:0,clipId:null,audioId:null,audioItemId:null};
      await tlSaveTracks(proj,items,null);return;
    }
    if(d.tlsetin!==undefined&&proj&&tlSelTrack==='v1'&&tlSelItemId){
      const hit=tlItemAtTime(proj,tlPlay.time);
      if(hit&&hit.item.id===tlSelItemId){const inp=document.querySelector('[data-tlin]');if(inp)inp.value=recClock(hit.local)}
      else toast('Scrub the playhead inside the selected clip first.');
      return;
    }
    if(d.tlsetout!==undefined&&proj&&tlSelTrack==='v1'&&tlSelItemId){
      const hit=tlItemAtTime(proj,tlPlay.time);
      if(hit&&hit.item.id===tlSelItemId){const inp=document.querySelector('[data-tlout]');if(inp)inp.value=recClock(hit.local)}
      else toast('Scrub the playhead inside the selected clip first.');
      return;
    }
    if(d.tlresettrim!==undefined&&proj&&tlSelTrack==='v1'&&tlSelItemId){
      const items=tlItems(proj).slice(),it=items.find(x=>x.id===tlSelItemId),cl=it&&tlClipById(proj,it.clipId);
      if(!it||!cl)return;
      it.in=0;it.out=cl.duration;
      await tlSaveTracks(proj,items,null);toast('Reset clip to full length.');return;
    }
    if(d.tlapplytrim!==undefined&&proj&&tlSelTrack==='v1'&&tlSelItemId){
      const items=tlItems(proj).slice(),it=items.find(x=>x.id===tlSelItemId),cl=it&&tlClipById(proj,it.clipId);
      if(!it||!cl)return;
      const ni=recParse(document.querySelector('[data-tlin]')?.value);
      const no=recParse(document.querySelector('[data-tlout]')?.value);
      if(isNaN(ni)||isNaN(no)||ni<0||no<=ni+0.1){toast('Set Out time after In time.');return}
      it.in=ni;it.out=Math.min(no,cl.duration||no);
      await tlSaveTracks(proj,items,null);toast('Updated clip trim on timeline.');return;
    }
    if(d.tlapplytrans!==undefined&&proj&&tlSelTrack==='v1'&&tlSelItemId){
      const items=tlItems(proj).slice(),it=items.find(x=>x.id===tlSelItemId);
      if(!it)return;
      const trVal=document.querySelector('[data-tltrans]')?.value||'none';
      const tdVal=parseFloat(document.querySelector('[data-tltransdur]')?.value||'0.5');
      it.transition=trVal;
      it.transitionDuration=trVal==='none'?0:Math.max(0.2,Math.min(2.5,isNaN(tdVal)?0.5:tdVal));
      await tlSaveTracks(proj,items,null);toast('Updated clip transition.');return;
    }
    if(d.tlasetoffset!==undefined&&proj&&tlSelTrack==='a1'&&tlSelItemId){
      const inp=document.querySelector('[data-tlaoffset]');if(inp)inp.value=recClock(tlPlay.time);return;
    }
    if(d.tlaapply!==undefined&&proj&&tlSelTrack==='a1'&&tlSelItemId){
      const aItems=tlAudioItems(proj).slice(),it=aItems.find(x=>x.id===tlSelItemId),ac=it&&tlAudioById(proj,it.audioId);
      if(!it||!ac)return;
      const off=recParse(document.querySelector('[data-tlaoffset]')?.value);
      const ni=recParse(document.querySelector('[data-tlain]')?.value);
      const no=recParse(document.querySelector('[data-tlaout]')?.value);
      const volPct=parseFloat(document.querySelector('[data-tlavol]')?.value||'100');
      const muted=!!document.querySelector('[data-tlamute]')?.checked;
      if(isNaN(off)||off<0||isNaN(ni)||isNaN(no)||ni<0||no<=ni+0.1){toast('Check audio start, In, and Out times.');return}
      it.offset=off;it.in=ni;it.out=Math.min(no,ac.duration||no);
      it.volume=Math.max(0,Math.min(2,(isNaN(volPct)?100:volPct)/100));
      it.muted=muted;
      await tlSaveTracks(proj,null,aItems);toast('Updated audio clip on Track A1.');return;
    }
    if(d.tlovsetoffset!==undefined&&proj&&tlSelTrack==='ov1'&&tlSelItemId){
      const inp=document.querySelector('[data-tlovoffset]');if(inp)inp.value=recClock(tlPlay.time);return;
    }
    if(d.tlovpin&&proj){
      const ovItems=tlOvItems(proj).map(x=>({...x}));
      const it=ovItems.find(x=>x.id===d.tlovpin);
      if(!it)return;
      tlSelTrack='ov1';tlSelItemId=it.id;
      if(it.pinClipId){
        it.pinClipId=null;it.pinOffset=null;
        await tlSaveTracks(proj,null,null,{ovItems});
        toast('Unpinned overlay — you can now move it freely on OV1.');
      }else{
        const vItems=tlItems(proj);
        if(!vItems.length){toast('Add a video clip on Track V1 first to pin this overlay.');return;}
        let host=vItems.find(v=>it.offset>=v.offset-0.01&&it.offset<v.offset+v.duration);
        if(!host){
          // Pick nearest V1 clip if overlay starts right at end or slightly outside
          host=vItems.reduce((best,v)=>{const bd=Math.abs(it.offset-best.offset),vd=Math.abs(it.offset-v.offset);return vd<bd?v:best;},vItems[0]);
        }
        it.pinClipId=host.id;
        it.pinOffset=Math.max(0,Math.round((it.offset-host.offset)*100)/100);
        const cl=tlClipById(proj,host.clipId);
        await tlSaveTracks(proj,null,null,{ovItems});
        toast(`Pinned to "${cl?.name||'clip'}" (+${recClock(it.pinOffset)}).`);
      }
      return;
    }
    if(d.tlovdup!==undefined&&proj&&tlSelTrack==='ov1'&&tlSelItemId){
      const ovItems=tlOvItems(proj).slice(),it=ovItems.find(x=>x.id===tlSelItemId);
      if(!it)return;
      const copy={...it,id:Math.random().toString(36).slice(2,12),offset:Math.round((it.offset+it.duration)*10)/10,pinClipId:null,pinOffset:null};
      ovItems.push(copy);tlSelItemId=copy.id;
      await tlSaveTracks(proj,null,null,{ovItems});toast('Duplicated overlay on Track OV1.');return;
    }
    if(d.tlovapply!==undefined&&proj&&tlSelTrack==='ov1'&&tlSelItemId){
      const ovItems=tlOvItems(proj).slice(),it=ovItems.find(x=>x.id===tlSelItemId);
      if(!it)return;
      const off=recParse(document.querySelector('[data-tlovoffset]')?.value);
      const dur=parseFloat(document.querySelector('[data-tlovdur]')?.value||'4');
      const xp=parseFloat(document.querySelector('[data-tlovx]')?.value||'8');
      const yp=parseFloat(document.querySelector('[data-tlovy]')?.value||'8');
      const sp=parseFloat(document.querySelector('[data-tlovscale]')?.value||'32');
      const op=parseFloat(document.querySelector('[data-tlovop]')?.value||'100');
      const aIn=document.querySelector('[data-tlovanimin]')?.value||'fade';
      const aOut=document.querySelector('[data-tlovanimout]')?.value||'fade';
      const aDur=parseFloat(document.querySelector('[data-tlovanimdur]')?.value||'0.4');
      const hid=!!document.querySelector('[data-tlovhide]')?.checked;
      if(isNaN(off)||off<0||isNaN(dur)||dur<0.2){toast('Check overlay start and duration.');return}
      it.offset=off;it.duration=Math.round(dur*10)/10;
      it.x=Math.max(0,Math.min(0.95,(isNaN(xp)?8:xp)/100));
      it.y=Math.max(0,Math.min(0.95,(isNaN(yp)?8:yp)/100));
      it.scale=Math.max(0.05,Math.min(1.5,(isNaN(sp)?32:sp)/100));
      it.opacity=Math.max(0.05,Math.min(1,(isNaN(op)?100:op)/100));
      it.animIn=aIn;it.animOut=aOut;
      it.animDur=Math.max(0.1,Math.min(2,isNaN(aDur)?0.4:aDur));
      it.hidden=hid;
      await tlSaveTracks(proj,null,null,{ovItems});toast('Updated media overlay on Track OV1.');return;
    }
    if(d.tlpreviewfps!==undefined&&proj){
      tlPreviewFps=!tlPreviewFps;
      renderProjectsView();
      return;
    }
    if(d.tlfpsreset!==undefined&&proj){
      tlFpsBox={x:0.017,y:0.026,scale:1};
      tlFpsPos='top-left';
      tlSaveFpsBox();
      const sel=$('#tlFpsPos');if(sel)sel.value='top-left';
      tlUpdateFpsOverlay(proj);
      toast('Reset FPS overlay position and size.');
      return;
    }
    if(d.tlexport!==undefined&&proj){
      const name=$('#tlExportName')?.value||proj.name+' edit';
      const burn=!!$('#tlBurnFps')?.checked;
      const pos=$('#tlFpsPos')?.value||'top-left';
      const payload={project:proj.id,name,burnFps:burn,fpsPosition:pos};
      if(burn){
        payload.fpsX=Math.round(tlFpsBox.x*10000)/10000;
        payload.fpsY=Math.round(tlFpsBox.y*10000)/10000;
        payload.fpsScale=Math.round(tlFpsBox.scale*100)/100;
      }
      if(await projPost('proj-export',payload))toast('Exporting timeline'+(burn?' with burned-in FPS overlay':'')+'…');
      return;
    }
  }

  // Click on V1 timeline block
  const block=e.target.closest('.tl-block[data-tlitem]');
  if(block&&typeof recSubTab!=='undefined'&&recSubTab==='projects'){
    const proj=activeProject();
    if(!proj)return;
    tlSelTrack='v1';tlSelItemId=block.dataset.tlitem;
    const it=tlItems(proj).find(x=>x.id===tlSelItemId);
    if(it)tlPlay.time=it.offset;
    renderProjectsView();
    return;
  }

  // Click on A1 audio block
  const ablock=e.target.closest('.tl-ablock[data-tlaudioitem]');
  if(ablock&&typeof recSubTab!=='undefined'&&recSubTab==='projects'){
    const proj=activeProject();
    if(!proj)return;
    tlSelTrack='a1';tlSelItemId=ablock.dataset.tlaudioitem;
    const it=tlAudioItems(proj).find(x=>x.id===tlSelItemId);
    if(it)tlPlay.time=it.offset;
    renderProjectsView();
    return;
  }

  // Click on ruler or FPS lane to seek playhead
  const seekEl=e.target.closest('#tlRuler,#tlFpsLane');
  if(seekEl&&typeof recSubTab!=='undefined'&&recSubTab==='projects'){
    const proj=activeProject();
    if(!proj||!tlItems(proj).length)return;
    const rect=seekEl.getBoundingClientRect();
    const frac=Math.max(0,Math.min(1,(e.clientX-rect.left)/rect.width));
    tlLoadPlayhead(proj,frac*tlTotalDur(proj),tlPlay.playing);
  }
});

// Refresh bottom-right export dock "Timeline" link when navigating between pages
document.addEventListener('click',e=>{
  if(e.target.closest('nav button[data-page],button[data-recsubtab]')){
    setTimeout(()=>{if(tlDockJobs.length)tlRenderExportDock(tlDockJobs)},40);
  }
});

// Interactive drag-to-move and corner-drag-to-resize for the FPS overlay preview
document.addEventListener('pointerdown',e=>{
  const ov=e.target.closest('#tlFpsOverlay');
  if(!ov)return;
  const stage=$('#tlVideoStage');
  if(!stage)return;
  e.preventDefault();
  const isResize=!!e.target.closest('#tlFpsResize');
  const rect=stage.getBoundingClientRect();
  ov.classList.add('active');
  try{ov.setPointerCapture(e.pointerId)}catch(err){}
  tlFpsDrag={
    mode:isResize?'resize':'move',
    pointerId:e.pointerId,
    startX:e.clientX,
    startY:e.clientY,
    origX:tlFpsBox.x,
    origY:tlFpsBox.y,
    origScale:tlFpsBox.scale,
    stageW:rect.width||640,
    stageH:rect.height||360,
  };
});

document.addEventListener('pointermove',e=>{
  if(!tlFpsDrag)return;
  const ov=$('#tlFpsOverlay'),stage=$('#tlVideoStage');
  if(!ov||!stage)return;
  const dx=e.clientX-tlFpsDrag.startX;
  const dy=e.clientY-tlFpsDrag.startY;
  if(tlFpsDrag.mode==='move'){
    const maxX=Math.max(0,1-(ov.offsetWidth/tlFpsDrag.stageW));
    const maxY=Math.max(0,1-(ov.offsetHeight/tlFpsDrag.stageH));
    tlFpsBox.x=Math.max(0,Math.min(maxX,tlFpsDrag.origX+(dx/tlFpsDrag.stageW)));
    tlFpsBox.y=Math.max(0,Math.min(maxY,tlFpsDrag.origY+(dy/tlFpsDrag.stageH)));
    tlFpsPos='custom';
    const sel=$('#tlFpsPos');if(sel)sel.value='custom';
  }else{
    const delta=(dx+dy*0.5)/160;
    tlFpsBox.scale=Math.max(0.5,Math.min(2.5,tlFpsDrag.origScale+delta));
  }
  tlUpdateFpsOverlay(activeProject());
});

document.addEventListener('pointerup',e=>{
  if(!tlFpsDrag)return;
  const ov=$('#tlFpsOverlay');
  if(ov){
    ov.classList.remove('active');
    try{ov.releasePointerCapture(tlFpsDrag.pointerId)}catch(err){}
  }
  tlFpsDrag=null;
  tlSaveFpsBox();
});

window.addEventListener('resize',()=>{
  if(page==='recordings'&&typeof recSubTab!=='undefined'&&recSubTab==='projects'&&tlPreviewFps){
    tlUpdateFpsOverlay(activeProject());
  }
});

document.addEventListener('change',e=>{
  if(page!=='recordings')return;
  if(e.target.id==='tlProjSelect'){
    const select=e.target,target=select.value;
    select.disabled=true;
    tlPlay.playing=false;$('#tlVideo')?.pause();$('#tlAudio')?.pause();
    tlSaveProject(false).then(ok=>{
      select.disabled=false;
      if(!ok){select.value=tlOpenId;return}
      projSelectedId=target;
      renderProjectsView();
    });
    return;
  }
  if(e.target.id==='tlBurnFps'){
    tlBurnFps=!!e.target.checked;
    if(tlBurnFps)tlPreviewFps=true;
    renderProjectsView();
  }
  if(e.target.id==='tlFpsPos'){
    tlFpsPos=e.target.value;
    if(tlFpsPos!=='custom'){
      tlApplyPresetBox(tlFpsPos);
      tlUpdateFpsOverlay(activeProject());
    }
  }
  if(e.target.matches('[data-tltrans]')){
    const durInp=document.querySelector('[data-tltransdur]');
    if(durInp)durInp.disabled=e.target.value==='none';
  }
  if(e.target.id==='tlFxFadeInOn'){
    const s=$('#tlFxFadeIn'),v=$('#tlFxFadeInVal');
    if(s)s.disabled=!e.target.checked;
    if(v)v.textContent=e.target.checked?(parseFloat(s?.value||'1').toFixed(1)+'s'):'Off';
  }
  if(e.target.id==='tlFxFadeOutOn'){
    const s=$('#tlFxFadeOut'),v=$('#tlFxFadeOutVal');
    if(s)s.disabled=!e.target.checked;
    if(v)v.textContent=e.target.checked?(parseFloat(s?.value||'1').toFixed(1)+'s'):'Off';
  }
});

document.addEventListener('input',e=>{
  if(page!=='recordings')return;
  if(e.target.id==='tlGlassOpacity'){
    tlGlass.opacity=Math.max(5,Math.min(90,parseInt(e.target.value,10)||36));
    tlApplyGlass();
    tlSaveGlass();
    return;
  }
  if(e.target.id==='tlFxVol'){
    const lbl=$('#tlFxVolVal');if(lbl)lbl.textContent=e.target.value+'%';
    const v=$('#tlVideo');if(v)v.volume=Math.max(0,Math.min(1,(parseFloat(e.target.value)||0)/100));
    return;
  }
  if(e.target.id==='tlFxFadeIn'){
    const lbl=$('#tlFxFadeInVal');if(lbl)lbl.textContent=parseFloat(e.target.value).toFixed(1)+'s';
    return;
  }
  if(e.target.id==='tlFxFadeOut'){
    const lbl=$('#tlFxFadeOutVal');if(lbl)lbl.textContent=parseFloat(e.target.value).toFixed(1)+'s';
    return;
  }
  if(e.target.id==='tlZoomRange'){
    tlZoom=parseFloat(e.target.value)||1;
    renderProjectsView();
  }
});

// Smart Drag & Drop: Project Bin videos -> V1 (left/right/between clips), images -> OV1, audio -> A1, and V1 reorder
function tlClearDropIndicators(){
  document.querySelectorAll('.tl-track-lane.drag-over').forEach(el=>el.classList.remove('drag-over'));
  document.querySelectorAll('.tl-drop-line').forEach(el=>el.remove());
}
function tlComputeV1DropSlot(lane,clientX){
  const blocks=[...lane.querySelectorAll('.tl-block[data-tlidx]')];
  const laneRect=lane.getBoundingClientRect();
  if(!blocks.length)return {idx:0,x:2,label:'Place on V1'};
  for(let i=0;i<blocks.length;i++){
    const r=blocks[i].getBoundingClientRect();
    const mid=r.left+r.width/2;
    if(clientX<mid){
      return {idx:i,x:Math.max(2,r.left-laneRect.left),label:i===0?'Insert at start':`Insert before #${i+1}`};
    }
    if(clientX<=r.right){
      return {idx:i+1,x:Math.min(laneRect.width-4,r.right-laneRect.left),label:i===blocks.length-1?'Append after last':`Insert between #${i+1} & #${i+2}`};
    }
  }
  const lastR=blocks[blocks.length-1].getBoundingClientRect();
  return {idx:blocks.length,x:Math.min(laneRect.width-4,lastR.right-laneRect.left),label:'Append to end'};
}
function tlShowDropLine(lane,x,kindClass,label){
  let line=lane.querySelector('.tl-drop-line');
  if(!line){
    line=document.createElement('div');
    line.className='tl-drop-line'+(kindClass?' '+kindClass:'');
    line.innerHTML='<span class="tl-drop-tag"></span>';
    lane.appendChild(line);
  }
  line.style.left=Math.max(2,x)+'px';
  const tag=line.querySelector('.tl-drop-tag');
  if(tag){
    tag.textContent=label||'';
    const laneW=lane.getBoundingClientRect().width;
    tag.style.left=(x>laneW-140)?'-130px':'6px';
  }
}

document.addEventListener('dragstart',e=>{
  if(page!=='recordings'||typeof recSubTab==='undefined'||recSubTab!=='projects')return;
  const block=e.target.closest('.tl-block[data-tlidx]');
  if(block){
    tlDrag={kind:'item',itemIdx:parseInt(block.dataset.tlidx,10),clipId:null,mediaId:null,audioId:null};
    block.classList.add('dragging');
    e.dataTransfer.effectAllowed='move';
    e.dataTransfer.setData('text/plain','tl-item');
    return;
  }
  const vCard=e.target.closest('.tl-clip-card[data-binclip]');
  if(vCard){
    tlDrag={kind:'bin-video',itemIdx:-1,clipId:vCard.dataset.binclip,mediaId:null,audioId:null};
    e.dataTransfer.effectAllowed='copy';
    e.dataTransfer.setData('text/plain','bin-video');
    return;
  }
  const mCard=e.target.closest('.tl-clip-card[data-binmedia]');
  if(mCard){
    tlDrag={kind:'bin-media',itemIdx:-1,clipId:null,mediaId:mCard.dataset.binmedia,audioId:null};
    e.dataTransfer.effectAllowed='copy';
    e.dataTransfer.setData('text/plain','bin-media');
    return;
  }
  const aCard=e.target.closest('.tl-clip-card[data-binaudio]');
  if(aCard){
    tlDrag={kind:'bin-audio',itemIdx:-1,clipId:null,mediaId:null,audioId:aCard.dataset.binaudio};
    e.dataTransfer.effectAllowed='copy';
    e.dataTransfer.setData('text/plain','bin-audio');
  }
});

document.addEventListener('dragend',()=>{
  document.querySelectorAll('.tl-block.dragging').forEach(el=>el.classList.remove('dragging'));
  tlClearDropIndicators();
  tlDrag={kind:null,itemIdx:-1,clipId:null,mediaId:null,audioId:null};
});

document.addEventListener('dragover',e=>{
  if(!tlDrag.kind)return;
  const scroll=e.target.closest('#tlScroll');
  if(!scroll)return;
  e.preventDefault();
  const proj=activeProject();
  const total=proj?Math.max(1,tlTotalDur(proj)):10;
  if(tlDrag.kind==='bin-media'){
    const ovLane=$('#tlOvLane');if(!ovLane)return;
    document.querySelectorAll('.tl-track-lane.drag-over').forEach(el=>{if(el!==ovLane)el.classList.remove('drag-over')});
    ovLane.classList.add('drag-over');
    const r=ovLane.getBoundingClientRect();
    const x=Math.max(0,Math.min(r.width,e.clientX-r.left));
    const t=r.width>0?(x/r.width)*total:0;
    tlShowDropLine(ovLane,x,'ov','OV1 @ '+recClock(t));
  }else if(tlDrag.kind==='bin-audio'){
    const aLane=$('#tlAudioLane');if(!aLane)return;
    document.querySelectorAll('.tl-track-lane.drag-over').forEach(el=>{if(el!==aLane)el.classList.remove('drag-over')});
    aLane.classList.add('drag-over');
    const r=aLane.getBoundingClientRect();
    const x=Math.max(0,Math.min(r.width,e.clientX-r.left));
    const t=r.width>0?(x/r.width)*total:0;
    tlShowDropLine(aLane,x,'audio','A1 @ '+recClock(t));
  }else{
    const vLane=$('#tlVideoLane');if(!vLane)return;
    document.querySelectorAll('.tl-track-lane.drag-over').forEach(el=>{if(el!==vLane)el.classList.remove('drag-over')});
    vLane.classList.add('drag-over');
    const slot=tlComputeV1DropSlot(vLane,e.clientX);
    tlShowDropLine(vLane,slot.x,'',slot.label);
  }
});

document.addEventListener('dragleave',e=>{
  const scroll=e.target.closest('#tlScroll');
  if(scroll&&!scroll.contains(e.relatedTarget))tlClearDropIndicators();
});

document.addEventListener('drop',async e=>{
  if(!tlDrag.kind)return;
  const scroll=e.target.closest('#tlScroll');
  if(!scroll)return;
  e.preventDefault();
  tlClearDropIndicators();
  const proj=activeProject();
  if(!proj)return;
  const total=Math.max(1,tlTotalDur(proj));

  if(tlDrag.kind==='bin-media'&&tlDrag.mediaId){
    const ovLane=$('#tlOvLane');
    const mc=tlMediaById(proj,tlDrag.mediaId);
    if(!mc)return;
    const r=ovLane?ovLane.getBoundingClientRect():scroll.getBoundingClientRect();
    const x=Math.max(0,Math.min(r.width,e.clientX-r.left));
    const dropT=r.width>0&&tlTotalDur(proj)>0?Math.max(0,Math.round(((x/r.width)*total)*10)/10):0;
    const ovItems=tlOvItems(proj).slice();
    const dur=tlTotalDur(proj)>0?Math.min(4,Math.max(1.5,Math.round((Math.max(1.5,tlTotalDur(proj)-dropT))*10)/10)):4;
    const newOv={id:Math.random().toString(36).slice(2,12),mediaId:mc.id,offset:dropT,duration:dur,x:0.08,y:0.08,scale:0.32,opacity:1,animIn:'fade',animOut:'fade',animDur:0.4,hidden:false,pinClipId:null,pinOffset:null};
    ovItems.push(newOv);
    tlSelTrack='ov1';tlSelItemId=newOv.id;
    await tlSaveTracks(proj,null,null,{ovItems});
    toast(`Placed "${mc.name}" on Track OV1 at ${recClock(dropT)}.`);
  }else if(tlDrag.kind==='bin-audio'&&tlDrag.audioId){
    const aLane=$('#tlAudioLane');
    const ac=tlAudioById(proj,tlDrag.audioId);
    if(!ac)return;
    const r=aLane?aLane.getBoundingClientRect():scroll.getBoundingClientRect();
    const x=Math.max(0,Math.min(r.width,e.clientX-r.left));
    const dropT=r.width>0&&tlTotalDur(proj)>0?Math.max(0,Math.round(((x/r.width)*total)*10)/10):0;
    const aItems=tlAudioItems(proj).slice();
    const newA={id:Math.random().toString(36).slice(2,12),audioId:ac.id,offset:dropT,in:0,out:ac.duration,volume:1,muted:false};
    aItems.push(newA);
    tlSelTrack='a1';tlSelItemId=newA.id;
    await tlSaveTracks(proj,null,aItems);
    toast(`Placed "${ac.name}" on Track A1 at ${recClock(dropT)}.`);
  }else{
    const vLane=$('#tlVideoLane');
    const items=tlItems(proj).slice();
    const slot=vLane?tlComputeV1DropSlot(vLane,e.clientX):{idx:items.length};
    let targetIdx=slot.idx;
    if(tlDrag.kind==='item'&&tlDrag.itemIdx>=0){
      const from=tlDrag.itemIdx;
      if(targetIdx===from||targetIdx===from+1){tlDrag={kind:null,itemIdx:-1,clipId:null,mediaId:null,audioId:null};return;}
      const [moved]=items.splice(from,1);
      if(targetIdx>from)targetIdx--;
      items.splice(Math.max(0,Math.min(items.length,targetIdx)),0,moved);
      await tlSaveTracks(proj,items,null);
    }else if(tlDrag.kind==='bin-video'&&tlDrag.clipId){
      const cl=tlClipById(proj,tlDrag.clipId);
      if(!cl)return;
      const newItem={id:Math.random().toString(36).slice(2,12),clipId:cl.id,in:0,out:cl.duration,transition:'none',transitionDuration:0,volume:1,fadeIn:0,fadeOut:0};
      items.splice(Math.max(0,Math.min(items.length,targetIdx)),0,newItem);
      tlSelTrack='v1';tlSelItemId=newItem.id;
      await tlSaveTracks(proj,items,null);
      toast(`Inserted "${cl.name}" on Track V1.`);
    }
  }
  tlDrag={kind:null,itemIdx:-1,clipId:null,mediaId:null,audioId:null};
});

// Interactive 16-frame mouse hover-scrubbing for Project Bin & Recordings thumbnails ([data-strip])
(function(){
  const FRAMES=16;
  const loadedStrips=new Set();
  let activeEl=null,lastClientX=0;
  function stopPreview(el){
    const target=el||activeEl;
    if(target){
      target.classList.remove('scrubbing');
      const tm=target.querySelector('.strip-time');
      if(tm)tm.classList.remove('show');
    }
    if(!el||el===activeEl)activeEl=null;
  }
  function scrubAt(el,clientX){
    const prev=el.querySelector('.strip-preview');
    if(!prev)return;
    const r=el.getBoundingClientRect();
    if(r.width<=0)return;
    const frac=Math.max(0,Math.min(1,(clientX-r.left)/r.width));
    const idx=Math.min(FRAMES-1,Math.floor(frac*FRAMES));
    const posPct=(idx/(FRAMES-1))*100;
    prev.style.backgroundPosition=posPct.toFixed(3)+'% 0%';
    const bar=el.querySelector('.strip-bar>span');
    if(bar)bar.style.width=(frac*100).toFixed(2)+'%';
    const cur=el.querySelector('.strip-cursor');
    if(cur)cur.style.left=(frac*100).toFixed(2)+'%';
    const tm=el.querySelector('.strip-time');
    const dur=parseFloat(el.dataset.dur||'0');
    if(tm&&dur>0){
      const sec=frac*dur;
      tm.textContent=(typeof recClock==='function'?recClock(sec):Math.round(sec)+'s');
      tm.style.left=Math.max(18,Math.min(82,frac*100)).toFixed(1)+'%';
      tm.classList.add('show');
    }
  }
  function startPreview(el,clientX){
    const url=el.dataset.strip;
    if(!url)return;
    stopPreview();
    activeEl=el;
    lastClientX=clientX;
    const activate=()=>{
      if(activeEl!==el||!el.isConnected)return;
      const prev=el.querySelector('.strip-preview');
      if(!prev)return;
      prev.style.backgroundImage=`url("${url}")`;
      el.classList.add('scrubbing');
      scrubAt(el,lastClientX);
    };
    if(loadedStrips.has(url)){activate();return;}
    const img=new Image();
    img.onload=()=>{loadedStrips.add(url);activate();};
    img.src=url;
  }
  document.addEventListener('mouseover',e=>{
    const el=e.target.closest('[data-strip]');
    if(!el||el===activeEl)return;
    startPreview(el,e.clientX);
  });
  document.addEventListener('mousemove',e=>{
    if(!activeEl)return;
    const el=e.target.closest('[data-strip]');
    if(el!==activeEl){stopPreview(activeEl);if(el)startPreview(el,e.clientX);return;}
    lastClientX=e.clientX;
    if(activeEl.classList.contains('scrubbing'))scrubAt(activeEl,e.clientX);
  });
  document.addEventListener('mouseout',e=>{
    if(!activeEl)return;
    const to=e.relatedTarget;
    if(to&&activeEl.contains(to))return;
    stopPreview(activeEl);
  });
  document.addEventListener('dragstart',()=>stopPreview());
})();

// Timeline Track V1 live hover-scrubbing: moving across any V1 clip previews that exact frame in the monitor
(function(){
  let hovering=false,hoverClipId=null,lastSeekAt=0,pendingSeek=null,seekTimer=0;
  function getScrubLine(lane){
    let line=lane.querySelector('.tl-hover-scrub');
    if(!line){
      line=document.createElement('div');
      line.className='tl-hover-scrub';
      line.innerHTML='<span class="tl-hover-scrub-tag"></span>';
      lane.appendChild(line);
    }
    return line;
  }
  function applyMonitorSeek(clipId,localTime){
    const v=$('#tlVideo');
    if(!v||tlPlay.playing)return;
    const src='/media/'+clipId;
    const currentSrc=v.getAttribute('src')||'';
    if(hoverClipId!==clipId||!currentSrc.endsWith(src)){
      hoverClipId=clipId;
      v.src=src;
      v.addEventListener('loadedmetadata',function onMeta(){
        v.removeEventListener('loadedmetadata',onMeta);
        if(!hovering||tlPlay.playing||hoverClipId!==clipId)return;
        try{v.currentTime=localTime}catch(err){}
      });
    }else if(v.readyState>=1){
      try{v.currentTime=localTime}catch(err){}
    }
  }
  function scheduleSeek(clipId,localTime){
    pendingSeek={clipId,localTime};
    const now=performance.now();
    const elapsed=now-lastSeekAt;
    if(elapsed>=55){
      lastSeekAt=now;
      const p=pendingSeek;pendingSeek=null;
      applyMonitorSeek(p.clipId,p.localTime);
    }else if(!seekTimer){
      seekTimer=setTimeout(()=>{
        seekTimer=0;
        if(!hovering||!pendingSeek)return;
        lastSeekAt=performance.now();
        const p=pendingSeek;pendingSeek=null;
        applyMonitorSeek(p.clipId,p.localTime);
      },55-elapsed);
    }
  }
  function endTimelineHover(restoreMonitor){
    if(!hovering)return;
    hovering=false;
    hoverClipId=null;
    pendingSeek=null;
    if(seekTimer){clearTimeout(seekTimer);seekTimer=0;}
    document.querySelectorAll('.tl-hover-scrub').forEach(el=>{el.style.display='none'});
    if(restoreMonitor&&!tlPlay.playing){
      const proj=activeProject();
      if(proj){
        tlPlay.clipId=null;
        tlLoadPlayhead(proj,tlPlay.time,false);
      }
    }
  }
  document.addEventListener('mousemove',e=>{
    if(page!=='recordings'||typeof recSubTab==='undefined'||recSubTab!=='projects')return;
    if(tlDrag&&tlDrag.kind){endTimelineHover(false);return;}
    const block=e.target.closest('.tl-block[data-tlitem]');
    const lane=$('#tlVideoLane');
    if(!block||!lane||!lane.contains(block)){
      if(hovering)endTimelineHover(true);
      return;
    }
    const proj=activeProject();
    if(!proj)return;
    const it=tlItems(proj).find(x=>x.id===block.dataset.tlitem);
    if(!it)return;
    const br=block.getBoundingClientRect();
    const lr=lane.getBoundingClientRect();
    if(br.width<=0)return;
    const frac=Math.max(0,Math.min(1,(e.clientX-br.left)/br.width));
    const localT=Math.max(it.in,Math.min(it.out,it.in+frac*it.duration));
    const timelineT=it.offset+frac*it.duration;
    hovering=true;
    const line=getScrubLine(lane);
    line.style.display='block';
    line.style.left=Math.max(0,Math.min(lr.width,e.clientX-lr.left))+'px';
    const tag=line.querySelector('.tl-hover-scrub-tag');
    if(tag)tag.textContent=recClock(timelineT);
    if(!tlPlay.playing){scheduleSeek(it.clipId,localT);tlPaintWord(proj,null,{item:it,local:localT})}
  });
  document.addEventListener('mouseout',e=>{
    if(!hovering)return;
    const lane=$('#tlVideoLane');
    if(!lane||!e.relatedTarget||!lane.contains(e.relatedTarget)){
      endTimelineHover(true);
    }
  });
  document.addEventListener('mousedown',e=>{
    if(hovering&&e.target.closest('.tl-block[data-tlitem]'))endTimelineHover(false);
  });
  document.addEventListener('dragstart',()=>endTimelineHover(false));
})();

// Word timings are relative to the source file, including the trim-in.
let tlCaptionBusy=false;
function tlCaptionPanel(item){
  const cc=item.captions||{font:'Arial Black',size:7,x:50,y:80};
  const slider=(key,label,min,max)=>`<label>${label} <input style="width:100px;vertical-align:middle" type="range" min="${min}" max="${max}" value="${cc[key]}" data-cc="${key}"><output>${cc[key]}%</output></label>`;
  return `<div id="tlCaptionPanel" class="tl-inspector-row" style="padding:8px 0;border-top:1px solid #ffffff24">
    <strong>Word captions</strong>
    <button id="tlGenerateWords" ${tlCaptionBusy?'disabled':''} title="Recognize English speech locally from this video clip">${tlCaptionBusy?'Transcribing...':item.captions?'Regenerate':'Auto-generate (English)'}</button>
    <select aria-label="Caption font" data-cc="font">${['Arial','Arial Black','Impact','Segoe UI','Verdana','Georgia','Consolas','Trebuchet MS'].map(f=>`<option ${cc.font===f?'selected':''}>${f}</option>`).join('')}</select>
    <label>Word entrance <select data-cc="animation">${tlEntranceOptions(cc)}</select></label>
    <label>Duration <input type="range" min="50" max="500" step="10" data-cc="entranceMs" value="${cc.entranceMs||180}" style="width:100px;vertical-align:middle"><output>${cc.entranceMs||180} ms</output></label>
    ${slider('size','Size',2,14)}${slider('x','Horizontal',5,95)}${slider('y','Vertical',8,92)}
    ${item.captions?`<button id="tlEditWords">Edit words &amp; groups</button><button id="tlRemoveWords">Remove captions</button>`:''}
  </div>`;
}

function tlPaintWord(proj,sample,hover){
  const el=$('#tlWord'),stage=$('#tlVideoStage');
  if(!el||!stage)return;
  const hit=hover||tlItemAtTime(proj,tlPlay.time);
  const cc=sample||hit?.item.captions;
  if(sample)el.textContent='Sample';
  else if(cc)tlDrawCaption(el,hit.item,hit.local);
  else el.replaceChildren();
  if(!el.firstChild)return;
  const px=stage.clientHeight*cc.size/100;
  el.style.whiteSpace='normal';el.style.width=Math.max(10,2*Math.min(cc.x,100-cc.x)-4)+'%';el.style.textAlign='center';
  Object.assign(el.style,{left:cc.x+'%',top:cc.y+'%',fontFamily:cc.font,fontSize:px+'px',webkitTextStroke:px*.11+'px black'});
}

function tlWireWords(proj,item){
  const panel=$('#tlCaptionPanel');
  if(!panel||!item)return;
  const style=()=>Object.fromEntries([...panel.querySelectorAll('[data-cc]')].map(e=>[e.dataset.cc,e.type==='range'?+e.value:e.value]));
  const save=(p,it,cc)=>tlSaveTracks(p,tlItems(p).map(v=>v.id===it.id?{...v,captions:cc}:v),null);
  panel.oninput=e=>{
    if(!e.target.dataset.cc)return;
    if(e.target.type==='range')e.target.nextElementSibling.value=e.target.value+(e.target.dataset.cc==='entranceMs'?' ms':'%');
    tlPaintWord(proj,style());
  };
  panel.onchange=async e=>{
    if(!e.target.dataset.cc)return;
    if(item.captions)await save(proj,item,{...item.captions,...style()});
  };
  panel.onfocusout=e=>{if(!panel.contains(e.relatedTarget))tlPaintWord(proj)};
  const remove=$('#tlRemoveWords');
  if(remove)$('#tlEditWords').onclick=()=>tlEditCaptions(item,cc=>save(proj,item,cc));
  if(remove)remove.onclick=()=>{if(confirm('Remove captions and all word edits from this clip?'))save(proj,item,null)};
  $('#tlGenerateWords').onclick=async()=>{
    if(tlCaptionBusy)return;
    if(item.captions&&!confirm('Regenerate captions and replace your word and group edits?'))return;
    const initial=style();
    tlCaptionBusy=true;
    const btn=$('#tlGenerateWords');
    if(remove){remove.disabled=true;$('#tlEditWords').disabled=true}
    btn.disabled=true;btn.textContent='Transcribing...';
    try{
      const r=await fetch('/api/proj-caption',{method:'POST',headers:{'Content-Type':'application/json','X-Hub-Token':state.token},body:JSON.stringify({project:proj.id,item:item.id})});
      const data=await r.json();
      if(!r.ok)throw Error(data.error||'Transcription failed');
      const p=projData.projects.find(v=>v.id===proj.id);
      const current=p&&tlItems(p).find(v=>v.id===item.id&&v.clipId===item.clipId&&v.in===item.in&&v.out===item.out);
      if(!current)throw Error('Clip changed during transcription. Generate again.');
      const settings=panel.isConnected?style():current.captions||initial;
      if(await save(p,current,{...settings,words:data.words}))toast(data.words.length+' words captioned. Captions will appear in the export.');
    }catch(err){toast(err.message)}
    finally{
      tlCaptionBusy=false;
      if(remove&&remove.isConnected){remove.disabled=false;$('#tlEditWords').disabled=false}
      const button=$('#tlGenerateWords');
      if(button){
        button.disabled=false;
        button.textContent=$('#tlRemoveWords')?'Regenerate':'Auto-generate (English)';
      }
    }
  };
}


// Caption editor keeps a private draft until Save.
function tlEditCaptions(item,save){
  const cc=structuredClone(item.captions),words=cc.words;
  const ids=words.map((_,i)=>i).filter(i=>words[i][0]<item.out&&(cc.ends?.[i]??words[i][1])>item.in);
  if(!ids.length){toast('No words in this trim. Try regenerating captions.');return}
  tlPlay.playing=false;
  $('#tlVideo')?.pause();$('#tlAudio')?.pause();
  const dlg=document.createElement('dialog');
  dlg.id='tlWordEditor';
  dlg.innerHTML=`
    <style>
    #tlWordEditor{width:min(720px,92vw);max-height:88vh;box-sizing:border-box;background:#151921;color:#f7f8fb;border:1px solid #ffffff30;border-radius:16px;padding:20px;box-shadow:0 20px 80px #0009;font:14px "Segoe UI",sans-serif}
    #tlWordEditor::backdrop{background:#050811b8}
    #tlWordEditor .bar{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin:8px 0}
    #tlWordEditor :is(button,input,select){width:auto;background:#252d3b;color:white;border:1px solid #ffffff25;border-radius:6px;padding:6px;min-width:0}
    #tlWordEditor button{cursor:pointer}
    #tlWordEditor button:hover{background:#384660}
    #tlWordEditor .line{display:grid;grid-template-columns:68px 1fr 95px 102px;align-items:center;gap:8px;padding:5px 8px}
    #tlWordEditor .cut{border-bottom:2px solid #efa15b;margin-bottom:6px}
    #tlWordEditor input[type=checkbox]{accent-color:#ffa65c}
    #tlWordEditor .hint{color:#bdc7da;font-size:12px}
    #tlWordEditor .current{background:#324056}
    </style>
    <div class="bar"><strong style="font-size:18px">Edit captions</strong>
    <select aria-label="Display mode" id="ccMode"><option value="single">One word at a time</option><option value="build">Build word by word</option><option value="whole">Show whole group</option></select></div>
    <div class="bar"><label>Word entrance <select id="ccEntrance">${tlEntranceOptions(cc)}</select></label>
    <label>Duration <input id="ccSpeed" type="range" min="50" max="500" step="10" value="${cc.entranceMs||180}"><output id="ccDuration">${cc.entranceMs||180} ms</output></label></div>
    <div class="bar"><label>Words per group <input id="ccCount" type="number" min="1" max="20" value="4" style="width:55px"></label><button id="ccAuto">Regroup</button><button id="ccHold">Hold until next group</button></div>
    <div class="hint">Correct the text below. Check End group to start fresh on the next word. Clear times are seconds from the clip start. Click a time to preview.</div>
    <div id="ccSample" style="padding:12px;text-align:center;background:#090c12;border-radius:8px;margin-top:12px;min-height:26px;font-size:21px;font-weight:bold;overflow-wrap:anywhere"></div>
    <div class="bar"><button id="ccPlay">Play preview</button><input id="ccTime" aria-label="Preview time" type="range" min="0" step=".001" style="flex:1"><output id="ccClock"></output></div>
    <div class="line hint"><span>Start (s)</span><span>Caption text</span><span>End group</span><span>Clear at (s)</span></div>
    <div id="ccRows" style="max-height:36vh;overflow:auto"></div>
    <div class="bar" style="justify-content:flex-end"><span id="ccError" role="alert" style="color:#ffb484;flex:1"></span><button id="ccCancel">Cancel</button><button id="ccSave" style="background:#ffa65c;color:#17191e;font-weight:bold">Save captions</button></div>`;
  document.body.append(dlg);
  const q=id=>dlg.querySelector('#cc'+id),mode=q('Mode'),time=q('Time'),rows=q('Rows');
  mode.value=cc.mode||'single';
  const final=ids.at(-1),limit=i=>Math.min(item.out,words[i+1]?.[0]??item.out);
  const natural=i=>Math.min(limit(i),words[i][1]);
  const relative=t=>+(t-item.in).toFixed(3);
  const ends=cc.ends??={};
  const singles=cc.singleEnds??={};
  function regroup(n){
    ids.forEach((i,j)=>{
      if((j+1)%n===0||i===final||words[i+1][0]-words[i][1]>.55)ends[i]=natural(i);
      else delete ends[i];
    });
  }
  if(!Object.keys(ends).length)regroup(4);
  ends[final]??=natural(final);
  time.max=relative(item.out);
  time.value=Math.max(0,tlPlay.time-item.offset);
  if(+time.value>=+time.max)time.value=0;
  const draft={...item,captions:cc};
  let active,frame;
  function preview(){
    const t=item.in+(+time.value);
    q('Clock').textContent=(+time.value).toFixed(2)+' s';
    tlDrawCaption(q('Sample'),draft,t);
    q('Sample').style.fontFamily=cc.font;
  }
  function stop(){cancelAnimationFrame(frame);q('Play').textContent='Play preview';frame=0}
  q('Play').onclick=()=>{
    if(frame){stop();return}
    if(+time.value>=+time.max)time.value=0;
    const origin=performance.now()-time.value*1000;
    q('Play').textContent='Pause';
    const tick=now=>{
      time.value=(now-origin)/1000;preview();
      if(+time.value>=+time.max)stop();else frame=requestAnimationFrame(tick);
    };
    frame=requestAnimationFrame(tick);
  };
  time.oninput=()=>{stop();preview()};
  function replayEntrance(){
    cc.animation=q('Entrance').value;
    cc.entranceMs=+q('Speed').value;
    q('Duration').textContent=cc.entranceMs+' ms';
    const t=item.in+(+time.value);
    const cue=tlCaptionFrame(draft,t);
    stop();
    time.value=relative(cue?.at??words[ids.find(i=>words[i][0]>=t)??ids[0]][0]);
    q('Play').click();
  }
  q('Entrance').onchange=replayEntrance;
  q('Speed').oninput=()=>{q('Duration').textContent=q('Speed').value+' ms'};
  q('Speed').onchange=replayEntrance;
  function draw(){
    cc.mode=mode.value;
    const single=cc.mode==='single',times=single?singles:ends;
    rows.innerHTML=ids.map(i=>`<div class="line" data-index="${i}"><button>${Math.max(0,relative(words[i][0])).toFixed(2)}</button><input aria-label="Word ${i+1}" maxlength="100" required><label><input type="checkbox" ${single||i===final?'disabled':''}> End</label><input aria-label="Clear time ${i+1}" type="number" step="any" required></div>`).join('');
    for(const row of rows.children){
      const i=+row.dataset.index,[text,cut,clear]=row.querySelectorAll('input');
      const seek=()=>{stop();time.value=Math.max(0,relative(words[i][0]));active?.classList.remove('current');active=row;row.classList.add('current');preview()};
      row.querySelector('button').onclick=seek;
      text.value=words[i][2];text.onfocus=seek;
      text.oninput=()=>{words[i][2]=text.value;preview()};
      function refresh(){
        cut.checked=ends[i]!=null;
        row.classList.toggle('cut',!single&&cut.checked);
        clear.disabled=clear.hidden=!single&&!cut.checked;
        clear.min=Math.max(.001,relative(words[i][0])+.001).toFixed(3);
        clear.max=relative(limit(i));
        clear.value=relative(Math.min(limit(i),times[i]??natural(i)));
      }
      cut.onchange=()=>{if(cut.checked)ends[i]=natural(i);else delete ends[i];refresh();seek()};
      clear.oninput=()=>{if(clear.validity.valid){times[i]=+(item.in+Number(clear.value)).toFixed(3);preview()}};
      refresh();
    }
    preview();
  }
  mode.onchange=draw;
  q('Auto').onclick=()=>{
    if(!q('Count').reportValidity()||!q('Count').value)return;
    regroup(+q('Count').value);if(mode.value==='single')mode.value='build';draw();
  };
  q('Hold').onclick=()=>{
    for(const i of ids){if(mode.value==='single')singles[i]=limit(i);else if(ends[i]!=null)ends[i]=limit(i)}
    draw();
  };
  dlg.onkeydown=e=>e.stopPropagation();
  dlg.onclose=()=>{stop();dlg.remove()};
  q('Cancel').onclick=()=>dlg.close();
  q('Save').onclick=async()=>{
    for(const input of rows.querySelectorAll('input:not(:disabled)')){
      if(input.type==='text')input.setCustomValidity(!input.value.trim()?'Enter a word or phrase.':'');
      if(!input.reportValidity())return;
    }
    stop();q('Save').disabled=true;
    if(await save(cc))dlg.close();
    else{q('Save').disabled=false;q('Error').textContent='Could not save. Please retry.'}
  };
  draw();dlg.showModal();
}

let tlOpenId=null,tlSavingView=false,tlPendingWrites=new Set();
let tlExportDraft='',tlScrollDraft=0;
function tlRememberView(){
  if(!tlOpenId)return;
  tlScrollDraft=$('#tlScroll')?.scrollLeft??tlScrollDraft;
  tlExportDraft=$('#tlExportName')?.value??tlExportDraft;
  return {time:tlPlay.time,zoom:tlZoom,scroll:tlScrollDraft,track:tlSelTrack,item:tlSelItemId,
    preview:tlPreviewFps,burn:tlBurnFps,pos:tlFpsPos,...tlFpsBox,exportName:tlExportDraft};
}
function tlRestoreProject(proj){
  const id=proj?.id||null;
  if(id===tlOpenId){tlRememberView();return}
  $('#tlVideo')?.pause();$('#tlAudio')?.pause();
  tlOpenId=id;
  const v=proj?.editor||{};
  tlPlay={playing:false,time:Math.min(v.time||0,proj?tlTotalDur(proj):0),itemIdx:0,clipId:null,audioId:null,audioItemId:null};
  tlSelTrack=v.track||'v1';
  const items=proj?(tlSelTrack==='a1'?tlAudioItems(proj):tlSelTrack==='ov1'?tlOvItems(proj):tlItems(proj)):[];
  tlSelItemId=items.some(it=>it.id===v.item)?v.item:null;
  tlZoom=v.zoom||1;tlShowClipFx=false;
  tlBurnFps=!!v.burn;tlPreviewFps=!!v.preview;tlFpsPos=v.pos||'top-left';
  tlFpsBox={x:v.x??.017,y:v.y??.026,scale:v.scale||1};
  tlExportDraft=v.exportName||'';tlScrollDraft=v.scroll||0;
  try{if(id)localStorage.setItem('vh_last_project',id)}catch{}
}
async function tlSaveProject(announce=true){
  if(tlSavingView)return false;
  const id=tlOpenId;
  if(!id)return true;
  tlSavingView=true;
  const editor=tlRememberView();
  try{
    if((await Promise.all([...tlPendingWrites])).includes(false))throw Error('Timeline save failed. Check your last edit before switching.');
    const r=await fetch('/api/proj-save-editor',{method:'POST',headers:{'Content-Type':'application/json','X-Hub-Token':state.token},body:JSON.stringify({project:id,editor})});
    const result=await r.json();
    if(!r.ok)throw Error(result.error||'Project save failed.');
    const p=projData.projects.find(p=>p.id===id);
    if(p)p.editor=editor;
    if(announce)toast('Saved '+(p?.name||'project')+' at '+recClock(editor.time)+'.');
    return true;
  }catch(e){toast(e.message);return false}
  finally{tlSavingView=false}
}

function tlEntranceOptions(cc){
  return Object.entries({none:'None',pop:'Pop',fade:'Fade in',zoom:'Zoom out',flash:'Gold to white'})
    .map(([key,label])=>`<option value="${key}" ${key===(cc.animation||'none')?'selected':''}>${label}</option>`).join('');
}

// Drive the effect from media time so pausing and seeking preserve its exact phase.
function tlDrawCaption(el,item,t){
  const cue=tlCaptionFrame(item,t);
  if(!cue){if(el.firstChild)el.replaceChildren();return}
  const {prefix,incoming,at,until}=cue;
  const {animation,entranceMs=180}=item.captions;
  const duration=Math.max(1,Math.min(entranceMs,Math.round((until-at)*750)));
  const progress=Math.min(1,Math.max(0,(t-at)*1000/duration));
  if(!el.lastElementChild||el.firstChild.textContent!==prefix||el.lastElementChild.textContent!==incoming){
    const span=document.createElement('span');
    span.textContent=incoming;
    el.replaceChildren(document.createTextNode(prefix),span);
  }
  const style=el.lastElementChild.style;
  let scale=1;
  if(animation==='pop')scale=progress<.6?.65+.47*progress/.6:1.12-.12*(progress-.6)/.4;
  if(animation==='zoom')scale=1.4-.4*progress;
  style.fontSize=scale+'em';
  style.opacity=animation==='fade'?String(progress):'1';
  style.color=animation==='flash'?`rgb(255,${Math.round(212+43*progress)},${Math.round(50+205*progress)})`:'white';
}

function tlCaptionFrame(item,t){
  const {words,ends={},mode='single',singleEnds={}}=item.captions;
  if(t<item.in||t>=item.out)return null;
  let lo=0,hi=words.length;
  while(lo<hi){
    const mid=(lo+hi)>>1;
    if(words[mid][0]<=t)lo=mid+1;else hi=mid;
  }
  const i=lo-1;
  if(i<0)return null;
  const last=j=>ends[j]!=null||!words[j+1]||words[j+1][0]>=item.out;
  let first=i,end=i;
  if(mode!=='single'){
    while(first>0&&!last(first-1)&&words[first-1][1]>item.in)first--;
    if(mode==='whole')while(!last(end))end++;
  }
  const limit=Math.min(item.out,words[end+1]?.[0]??item.out);
  const clear=mode==='single'?singleEnds[end]??words[end][1]:last(end)?ends[end]??words[end][1]:limit;
  const until=Math.min(limit,clear);
  if(t>=until)return null;
  const at=Math.max(item.in,words[mode==='whole'?first:i][0]);
  const phrase=words.slice(first,end+1).map(w=>w[2]);
  if(mode==='build'&&phrase.length>1){
    const incoming=phrase.pop();
    return {prefix:phrase.join(' ')+' ',incoming,at,until};
  }
  return {prefix:'',incoming:phrase.join(' '),at,until};
}
