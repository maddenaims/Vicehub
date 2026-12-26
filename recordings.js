let recData=null,recLoading=false,recLauncher='all',recSearch='',recPlaying=null,recLive=null,recMarks={changed:null,seq:null},recOpenOrphans={},recSubTab='recordings',recQuickProj=null;
const recCss=document.createElement('style');recCss.textContent=`.rec-live{display:flex;gap:10px;flex-wrap:wrap;margin:6px 0 14px}.rec-pill{border:1px solid var(--line);border-radius:999px;padding:6px 12px;font-size:12px;color:var(--muted);background:var(--panel)}.rec-pill.on{color:#ffb4b4;border-color:#7a3b3b;background:#2c1b1d}.rec-pill.ok{color:var(--accent);border-color:#405038}.rec-pill.off{opacity:.75}.rec-settings-fold{border:1px solid var(--line);border-radius:12px;background:var(--panel);margin-bottom:14px;overflow:hidden}.rec-settings-fold summary{padding:10px 16px;cursor:pointer;font-size:13px;font-weight:600;display:flex;align-items:center;justify-content:space-between;gap:12px;list-style:none;user-select:none}.rec-settings-fold summary::-webkit-details-marker{display:none}.rec-settings-fold[open] summary{border-bottom:1px solid var(--line)}.rec-settings{display:grid;grid-template-columns:minmax(260px,1fr) auto;gap:12px 18px;align-items:end;padding:14px 18px}.rec-settings label{margin:0 0 6px}.rec-checks{display:flex;gap:16px;flex-wrap:wrap;grid-column:1 / -1}.rec-checks label{margin:0}.rec-topbar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;justify-content:space-between;margin:6px 0 10px}.rec-stats-inline{display:flex;gap:14px;align-items:center;flex-wrap:wrap;font-size:12px;color:var(--muted)}.rec-stats-inline strong{color:var(--text);font-size:14px;margin-right:3px}.rec-tools{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:6px 0 8px}.rec-tools input{max-width:280px;padding:7px 10px}.rec-tools button{padding:6px 11px;font-size:12px}.rec-tools button.sel{background:#293326;color:var(--accent);border-color:#405038}.rec-group{margin:18px 0 10px;display:flex;justify-content:space-between;align-items:baseline;border-bottom:1px solid var(--line);padding-bottom:6px}.rec-group h2{margin:0;font-size:17px}.rec-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(275px,1fr));gap:14px;align-items:start}.rec-card{border:1px solid var(--line);border-radius:12px;background:var(--panel);overflow:hidden;display:flex;flex-direction:column;transition:border-color .15s,transform .15s,box-shadow .15s}.rec-card:hover{border-color:#4b5d47;transform:translateY(-1px);box-shadow:0 8px 22px rgba(0,0,0,.28)}.rec-card.playing{border-color:var(--accent);box-shadow:0 0 0 1px var(--accent)}.rec-thumb{position:relative;aspect-ratio:16/9;background:linear-gradient(135deg,#171c24,#0d1016);overflow:hidden;cursor:pointer;display:flex;align-items:center;justify-content:center;user-select:none}.rec-thumb img{width:100%;height:100%;object-fit:cover;display:block;transition:transform .22s ease}.rec-card:hover .rec-thumb img{transform:scale(1.03)}.rec-thumb-ph{position:absolute;font-size:28px;opacity:.22;pointer-events:none}.rec-thumb-play{position:absolute;inset:0;z-index:3;display:flex;align-items:center;justify-content:center;background:rgba(0,0,0,.22);opacity:0;transition:opacity .15s;pointer-events:none}.rec-thumb:hover .rec-thumb-play{opacity:1}.rec-thumb-play span{width:46px;height:46px;border-radius:999px;background:rgba(15,20,25,.84);border:1px solid rgba(255,255,255,.3);color:#fff;display:flex;align-items:center;justify-content:center;font-size:18px;padding-left:3px;box-shadow:0 4px 16px rgba(0,0,0,.55)}.rec-thumb-dur{position:absolute;right:7px;bottom:7px;z-index:3;padding:2px 6px;border-radius:5px;background:rgba(8,10,14,.84);color:#f3f6f8;font:600 11px Consolas,monospace;letter-spacing:.02em}.rec-thumb-fps{position:absolute;left:7px;top:7px;z-index:3;padding:2px 7px;border-radius:6px;background:rgba(14,22,15,.82);border:1px solid rgba(189,237,148,.42);color:#cef5ac;font:600 11px 'Segoe UI',sans-serif;backdrop-filter:blur(6px)}.rec-thumb-fps.live{background:rgba(120,22,26,.88);border-color:#ff7b7b;color:#ffd0d0}.rec-thumb-fps.base{background:rgba(18,24,30,.82);border-color:rgba(160,185,210,.35);color:#cfe0f0}.rec-thumb-tags{position:absolute;left:7px;bottom:7px;z-index:3;display:flex;gap:4px}.rec-thumb-tag{padding:2px 6px;border-radius:5px;background:rgba(10,13,18,.78);color:#c8d1dc;font-size:10px;border:1px solid rgba(255,255,255,.12)}.rec-card-body{padding:10px 12px 11px;display:flex;flex-direction:column;gap:6px;min-width:0}.rec-card-title{font-weight:650;font-size:13.5px;line-height:1.3;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;word-break:break-word;cursor:pointer}.rec-card-title:hover{color:var(--accent)}.rec-card-meta{font-size:11.5px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.rec-card-fps{display:grid;grid-template-columns:auto minmax(48px,1fr);gap:8px;align-items:center;padding:4px 7px;border-radius:7px;background:rgba(12,16,21,.68);border:1px solid rgba(255,255,255,.07);font-size:11px;color:var(--muted)}.rec-card-fps b{color:var(--text);font-weight:700}.rec-card-fps svg{width:100%;height:20px;display:block}.rec-card-acts{display:flex;gap:4px;flex-wrap:wrap;align-items:center;margin-top:2px}.rec-card-acts button{padding:4px 7px;font-size:11px;border-radius:6px}button.rec-del{color:#ffb4b4}button.rec-del:hover{border-color:#7a3b3b}.rec-card-acts select{width:auto;max-width:118px;padding:3px 6px;font-size:11px;border-radius:6px}.rec-watch{border:1px solid var(--line);border-radius:14px;background:var(--panel);padding:14px 16px;margin:8px 0 18px;display:grid;grid-template-columns:minmax(0,1.75fr) minmax(260px,0.95fr);gap:16px;align-items:start}.rec-watch-main{display:flex;flex-direction:column;gap:10px;min-width:0}.rec-watch-main video{width:100%;max-height:560px;background:#000;border-radius:10px;display:block}.rec-watch-head{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap}.rec-watch-title{font-size:16px;font-weight:700;word-break:break-word}.rec-watch-side{display:flex;flex-direction:column;gap:10px;min-width:0;max-height:620px;overflow-y:auto}.rec-actions{display:flex;gap:6px;flex-wrap:wrap;align-items:center}.rec-actions button{padding:6px 10px;font-size:12px}.rec-actions select{width:auto;padding:6px;font-size:12px}.rec-caps{display:grid;gap:8px}.rec-cap{display:grid;grid-template-columns:repeat(2,minmax(64px,1fr));gap:8px 10px;align-items:center;background:#11161b;border:1px solid var(--line);border-radius:9px;padding:9px 11px}.rec-cap b{display:block;font-size:16px;color:var(--text)}.rec-cap span{font-size:10.5px;color:var(--muted)}.rec-cap svg{width:100%;height:30px}.rec-cap .rec-cap-wide{grid-column:1 / -1}.rec-base{background:#141a14}.rec-nofps{font-size:12px;color:#d8b26a}.rec-badge{display:inline-block;font-size:10px;letter-spacing:.5px;padding:2px 6px;border-radius:5px;border:1px solid var(--line);margin-left:5px;color:var(--muted)}.rec-badge.live{color:#ffb4b4;border-color:#7a3b3b}.rec-video{margin-top:0}.rec-video video{width:100%;max-height:560px;background:#000;border-radius:10px}.rec-orphans{margin:10px 0 0}.rec-orphans>button{font-size:12px;padding:6px 10px}@media(max-width:1050px){.rec-watch{grid-template-columns:1fr}.rec-watch-side{max-height:none}}`;document.head.append(recCss);
function recTime(s){return s?new Date(s*1000).toLocaleString([], {year:'numeric',month:'short',day:'numeric',hour:'numeric',minute:'2-digit'}):'—'}
function recDur(s){s=Math.max(0,Math.round(s||0));const h=Math.floor(s/3600),m=Math.floor(s%3600/60),x=s%60;return (h?h+':'+String(m).padStart(2,'0'):m)+':'+String(x).padStart(2,'0')}
function recSize(b){return b>=1073741824?(b/1073741824).toFixed(2)+' GB':(b/1048576).toFixed(0)+' MB'}
function recSpark(series){if(!series||series.length<2)return '';const min=Math.min(...series),max=Math.max(...series),span=Math.max(1,max-min),w=200,h=34;const pts=series.map((v,i)=>`${(i/(series.length-1)*w).toFixed(1)},${(h-2-(v-min)/span*(h-4)).toFixed(1)}`).join(' ');return `<svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" aria-label="FPS over time, ${min} to ${max}"><polyline points="${pts}" fill="none" stroke="#bded94" stroke-width="1.5" vector-effect="non-scaling-stroke"/></svg>`}
function recBase(b,label){if(!b)return '';return `<div class="rec-cap rec-base"><div><b>${b.avg}</b><span>Base FPS avg</span></div><div><b>${b.min}–${b.max}</b><span>Base min–max</span></div><div class="rec-cap-wide" title="Base FPS over time">${recSpark(b.series)}</div><div class="small rec-cap-wide">${label} (${b.samples}s)</div></div>`}
function recCap(c){const head=c.measures==='screen'?'On-screen FPS (with frame gen) · CapFrameX':'CapFrameX · '+esc(c.process);return `<div class="small" style="margin-top:2px">${head}</div>${c.warning?`<div class="rec-nofps">⚠ ${esc(c.warning)}</div>`:''}`+recCapRow(c)+recBase(c.base,"Game's own FPS counter (real frames, no frame gen)")}
function recCapRow(c){return (c.frameGen?`<div class="small" style="margin:2px 0">Frame gen: ${c.avg} FPS (${c.baseFromPairs} base FPS)</div>`:'')+`<div class="rec-cap"><div><b>${c.avg}</b><span>Avg FPS</span></div><div><b>${c.p1}</b><span>1% low</span></div><div><b>${c.p01}</b><span>0.1% low</span></div><div><b>${recDur(c.duration)}</b><span>${c.frames.toLocaleString()} frames</span></div><div class="rec-cap-wide" title="FPS over the capture">${recSpark(c.series)}</div><div class="small rec-cap-wide" style="display:flex;justify-content:space-between;align-items:center;gap:6px"><span>${esc(c.process)}</span><button data-reccapture="${esc(c.path)}" style="padding:3px 7px;font-size:11px">Show file</button></div></div>`}
async function loadRecordings(){if(recLoading)return;recLoading=true;try{const r=await fetch('/api/recordings');const d=await r.json();if(!r.ok)throw Error(d.error);recData=d;recLive=d.live}catch(e){toast(e.message)}finally{recLoading=false;if(page==='recordings')renderRecordings()}}
async function recPost(action,args,update=true){try{const r=await fetch('/api/'+action,{method:'POST',headers:{'Content-Type':'application/json','X-Hub-Token':state.token},body:JSON.stringify(args)});const d=await r.json();if(!r.ok)throw Error(d.error);if(update){recData=d;recLive=d.live;if(page==='recordings')renderRecList()}return true}catch(e){toast(e.message);return false}}
function recLiveBar(){const s=recLive;if(!s||!s.obs)return '<div class="rec-live"><span class="rec-pill off">Live status starting…</span></div>';const o=s.obs,c=s.cfx;return `<div class="rec-live"><span class="rec-pill ${o.recording?'on':o.running?'ok':'off'}">${o.recording?'● OBS recording '+recDur(o.elapsed):o.running?'OBS open · not recording':'OBS closed'}</span><span class="rec-pill ${c.capturing?'on':c.running?'ok':'off'}">${c.capturing?'● CapFrameX capturing '+recDur(c.elapsed):c.running?'CapFrameX open · idle':'CapFrameX closed'}</span>${s.presenter?'<span class="rec-pill ok">Frame gen presenter running</span>':''}${s.baseFps!=null?`<span class="rec-pill ok">Base ${s.baseFps} FPS</span>`:''}<span class="rec-pill ${s.game?'ok':'off'}">${s.game?'Game: '+esc((recData?.profiles||[]).find(p=>p.id===s.game.launcher)?.name||s.game.process):'No game running'}</span><span class="rec-pill off">F8 confirmation ${s.settings?.overlay?'on':'off'}</span></div>`}
function renderRecordings(){
 if(!recData){if(!recLoading)loadRecordings();$('#content').innerHTML='<div class="empty">Finding your recordings and FPS captures…</div>';return}
 if(typeof projData!=='undefined'&&!projData&&!projLoading)loadProjects(true);
 const s=recData.settings,pCount=(typeof projData!=='undefined'&&projData)?` (${projData.projects.length})`:'';
 $('#content').innerHTML=`<div id="recLive">${recLiveBar()}</div>${recSubTab==='recordings'?'<div id="recRecorder"></div>':''}<div class="rec-subnav"><button class="${recSubTab==='recordings'?'active':''}" data-recsubtab="recordings">● Recordings</button><button class="${recSubTab==='projects'?'active':''}" data-recsubtab="projects">▤ Projects & Timeline${pCount}</button><button class="${recSubTab==='image'?'active':''}" data-recsubtab="image">🎨 Image &amp; Thumbnail Studio</button></div>${recSubTab==='recordings'?`<details class="rec-settings-fold" ${recData.rootExists?'':'open'}><summary><span>⚙ Recording settings &amp; folders</span><span class="small">${esc(s.root)} · OBS ${s.obsPath?'ready':'not found'} · CapFrameX ${s.cfxPath?'ready':'not found'}</span></summary><form class="rec-settings" id="recSettings"><div><label>Recordings library folder</label><div class="path-row"><input name="root" value="${esc(s.root)}" placeholder="C:\\Videos\\GTA Recordings"><button type="button" data-pick="folder" data-pick-title="Choose recordings library folder">Browse…</button></div></div><div style="display:flex;gap:8px"><button type="button" data-recopenlib>Open folder ↗</button><button class="primary">Save</button></div><div class="rec-checks"><label class="check"><input type="checkbox" name="autoFile" ${s.autoFile?'checked':''}> File new recordings into a folder per launcher</label><label class="check"><input type="checkbox" name="overlay" ${s.overlay?'checked':''}> Show F8 confirmation over the game</label><label class="check"><input type="checkbox" name="sound" ${s.sound?'checked':''}> Play a confirmation sound</label><label class="check"><input type="checkbox" name="indicator" ${s.indicator?'checked':''}> Keep a small REC badge on screen while recording</label><label class="check"><input type="checkbox" name="autoStart" ${s.autoStart?'checked':''}> Open OBS and CapFrameX when I launch a game</label><label class="check"><input type="checkbox" name="cfxControl" ${s.cfxControl?'checked':''}> Start CapFrameX captures with OBS, on the frame-gen process when it's running</label></div><div class="small" style="grid-column:1 / -1">OBS: ${esc(s.obsPath||'not found yet, open it once')} · CapFrameX: ${esc(s.cfxPath||'not found yet, open it once')} <button type="button" data-recstartapps style="padding:5px 10px;font-size:12px;margin-left:8px">Open them now</button></div></form></details>`:''}<div id="recList"></div>`;
 recRenderRecorder(true);const sf=$('#recSettings');if(sf)sf.onsubmit=async e=>{e.preventDefault();const f=e.target;if(await recPost('rec-settings',{root:f.elements.root.value,autoFile:f.elements.autoFile.checked,overlay:f.elements.overlay.checked,sound:f.elements.sound.checked,indicator:f.elements.indicator.checked,autoStart:f.elements.autoStart.checked,cfxControl:f.elements.cfxControl.checked}))toast('Recording settings saved.')};
 if(recSubTab==='projects'&&typeof renderProjectsView==='function')renderProjectsView();
 else if(recSubTab==='image'&&typeof renderImageEditorView==='function')renderImageEditorView();
 else renderRecList();
}
function recMatches(r){if(!recSearch)return true;const q=recSearch.toLowerCase();return (r.name+' '+r.folder+' '+(r.note||'')+' '+r.captures.map(c=>c.process+' '+c.game).join(' ')).toLowerCase().includes(q)}
function renderRecList(){
 const box=$('#recList');if(!box||!recData)return;
 const groups=recData.groups.filter(g=>recLauncher==='all'||g.id===recLauncher);
 const all=recData.groups.flatMap(g=>g.recordings),withFps=all.filter(r=>r.captures.length).length,secs=all.reduce((a,r)=>a+(r.stop-r.start),0),bytes=all.reduce((a,r)=>a+r.size,0);
 const opts=r=>`<select data-recassign="${r.id}" title="Launcher"><option value="">Launcher…</option>${recData.profiles.map(p=>`<option value="${p.id}" ${p.id===r.launcher?'selected':''}>${esc(p.name)}</option>`).join('')}</select>`;
 const quickProjHtml=r=>{if(recQuickProj!==r.id)return '';const projs=(typeof projData!=='undefined'&&projData?.projects)||[];return `<div class="tl-quick-proj"><span class="small">Copy with FPS data to project:</span><select data-recquickselect>${projs.map(p=>`<option value="${esc(p.name)}">${esc(p.name)}</option>`).join('')}<option value="__new__">+ New project folder…</option></select><input data-recquicknew placeholder="New project name" ${projs.length?'hidden':''}><label class="check" style="margin:0;font-size:12px"><input type="checkbox" data-recquicktl checked> Add to timeline</label><button class="primary" data-recquickgo="${r.id}">Send</button><button data-recquickclose>Cancel</button></div>`};

 // YouTube Watch-Page stage when a recording is actively playing / trimming
 const activeRec=recPlaying?all.find(r=>r.id===recPlaying):null;
 const watchHtml=activeRec?`<div class="rec-watch">
   <div class="rec-watch-main">
     <div class="rec-video"><video controls autoplay preload="metadata" src="/media/${activeRec.id}"></video><div class="small" data-recvideoerr hidden>This video's format can't play inside the hub. Use Open ↗ to play it in your video player.</div></div>
     <div class="rec-watch-head">
       <div>
         <div class="rec-watch-title">${esc(activeRec.name)}${activeRec.clip?'<span class="rec-badge">Clip</span>':''}${activeRec.trims?'<span class="rec-badge">Trimmed</span>':''}</div>
         <div class="rec-meta">${recTime(activeRec.start)} · ${recDur(activeRec.stop-activeRec.start)} · ${recSize(activeRec.size)} · <span title="${esc(activeRec.path)}">${esc(activeRec.folder)}</span></div>
       </div>
       <div class="rec-actions">
         <button class="${recEdit&&recEdit.id===activeRec.id?'primary':''}" data-recedit="${activeRec.id}">✂ Trim / clip</button>
         <button data-recquick="${activeRec.id}">→ Project</button>
         <button data-recnote="${activeRec.id}">${activeRec.note?'Edit note':'Add note'}</button>
         <button data-recopen="${activeRec.id}">Open ↗</button>
         <button data-recreveal="${activeRec.id}">Folder</button>
         <button class="rec-del" data-recdelete="${activeRec.id}">🗑 Delete</button>
         ${opts(activeRec)}
         <button data-recplay="${activeRec.id}">✕ Close</button>
       </div>
     </div>
     ${recNoteHtml(activeRec)}${quickProjHtml(activeRec)}${recJobHtml(activeRec)}${recEditorHtml(activeRec)}
   </div>
   <div class="rec-watch-side">
     <strong style="font-size:13px">FPS Telemetry</strong>
     ${activeRec.captures.length?`<div class="rec-caps">${activeRec.captures.map(recCap).join('')}</div>`:(activeRec.base?recBase(activeRec.base,"Game's own FPS counter"):'<div class="rec-nofps">No CapFrameX FPS data overlaps this recording.</div>')}
   </div>
 </div>`:'';

 const card=r=>{
   const c=r.captures[0]||null;
   const fpsPill=r.live?`<span class="rec-thumb-fps live">● LIVE</span>`:c?`<span class="rec-thumb-fps">${c.avg} FPS${c.p1!=null?' · 1% '+c.p1:''}</span>`:(r.base?`<span class="rec-thumb-fps base">Base ${r.base.avg} FPS</span>`:'');
   const series=c?.series||r.base?.series||null;
   const fpsMini=c?`<div class="rec-card-fps"><span><b>${c.avg}</b> avg · <b>${c.p1}</b> 1%${c.base?` · Base ${c.base.avg}`:''}</span>${series?recSpark(series):''}</div>`:(r.base?`<div class="rec-card-fps"><span>Base <b>${r.base.avg}</b> FPS</span>${series?recSpark(series):''}</div>`:'');
   const isPlay=recPlaying===r.id;
   return `<div class="rec-card ${isPlay?'playing':''}" ${r.live?'':`data-card="${r.id}"`}>
     <div class="rec-thumb" ${r.live?'':`data-recplay="${r.id}" data-strip="/strip/${r.id}" data-dur="${Math.max(0,r.stop-r.start).toFixed(2)}"`} title="${r.live?'Recording in progress':'Move mouse across thumbnail to scrub · Click to play ' + esc(r.name)}">
       <span class="rec-thumb-ph">🎬</span>
       ${r.live?'':`<img loading="lazy" src="/thumb/${r.id}" alt="" onerror="this.style.display='none'"><div class="strip-preview"></div><div class="strip-cursor"></div><div class="strip-time"></div><div class="strip-bar"><span></span></div>`}
       ${fpsPill}
       ${r.live?'':`<button type="button" class="rec-pick" data-recsel="${r.id}" aria-pressed="false" aria-label="Select ${esc(r.name)}" title="Select (Shift+click selects a range)">✓</button>`}
       <div class="rec-thumb-tags">${r.clip?'<span class="rec-thumb-tag">Clip</span>':''}${r.trims?'<span class="rec-thumb-tag">Trimmed</span>':''}${!r.inLibrary&&!r.live?'<span class="rec-thumb-tag">External</span>':''}</div>
       <span class="rec-thumb-dur">${recDur(r.stop-r.start)}</span>
       ${r.live?'':`<div class="rec-thumb-play"><span>${isPlay?'❚❚':'▶'}</span></div>`}
     </div>
     <div class="rec-card-body">
       <div class="rec-card-title" ${r.live?'':`data-recplay="${r.id}"`} title="${esc(r.name)}">${esc(r.name)}</div>
       <div class="rec-card-meta" title="${esc(r.path)}">${recTime(r.start)} · ${recSize(r.size)}</div>
       ${fpsMini}
       ${!isPlay?recNoteHtml(r)+quickProjHtml(r)+recJobHtml(r):''}
       <div class="rec-card-acts">
         ${r.live?'':`<button class="${isPlay?'primary':''}" data-recplay="${r.id}">${isPlay?'Playing':'▶ Play'}</button><button data-recedit="${r.id}">✂ Trim</button><button data-recquick="${r.id}">→ Project</button><button data-recopen="${r.id}" title="Open in system player">↗</button>`}
         <button data-recnote="${r.id}" title="${r.note?'Edit note':'Add note'}">✎</button>
         <button data-recreveal="${r.id}" title="Show in folder">📁</button>
         ${r.live?'':`<button class="rec-del" data-recdelete="${r.id}" title="Delete recording">🗑 Delete</button>`}
         ${r.live?'':opts(r)}
         ${!r.inLibrary&&!r.live?`<button data-recmove="${r.id}" data-launcher="${r.launcher}">Move</button>`:''}
       </div>
     </div>
   </div>`;
 };

 box.innerHTML=`<div class="rec-topbar">
   <div class="rec-tools"><input id="recSearch" placeholder="Search recordings" value="${esc(recSearch)}"><button class="${recLauncher==='all'?'sel':''}" data-reclauncher="all">All</button>${recData.groups.map(g=>`<button class="${recLauncher===g.id?'sel':''}" data-reclauncher="${g.id}">${esc(g.name)} · ${g.recordings.length}</button>`).join('')}<button data-recrefresh>Refresh</button></div>
   <div class="rec-stats-inline"><span><strong>${all.length}</strong>clips (${recSize(bytes)})</span><span><strong>${(secs/3600).toFixed(1)}h</strong>recorded</span><span><strong>${withFps}</strong>with FPS</span></div>
 </div>`+
 `<div class="rec-selbar"><strong data-recselinfo></strong><button type="button" data-recselall>Select all</button><button type="button" data-recselnone>Clear</button><button type="button" class="rec-del" data-recseldel>🗑 Delete selected</button></div>`+
 watchHtml+
 groups.map(g=>{const rs=g.recordings.filter(recMatches);if(!rs.length&&!g.captures.length&&recLauncher==='all')return '';const key=g.id||'none';return `<div class="rec-group"><h2>${esc(g.name)}</h2><span class="small">${g.recordings.length} recordings · ${g.recordings.filter(r=>r.captures.length).length} with FPS data</span></div>${rs.length?`<div class="rec-grid">${rs.map(card).join('')}</div>`:'<div class="empty" style="padding:20px">No recordings here yet.</div>'}${g.captures.length?`<div class="rec-orphans"><button data-recorphans="${key}">${recOpenOrphans[key]?'Hide':'Show'} ${g.captures.length} FPS captures without a video</button>${recOpenOrphans[key]?`<div class="rec-caps" style="margin-top:8px;grid-template-columns:repeat(auto-fill,minmax(280px,1fr))">${g.captures.map(c=>`<div><div class="small" style="margin-bottom:4px">${recTime(c.start)}</div>`+recCap(c)+`</div>`).join('')}</div>`:''}</div>`:''}`}).join('');
 const v=box.querySelector('video');if(v)v.addEventListener('error',()=>{const n=box.querySelector('[data-recvideoerr]');if(n)n.hidden=false});recAfterRender(box);recSelPaint();
 const q=$('#recSearch');q.oninput=()=>{recSearch=q.value;const pos=q.selectionStart;renderRecList();const n=$('#recSearch');n.focus();n.setSelectionRange(pos,pos)};
}
// Selecting several videos. Only videos on screen stay selected, so Delete never touches a hidden one.
const recSel=new Set();let recSelLast=null,recSelBusy=false;
const recSelCss=document.createElement('style');recSelCss.textContent=`#recList button.rec-pick{position:absolute;top:7px;right:7px;z-index:4;width:26px;height:26px;min-width:0;padding:0;border-radius:7px;border:2px solid rgba(255,255,255,.75);background:rgba(8,10,14,.6);color:transparent;font-size:15px;font-weight:700;line-height:1;cursor:pointer}#recList button.rec-pick:hover{color:rgba(255,255,255,.7)}#recList button.rec-pick[aria-pressed=true]{background:var(--accent);border-color:var(--accent);color:#14200f}.rec-card.picked{border-color:var(--accent);box-shadow:0 0 0 2px var(--accent)}.rec-selbar{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:0 0 10px;font-size:13px}.rec-selbar.on{position:sticky;top:8px;z-index:20;padding:9px 12px;border:1px solid var(--accent);border-radius:10px;background:#161d24;box-shadow:0 8px 22px rgba(0,0,0,.4)}.rec-selbar button{padding:6px 11px;font-size:12px}`;document.head.append(recSelCss);
const recCards=()=>[...document.querySelectorAll('#recList [data-card]')];
function recSelPaint(){const box=$('#recList');if(!box)return;const cards=recCards(),shown=new Set(cards.map(c=>c.dataset.card));
 for(const id of recSel)if(!shown.has(id))recSel.delete(id);
 let bytes=0;for(const c of cards){const on=recSel.has(c.dataset.card);c.classList.toggle('picked',on);c.querySelector('.rec-pick').setAttribute('aria-pressed',on);if(on)bytes+=recFind(c.dataset.card)?.size||0}
 const bar=box.querySelector('.rec-selbar');if(!bar)return;const n=recSel.size;bar.hidden=!cards.length;bar.classList.toggle('on',n>0);
 bar.querySelector('[data-recselinfo]').textContent=n?`${n} selected · ${recSize(bytes)}`:'';
 bar.querySelector('[data-recselall]').hidden=n===shown.size;bar.querySelector('[data-recselnone]').hidden=!n;
 const del=bar.querySelector('[data-recseldel]');del.hidden=!n;del.disabled=recSelBusy}
function recSelToggle(id,range){const ids=recCards().map(c=>c.dataset.card),a=ids.indexOf(recSelLast),b=ids.indexOf(id),on=!recSel.has(id);
 for(const x of range&&a>=0&&b>=0?ids.slice(Math.min(a,b),Math.max(a,b)+1):[id])on?recSel.add(x):recSel.delete(x);
 recSelLast=id;recSelPaint()}
async function recSelDelete(){const picked=[...recSel].map(recFind).filter(Boolean),n=picked.length;if(!n||recSelBusy)return;
 const names=picked.slice(0,5).map(r=>r.name).join('\n')+(n>5?`\n…and ${n-5} more`:'');
 if(!confirm(`Delete ${n} video${n>1?'s':''} (${recSize(picked.reduce((a,r)=>a+r.size,0))})? ${n>1?'They move':'It moves'} to the Recycle Bin, so you can restore ${n>1?'them':'it'} from there.\n\n${names}`))return;
 const ids=picked.map(r=>r.id);if(ids.includes(recPlaying))recPlaying=null;if(recEdit&&ids.includes(recEdit.id))recEdit=null;
 recSelBusy=true;renderRecList();
 const ok=await recPost('rec-delete-many',{ids});recSelBusy=false;
 if(ok){recSel.clear();recSelPaint();toast(`Moved ${n} video${n>1?'s':''} to the Recycle Bin.`)}else loadRecordings()}
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&page==='recordings'&&recSel.size&&!document.querySelector('dialog[open]')){recSel.clear();recSelPaint()}});
document.addEventListener('click',async e=>{if(page!=='recordings')return;
 const pick=e.target.closest('[data-recsel]')||(recSel.size&&!e.target.closest('button')&&e.target.closest('[data-card] .rec-thumb'));
 if(pick){recSelToggle(pick.closest('[data-card]').dataset.card,e.shiftKey);return}
 if(e.target.closest('[data-recselall]')){recCards().forEach(c=>recSel.add(c.dataset.card));recSelPaint();return}
 if(e.target.closest('[data-recselnone]')){recSel.clear();recSelPaint();return}
 if(e.target.closest('[data-recseldel]')){await recSelDelete();return}
 const playTarget=e.target.closest('[data-recplay]');
 if(playTarget&&!e.target.closest('button')){const id=playTarget.dataset.recplay;recPlaying=recPlaying===id?null:id;renderRecList();if(recPlaying)window.scrollTo({top:0,behavior:'smooth'});return}
 const b=e.target.closest('button');if(!b)return;const d=b.dataset;
 if(d.recsubtab){recSubTab=d.recsubtab;renderRecordings();return}
 if(d.recopenproj){recSubTab='projects';if(typeof projData!=='undefined'&&projData){const f=projData.projects.find(p=>p.name===d.recopenproj);if(f)projSelectedId=f.id}renderRecordings();return}
 if(d.recquick){recQuickProj=recQuickProj===d.recquick?null:d.recquick;renderRecList();return}
 if(d.recquickclose!==undefined){recQuickProj=null;renderRecList();return}
 if(d.recquickgo){const wrap=b.closest('.tl-quick-proj'),sel=wrap?.querySelector('[data-recquickselect]'),ni=wrap?.querySelector('[data-recquicknew]'),tl=wrap?.querySelector('[data-recquicktl]');const proj=sel?.value==='__new__'?(ni?.value||'').trim():sel?.value;if(!proj){toast('Enter a project folder name.');ni?.focus();return}if(await projPost('proj-add-recording',{project:proj,recId:d.recquickgo,addToTimeline:!!tl?.checked})){recQuickProj=null;renderRecList();toast('Copied recording + FPS data to project "'+proj+'".')}return}
 if(d.reclauncher!==undefined){recLauncher=d.reclauncher;renderRecList()}
 if(d.recrefresh!==undefined){recData=null;renderRecordings()}
 if(d.recplay){recPlaying=recPlaying===d.recplay?null:d.recplay;renderRecList();if(recPlaying)window.scrollTo({top:0,behavior:'smooth'})}
 if(d.recopen)await recPost('rec-open',{id:d.recopen},false);
 if(d.recreveal)await recPost('rec-reveal',{id:d.recreveal},false);
 if(d.recdelete){const r=recData.groups.flatMap(g=>g.recordings).find(r=>r.id===d.recdelete);if(r&&confirm(`Delete "${r.name}"? It moves to the Recycle Bin, so you can restore it from there.`)){if(recPlaying===r.id)recPlaying=null;if(recEdit&&recEdit.id===r.id)recEdit=null;renderRecList();if(await recPost('rec-delete',{id:r.id}))toast('Moved to the Recycle Bin.')}}
 if(d.recstartapps!==undefined){if(await recPost('rec-start-apps',{}))toast('Opening OBS and CapFrameX…')}
 if(d.recopenlib!==undefined)await recPost('rec-open-library',{},false);
 if(d.reccapture)await recPost('rec-open-capture',{path:d.reccapture},false);
 if(d.recorphans){recOpenOrphans[d.recorphans]=!recOpenOrphans[d.recorphans];renderRecList()}
 if(d.recmove){const name=recData.profiles.find(p=>p.id===d.launcher)?.name||'Unsorted';if(confirm(`Move this video into ${recData.root}\\${name}? Its FPS data is copied next to it. If a video editor project uses the file from its current folder, you'll need to relink it.`)){recPlaying=null;if(await recPost('rec-move',{id:d.recmove,launcher:d.launcher}))toast('Moved into your recordings library.')}}
});
document.addEventListener('change',async e=>{if(page!=='recordings')return;const qs=e.target.closest('select[data-recquickselect]');if(qs){const ni=qs.closest('.tl-quick-proj')?.querySelector('[data-recquicknew]');if(ni){ni.hidden=qs.value!=='__new__';if(!ni.hidden)ni.focus()}return}const es=e.target.closest('select[data-receditproject]');if(es&&recEdit){recEdit.project=es.value;renderRecList();return}const s=e.target.closest('select[data-recassign]');if(!s)return;const r=recData.groups.flatMap(g=>g.recordings).find(r=>r.id===s.dataset.recassign);if(r&&r.inLibrary&&!confirm('Move this video (and its FPS data) into the '+(s.selectedOptions[0].text)+' folder?')){renderRecList();return}recPlaying=null;if(await recPost('rec-assign',{id:s.dataset.recassign,launcher:s.value}))toast('Launcher updated.')});
setInterval(async()=>{if(page!=='recordings'||document.hidden)return;try{const r=await fetch('/api/capture-status');if(!r.ok)return;const st=await r.json();recLive=st;recJobsTick(st.clipJobs);if(typeof tlExportJobsTick==='function')tlExportJobsTick(st.exportJobs);const live=$('#recLive');if(live)live.innerHTML=recLiveBar();recRenderRecorder();if(recMarks.changed!==null&&(st.changed!==recMarks.changed||st.seq!==recMarks.seq)){loadRecordings();if(typeof loadProjects==='function')loadProjects(true)}recMarks={changed:st.changed,seq:st.seq}}catch(e){}},1500);

// ---------------------------------------------------------------- trim, clips and notes (clips.py)
let recEdit=null,recNoteEdit=null,recJobSeen={},recScrub=null;
const recClipCss=document.createElement('style');recClipCss.textContent=`.rec-note{margin-top:8px;padding:8px 11px;border-left:3px solid #405038;background:#11161b;border-radius:6px;font-size:13px;white-space:pre-wrap;word-break:break-word}.rec-noteedit{margin-top:8px;display:grid;gap:6px}.rec-noteedit textarea{width:100%;min-height:74px;resize:vertical;font:inherit;background:#11161b;color:var(--text);border:1px solid var(--line);border-radius:7px;padding:9px}.rec-noteedit div{display:flex;gap:6px}.rec-noteedit button{padding:6px 11px;font-size:13px}.rec-job{margin-top:8px;font-size:12px;color:var(--muted);display:flex;gap:10px;align-items:center;flex-wrap:wrap}.rec-job progress{width:180px;accent-color:#bded94}.rec-job.err{color:#ffb4b4}.rec-job.ok{color:var(--accent)}.rec-job button{padding:4px 8px;font-size:11px}.rec-edit{margin-top:10px;padding:14px 16px;border:1px solid var(--line);border-radius:9px;background:#11161b;display:grid;gap:11px}.rec-edit-row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}.rec-edit-row input:not([type=checkbox]){width:110px;padding:7px}.rec-edit-row input.rec-clipname{width:280px}.rec-edit-row button{padding:6px 10px;font-size:12px}.rec-scrub-wrap{padding:22px 10px 4px;user-select:none;touch-action:none}.rec-scrub{position:relative;height:42px;background:#181f27;border:1px solid var(--line);border-radius:8px;cursor:pointer}.rec-scrub-bg{position:absolute;inset:2px 0;opacity:.32;pointer-events:none}.rec-scrub-bg svg{width:100%;height:100%;display:block}.rec-scrub-dim{position:absolute;top:0;bottom:0;background:rgba(8,10,13,.66);pointer-events:none;border-radius:7px}.rec-scrub-sel{position:absolute;top:-1px;bottom:-1px;border-top:3px solid var(--accent);border-bottom:3px solid var(--accent);background:rgba(189,237,148,.13);cursor:grab;box-sizing:border-box}.rec-scrub-sel:active{cursor:grabbing}.rec-scrub-handle{position:absolute;top:-3px;bottom:-3px;width:16px;margin-left:-8px;background:var(--accent);border-radius:6px;cursor:ew-resize;display:flex;align-items:center;justify-content:center;box-shadow:0 2px 8px rgba(0,0,0,.55);z-index:3;transition:transform .08s}.rec-scrub-handle:hover,.rec-scrub-handle.active{transform:scaleX(1.12);background:#d2f6b2}.rec-scrub-handle:after{content:'';width:2px;height:16px;border-left:2px solid #182414;border-right:2px solid #182414;box-sizing:content-box}.rec-scrub-tip{position:absolute;bottom:calc(100% + 6px);left:50%;transform:translateX(-50%);background:#232e20;border:1px solid #536b46;color:var(--accent);font:11px Consolas,monospace;padding:2px 6px;border-radius:5px;white-space:nowrap;pointer-events:none}.rec-scrub-playhead{position:absolute;top:-4px;bottom:-4px;width:2px;background:#ff6b6b;pointer-events:none;z-index:2}.rec-scrub-playhead:before{content:'';position:absolute;top:-2px;left:-4px;border-left:5px solid transparent;border-right:5px solid transparent;border-top:6px solid #ff6b6b}.rec-scrub-times{display:flex;justify-content:space-between;font:11px Consolas,monospace;color:var(--muted);margin-top:5px}main:has(#recList){max-width:none}.rec-video video{max-height:calc(100vh - 120px)}`;document.head.append(recClipCss);
function recClock(s){s=Math.round(Math.max(0,s||0)*10)/10;const h=Math.floor(s/3600),m=Math.floor(s%3600/60),x=(s%60).toFixed(1).padStart(4,'0');return (h?h+':'+String(m).padStart(2,'0'):m)+':'+x}
function recParse(t){t=String(t).trim();if(!t)return NaN;const p=t.split(':');if(p.length>3||p.some(x=>x.trim()===''||isNaN(x)))return NaN;return p.reduce((a,x)=>a*60+parseFloat(x),0)}
function recFind(id){return recData?recData.groups.flatMap(g=>g.recordings).find(r=>r.id===id):null}
function recJobsFor(id){return (recLive?.clipJobs||[]).filter(j=>j.rec===id)}
function recNoteHtml(r){const clip=r.clip?`<div class="rec-meta">Clip of ${esc(r.clip.of)}, ${recClock(r.clip.start)} to ${recClock(r.clip.end)}</div>`:'';
 if(recNoteEdit&&recNoteEdit.id===r.id)return clip+`<div class="rec-noteedit"><textarea data-recnotetext placeholder="What happened in this recording? Settings, bugs to report, good moments…">${esc(recNoteEdit.text)}</textarea><div><button class="primary" data-recnotesave="${r.id}">Save note</button><button data-recnotecancel>Cancel</button></div></div>`;
 return clip+(r.note?`<div class="rec-note">${esc(r.note)}</div>`:'')}
function recJobHtml(r){return recJobsFor(r.id).map(j=>{
 if(j.state==='running')return `<div class="rec-job" data-recjob="${j.id}"><span>${j.kind==='clip'?'Saving clip '+esc(j.output):'Trimming '+esc(j.source)}${j.project?' → '+esc(j.project):''}…</span><progress max="1" value="${j.progress}"></progress><span data-recjobpct>${Math.round(j.progress*100)}%</span><button data-recjobcancel="${j.id}">Cancel</button></div>`;
 if(j.state==='done')return `<div class="rec-job ok"><span>✓ ${j.project?(j.kind==='clip'?'Saved clip '+esc(j.output)+' into project '+esc(j.project)+' ('+recClock(j.end-j.start)+') with FPS data':'Trimmed into project '+esc(j.project)+' ('+recClock(j.end-j.start)+') with FPS data. Original in Recycle Bin.'):(j.kind==='clip'?'Saved clip '+esc(j.output)+' next to this video ('+recClock(j.end-j.start)+') with FPS data':'Trimmed to '+recClock(j.end-j.start)+'. The original is in the Recycle Bin if you need it back.')}</span>${j.project?`<button data-recopenproj="${esc(j.project)}">Open in Timeline →</button>`:''}<button data-recjobdismiss="${j.id}">OK</button></div>`;
 return `<div class="rec-job ${j.state==='error'?'err':''}"><span>${j.state==='error'?'⚠ '+esc(j.error):(j.kind==='clip'?'Clip':'Trim')+' cancelled.'}</span><button data-recjobdismiss="${j.id}">Dismiss</button></div>`}).join('')}
function recEditorHtml(r){const e=recEdit;if(!e||e.id!==r.id)return '';const busy=recJobsFor(r.id).some(j=>j.state==='running');const projs=(typeof projData!=='undefined'&&projData?.projects)||[];const hasProj=!!e.project;const bgSeries=r.captures?.[0]?.series||r.base?.series||null;
 return `<div class="rec-edit" data-receditor="${r.id}">
<div class="rec-scrub-wrap">
  <div class="rec-scrub" data-recscrub title="Drag the left and right green handles to set start & end, or click to scrub">
    ${bgSeries&&bgSeries.length>=2?`<div class="rec-scrub-bg">${recSpark(bgSeries)}</div>`:''}
    <div class="rec-scrub-dim" data-recdiml style="left:0;width:0%"></div>
    <div class="rec-scrub-dim" data-recdimr style="right:0;width:0%"></div>
    <div class="rec-scrub-sel" data-recsel style="left:0%;width:100%" title="Drag selection to slide clip window"></div>
    <div class="rec-scrub-playhead" data-recph style="left:0%"></div>
    <div class="rec-scrub-handle" data-rechandle="start" style="left:0%" title="Drag to set clip start"><span class="rec-scrub-tip" data-rectip="start">0:00.0</span></div>
    <div class="rec-scrub-handle" data-rechandle="end" style="left:100%" title="Drag to set clip end"><span class="rec-scrub-tip" data-rectip="end">—</span></div>
  </div>
  <div class="rec-scrub-times"><span>0:00.0</span><span data-receditlen></span><span data-recdurlabel>${e.dur?recClock(e.dur):''}</span></div>
</div>
<div class="rec-edit-row"><span>Start</span><input data-receditfield="start" value="${recClock(e.start)}"><button data-recsetstart>Set to playhead</button><span style="width:12px"></span><span>End</span><input data-receditfield="end" value="${e.end==null?'':recClock(e.end)}" placeholder="end of video"><button data-recsetend>Set to playhead</button></div>
<div class="rec-edit-row"><button data-recpreview>▶ Preview selection</button><label class="check" style="margin:0"><input type="checkbox" data-receditexact ${e.exact?'checked':''}> Exact cut (re-encodes, slower)</label></div>
<div class="rec-edit-row"><span class="small">Destination</span><select data-receditproject style="width:auto;min-width:210px;padding:7px"><option value="" ${!e.project?'selected':''}>Keep in recordings library</option>${projs.map(p=>`<option value="${esc(p.name)}" ${e.project===p.name?'selected':''}>Project: ${esc(p.name)}</option>`).join('')}<option value="__new__" ${e.project==='__new__'?'selected':''}>+ New project folder…</option></select>${e.project==='__new__'?`<input data-receditnewproj value="${esc(e.newProject||'')}" placeholder="New project name" style="width:200px">`:''}${hasProj?`<label class="check" style="margin:0"><input type="checkbox" data-receditaddtl ${e.addToTimeline!==false?'checked':''}> Add to timeline</label>`:''}</div>
<div class="rec-edit-row"><input class="rec-clipname" data-receditname value="${esc(e.name)}" placeholder="Clip name"><button class="primary" data-recsaveclip ${busy?'disabled':''}>Save as new clip</button><button data-rectrim ${busy?'disabled':''}>Trim this recording…</button><button data-receditclose>Close</button></div>
<div class="small">Drag the two green handles to scrub and pick your start and end frames (or drag the middle highlight to slide the window). Clips and trims automatically keep their CapFrameX &amp; base FPS data.</div></div>`}
function recEditUpdate(setInputs){const e=recEdit,box=e&&document.querySelector(`[data-receditor="${e.id}"]`);if(!box)return;const dur=e.dur||0,end=e.end==null?dur:e.end;
 if(dur>0){
  const lPct=Math.max(0,Math.min(100,e.start/dur*100));
  const rPct=Math.max(lPct,Math.min(100,end/dur*100));
  const phPct=Math.max(0,Math.min(100,(e.t||0)/dur*100));
  const dl=box.querySelector('[data-recdiml]'),dr=box.querySelector('[data-recdimr]'),sel=box.querySelector('[data-recsel]');
  const hs=box.querySelector('[data-rechandle="start"]'),he=box.querySelector('[data-rechandle="end"]'),ph=box.querySelector('[data-recph]');
  const ts=box.querySelector('[data-rectip="start"]'),te=box.querySelector('[data-rectip="end"]'),du=box.querySelector('[data-recdurlabel]');
  if(dl)dl.style.width=lPct+'%';
  if(dr)dr.style.width=(100-rPct)+'%';
  if(sel){sel.style.left=lPct+'%';sel.style.width=(rPct-lPct)+'%'}
  if(hs)hs.style.left=lPct+'%';
  if(he)he.style.left=rPct+'%';
  if(ph)ph.style.left=phPct+'%';
  if(ts)ts.textContent=recClock(e.start);
  if(te)te.textContent=recClock(end);
  if(du)du.textContent=recClock(dur);
 }
 box.querySelector('[data-receditlen]').textContent=e.end==null&&!dur?'':end>e.start?'Selected '+recClock(end-e.start):'End must be after start';
 if(setInputs){box.querySelector('[data-receditfield="start"]').value=recClock(e.start);box.querySelector('[data-receditfield="end"]').value=e.end==null?'':recClock(e.end)}}
function recAfterRender(box){const v=box.querySelector('video');
 if(v&&recEdit&&recEdit.id===recPlaying){
  const syncDur=()=>{const e=recEdit;if(!e)return;if(isFinite(v.duration)&&v.duration>0){e.dur=v.duration;if(e.end==null||e.end>v.duration)e.end=v.duration}if(e.t)v.currentTime=e.t;recEditUpdate(true)};
  v.addEventListener('loadedmetadata',syncDur);
  if(v.readyState>=1)syncDur();
  v.addEventListener('timeupdate',()=>{const e=recEdit;if(!e)return;e.t=v.currentTime;if(e.preview&&v.currentTime>=(e.end??Infinity)){v.pause();e.preview=false}const ph=box.querySelector('[data-recph]');if(ph&&e.dur>0)ph.style.left=Math.max(0,Math.min(100,v.currentTime/e.dur*100))+'%'});
  recEditUpdate(false)}
 if(recNoteEdit){const t=box.querySelector('[data-recnotetext]');if(t){t.focus();t.setSelectionRange(t.value.length,t.value.length)}}}
document.addEventListener('pointerdown',e=>{
 if(page!=='recordings'||!recEdit)return;
 const bar=e.target.closest('[data-recscrub]');if(!bar)return;
 const v=document.querySelector('.rec-video video');
 const dur=recEdit.dur||(v&&isFinite(v.duration)?v.duration:0);
 if(!(dur>0))return;
 recEdit.dur=dur;
 if(recEdit.end==null)recEdit.end=dur;
 e.preventDefault();
 const handle=e.target.closest('[data-rechandle]');
 const sel=e.target.closest('[data-recsel]');
 const rect=bar.getBoundingClientRect();
 const timeAt=cx=>Math.max(0,Math.min(dur,((cx-rect.left)/rect.width)*dur));
 let mode='seek';
 if(handle)mode=handle.dataset.rechandle;
 else if(sel)mode='window';
 if(handle)handle.classList.add('active');
 const wasPlaying=v&&!v.paused;
 if(v&&(mode==='start'||mode==='end'||mode==='window'))v.pause();
 recEdit.preview=false;
 recScrub={mode,bar,rect,dur,v,handle,start0:recEdit.start,end0:recEdit.end,downT:timeAt(e.clientX),wasPlaying};
 bar.setPointerCapture(e.pointerId);
 if(mode==='seek'){const t=timeAt(e.clientX);recEdit.t=t;if(v)v.currentTime=t;recEditUpdate(false)}
});
document.addEventListener('pointermove',e=>{
 if(!recScrub||!recEdit)return;
 const {mode,rect,dur,v,start0,end0,downT}=recScrub;
 const t=Math.max(0,Math.min(dur,((e.clientX-rect.left)/rect.width)*dur));
 const minGap=Math.min(0.25,dur*0.02);
 if(mode==='start'){
  recEdit.start=Math.min(t,(recEdit.end??dur)-minGap);
  recEdit.t=recEdit.start;
  if(v)v.currentTime=recEdit.start;
  recEditUpdate(true);
 }else if(mode==='end'){
  recEdit.end=Math.max(t,recEdit.start+minGap);
  recEdit.t=recEdit.end;
  if(v)v.currentTime=recEdit.end;
  recEditUpdate(true);
 }else if(mode==='window'){
  const len=end0-start0;
  let ns=start0+(t-downT);
  ns=Math.max(0,Math.min(dur-len,ns));
  recEdit.start=ns;recEdit.end=ns+len;
  recEdit.t=ns;
  if(v)v.currentTime=ns;
  recEditUpdate(true);
 }else if(mode==='seek'){
  recEdit.t=t;
  if(v)v.currentTime=t;
  recEditUpdate(false);
 }
});
document.addEventListener('pointerup',e=>{
 if(!recScrub)return;
 if(recScrub.handle)recScrub.handle.classList.remove('active');
 try{recScrub.bar.releasePointerCapture(e.pointerId)}catch(_){}
 recScrub=null;
});
document.addEventListener('pointercancel',()=>{
 if(!recScrub)return;
 if(recScrub.handle)recScrub.handle.classList.remove('active');
 recScrub=null;
});
function recJobsTick(jobs){let reload=false;for(const j of jobs||[]){if(recJobSeen[j.id]==='running'&&j.state!=='running')reload=true;recJobSeen[j.id]=j.state;
 const row=document.querySelector(`[data-recjob="${j.id}"]`);if(row&&j.state==='running'){row.querySelector('progress').value=j.progress;row.querySelector('[data-recjobpct]').textContent=Math.round(j.progress*100)+'%'}}
 if(reload){loadRecordings();if(typeof loadProjects==='function')loadProjects(true)}}
function recReleaseVideo(){const v=document.querySelector('.rec-video video');if(v){v.pause();v.removeAttribute('src');v.load()}}
document.addEventListener('click',async e=>{const b=e.target.closest('button');if(!b||page!=='recordings')return;const d=b.dataset,ed=recEdit,v=document.querySelector('.rec-video video');
 if(d.recedit){if(recEdit&&recEdit.id===d.recedit&&recPlaying===d.recedit)recEdit=null;else{const r=recFind(d.recedit);recEdit={id:d.recedit,start:0,end:null,dur:0,exact:true,name:(r?r.name.replace(/\.[^.]+$/,''):'')+' clip',project:'',newProject:'',addToTimeline:true};recPlaying=d.recedit}renderRecList();return}
 if(d.recsetstart!==undefined&&ed&&v){ed.start=v.currentTime;recEditUpdate(true)}
 if(d.recsetend!==undefined&&ed&&v){ed.end=v.currentTime;recEditUpdate(true)}
 if(d.recpreview!==undefined&&ed&&v){v.currentTime=ed.start;ed.preview=true;v.play()}
 if(d.receditclose!==undefined){recEdit=null;renderRecList()}
 if((d.recsaveclip!==undefined||d.rectrim!==undefined)&&ed){const trim=d.rectrim!==undefined,end=ed.end==null?1e9:ed.end;
  if(!(end>ed.start+0.2)){toast('Set the end after the start.');return}
  const projName=ed.project==='__new__'?(ed.newProject||'').trim():(ed.project||'');
  if(ed.project==='__new__'&&!projName){toast('Enter a name for the new project folder.');return}
  if(trim&&!confirm(`Trim this recording to ${recClock(ed.start)} – ${ed.end==null?'the end':recClock(ed.end)}${projName?' and move it into project "'+projName+'"':''}? Everything outside that part is cut from the file. The original goes to the Recycle Bin, so you can restore it from there.`))return;
  const args={id:ed.id,start:ed.start,end,exact:ed.exact,name:ed.name,project:projName,addToTimeline:!!(projName&&ed.addToTimeline!==false)};
  if(trim){recReleaseVideo();recPlaying=null;recEdit=null}
  if(await recPost(trim?'rec-trim':'rec-clip',args))toast(trim?'Trimming. You can keep using the hub.':'Saving clip. You can keep using the hub.')}
 if(d.recnote){const r=recFind(d.recnote);recNoteEdit={id:d.recnote,text:r?.note||''};renderRecList()}
 if(d.recnotecancel!==undefined){recNoteEdit=null;renderRecList()}
 if(d.recnotesave){const t=document.querySelector('[data-recnotetext]'),text=t?t.value:(recNoteEdit?.text||'');recNoteEdit=null;if(await recPost('rec-note',{id:d.recnotesave,note:text}))toast(text.trim()?'Note saved.':'Note removed.');else{recNoteEdit={id:d.recnotesave,text};renderRecList()}}
 if(d.recjobcancel)await recPost('rec-job-cancel',{job:d.recjobcancel});
 if(d.recjobdismiss)await recPost('rec-job-dismiss',{job:d.recjobdismiss});
});
document.addEventListener('input',e=>{if(page!=='recordings')return;const t=e.target;
 if(t.matches('[data-recnotetext]')&&recNoteEdit){recNoteEdit.text=t.value;return}
 if(!recEdit)return;
 if(t.dataset.receditfield){const f=t.dataset.receditfield,val=recParse(t.value);if(f==='end'&&!t.value.trim())recEdit.end=null;else if(!isNaN(val))recEdit[f]=val;recEditUpdate(false)}
 if(t.matches('[data-receditname]'))recEdit.name=t.value;
 if(t.matches('[data-receditnewproj]'))recEdit.newProject=t.value;
 if(t.matches('[data-receditaddtl]'))recEdit.addToTimeline=t.checked;
 if(t.matches('[data-receditexact]'))recEdit.exact=t.checked});


// ---------------------------------------------------------------- built-in recorder (recorder.py)
let recRecSig='',recRecBusy=false,recIntroShown=false;
const recRecCss=document.createElement('style');recRecCss.textContent=`.rr-dlg{width:min(620px,94vw);max-height:90vh;overflow:auto;background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:14px;padding:20px 24px}.rr-dlg[open]{display:grid;gap:12px}.rr-dlg::backdrop{background:rgba(5,8,12,.72)}.rr-dlg h2{margin:0;font-size:20px}.rr-dlg h3{margin:6px 0 0;font-size:14px}.rr-choice{display:flex;gap:10px;align-items:flex-start;padding:10px 12px;border:1px solid var(--line);border-radius:8px}.rr-meters{display:grid;gap:6px}.rr-meter{display:grid;grid-template-columns:110px minmax(0,1fr);gap:10px;align-items:center;font-size:12px;color:var(--muted)}.rr-bar{position:relative;height:10px;border-radius:5px;overflow:hidden;background:linear-gradient(90deg,#6fbf5a 0 70%,#e0c04a 70% 90%,#e0605a 90%)}.rr-bar i{position:absolute;right:0;top:0;bottom:0;width:100%;background:#11161b;transition:width .08s linear}.rr-ram{font-size:13px;padding:8px 11px;border:1px solid var(--line);border-radius:8px;background:#11161b}.rr-keyin{width:auto;min-width:44px;max-width:130px;text-align:center;cursor:pointer;border:1px solid var(--line);border-bottom-width:3px;border-radius:7px;padding:4px 9px;font:600 13px Consolas,monospace;background:#11161b;color:var(--text)}.rr-keyin:focus{border-color:var(--accent);outline:none}.rr-card{border:1px solid var(--line);border-radius:12px;background:var(--panel);padding:14px 18px;margin:0 0 14px;display:grid;gap:10px}.rr-card h3{margin:0;font-size:15px}.rr-row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.rr-row.between{justify-content:space-between}.rr-keys{display:flex;gap:8px;flex-wrap:wrap;align-items:center}.rr-key{border:1px solid var(--line);border-bottom-width:3px;border-radius:7px;padding:3px 9px;font:600 12px Consolas,monospace;background:#11161b;color:var(--text)}.rr-prog{width:100%;height:10px;accent-color:#bded94}.rr-err{color:#ffb4b4;font-size:12px}.rr-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:10px 16px}.rr-grid label{display:grid;gap:4px;font-size:12px;color:var(--muted)}.rr-grid input[type=text],.rr-grid input[type=number],.rr-grid select{padding:6px 8px}.rr-modal{position:fixed;inset:0;background:rgba(5,8,12,.72);z-index:60;display:flex;align-items:center;justify-content:center;padding:20px}.rr-dialog{max-width:620px;width:100%;background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:22px 26px;display:grid;gap:12px;max-height:90vh;overflow:auto}.rr-dialog h2{margin:0;font-size:20px}.rr-dialog ul{margin:0;padding-left:20px;display:grid;gap:7px;font-size:13.5px}.rr-note{font-size:12px;color:var(--muted)}`;document.head.append(recRecCss);
function recRecorder(){return recLive&&recLive.recorder?recLive.recorder:null}
async function recrAct(action,args={},msg){try{const r=await fetch('/api/'+action,{method:'POST',headers:{'Content-Type':'application/json','X-Hub-Token':state.token},body:JSON.stringify(args)});const d=await r.json();if(!r.ok)throw Error(d.error);if(d.live)recLive=d.live;if(msg)toast(msg);recRecSig='';recRenderRecorder(true);return true}catch(e){toast(e.message);recRecSig='';recRenderRecorder(true);return false}}
function recrKeyHtml(k){return `<span class="rr-key">${esc(k)}</span>`}
function recRenderRecorder(force){
 const box=$('#recRecorder');if(!box)return;const r=recRecorder();
 if(!r){box.innerHTML='';return}
 const sig=JSON.stringify(r,(k,v)=>k==='time'?undefined:v);
 if(!force&&sig===recRecSig)return;
 if(!force&&box.contains(document.activeElement)&&/INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName))return;
 recRecSig=sig;const s=r.settings||{},j=r.job||{};
 if(!r.available){box.innerHTML='';return}
 if(!r.installed){
  const busy=['downloading','extracting','configuring'].includes(j.state);
  box.innerHTML=`<div class="rr-card"><div class="rr-row between"><h3>● Record with one key, no OBS window needed</h3>${busy?'':`<div class="rr-row"><button data-recr="settings">⚙ Recorder settings</button><button data-recr="intro">What is this?</button><button class="primary" data-recr="intro">Set up recorder (~150 MB)</button></div>`}</div>${busy?`<div class="small">${esc(j.message)}</div><progress class="rr-prog" max="1" value="${j.progress||0}"></progress><div><button data-recr="cancel">Cancel</button></div>`:`<div class="small">Press ${recrKeyHtml(s.toggleKey)} to start and stop recording${s.replayEnabled?`, and ${recrKeyHtml(s.replayKey)} to save the last ${recrLen(s.replaySeconds)}`:''}. Vicehub uses OBS in the background to do the recording.</div>`}${j.state==='error'?`<div class="rr-err">${esc(j.error||'Setup failed.')}</div>`:''}</div>`;
  if(!s.introSeen&&!recIntroShown&&!busy){recIntroShown=true;recShowIntro()}
  return}
 const on=r.enabled,statusPill=!on?'<span class="rec-pill off">Recorder off</span>':r.recording?'<span class="rec-pill on">● Recording</span>':r.ready?'<span class="rec-pill ok">Ready</span>':r.running?'<span class="rec-pill off">Starting…</span>':'<span class="rec-pill off">Waiting for a game</span>';
 const he=Object.entries(r.hotkeyErrors||{}).map(([k,v])=>`<div class="rr-err">${esc(v)}.</div>`).join('');
 box.innerHTML=`<div class="rr-card"><div class="rr-row between"><div class="rr-row"><h3>● Recorder</h3>${statusPill}${!s.replayEnabled?'<span class="rec-pill off">Replay off</span>':r.replayActive?'<span class="rec-pill ok">Replay buffer on · last '+recrLen(s.replaySeconds)+'</span>':''}${r.target?`<span class="rec-pill off">Capturing ${esc(r.target.split(':')[1]||'the screen')}</span>`:''}</div><div class="rr-row"><label class="check" style="margin:0"><input type="checkbox" data-recr-enable ${on?'checked':''}> On</label></div></div>
 <div class="rr-keys">${recrKeyHtml(s.toggleKey)} start / stop recording ${s.replayEnabled?`${recrKeyHtml(s.replayKey)} save the last ${recrLen(s.replaySeconds)}`:''}</div>
 <div class="rr-row"><button data-recr="toggle" ${on?'':'disabled'}>${r.recording?'■ Stop recording':'● Start recording'}</button>${s.replayEnabled?`<button data-recr="replay" ${on?'':'disabled'}>Save last ${recrLen(s.replaySeconds)}</button>`:''}${r.running?`<button data-recr="stop" ${r.recording?'disabled':''}>Close recorder</button>`:`<button data-recr="start" ${on?'':'disabled'}>Open recorder now</button>`}<button data-recr="settings">⚙ Recorder settings</button><button data-recr="intro">How it works</button></div>
 ${r.restartNeeded?'<div class="rr-err" style="color:#d8b26a">Some changes apply the next time the recorder opens. <button data-recr="restart" style="padding:3px 8px;font-size:11px">Restart recorder</button></div>':''}${r.error&&on&&!r.ready?`<div class="small">${esc(r.error)}</div>`:''}${he}
 ${r.recording?'<div class="rr-meters" id="rrMeters"></div>':''}
</div>`;
}
function recShowIntro(){
 if(document.querySelector('.rr-modal'))return;const r=recRecorder(),s=(r&&r.settings)||{toggleKey:'=',replayKey:'-',replaySeconds:30};
 const m=document.createElement('div');m.className='rr-modal';
 m.innerHTML=`<div class="rr-dialog" role="dialog" aria-label="About the recorder"><h2>Record your gameplay with one key</h2><div>Vicehub can record for you, so you never have to open or set up OBS.</div><ul><li><b>Press ${esc(s.toggleKey)}</b> to start and stop a recording. A small message shows in the game so you know it worked.</li><li><b>Replay (optional):</b> press ${esc(s.replayKey)} to save the last ${esc(recrLen(s.replaySeconds))} as a clip, after something cool happens.</li><li>It records the game you launched from Vicehub, with game sound. If the game itself can\'t be captured, it records the screen the game is on. Turn on your microphone in the recorder settings if you want it.</li><li>Recordings and clips appear on this page, sorted by launcher, ready to play, trim and share.</li></ul><div class="rr-note"><b>How it works:</b> Vicehub downloads OBS Studio (free, open source, about 150 MB) into its own folder and runs it hidden in the background. It does not touch an OBS you already have installed. You can remove it any time in the recorder settings.</div>${r&&r.installed?'':`<label class="check rr-choice"><input type="checkbox" data-rr-replay ${s.replayEnabled===false?'':'checked'}> <span><b>Turn on replay</b><br><span class="rr-note">Keeps the last ${esc(recrLen(s.replaySeconds))} in memory while you play (about ${recrRam(s.replaySeconds,s.quality,r&&r.bitrates)} of RAM). You can change this later in Recorder settings.</span></span></label>`}<div class="rr-row" style="justify-content:flex-end">${r&&r.installed?'<button class="primary" data-rr-modal="later">Close</button>':'<button data-rr-modal="later">Not now</button><button class="primary" data-rr-modal="install">Download and set up</button>'}</div></div>`;
 document.body.append(m);
}
document.addEventListener('click',async e=>{
 const mb=e.target.closest('[data-rr-modal]');
 if(mb){const act=mb.dataset.rrModal,modal=mb.closest('.rr-modal'),box=modal.querySelector('[data-rr-replay]'),choice=box?{replayEnabled:box.checked}:{};modal.remove();await recrAct('rec-recorder-intro-seen');if(act==='install')await recrAct('rec-recorder-install',choice);return}
 if(page!=='recordings')return;const b=e.target.closest('[data-recr]');if(!b)return;const a=b.dataset.recr;
 if(a==='intro')recShowIntro();
 else if(a==='cancel')await recrAct('rec-recorder-cancel');
 else if(a==='toggle')await recrAct('rec-recorder-toggle');
 else if(a==='replay')await recrAct('rec-recorder-replay');
 else if(a==='start')await recrAct('rec-recorder-start',{},'Opening the recorder in the background…');
 else if(a==='stop')await recrAct('rec-recorder-stop');
 else if(a==='restart')await recrAct('rec-recorder-restart');
 else if(a==='settings')openRecorderSettings();
});
document.addEventListener('change',async e=>{
 if(page!=='recordings')return;
 const en=e.target.closest('[data-recr-enable]');if(en){await recrAct('rec-recorder-enable',{enabled:en.checked});return}
});

// Recorder settings window: opened from the Recording tab and from Hub settings.
let recrDlg=null;
function recrLen(n){return n<120?n+' seconds':(n%60?(n/60).toFixed(1):n/60)+' minutes'}
function recrRam(seconds,quality,rates){const kbps=((rates||{})[quality]||14000)+160,mb=kbps*seconds/8/1000;return mb>=1000?(mb/1000).toFixed(1)+' GB':Math.max(1,Math.round(mb))+' MB'}
async function openRecorderSettings(){
 if(!recrDlg){recrDlg=document.createElement('dialog');recrDlg.className='rr-dlg';document.body.append(recrDlg);
  recrDlg.addEventListener('click',async e=>{const b=e.target.closest('button');if(!b)return;const d=b.dataset;
   if(d.rrClose!==undefined)recrDlg.close();
   else if(d.rrLen){await recrSave({replaySeconds:Number(d.rrLen)})}
   else if(d.rrRemove!==undefined){if(confirm('Remove the recorder and its downloaded OBS? Your recordings stay where they are.')){await recrSave(null,'rec-recorder-remove');}}});
  recrDlg.addEventListener('input',e=>{const t=e.target;if(t.dataset.rrSet!=='replaySeconds')return;const r=recRecorder(),n=Number(t.value);if(r&&n>=5&&n<=1200)recrDlg.querySelector('[data-rr-ram]').textContent=recrRam(n,r.settings.quality,r.bitrates)});
  recrDlg.addEventListener('change',async e=>{const t=e.target.closest('[data-rr-set]');if(!t)return;await recrSave({[t.dataset.rrSet]:t.type==='checkbox'?t.checked:(t.type==='number'?Number(t.value):t.value)})});
  recrDlg.addEventListener('keydown',async e=>{const inp=e.target.closest('[data-rr-key]');if(!inp||['Control','Shift','Alt','Meta','Tab','Escape'].includes(e.key))return;e.preventDefault();
   const k=recrKeyName(e.code);if(!k){recrDlgDraw('That key can’t be used.',true);return}
   await recrSave({[inp.dataset.rrKey]:[e.ctrlKey?'Ctrl':'',e.altKey?'Alt':'',e.shiftKey?'Shift':'',k].filter(Boolean).join('+')})});
 }
 try{const r=await fetch('/api/capture-status');const d=await r.json();recLive=d}catch(e){}
 if(!recRecorder()){toast('The recorder is not available yet.');return}
 recrDlgDraw();if(!recrDlg.open)recrDlg.showModal();
}
function recrKeyName(code){return code.startsWith('Key')?code.slice(3):code.startsWith('Digit')?code.slice(5):/^F\d+$/.test(code)?code:({Backquote:'`',Minus:'-',Equal:'=',BracketLeft:'[',BracketRight:']',Semicolon:';',Quote:"'",Comma:',',Period:'.',Slash:'/',Backslash:'\\',Space:'Space',Insert:'Insert',Delete:'Delete',Home:'Home',End:'End',PageUp:'PageUp',PageDown:'PageDown',Pause:'Pause',ScrollLock:'ScrollLock',PrintScreen:'PrintScreen'})[code]}
async function recrSave(args,action='rec-recorder-settings'){
 try{const r=await fetch('/api/'+action,{method:'POST',headers:{'Content-Type':'application/json','X-Hub-Token':state.token},body:JSON.stringify(args||{})});const d=await r.json();if(!r.ok)throw Error(d.error);if(d.live)recLive=d.live;recrDlgDraw('Saved.')}
 catch(e){recrDlgDraw(e.message,true)}
 recRecSig='';recRenderRecorder(true);
}
function recrDlgDraw(msg,bad){
 const r=recRecorder();if(!recrDlg||!r)return;const s=r.settings;
 const opt=(v,cur,label)=>`<option value="${v}" ${String(cur)===String(v)?'selected':''}>${label}</option>`;
 const check=(k,label)=>`<label class="check"><input type="checkbox" data-rr-set="${k}" ${s[k]?'checked':''}> ${label}</label>`;
 recrDlg.innerHTML=`<div class="rr-row between"><h2>Recorder settings</h2><button type="button" data-rr-close title="Close">✕</button></div>
 ${r.installed?'':'<div class="rr-note">The recorder isn’t set up yet. You can choose your settings now and set it up from the Recording tab.</div>'}
 <h3>Hotkeys</h3><div class="rr-grid"><label>Start / stop recording<input type="text" class="rr-keyin" data-rr-key="toggleKey" value="${esc(s.toggleKey)}" readonly></label><label>Save a replay clip<input type="text" class="rr-keyin" data-rr-key="replayKey" value="${esc(s.replayKey)}" readonly ${s.replayEnabled?'':'disabled'}></label></div>
 <div class="rr-note">Click a box, then press the new key. Plain keys like = or - can’t be typed in other apps while a game or the recorder is open.</div>${check('hotkeysAlways','Keys work even when no game is open')}
 <h3>Replay</h3>${check('replayEnabled','Enable replay (save a clip of what just happened)')}
 ${s.replayEnabled?`<div class="rr-row">${[15,30,60,120,300,600].map(n=>`<button type="button" data-rr-len="${n}" class="${s.replaySeconds===n?'primary':''}">${n<60?n+'s':n/60+' min'}</button>`).join('')}<label style="margin:0">or <input type="number" min="5" max="1200" data-rr-set="replaySeconds" value="${s.replaySeconds}" style="width:90px"> seconds</label></div>
 <div class="rr-ram">Replay uses about <b data-rr-ram>${recrRam(s.replaySeconds,s.quality,r.bitrates)}</b> of RAM at ${esc(s.quality)} quality, on top of what the recorder itself uses.</div>`:'<div class="rr-note">Replay is off. No memory is set aside for it and its key is free for other apps.</div>'}
 <h3>Video and sound</h3><div class="rr-grid">
  <label>Sound to record<select data-rr-set="audioSource">${opt('desktop',s.audioSource,'Desktop sound (everything you hear)')}${opt('game',s.audioSource,'Game sound only (silent with no game open)')}</select></label>
  <label>Quality (higher uses more RAM and disk)<select data-rr-set="quality">${opt('standard',s.quality,'Standard')}${opt('high',s.quality,'High')}${opt('ultra',s.quality,'Ultra')}</select></label>
  <label>Frame rate<select data-rr-set="fps">${opt(60,s.fps,'60 FPS')}${opt(30,s.fps,'30 FPS')}</select></label>
  <label>Resolution<select data-rr-set="resolution">${opt('1080p',s.resolution,'1080p')}${opt('native',s.resolution,'Your screen size')}</select></label>
  <label>Encoder<select data-rr-set="encoder">${opt('auto',s.encoder,'Graphics card (auto)')}${opt('x264',s.encoder,'Processor (slower)')}</select></label>
  <label>What to capture<select data-rr-set="captureMode">${opt('auto',s.captureMode,'Automatic (game, with the screen as backup)')}${opt('window',s.captureMode,'Game window')}${opt('display',s.captureMode,'Whole screen')}</select></label></div>
 ${check('micOn','Record my microphone')}${check('autoLaunch','Start the recorder when a game opens')}${check('closeWithGame','Close it after the game closes')}
 <div class="rr-note">Changing replay, its length, quality, frame rate, resolution or encoder restarts an open recorder, which clears the replay it is holding.</div>
 ${msg?`<div class="${bad?'rr-err':'rr-note'}" role="status">${esc(msg)}</div>`:''}
 <div class="rr-row between">${r.installed?`<span class="rr-note">Recorder ${esc(r.version||'')} <button type="button" data-rr-remove>Remove recorder</button></span>`:'<span></span>'}<button type="button" class="primary" data-rr-close>Done</button></div>`;
}
window.openRecorderSettings=openRecorderSettings;

// Live sound levels, shown on the Recorder card while it records.
let recrMeterBusy=false;
setInterval(async()=>{const box=$('#rrMeters');if(!box||document.hidden||recrMeterBusy)return;recrMeterBusy=true;
 try{const r=await fetch('/api/recorder-levels');if(!r.ok)return;const d=await r.json();
  if(box.childElementCount!==d.meters.length)box.innerHTML=d.meters.map(m=>`<div class="rr-meter"><span>${esc(m.label)}</span><div class="rr-bar" role="meter" aria-label="${esc(m.label)} level" aria-valuemin="0" aria-valuemax="100"><i></i></div></div>`).join('');
  d.meters.forEach((m,i)=>{const bar=box.children[i].querySelector('.rr-bar');bar.firstElementChild.style.width=(100-m.level*100)+'%';bar.setAttribute('aria-valuenow',Math.round(m.level*100))});
 }catch(e){}finally{recrMeterBusy=false}},100);
