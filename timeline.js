/* Projects & Multi-Clip Timeline Editor for ViceHub (backed by projects.py) */
let projData=null,projLoading=false,projSelectedId=null,tlSelItemId=null,tlSelTrack='v1',tlZoom=1;
let tlPlay={playing:false,time:0,itemIdx:0,clipId:null,audioId:null,audioItemId:null};
let tlDrag={kind:null,itemIdx:-1,clipId:null};
let tlExportSeen={};
let tlBurnFps=false,tlFpsPos='top-left';

const tlCss=document.createElement('style');
tlCss.textContent=`
.rec-subnav{display:flex;gap:8px;align-items:center;margin:0 0 18px;border-bottom:1px solid var(--line);padding-bottom:12px}
.rec-subnav button{padding:9px 16px;font-size:13px;border-radius:9px}
.rec-subnav button.active{background:#293326;color:var(--accent);border-color:#405038;font-weight:650}
.tl-bar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;padding:14px 18px;border:1px solid var(--line);border-radius:12px;background:var(--panel);margin-bottom:16px}
.tl-bar select{width:auto;min-width:220px;padding:8px 11px}
.tl-bar input{width:220px;padding:8px 11px}
.tl-bar button{padding:8px 12px;font-size:13px}
.tl-workspace{display:grid;gap:16px}
.tl-monitor{border:1px solid var(--line);border-radius:12px;background:var(--panel);padding:14px 16px}
.tl-video-wrap{position:relative;background:#080a0d;border-radius:9px;overflow:hidden;display:flex;justify-content:center;align-items:center;min-height:260px}
.tl-video-wrap video{width:100%;max-height:460px;background:#000;display:block;transition:opacity .08s linear}
.tl-video-empty{color:var(--muted);font-size:13px;padding:60px 20px;text-align:center}
.tl-hud{display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:10px;margin-top:12px;padding:10px 14px;border:1px solid var(--line);border-radius:9px;background:#11161b}
.tl-hud-stat b{display:block;font-size:18px;color:var(--text)}
.tl-hud-stat b.acc{color:var(--accent)}
.tl-hud-stat span{font-size:11px;color:var(--muted)}
.tl-transport{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:12px}
.tl-transport button{padding:7px 12px;font-size:13px}
.tl-timecode{font:13px Consolas,monospace;color:var(--accent);margin-left:auto}
.tl-panel{border:1px solid var(--line);border-radius:12px;background:var(--panel);padding:14px 16px}
.tl-head{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:12px}
.tl-head h3{margin:0;font-size:16px}
.tl-head-tools{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.tl-head-tools button{padding:6px 10px;font-size:12px}
.tl-zoom{display:flex;align-items:center;gap:8px;font-size:12px;color:var(--muted)}
.tl-zoom input{width:110px;padding:0;accent-color:var(--accent)}
.tl-scroll{overflow-x:auto;border:1px solid var(--line);border-radius:9px;background:#0e1217;position:relative;padding-bottom:6px}
.tl-canvas{position:relative;min-width:100%}
.tl-ruler{height:24px;border-bottom:1px solid var(--line);position:relative;cursor:pointer;user-select:none;background:#141a21}
.tl-tick{position:absolute;top:0;bottom:0;border-left:1px solid #2b333d;font:10px Consolas,monospace;color:var(--muted);padding:3px 4px;pointer-events:none}
.tl-track-row{display:flex;align-items:stretch;border-bottom:1px solid #222931;min-height:66px;position:relative}
.tl-track-row.audio-row{min-height:54px;background:#0d1218}
.tl-track-row.fps-row{min-height:62px;border-bottom:0;background:#0b0f13}
.tl-track-label{width:76px;flex:0 0 76px;border-right:1px solid var(--line);padding:6px;font-size:11px;color:var(--muted);display:flex;flex-direction:column;justify-content:center;align-items:center;gap:2px;background:#141a21;position:sticky;left:0;z-index:3}
.tl-track-mute{padding:2px 6px;font-size:11px;border-radius:5px;border:1px solid var(--line);background:#1b222a;color:var(--muted)}
.tl-track-mute.muted{color:#ff8f8f;border-color:#7a3b3b;background:#2b191b}
.tl-track-lane{position:relative;flex:1;min-height:64px;display:flex;align-items:stretch;padding:6px 0}
.tl-track-lane.audio-lane{min-height:52px;display:block;padding:6px 0}
.tl-track-lane.drag-over{background:#1b281c}
.tl-block{position:relative;height:54px;border:1px solid #405038;border-radius:7px;background:linear-gradient(180deg,#233022,#1a241b);padding:6px 8px;margin-right:2px;overflow:hidden;cursor:grab;user-select:none;display:flex;flex-direction:column;justify-content:space-between;min-width:44px;transition:border-color .12s}
.tl-block:hover{border-color:var(--accent)}
.tl-block.sel{border-color:var(--accent);box-shadow:0 0 0 1px var(--accent);background:linear-gradient(180deg,#2c3d2a,#1f2c20)}
.tl-block.dragging{opacity:.45}
.tl-block-title{font-size:12px;font-weight:650;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tl-block-sub{font-size:10px;color:#b8d4a7;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tl-trans-tag{display:inline-block;font-size:9px;padding:1px 5px;border-radius:4px;background:#192836;border:1px solid #3c658a;color:#9cd1ff;margin-right:4px;vertical-align:middle}
.tl-ablock{position:absolute;top:6px;height:40px;border:1px solid #375772;border-radius:7px;background:linear-gradient(180deg,#1d3144,#152331);padding:4px 8px;overflow:hidden;cursor:pointer;user-select:none;display:flex;flex-direction:column;justify-content:center;min-width:34px}
.tl-ablock:hover{border-color:#7bc3ff}
.tl-ablock.sel{border-color:#7bc3ff;box-shadow:0 0 0 1px #7bc3ff;background:linear-gradient(180deg,#244059,#1a2e41)}
.tl-ablock.muted{opacity:.45}
.tl-ablock-title{font-size:11px;font-weight:650;color:#d6ecff;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tl-ablock-sub{font-size:10px;color:#8cb8dc;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tl-fps-lane{position:relative;flex:1;height:60px;cursor:pointer}
.tl-fps-lane svg{width:100%;height:100%;display:block}
.tl-playhead{position:absolute;top:0;bottom:0;width:2px;background:#ff6b6b;pointer-events:none;z-index:4}
.tl-playhead:before{content:'';position:absolute;top:0;left:-5px;border-left:6px solid transparent;border-right:6px solid transparent;border-top:8px solid #ff6b6b}
.tl-inspector{margin-top:12px;padding:12px 14px;border:1px solid var(--line);border-radius:9px;background:#11161b;display:grid;gap:10px}
.tl-inspector-row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.tl-inspector-row input,.tl-inspector-row select{width:auto;min-width:85px;padding:6px 8px}
.tl-inspector-row button{padding:6px 10px;font-size:12px}
.tl-bin-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:10px}
.tl-clip-card{border:1px solid var(--line);border-radius:10px;background:#11161b;padding:12px 14px;display:flex;flex-direction:column;gap:8px;cursor:grab}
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
`;
document.head.append(tlCss);

const TL_TRANS_LABELS={none:'Cut',fade:'Crossfade',fadeblack:'Dip to black',wipeleft:'Wipe left',wiperight:'Wipe right'};

async function loadProjects(silent=false){
  if(projLoading)return;
  projLoading=true;
  try{
    const r=await fetch('/api/projects');
    const d=await r.json();
    if(!r.ok)throw Error(d.error);
    projData=d;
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
    if(d.createdId)projSelectedId=d.createdId;
    else if(!projSelectedId||!d.projects.some(p=>p.id===projSelectedId))projSelectedId=d.projects[0]?.id||null;
    if(page==='recordings'){
      updateRecSubnavCount();
      if(typeof recSubTab!=='undefined'&&recSubTab==='projects')renderProjectsView();
    }
    return true;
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
  return proj?.timeline?.tracks?.find(t=>t.type===type)||{id:type==='audio'?'a1':'v1',type,name:type==='audio'?'Audio 1':'Video 1',muted:false,volume:1,items:[]};
}
function tlClipById(proj,clipId){return proj.clips.find(c=>c.id===clipId)||null}
function tlAudioById(proj,audioId){return (proj.audioClips||[]).find(a=>a.id===audioId)||null}
function tlItems(proj){return tlTrack(proj,'video').items||[]}
function tlAudioItems(proj){return tlTrack(proj,'audio').items||[]}
function tlTotalDur(proj){
  const vEnd=tlItems(proj).reduce((m,it)=>Math.max(m,(it.offset||0)+(it.duration||0)),0);
  const aEnd=tlAudioItems(proj).reduce((m,it)=>Math.max(m,(it.offset||0)+(it.duration||0)),0);
  return Math.max(vEnd,aEnd,proj?.timeline?.duration||0);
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

function tlBuildFpsSvg(proj,widthPx){
  const items=tlItems(proj),total=tlTotalDur(proj);
  if(!items.length||total<=0)return '';
  const allVals=items.flatMap(it=>it.fpsSeries||[]);
  if(!allVals.length){
    return `<div class="small" style="padding:20px 14px;color:var(--muted)">No FPS data on timeline clips yet.</div>`;
  }
  const minV=Math.max(0,Math.floor(Math.min(...allVals)*0.9));
  const maxV=Math.max(minV+10,Math.ceil(Math.max(...allVals)*1.05));
  const h=60,padY=6;
  const yFor=v=>h-padY-((v-minV)/(maxV-minV))*(h-padY*2);
  let polylines='',fills='',dividers='';
  for(const it of items){
    const x0=(it.offset/total)*widthPx;
    const w=(it.duration/total)*widthPx;
    dividers+=`<line x1="${x0.toFixed(1)}" y1="0" x2="${x0.toFixed(1)}" y2="${h}" stroke="#263038" stroke-width="1"/>`;
    const s=it.fpsSeries||[];
    if(s.length>=2){
      const pts=s.map((v,i)=>`${(x0+(i/(s.length-1))*w).toFixed(1)},${yFor(v).toFixed(1)}`).join(' ');
      const firstX=x0.toFixed(1),lastX=(x0+w).toFixed(1);
      fills+=`<polygon points="${firstX},${h-padY} ${pts} ${lastX},${h-padY}" fill="rgba(189,237,148,0.12)"/>`;
      polylines+=`<polyline points="${pts}" fill="none" stroke="#bded94" stroke-width="1.6"/>`;
    }else if(s.length===1){
      const y=yFor(s[0]).toFixed(1);
      polylines+=`<line x1="${x0.toFixed(1)}" y1="${y}" x2="${(x0+w).toFixed(1)}" y2="${y}" stroke="#bded94" stroke-width="1.6"/>`;
    }
  }
  return `<svg viewBox="0 0 ${widthPx} ${h}" preserveAspectRatio="none">${dividers}${fills}${polylines}<text x="6" y="13" fill="#9ca9ad" font-size="10" font-family="Consolas,monospace">${maxV} FPS</text><text x="6" y="${h-4}" fill="#9ca9ad" font-size="10" font-family="Consolas,monospace">${minV} FPS</text></svg>`;
}

function tlBuildRuler(total,widthPx){
  if(total<=0)return '';
  const targetTicks=Math.max(4,Math.floor(widthPx/90));
  const rawStep=total/targetTicks;
  const steps=[1,2,5,10,15,30,60,120,300,600];
  const step=steps.find(s=>s>=rawStep)||600;
  let html='';
  for(let t=0;t<=total+0.01;t+=step){
    const x=(t/total)*widthPx;
    html+=`<div class="tl-tick" style="left:${x.toFixed(1)}px">${recDur(t)}</div>`;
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
  if(reload)loadProjects(true);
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
  const projectOpts=projData.projects.map(p=>`<option value="${p.id}" ${proj&&p.id===proj.id?'selected':''}>${esc(p.name)} (${p.clips.length} clips)</option>`).join('');
  let html=`<div class="tl-bar">
    <strong style="font-size:14px">Project</strong>
    ${projData.projects.length?`<select id="tlProjSelect">${projectOpts}</select>`:'<span class="small">No projects yet</span>'}
    <input id="tlNewProjName" placeholder="New project folder name…">
    <button class="primary" data-tlcreateproj>+ New project</button>
    ${proj?`<button data-tlopenfolder="${proj.id}">Open folder ↗</button><button data-tlrenameproj="${proj.id}">Rename</button><button data-tldelproj="${proj.id}">Delete</button>`:''}
  </div>`;

  if(!proj){
    html+=`<div class="empty">Create your first named project folder above, or trim/clip any recording in the <b>Recordings</b> tab and send it straight to a project.<br><span class="small">Projects are stored in ${esc(projData.root)}</span></div>`;
    box.innerHTML=html;
    return;
  }

  const vTrack=tlTrack(proj,'video'),aTrack=tlTrack(proj,'audio');
  const items=vTrack.items||[],aItems=aTrack.items||[];
  const total=tlTotalDur(proj);
  const hit=tlItemAtTime(proj,tlPlay.time);
  const curClip=hit?tlClipById(proj,hit.item.clipId):null;
  const curFps=tlFpsAtTime(proj,tlPlay.time);
  const selV=tlSelTrack==='v1'?items.find(it=>it.id===tlSelItemId)||null:null;
  const selVClip=selV?tlClipById(proj,selV.clipId):null;
  const selA=tlSelTrack==='a1'?aItems.find(it=>it.id===tlSelItemId)||null:null;
  const selAClip=selA?tlAudioById(proj,selA.audioId):null;
  const laneWidth=Math.max(760,Math.round(760*tlZoom));
  const phLeft=total>0?Math.max(0,Math.min(laneWidth,(tlPlay.time/total)*laneWidth)):0;

  // Monitor + FPS HUD
  html+=`<div class="tl-workspace">
    <div class="tl-monitor">
      <div class="tl-video-wrap">
        ${items.length?`<video id="tlVideo" preload="metadata" playsinline></video>`:`<div class="tl-video-empty">Timeline is empty.<br>Add clips from the Project Clip Bin below (or drag them onto Track V1) to preview and edit.</div>`}
        <audio id="tlAudio" preload="metadata" hidden></audio>
      </div>
      <div class="tl-transport">
        <button data-tlstart ${items.length?'':'disabled'}>⏮ Start</button>
        <button data-tlprev ${items.length?'':'disabled'}>◀ Prev clip</button>
        <button class="primary" data-tltoggle ${items.length?'':'disabled'}>${tlPlay.playing?'⏸ Pause':'▶ Play timeline'}</button>
        <button data-tlnext ${items.length?'':'disabled'}>Next clip ▶</button>
        <button data-tlsplit ${items.length||aItems.length?'':'disabled'} title="Split clip at playhead (S)">✂ Split (S)</button>
        <span class="small" id="tlNowClip">${curClip?'Clip: '+esc(curClip.name):''}</span>
        <span class="tl-timecode" id="tlTimecode">${recClock(tlPlay.time)} / ${recClock(total)}</span>
      </div>
      <div class="tl-hud" id="tlHud">
        <div class="tl-hud-stat"><b class="acc" id="tlHudLive">${curFps!=null?curFps:'—'}</b><span>Live FPS at playhead</span></div>
        <div class="tl-hud-stat"><b id="tlHudClipAvg">${curClip&&curClip.fpsAvg!=null?curClip.fpsAvg:'—'}</b><span>Active clip avg FPS</span></div>
        <div class="tl-hud-stat"><b id="tlHudClipP1">${curClip&&curClip.fpsP1!=null?curClip.fpsP1:'—'}</b><span>Active clip 1% low</span></div>
        <div class="tl-hud-stat"><b id="tlHudClipBase">${curClip&&curClip.base?curClip.base.avg:'—'}</b><span>Active clip base FPS</span></div>
        <div class="tl-hud-stat"><b>${proj.timeline.fpsAvg!=null?proj.timeline.fpsAvg:'—'}</b><span>Timeline avg FPS</span></div>
        <div class="tl-hud-stat"><b>${proj.timeline.fpsP1Min!=null?proj.timeline.fpsP1Min:'—'}</b><span>Lowest 1% low</span></div>
      </div>
    </div>`;

  // Interactive Multi-Clip Timeline
  html+=`<div class="tl-panel">
      <div class="tl-head">
        <div><h3>Timeline · ${esc(proj.name)}</h3><div class="small">${items.length} video · ${aItems.length} audio · ${recClock(total)} total · Press <b>S</b> to split at playhead</div></div>
        <div class="tl-head-tools">
          <button data-tladdaudio>+ Add audio track clip</button>
          <div class="tl-zoom"><span>Zoom</span><input type="range" id="tlZoomRange" min="1" max="5" step="0.5" value="${tlZoom}"><span>${tlZoom}x</span></div>
        </div>
      </div>
      <div class="tl-scroll" id="tlScroll">
        <div class="tl-canvas" style="width:${laneWidth+76}px">
          <div style="display:flex">
            <div class="tl-track-label" style="height:24px;padding:0;font-size:10px">TIME</div>
            <div class="tl-ruler" id="tlRuler" style="width:${laneWidth}px">${tlBuildRuler(total,laneWidth)}</div>
          </div>
          <div class="tl-track-row">
            <div class="tl-track-label">
              <strong>V1</strong>
              <button class="tl-track-mute ${vTrack.muted?'muted':''}" data-tltrackmute="video" title="Mute/unmute video track audio">${vTrack.muted?'🔇':'🔊'}</button>
            </div>
            <div class="tl-track-lane" id="tlVideoLane" style="width:${laneWidth}px">
              ${items.length?items.map((it,idx)=>{
                const cl=tlClipById(proj,it.clipId);
                const wPct=total>0?(it.duration/total)*100:100;
                const fpsTag=cl&&cl.fpsAvg!=null?`${cl.fpsAvg} FPS${cl.fpsP1!=null?' · 1% '+cl.fpsP1:''}`:'No FPS';
                const transBadge=(idx>0&&it.transition&&it.transition!=='none')?`<span class="tl-trans-tag">${esc(TL_TRANS_LABELS[it.transition]||it.transition)} ${it.transitionDuration}s</span>`:'';
                return `<div class="tl-block ${tlSelTrack==='v1'&&tlSelItemId===it.id?'sel':''}" draggable="true" data-tlitem="${it.id}" data-tlidx="${idx}" style="width:${wPct.toFixed(4)}%" title="${esc(cl?.name||'Clip')} (${recClock(it.duration)}) · ${fpsTag}">
                  <div class="tl-block-title">${transBadge}${idx+1}. ${esc(cl?.name||'Clip')}</div>
                  <div class="tl-block-sub">${recClock(it.duration)} · ${fpsTag}</div>
                </div>`;
              }).join(''):`<div class="small" style="padding:18px 14px;color:var(--muted)">Drop clips here or click <b>+ Timeline</b> on any clip below.</div>`}
            </div>
          </div>
          <div class="tl-track-row audio-row">
            <div class="tl-track-label">
              <strong>A1</strong>
              <button class="tl-track-mute ${aTrack.muted?'muted':''}" data-tltrackmute="audio" title="Mute/unmute audio track">${aTrack.muted?'🔇':'🔊'}</button>
            </div>
            <div class="tl-track-lane audio-lane" id="tlAudioLane" style="width:${laneWidth}px">
              ${aItems.length?aItems.map(it=>{
                const leftPct=total>0?(it.offset/total)*100:0;
                const wPct=total>0?Math.max(2,(it.duration/total)*100):25;
                return `<div class="tl-ablock ${tlSelTrack==='a1'&&tlSelItemId===it.id?'sel':''} ${it.muted?'muted':''}" data-tlaudioitem="${it.id}" style="left:${leftPct.toFixed(3)}%;width:${wPct.toFixed(3)}%" title="${esc(it.name)} · ${recClock(it.duration)} @ ${recClock(it.offset)}">
                  <div class="tl-ablock-title">♪ ${esc(it.name)}</div>
                  <div class="tl-ablock-sub">${recClock(it.duration)} · ${Math.round((it.volume??1)*100)}%</div>
                </div>`;
              }).join(''):`<div class="small" style="padding:12px 14px;color:var(--muted)">No audio clips yet. Click <b>+ Add audio track clip</b> above to layer music or voiceover.</div>`}
            </div>
          </div>
          <div class="tl-track-row fps-row">
            <div class="tl-track-label"><strong>FPS</strong><span>Data</span></div>
            <div class="tl-fps-lane" id="tlFpsLane" style="width:${laneWidth}px">${tlBuildFpsSvg(proj,laneWidth)}</div>
          </div>
          ${items.length||aItems.length?`<div class="tl-playhead" id="tlPlayhead" style="left:${(76+phLeft).toFixed(1)}px"></div>`:''}
        </div>
      </div>`;

  // Selected V1 video clip inspector
  if(selV&&selVClip){
    const idx=items.findIndex(it=>it.id===selV.id);
    html+=`<div class="tl-inspector">
      <div class="tl-inspector-row">
        <strong>Video clip: ${esc(selVClip.name)}</strong>
        <span class="tl-fps-pill ${selVClip.fpsAvg==null?'none':''}">${selVClip.fpsAvg!=null?`Avg ${selVClip.fpsAvg} FPS${selVClip.fpsP1!=null?' · 1% '+selVClip.fpsP1:''}${selVClip.fpsP01!=null?' · 0.1% '+selVClip.fpsP01:''}`:'No CapFrameX FPS'}</span>
        ${selVClip.base?`<span class="tl-fps-pill">Base ${selVClip.base.avg} FPS</span>`:''}
        <span style="margin-left:auto;display:flex;gap:6px;flex-wrap:wrap">
          <button data-tlmove="-1" ${idx<=0?'disabled':''}>◀ Move left</button>
          <button data-tlmove="1" ${idx>=items.length-1?'disabled':''}>Move right ▶</button>
          <button data-tlsplit>✂ Split</button>
          <button data-tldup>⧉ Duplicate</button>
          <button data-tlremove>✕ Remove</button>
        </span>
      </div>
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

  // Export Timeline Row (with Burned-in FPS Overlay controls)
  const exporting=(recLive?.exportJobs||projData?.exportJobs||[]).some(j=>j.project===proj.id&&j.state==='running');
  html+=`<div class="tl-export-row">
      <strong style="font-size:13px">Export timeline</strong>
      <input id="tlExportName" value="${esc(proj.name+' edit')}" placeholder="Export filename">
      <label class="check"><input type="checkbox" id="tlBurnFps" ${tlBurnFps?'checked':''}> Burn FPS overlay</label>
      <select id="tlFpsPos" ${tlBurnFps?'':'disabled'} title="FPS overlay corner">
        <option value="top-left" ${tlFpsPos==='top-left'?'selected':''}>Top-Left</option>
        <option value="top-right" ${tlFpsPos==='top-right'?'selected':''}>Top-Right</option>
        <option value="bottom-left" ${tlFpsPos==='bottom-left'?'selected':''}>Bottom-Left</option>
        <option value="bottom-right" ${tlFpsPos==='bottom-right'?'selected':''}>Bottom-Right</option>
      </select>
      <button class="primary" data-tlexport ${items.length&&!exporting?'':'disabled'}>Export MP4 + Merged FPS</button>
      <span class="small">Saves to ${esc(proj.name)}\\exports\\</span>
    </div>
    ${tlExportJobsHtml(proj)}
  </div>`;

  // Project Clip Bin
  const allRecs=(recData?.groups||[]).flatMap(g=>g.recordings).filter(r=>!r.live);
  html+=`<div class="tl-panel">
      <div class="tl-head">
        <div><h3>Project Clip Bin (${proj.clips.length})</h3><div class="small">Clips saved in ${esc(proj.path)} — each keeps its own sliced FPS telemetry</div></div>
        ${allRecs.length?`<div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap">
          <select id="tlImportRec" style="width:auto;max-width:280px;padding:6px 9px;font-size:12px">
            <option value="">Import recording into project…</option>
            ${allRecs.map(r=>`<option value="${r.id}">${esc(r.name)} (${recDur(r.stop-r.start)})</option>`).join('')}
          </select>
          <button data-tlimportrec style="padding:6px 10px;font-size:12px">+ Import</button>
        </div>`:''}
      </div>
      ${proj.clips.length?`<div class="tl-bin-grid">${proj.clips.map(c=>`
        <div class="tl-clip-card" draggable="true" data-binclip="${c.id}">
          <div class="tl-clip-head">
            <div class="tl-clip-name">${esc(c.name)}</div>
            <span class="tl-fps-pill ${c.fpsAvg==null?'none':''}">${c.fpsAvg!=null?`${c.fpsAvg} FPS${c.fpsP1!=null?' · 1% '+c.fpsP1:''}`:'No FPS'}</span>
          </div>
          <div class="small">${recClock(c.duration)} · ${recSize(c.size)}${c.base?` · Base ${c.base.avg} FPS`:''}</div>
          ${c.fpsSeries&&c.fpsSeries.length>=2?`<div style="height:26px">${recSpark(c.fpsSeries)}</div>`:''}
          <div class="tl-clip-actions">
            <button class="primary" data-tladdclip="${c.id}">+ Timeline</button>
            <button data-recreveal="${c.id}">Show file</button>
            <button data-tlrmclip="${c.id}">Remove</button>
          </div>
        </div>`).join('')}</div>`:`<div class="empty" style="padding:28px">No clips in this project yet.<br>Trim/clip a recording in the <b>Recordings</b> tab and pick <b>${esc(proj.name)}</b>, or import one above.</div>`}
    </div>`;

  // Audio Bin (when audio files exist in project)
  if(proj.audioClips&&proj.audioClips.length){
    html+=`<div class="tl-panel">
      <div class="tl-head"><h3>Project Audio Clips (${proj.audioClips.length})</h3><button data-tladdaudio style="padding:6px 10px;font-size:12px">+ Add audio file</button></div>
      <div class="tl-bin-grid">${proj.audioClips.map(a=>`
        <div class="tl-clip-card" style="cursor:default">
          <div class="tl-clip-head"><div class="tl-clip-name">♪ ${esc(a.name)}</div><span class="small">${recClock(a.duration)}</span></div>
          <div class="small">${recSize(a.size)}</div>
          <div class="tl-clip-actions">
            <button class="primary" data-tladdaudiobin="${a.id}">+ Track A1</button>
            <button data-tlrmaudio="${a.id}">Remove</button>
          </div>
        </div>`).join('')}</div>
    </div>`;
  }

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

  html+=`</div>`;
  box.innerHTML=html;
  tlWireMonitor(proj);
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
  const elapsed=tlPlay.time-cur.offset;
  if(tlPlay.itemIdx>0&&cur.transition&&cur.transition!=='none'&&cur.transitionDuration>0&&elapsed<cur.transitionDuration){
    op=Math.max(0.1,Math.min(1,elapsed/cur.transitionDuration));
  }
  const next=items[tlPlay.itemIdx+1];
  if(next&&next.transition&&next.transition!=='none'&&next.transitionDuration>0){
    const left=(cur.offset+cur.duration)-tlPlay.time;
    if(left<next.transitionDuration)op=Math.min(op,Math.max(0.1,left/next.transitionDuration));
  }
  v.style.opacity=op.toFixed(2);
}

function tlWireMonitor(proj){
  const v=$('#tlVideo');
  const items=tlItems(proj);
  if(!v||!items.length)return;
  const vTrack=tlTrack(proj,'video');
  v.muted=!!vTrack.muted;
  v.volume=Math.min(1,Math.max(0,vTrack.volume??1));
  tlLoadPlayhead(proj,tlPlay.time,false);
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
  const laneWidth=Math.max(760,Math.round(760*tlZoom));
  const ph=$('#tlPlayhead');
  if(ph&&total>0)ph.style.left=(76+Math.max(0,Math.min(laneWidth,(tlPlay.time/total)*laneWidth))).toFixed(1)+'px';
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
}

async function tlSaveTracks(proj,vItems,aItems,opts={}){
  const vTr=tlTrack(proj,'video'),aTr=tlTrack(proj,'audio');
  const tl={tracks:[
    {
      id:vTr.id||'v1',type:'video',name:vTr.name||'Video 1',
      muted:opts.vMuted!==undefined?opts.vMuted:!!vTr.muted,
      volume:opts.vVolume!==undefined?opts.vVolume:(vTr.volume??1),
      items:(vItems||vTr.items||[]).map(it=>({
        id:it.id,clipId:it.clipId,in:it.in,out:it.out,
        transition:it.transition||'none',transitionDuration:it.transitionDuration||0,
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
  ]};
  return await projPost('proj-timeline-save',{project:proj.id,timeline:tl});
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
  const right={id:Math.random().toString(36).slice(2,12),clipId:it.clipId,in:Math.round(splitLocal*100)/100,out:it.out,transition:'none',transitionDuration:0};
  it.out=Math.round(splitLocal*100)/100;
  vItems.splice(hit.idx+1,0,right);
  tlSelTrack='v1';tlSelItemId=right.id;
  if(await tlSaveTracks(proj,vItems,null))toast('Split video clip at '+recClock(t)+'.');
}

// Keyboard shortcut: S to split at playhead
document.addEventListener('keydown',async e=>{
  if(page!=='recordings'||typeof recSubTab==='undefined'||recSubTab!=='projects')return;
  if(e.ctrlKey||e.metaKey||e.altKey)return;
  const tag=(e.target?.tagName||'').toUpperCase();
  if(tag==='INPUT'||tag==='TEXTAREA'||tag==='SELECT')return;
  if(e.key==='s'||e.key==='S'){
    e.preventDefault();
    await tlSplitAtPlayhead(activeProject());
  }
});

// Click handlers for Projects & Timeline
document.addEventListener('click',async e=>{
  if(page!=='recordings')return;
  const b=e.target.closest('button');
  if(b){
    const d=b.dataset;
    const proj=activeProject();
    if(d.tlcreateproj!==undefined){
      const inp=$('#tlNewProjName'),name=(inp?.value||'').trim();
      if(!name){toast('Enter a project folder name.');inp?.focus();return}
      if(await projPost('proj-create',{name})){if(inp)inp.value='';toast('Created project "'+name+'".')}
      return;
    }
    if(d.tlopenfolder){await projPost('proj-open-folder',{id:d.tlopenfolder});return}
    if(d.tlrenameproj&&proj){
      const nn=prompt('Rename project folder:',proj.name);
      if(nn&&nn.trim()&&nn.trim()!==proj.name){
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
    if(d.tltrackmute&&proj){
      if(d.tltrackmute==='video'){
        const cur=!!tlTrack(proj,'video').muted;
        await tlSaveTracks(proj,null,null,{vMuted:!cur});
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
    if(d.tlexport!==undefined&&proj){
      const name=$('#tlExportName')?.value||proj.name+' edit';
      const burn=!!$('#tlBurnFps')?.checked;
      const pos=$('#tlFpsPos')?.value||'top-left';
      if(await projPost('proj-export',{project:proj.id,name,burnFps:burn,fpsPosition:pos}))toast('Exporting timeline'+(burn?' with burned-in FPS overlay':'')+'…');
      return;
    }
    if(d.tlexportcancel){await projPost('proj-export-cancel',{job:d.tlexportcancel});return}
    if(d.tlexportdismiss){await projPost('proj-export-dismiss',{job:d.tlexportdismiss});return}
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

document.addEventListener('change',e=>{
  if(page!=='recordings')return;
  if(e.target.id==='tlProjSelect'){
    projSelectedId=e.target.value;
    tlSelItemId=null;tlSelTrack='v1';tlPlay={playing:false,time:0,itemIdx:0,clipId:null,audioId:null,audioItemId:null};
    renderProjectsView();
  }
  if(e.target.id==='tlBurnFps'){
    tlBurnFps=!!e.target.checked;
    const sel=$('#tlFpsPos');if(sel)sel.disabled=!tlBurnFps;
  }
  if(e.target.id==='tlFpsPos'){tlFpsPos=e.target.value}
  if(e.target.matches('[data-tltrans]')){
    const durInp=document.querySelector('[data-tltransdur]');
    if(durInp)durInp.disabled=e.target.value==='none';
  }
});

document.addEventListener('input',e=>{
  if(page!=='recordings')return;
  if(e.target.id==='tlZoomRange'){
    tlZoom=parseFloat(e.target.value)||1;
    renderProjectsView();
  }
});

// Drag & Drop: reorder blocks on track V1 OR drop clip from Clip Bin onto track V1
document.addEventListener('dragstart',e=>{
  if(page!=='recordings'||typeof recSubTab==='undefined'||recSubTab!=='projects')return;
  const block=e.target.closest('.tl-block[data-tlidx]');
  if(block){
    tlDrag={kind:'item',itemIdx:parseInt(block.dataset.tlidx,10),clipId:null};
    block.classList.add('dragging');
    e.dataTransfer.effectAllowed='move';
    return;
  }
  const card=e.target.closest('.tl-clip-card[data-binclip]');
  if(card){
    tlDrag={kind:'bin',itemIdx:-1,clipId:card.dataset.binclip};
    e.dataTransfer.effectAllowed='copy';
  }
});

document.addEventListener('dragend',()=>{
  document.querySelectorAll('.tl-block.dragging').forEach(el=>el.classList.remove('dragging'));
  document.querySelectorAll('.tl-track-lane.drag-over').forEach(el=>el.classList.remove('drag-over'));
  tlDrag={kind:null,itemIdx:-1,clipId:null};
});

document.addEventListener('dragover',e=>{
  if(!tlDrag.kind)return;
  const lane=e.target.closest('#tlVideoLane');
  if(!lane)return;
  e.preventDefault();
  lane.classList.add('drag-over');
});

document.addEventListener('dragleave',e=>{
  const lane=e.target.closest('#tlVideoLane');
  if(lane&&!lane.contains(e.relatedTarget))lane.classList.remove('drag-over');
});

document.addEventListener('drop',async e=>{
  if(!tlDrag.kind)return;
  const lane=e.target.closest('#tlVideoLane');
  if(!lane)return;
  e.preventDefault();
  lane.classList.remove('drag-over');
  const proj=activeProject();
  if(!proj)return;
  const items=tlItems(proj).slice();
  const targetBlock=e.target.closest('.tl-block[data-tlidx]');
  let targetIdx=targetBlock?parseInt(targetBlock.dataset.tlidx,10):items.length;

  if(tlDrag.kind==='item'&&tlDrag.itemIdx>=0){
    const from=tlDrag.itemIdx;
    if(from===targetIdx)return;
    const [moved]=items.splice(from,1);
    if(targetIdx>from)targetIdx--;
    items.splice(Math.max(0,Math.min(items.length,targetIdx)),0,moved);
    await tlSaveTracks(proj,items,null);
  }else if(tlDrag.kind==='bin'&&tlDrag.clipId){
    const cl=tlClipById(proj,tlDrag.clipId);
    if(!cl)return;
    const newItem={id:Math.random().toString(36).slice(2,12),clipId:cl.id,in:0,out:cl.duration,transition:'none',transitionDuration:0};
    items.splice(Math.max(0,Math.min(items.length,targetIdx)),0,newItem);
    tlSelTrack='v1';tlSelItemId=newItem.id;
    await tlSaveTracks(proj,items,null);
    toast('Added "'+cl.name+'" to timeline.');
  }
  tlDrag={kind:null,itemIdx:-1,clipId:null};
});
