// Diagnostics (Doctor, Crash Drawer, Safe Mode), Playtime & Benchmark Compare, and Hub Backup Wizard.
(()=>{
let diagTab='doctor',doctorData=null,storageData=null,crashData=null,benchRuns=null,benchSelected=new Set(),benchCompare=null,backupData=null;

function fmtDuration(sec){
 sec=Math.max(0,Math.round(Number(sec)||0));
 if(sec<60)return sec+'s';
 const m=Math.floor(sec/60),h=Math.floor(m/60),remM=m%60;
 return h?`${h}h ${remM}m`:`${m}m`;
}
window.formatPlaytime=fmtDuration;

window.homeDiagBanners=function(){
 const parts=[];
 const sm=state?.safeMode||[];
 if(sm.length){
  parts.push(`<div class="fw-conflict-banner" style="background:rgba(255,190,118,.12);border-color:rgba(255,190,118,.45)"><div><strong>🛡 Safe Mode active</strong><div class="small" style="margin-top:2px">${sm.map(x=>`${esc(x.launcher)} (${x.count} mod files stashed)`).join(' · ')}. Mods auto-restore when the game closes, or restore manually now.</div></div><button type="button" class="primary" data-diag-restore-all="1">Restore all mods</button></div>`);
 }
 const lc=state?.lastCrash;
 if(lc&&lc.unseen){
  parts.push(`<div class="fw-conflict-banner"><div><strong>⚠ Possible crash detected on ${esc(lc.launcher||'Launcher')}</strong><div class="small" style="color:#ffd4d4;margin-top:2px">${lc.quickExit?`Exited after ${lc.durationSec}s · `:''}${(lc.highlights||[]).length} error line(s) found in logs.</div></div><div class="actions" style="margin:0"><button type="button" class="primary" data-open-crash-drawer="1">Inspect crash &amp; logs</button><button type="button" data-dismiss-crash="1">Dismiss</button></div></div>`);
 }
 return parts.join('');
};

async function fetchDoctor(){
 try{const [r1,r2]=await Promise.all([fetch('/api/doctor'),fetch('/api/storage-overview')]);const d1=await r1.json(),d2=await r2.json();if(!r1.ok)throw Error(d1.error);doctorData=d1;if(r2.ok)storageData=d2}catch(e){toast(e.message)}
 if(page==='tools')renderTools();
}
function fmtMb(bytes){const mb=(Number(bytes)||0)/1048576;return mb>=1024?(mb/1024).toFixed(2)+' GB':mb.toFixed(1)+' MB'}
async function fetchCrash(profileId=''){
 try{const r=await fetch('/api/crash-inspect?'+new URLSearchParams(profileId?{profile:profileId}:{}));const d=await r.json();if(!r.ok)throw Error(d.error);crashData=d}catch(e){toast(e.message)}
 if(page==='tools')renderTools();
}
async function fetchBenchmarks(){
 try{const r=await fetch('/api/benchmarks');const d=await r.json();if(!r.ok)throw Error(d.error);benchRuns=d.runs||[]}catch(e){benchRuns=[];toast(e.message)}
 if(page==='tools')renderTools();
}
async function runBenchCompare(){
 const ids=[...benchSelected];
 if(ids.length<2){benchCompare=null;if(page==='tools')renderTools();return}
 try{const r=await fetch('/api/benchmarks-compare?'+new URLSearchParams({ids:ids.join(',')}));const d=await r.json();if(!r.ok)throw Error(d.error);benchCompare=d}catch(e){toast(e.message)}
 if(page==='tools')renderTools();
}
async function fetchBackups(){
 try{const r=await fetch('/api/backups');const d=await r.json();if(!r.ok)throw Error(d.error);backupData=d}catch(e){toast(e.message)}
 if(page==='tools')renderTools();
}

function renderShaderAndStorageCards(){
 if(!storageData)return '';
 const sc=storageData.shaderCaches||{buckets:[],totalBytes:0,totalFiles:0};
 const st=storageData.storage||{buckets:[],totalBytes:0};
 const scRows=(sc.buckets||[]).map(b=>`<label class="row" style="cursor:pointer"><div style="display:flex;align-items:center;gap:10px;min-width:0"><input type="checkbox" class="shader-pick" value="${esc(b.id)}" ${b.exists&&b.files>0?'checked':''} ${!b.exists?'disabled':''} style="width:auto"><div><strong>${esc(b.label)}</strong> <span class="small">${esc(b.category)}</span><div class="small">${b.exists?`${b.files} file(s) · ${fmtMb(b.bytes)}`:'Not present on this PC'}</div></div></div><div><strong>${b.exists?fmtMb(b.bytes):'—'}</strong></div></label>`).join('');
 const palette=['#bded94','#74b9ff','#ffbe76','#ff7675','#a29bfe','#55efc4','#fdcb6e','#81ecec'];
 const maxB=Math.max(st.totalBytes||1,1);
 const barSegs=(st.buckets||[]).filter(b=>b.bytes>0).map((b,i)=>`<div title="${esc(b.label)}: ${fmtMb(b.bytes)}" style="height:100%;width:${Math.max(1,(b.bytes/maxB)*100).toFixed(2)}%;background:${palette[i%palette.length]}"></div>`).join('');
 const stRows=(st.buckets||[]).map((b,i)=>`<div class="row"><div><div style="display:flex;align-items:center;gap:8px"><span style="display:inline-block;width:10px;height:10px;border-radius:3px;background:${palette[i%palette.length]}"></span><strong>${esc(b.label)}</strong><span class="small">${b.files} file(s)</span></div><span class="small">${esc(b.cleanNote)}</span></div><div class="actions" style="margin:0;align-items:center"><strong>${fmtMb(b.bytes)}</strong>${b.cleanable&&b.files>0?`<button type="button" data-clean-storage="${esc(b.id)}" data-clean-label="${esc(b.label)}">Clean</button>`:''}</div></div>`).join('');
 return `<div class="card" style="padding:18px;margin-top:20px"><div class="sectionhead" style="margin-top:0"><div><h2 style="margin:0">Shader Cache Cleaner</h2><span class="small">Total: ${fmtMb(sc.totalBytes)} across ${sc.totalFiles} file(s) · Close games before clearing</span></div><div class="actions" style="margin:0"><button type="button" id="clearSelectedShaders" class="primary">Clear selected caches</button></div></div>${scRows||'<p class="small">No shader cache directories detected.</p>'}</div><div class="card" style="padding:18px;margin-top:16px"><div class="sectionhead" style="margin-top:0"><div><h2 style="margin:0">Vicehub Storage Manager</h2><span class="small">Total tracked: ${fmtMb(st.totalBytes)} · Mods, saves &amp; recordings are never auto-deleted</span></div></div><div style="display:flex;height:10px;border-radius:6px;overflow:hidden;background:#1d242c;margin:8px 0 14px">${barSegs}</div>${stRows}</div>`;
}
function renderDoctorTab(){
 if(!doctorData){fetchDoctor();return '<div class="empty">Running system health checks…</div>'}
 const d=doctorData;
 return `<div class="library-summary"><div><strong style="color:var(--accent)">${d.passed}</strong><span>Passed</span></div><div><strong style="color:#ffbe76">${d.warnings}</strong><span>Warnings</span></div><div><strong style="color:#ff8a8a">${d.errors}</strong><span>Errors</span></div></div><div class="sectionhead"><span class="small">Checked ${esc(d.checkedAt)}</span><button type="button" id="rerunDoctor" class="primary">Re-run health check</button></div>${(d.checks||[]).map(c=>{const pill=c.status==='ok'?'fw-any':(c.status==='warn'?'fw-vise':'fw-conflict');const lbl=c.status==='ok'?'OK':(c.status==='warn'?'Warning':'Error');return `<div class="row"><div><div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap"><span class="fw-pill ${pill}">${lbl}</span><strong>${esc(c.title)}</strong><span class="small">${esc(c.category)}</span></div><span class="small">${esc(c.detail)}</span></div><div class="actions">${c.fixAction?`<button type="button" class="primary" data-doctor-fix="${esc(c.fixAction)}" data-doctor-args="${esc(JSON.stringify(c.fixArgs||{}))}">${esc(c.fixLabel||'Fix')}</button>`:''}</div></div>`}).join('')}${renderShaderAndStorageCards()}`;
}

function renderCrashTab(){
 const profiles=state.profiles||[];
 const cur=crashData||state.lastCrash;
 const sel=`<div class="catalogue-toolbar" style="margin:12px 0"><select id="crashProfilePick">${profiles.map(p=>`<option value="${p.id}" ${cur?.profile===p.id?'selected':''}>${esc(p.name)}</option>`).join('')}</select><button type="button" id="runCrashInspect" class="primary">Scan latest logs &amp; events</button>${cur?.reportText?'<button type="button" id="copyCrashReport">Copy diagnostic report</button>':''}</div>`;
 if(!cur||!cur.available)return sel+'<div class="empty">Click "Scan latest logs &amp; events" to inspect launcher logs, crash dumps, and Windows Application Error events.</div>';
 return `${sel}<div class="card" style="padding:16px 18px;margin-bottom:14px"><div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap"><div><strong>${esc(cur.launcher)} · ${esc(cur.framework||'No framework')}</strong><div class="small">Captured ${esc(cur.capturedAt||'')}${cur.durationSec!=null?' · Last session: '+cur.durationSec+'s':''} · ${(cur.installedMods||[]).length} hub mods installed</div></div>${cur.unseen?'<button type="button" data-dismiss-crash="1">Mark seen</button>':''}</div>${(cur.highlights||[]).length?`<div style="margin-top:12px"><strong style="color:#ff9e9e">Highlighted Errors</strong><pre style="white-space:pre-wrap;background:#0d1216;padding:12px;border-radius:8px;font:12px/1.5 Consolas,monospace;margin-top:6px;max-height:220px;overflow:auto">${esc(cur.highlights.join('\n'))}</pre></div>`:'<p class="small" style="margin-top:10px">No fatal error keywords detected in the latest log tails.</p>'}${(cur.windowsEvents||[]).length?`<div style="margin-top:12px"><strong>Windows Application Error Events (last 24h)</strong>${cur.windowsEvents.map(ev=>`<div class="small" style="margin-top:6px;padding:8px;background:#0d1216;border-radius:6px">[${esc(ev.time)}] Event ${esc(ev.id)} (${esc(ev.provider)}): ${esc(ev.message)}</div>`).join('')}</div>`:''}${(cur.dumps||[]).length?`<div style="margin-top:12px"><strong>Crash Dumps (.dmp)</strong>${cur.dumps.map(dp=>`<div class="small">${esc(dp.modified)} · ${esc(dp.name)} (${(dp.size/1048576).toFixed(1)} MB)</div>`).join('')}</div>`:''}</div>${(cur.logs||[]).map(lg=>`<details class="card" style="padding:14px 18px;margin:10px 0"><summary><strong>${esc(lg.name)}</strong> <span class="small">· ${esc(lg.modified)} · ${lg.errorCount} error hit(s)</span></summary><pre style="white-space:pre-wrap;background:#0d1216;padding:12px;border-radius:8px;font:12px/1.45 Consolas,monospace;margin-top:10px;max-height:300px;overflow:auto">${esc(lg.tail)}</pre></details>`).join('')}`;
}

function renderPlaytimeTab(){
 const pt=state.playtime||{totals:{},recent:[],active:null};
 const profiles=state.profiles||[];
 const totalSec=Object.values(pt.totals||{}).reduce((s,t)=>s+(t.totalSec||0),0);
 const totalSessions=Object.values(pt.totals||{}).reduce((s,t)=>s+(t.sessions||0),0);
 const totalsHtml=profiles.map(p=>{
  const t=(pt.totals||{})[p.id]||{totalSec:0,sessions:0,lastPlayed:''};
  return `<div class="row"><div><strong>${esc(p.name)}</strong><span class="small">${t.sessions} session${t.sessions===1?'':'s'}${t.lastPlayed?' · Last played '+esc(t.lastPlayed):' · Never launched via hub'}</span></div><div><strong>${fmtDuration(t.totalSec)}</strong></div></div>`;
 }).join('');
 const recentHtml=(pt.recent||[]).map(s=>`<div class="row"><div><strong>${esc(s.launcher)}</strong>${s.safeMode?' <span class="fw-pill fw-vise">Safe Mode</span>':''}<span class="small">${esc(s.started)} → ${esc(s.ended)}</span></div><div><strong>${fmtDuration(s.durationSec)}</strong></div></div>`).join('')||'<p class="small">No completed sessions recorded yet.</p>';
 return `<div class="library-summary"><div><strong>${fmtDuration(totalSec)}</strong><span>Total tracked playtime</span></div><div><strong>${totalSessions}</strong><span>Sessions logged</span></div></div><div class="sectionhead"><h2>Per-Launcher Playtime</h2><button type="button" id="clearPlaytime">Clear history</button></div>${totalsHtml}<div class="sectionhead" style="margin-top:20px"><h2>Recent Sessions</h2></div>${recentHtml}`;
}

function renderBenchTab(){
 if(benchRuns===null){fetchBenchmarks();return '<div class="empty">Loading CapFrameX captures…</div>'}
 const deltaTag=(v,pct)=>{if(v===0)return '<span class="small">Baseline</span>';const pos=v>0;return `<span style="color:${pos?'var(--accent)':'#ff9e9e'};font-weight:600">${pos?'+':''}${v} (${pos?'+':''}${pct}%)</span>`};
 let cmpHtml='';
 if(benchCompare&&benchCompare.runs?.length>=2){
  const maxAvg=Math.max(...benchCompare.runs.map(r=>r.avg||1),1);
  cmpHtml=`<div class="card" style="padding:18px;margin:14px 0"><div class="sectionhead" style="margin-top:0"><h2>Side-by-Side Comparison</h2><span class="small">First selected run is the baseline</span></div><div style="overflow-x:auto"><table style="width:100%;border-collapse:collapse;font-size:13px"><thead><tr style="border-bottom:1px solid var(--line);text-align:left"><th style="padding:8px">Capture</th><th style="padding:8px">Launcher</th><th style="padding:8px">Avg FPS</th><th style="padding:8px">1% Low</th><th style="padding:8px">0.1% Low</th><th style="padding:8px">Duration</th></tr></thead><tbody>${benchCompare.runs.map(r=>`<tr style="border-bottom:1px solid var(--line)"><td style="padding:8px"><strong>${esc(r.name)}</strong>${r.frameGen?' <span class="fw-pill fw-vise">FG</span>':''}<div style="height:6px;background:#232a32;border-radius:3px;margin-top:6px;overflow:hidden"><div style="height:100%;width:${Math.round((r.avg/maxAvg)*100)}%;background:var(--accent)"></div></div></td><td style="padding:8px">${esc(r.launcher)}</td><td style="padding:8px"><strong>${r.avg}</strong><div>${deltaTag(r.deltas.avg,r.deltas.avgPct)}</div></td><td style="padding:8px"><strong>${r.p1}</strong><div>${deltaTag(r.deltas.p1,r.deltas.p1Pct)}</div></td><td style="padding:8px"><strong>${r.p01}</strong><div>${deltaTag(r.deltas.p01,r.deltas.p01Pct)}</div></td><td style="padding:8px">${r.duration}s</td></tr>`).join('')}</tbody></table></div></div>`;
 }
 return `<div class="sectionhead"><span class="small">Select 2–4 CapFrameX captures to compare Avg FPS, 1% lows, and 0.1% lows side by side.</span><div class="actions" style="margin:0"><button type="button" id="refreshBench">Refresh captures</button><button type="button" id="runBenchCmp" class="primary" ${benchSelected.size<2?'disabled':''}>Compare selected (${benchSelected.size})</button></div></div>${cmpHtml}${benchRuns.length?benchRuns.slice(0,40).map(r=>`<label class="row" style="cursor:pointer"><div style="display:flex;align-items:center;gap:10px;min-width:0"><input type="checkbox" data-bench-pick="${esc(r.id)}" ${benchSelected.has(r.id)?'checked':''} style="width:auto"><div><strong>${esc(r.name)}</strong> <span class="small">${esc(r.launcher)} · ${esc(r.date)}</span><div class="small">Avg ${r.avg} FPS · 1% ${r.p1} · 0.1% ${r.p01} · ${r.duration}s${r.resolution?' · '+esc(r.resolution):''}</div></div></div></label>`).join(''):'<div class="empty">No CapFrameX captures found yet. Record a benchmark in CapFrameX and click Refresh captures.</div>'}`;
}

function renderBackupTab(){
 if(!backupData){fetchBackups();return '<div class="empty">Scanning hub data…</div>'}
 const prefs=state.desktopPrefs||{minimizeToTrayOnLaunch:false,restoreOnExit:true,gamepadEnabled:true};
 return `<div class="card" style="padding:18px;margin:14px 0"><h2 style="margin-top:0">Create Hub Backup (.zip)</h2><p class="small">Select what to include. Restoring a backup automatically creates a safety snapshot first.</p><div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:10px;margin:12px 0">${(backupData.sections||[]).map(s=>`<label style="display:flex;align-items:center;gap:8px;padding:10px;border:1px solid var(--line);border-radius:8px;cursor:pointer"><input type="checkbox" class="bk-sec" value="${esc(s.id)}" ${s.id!=='mods'?'checked':''} style="width:auto"><div><strong>${esc(s.label)}</strong><div class="small">${s.files} files · ${(s.bytes/1048576).toFixed(1)} MB</div></div></label>`).join('')}</div><div style="display:flex;gap:10px;flex-wrap:wrap"><input id="bkLabel" placeholder="Optional label (e.g. before-update)" style="max-width:260px"><button type="button" id="createBackupBtn" class="primary">Create backup ZIP</button></div></div><div class="sectionhead"><h2>Saved Backups</h2><span class="small">${esc(backupData.backupsDir||'')}</span></div>${(backupData.backups||[]).map(b=>`<div class="row"><div><strong>${esc(b.name)}</strong><span class="small">${esc(b.created)} · ${(b.size/1048576).toFixed(2)} MB · ${(b.sections||[]).join(', ')}</span></div><div class="actions"><a href="/api/backup-download/${encodeURIComponent(b.name)}" download="${esc(b.name)}"><button type="button">Download</button></a><button type="button" class="primary" data-bk-restore="${esc(b.name)}">Restore</button><button type="button" class="danger" data-bk-delete="${esc(b.name)}">Delete</button></div></div>`).join('')||'<p class="small">No hub backups created yet.</p>'}<div class="card" style="padding:18px;margin-top:20px"><h2 style="margin-top:0">Desktop Tray &amp; Controller Preferences</h2><label style="display:flex;align-items:center;gap:10px;margin:10px 0;cursor:pointer"><input type="checkbox" id="prefTrayLaunch" ${prefs.minimizeToTrayOnLaunch?'checked':''} style="width:auto"><span>Minimize Vicehub to the Windows system tray when launching a game</span></label><label style="display:flex;align-items:center;gap:10px;margin:10px 0;cursor:pointer"><input type="checkbox" id="prefTrayRestore" ${prefs.restoreOnExit?'checked':''} style="width:auto"><span>Automatically restore Vicehub window when the game closes</span></label><label style="display:flex;align-items:center;gap:10px;margin:10px 0;cursor:pointer"><input type="checkbox" id="prefGamepad" ${prefs.gamepadEnabled?'checked':''} style="width:auto"><span>Enable Gamepad / Controller navigation on Home &amp; menus</span></label></div>`;
}

window.openCrashDrawer=function(profileId=''){
 page='tools';diagTab='crash';render();fetchCrash(profileId);
};

window.renderTools=function(){
 const tabs=`<div class="sg-tabs" role="tablist"><button role="tab" data-diag-tab="doctor" class="${diagTab==='doctor'?'active':''}">System Doctor</button><button role="tab" data-diag-tab="crash" class="${diagTab==='crash'?'active':''}">Crash Drawer</button><button role="tab" data-diag-tab="playtime" class="${diagTab==='playtime'?'active':''}">Playtime</button><button role="tab" data-diag-tab="bench" class="${diagTab==='bench'?'active':''}">Benchmark Compare</button><button role="tab" data-diag-tab="backup" class="${diagTab==='backup'?'active':''}">Backup &amp; Desktop</button></div>`;
 const body=diagTab==='doctor'?renderDoctorTab():diagTab==='crash'?renderCrashTab():diagTab==='playtime'?renderPlaytimeTab():diagTab==='bench'?renderBenchTab():renderBackupTab();
 $('#content').innerHTML=`<div class="sectionhead" style="margin-top:0"><h1>Tools, Health &amp; Benchmarks</h1><span class="small">Press <code>Ctrl+K</code> anywhere for quick commands</span></div>${tabs}${body}`;
};

document.addEventListener('change',async e=>{
 const el=e.target;
 if(el.dataset?.benchPick){
  const id=el.dataset.benchPick;
  if(el.checked){if(benchSelected.size>=4){el.checked=false;toast('Compare up to 4 captures at once.');return}benchSelected.add(id)}
  else benchSelected.delete(id);
  renderTools();return;
 }
 if(el.id==='prefTrayLaunch'||el.id==='prefTrayRestore'||el.id==='prefGamepad'){
  await api('desktop-prefs',{minimizeToTrayOnLaunch:$('#prefTrayLaunch')?.checked,restoreOnExit:$('#prefTrayRestore')?.checked,gamepadEnabled:$('#prefGamepad')?.checked});
  toast('Saved desktop preferences.');
 }
});

document.addEventListener('click',async e=>{
 const b=e.target.closest('button');if(!b)return;
 if(b.dataset.diagTab){diagTab=b.dataset.diagTab;renderTools();return}
 if(b.dataset.diagRestoreAll){if(await api('diag-safemode-restore',{}))toast('Restored all Safe Mode mod files.');return}
 if(b.dataset.openCrashDrawer){window.openCrashDrawer();return}
 if(b.dataset.dismissCrash){await api('diag-crash-dismiss',{});return}
 if(b.id==='rerunDoctor'){doctorData=null;storageData=null;fetchDoctor();return}
 if(b.id==='clearSelectedShaders'){
  const targets=[...document.querySelectorAll('.shader-pick:checked')].map(x=>x.value);
  if(!targets.length){toast('Select at least one shader cache to clear.');return}
  if(confirm('Clear selected GPU/launcher shader caches? Games will rebuild shaders on next launch.')){
   b.disabled=true;
   try{if(await api('diag-clear-shaders',{targets})){toast(state.diagResult?.message||'Cleared shader caches.');doctorData=null;storageData=null;fetchDoctor()}}finally{b.disabled=false}
  }
  return;
 }
 if(b.dataset.cleanStorage){
  const bucket=b.dataset.cleanStorage,lbl=b.dataset.cleanLabel||bucket;
  if(confirm('Clean '+lbl+'? This frees disk space without touching your mods, saves, or recordings.')){
   if(await api('diag-clean-storage',{bucket})){toast(state.diagResult?.message||'Cleaned storage.');doctorData=null;storageData=null;fetchDoctor()}
  }
  return;
 }
 if(b.dataset.doctorFix){
  const act=b.dataset.doctorFix,args=JSON.parse(b.dataset.doctorArgs||'{}');
  if(await api(act,args)){toast('Applied fix.');doctorData=null;storageData=null;fetchDoctor()}
  return;
 }
 if(b.id==='runCrashInspect'){fetchCrash($('#crashProfilePick')?.value||'');return}
 if(b.id==='copyCrashReport'){
  const txt=(crashData||state.lastCrash)?.reportText||'';
  if(!txt)return;
  try{await navigator.clipboard.writeText(txt);toast('Copied diagnostic report to clipboard.')}catch{toast('Copy failed.')}
  return;
 }
 if(b.id==='clearPlaytime'){if(confirm('Clear all tracked playtime and session history?'))await api('playtime-clear',{});return}
 if(b.id==='refreshBench'){benchRuns=null;benchCompare=null;fetchBenchmarks();return}
 if(b.id==='runBenchCmp'){runBenchCompare();return}
 if(b.id==='createBackupBtn'){
  const secs=[...document.querySelectorAll('.bk-sec:checked')].map(x=>x.value);
  if(!secs.length){toast('Select at least one section.');return}
  if(await api('backup-create',{sections:secs,label:$('#bkLabel')?.value||''})){backupData=state.backups;toast('Created backup ZIP.');renderTools()}
  return;
 }
 if(b.dataset.bkRestore){
  if(confirm('Restore backup "'+b.dataset.bkRestore+'"? A safety backup of your current config & saves will be created first.')){
   if(await api('backup-restore',{name:b.dataset.bkRestore})){backupData=state.backups;toast('Restored backup.');render()}
  }
  return;
 }
 if(b.dataset.bkDelete){
  if(confirm('Delete backup "'+b.dataset.bkDelete+'"?')){
   if(await api('backup-delete',{name:b.dataset.bkDelete})){backupData=state.backups;renderTools()}
  }
  return;
 }
});
})();
