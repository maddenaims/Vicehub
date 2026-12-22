// Mods from GitHub & Browse Mods: 1-click add by link, unified update checks, and updates.
const GH_ORIGIN='https://'+'github.com/';
const GTAHUB_ORIGIN='https://git.gtahub.st/';
const ghRepoOrigin=host=>host==='git.gtahub.st'?GTAHUB_ORIGIN:GH_ORIGIN;
const ghHostLabel=host=>host==='git.gtahub.st'?'GTAHub':'GitHub';
const ghDialog=document.createElement('dialog');ghDialog.id='githubDialog';ghDialog.style.width='680px';
ghDialog.innerHTML=`<h2 id="ghTitle">Add a mod from GitHub or GTAHub</h2><p>Mods run inside your game, so only add ones from authors you trust.</p><form id="ghFind"><label for="ghUrl">GitHub or GTAHub link</label><div style="display:flex;gap:8px"><input id="ghUrl" required placeholder="github.com/owner/mod or git.gtahub.st/owner/mod"><button class="primary" style="white-space:nowrap">Find files</button></div></form><div id="ghResult"></div><div class="actions"><button type="button" id="ghCancel">Cancel</button><button type="button" id="ghAdd" class="primary" disabled>Add to library</button></div>`;
document.body.append(ghDialog);
let ghInfo=null,ghMod=null,ghChecking=false,ghPresetName='',ghPresetSource='';
const ghDate=s=>{const t=Date.parse(s);return isNaN(t)?'':new Date(t).toLocaleDateString([], {year:'numeric',month:'short',day:'numeric'})};
function ghOpen(mod=null,presetUrl='',presetName='',presetSource='',onAdded=null){
 window._onGhAdded=onAdded;
 ghMod=mod;ghInfo=null;ghPresetName=presetName||'';ghPresetSource=presetSource||'';
 $('#ghTitle').textContent=mod?'Choose version · '+mod.name:'Add a mod from GitHub or GTAHub';
 $('#ghAdd').textContent=mod?'Use this version':'Add to library';$('#ghAdd').disabled=true;$('#ghResult').innerHTML='';
 const modSrc=mod?.source||'';
 $('#ghUrl').value=presetUrl||(mod?.github?ghRepoOrigin(mod.github.host)+mod.github.repo:mod?.latest?.url||((modSrc.startsWith(GH_ORIGIN)||modSrc.startsWith(GTAHUB_ORIGIN))?modSrc:''));
 ghDialog.showModal();if($('#ghUrl').value)ghFind()}
async function ghFind(){const box=$('#ghResult');ghInfo=null;$('#ghAdd').disabled=true;const rawUrl=$('#ghUrl').value.trim();box.innerHTML=`<p>Reading ${/gtahub\.st/i.test(rawUrl)?'GTAHub':'GitHub'}…</p>`;
 try{const r=await fetch('/api/mod-github?'+new URLSearchParams({url:$('#ghUrl').value.trim()}));const d=await r.json();if(!r.ok)throw Error(d.error);ghInfo=d;
  const size=c=>c.bytes?' · '+(c.bytes/1048576).toFixed(1)+' MB':'';
  box.innerHTML=`<label for="ghChoice">File</label><select id="ghChoice">${d.choices.map(c=>`<option value="${esc(c.id)}" ${c.id===d.selected?'selected':''}>${esc(c.tag)} · ${esc(c.file)}${c.installer?' · EXE installer':''}${size(c)} · ${esc(ghDate(c.published))}${c.prerelease?' · pre-release':''}${ghMod?.github?.id===c.id?' · in hub':''}</option>`).join('')}</select>${d.choices[0].kind==='source'?'<p class="small">This repository has no release with a ZIP, ASI or EXE file, so the hub will use its current source files.</p>':''}${ghMod?`<p class="small">${ghMod.kind==='installer'?'Downloads the selected EXE into your library without running it automatically.':ghMod.installations.length?'Also updates it in: '+ghMod.installations.map(i=>esc(i.launcher)).join(', ')+'. Close the game and launcher first. Settings files you edited are kept.':'Replaces the copy in your library.'}</p>`:`<label for="ghName">Mod name</label><input id="ghName" maxlength="150" value="${esc(ghPresetName||d.name)}">`}`;$('#ghAdd').disabled=false}
 catch(e){box.innerHTML=`<div class="notice">${esc(e.message)}</div>`}}
$('#ghFind').onsubmit=e=>{e.preventDefault();ghFind()};
$('#ghUrl').oninput=()=>{ghInfo=null;$('#ghAdd').disabled=true};
$('#ghCancel').onclick=()=>ghDialog.close();
async function ghPost(action,args,working){toast(working);if(!await api(action,args))return false;toast((state.report||[]).join('\n')||'Done');return true}
$('#ghAdd').onclick=async()=>{if(!ghInfo)return;const adding=!ghMod,args={url:ghInfo.url,choice:$('#ghChoice').value};
 if(adding){args.name=$('#ghName').value.trim();if(ghPresetSource)args.source=ghPresetSource}else args.mod=ghMod.id;
 $('#ghAdd').disabled=true;const ok=await ghPost('mod-github-add',args,`Downloading from ${ghInfo.hostLabel||'GitHub'}…`);$('#ghAdd').disabled=!ghInfo;
 if(!ok){$('#ghError')?.remove();$('#ghResult').insertAdjacentHTML('beforeend',`<div class="notice" id="ghError">${esc($('#toast').textContent)}</div>`)}
 if(ok){ghDialog.close();const cb=adding&&window._onGhAdded;window._onGhAdded=null;if(cb){await cb(state.added);}else{page='mods';if(adding)librarySelected=state.added||null;render()}}};

const ghMods=()=>(state.packages||[]).filter(m=>m.github||m.detectedRepo);
const checkableMods=()=>(state.packages||[]).filter(m=>m.github||m.detectedRepo||(m.source||'').includes('gta6-mods.fr/')||!m.latest?.checked);
const allModUpdates=()=>(state.packages||[]).filter(m=>m.latest?.available);
function ghCurrentRelease(m){return m.github?.tag||m.version||m.latest?.currentTag||''}
function ghLatestRelease(m){return m.latest?.tag||(m.github&&m.latest?.checked&&!m.latest?.available?m.github.tag:'')}
function ghReleaseLine(m){
 const cur=ghCurrentRelease(m),lat=ghLatestRelease(m),avail=!!m.latest?.available;
 if(cur&&lat){
  return avail
   ?`<p class="small" style="margin:4px 0">Current release: <strong>${esc(cur)}</strong> — Latest release: <strong style="color:var(--accent)">${esc(lat)}</strong></p>`
   :`<p class="small" style="margin:4px 0">Current release: <strong>${esc(cur)}</strong> — Latest release: ${esc(lat)} (Up to date)</p>`;
 }
 if(lat){
  return `<p class="small" style="margin:4px 0">Current release: <strong>${esc(cur||'Unknown')}</strong> — Latest release: <strong${avail?' style="color:var(--accent)"':''}>${esc(lat)}</strong></p>`;
 }
 if(cur)return `<p class="small" style="margin:4px 0">Current release: <strong>${esc(cur)}</strong></p>`;
 return '';
}
function ghLibraryBar(){
 const all=state.packages||[];if(!all.length)return '';
 const ready=allModUpdates(),trackable=checkableMods();
 const last=all.map(m=>m.latest?.checked||'').sort().at(-1);
 if(ready.length){
  return `<div class="row" style="align-items:flex-start"><div><strong>${ready.length} mod update${ready.length===1?'':'s'} available</strong><div class="small" style="display:flex;flex-wrap:wrap;gap:6px 10px;align-items:center;margin-top:4px">${ready.map(m=>`<span style="display:inline-flex;align-items:center;gap:5px">${esc(m.name)}${ghCurrentRelease(m)?' ('+esc(ghCurrentRelease(m))+' → '+esc(m.latest.tag||'latest')+')':m.latest.tag?' ('+esc(m.latest.tag)+')':''}<button type="button" data-patchnotes="${m.id}" style="padding:2px 8px;font-size:11px;border-radius:6px">Patch notes</button></span>`).join('')}</div><span class="small" style="display:block;margin-top:5px">Or update individual mods using the Update button on any mod below.</span></div><div class="actions"><button data-modcheck>Check for updates</button><button class="primary" data-modupdateall>Update all</button></div></div>`;
 }
 return `<div class="row"><div><strong>Mod updates</strong><span class="small">${last?'Last checked '+esc(new Date(last).toLocaleString([], {dateStyle:'medium',timeStyle:'short'})):trackable.length?'Identify installed mods and check GitHub / Browse Mods for newer releases.':'Connect a mod to GitHub or Browse Mods to check for updates.'}</span></div><div class="actions"><button data-modcheck>Check for updates</button></div></div>`;
}
function ghBadge(m){return m.latest?.available?` · <span style="color:var(--text)">Update ${esc(m.latest.tag||'available')}</span>`:''}
function ghCardUpdateBtn(m){return m.latest?.available?`<button type="button" data-patchnotes="${m.id}">Notes</button><button class="primary" data-modupdate="${m.id}">Update</button>`:''}
function ghDetail(m){
 const g=m.github,l=m.latest,repo=g?.repo||m.detectedRepo||l?.repo||'',hasSite=(m.source||'').includes('gta6-mods.fr/'),isExe=m.kind==='installer';
 const cur=ghCurrentRelease(m),lat=ghLatestRelease(m);
 const relHeading=(cur||lat)?`Current release: ${esc(cur||'Unknown')}${lat?' — Latest release: '+esc(lat):''}`:(l?.available?'Update available':'Mod updates');
 const notesBtn=l?.available?`<button type="button" data-patchnotes="${m.id}">Patch notes</button>`:'';
 if(g||repo){
  const origin=ghRepoOrigin(g?.host);
  const hostLbl=g?.host==='git.gtahub.st'?'GTAHub · ':'';
  const repoLink=`<a href="${origin+esc(repo)}" target="_blank" rel="noopener noreferrer">${hostLbl}${esc(repo)} ↗</a>`;
  const sub=`${repoLink}${g?.file?' · '+esc(g.file):l?.via==='github-detected'?' · Auto-identified':l?.via==='site-github'?' · Linked on Browse Mods':''}${l?'<br>'+(l.note?esc(l.note):l.available?(isExe?'Downloads the new EXE without running it automatically.':'Settings files you edited are kept.'):'Up to date'):''}`;
  return `<div class="row"><div><strong>${relHeading}</strong><span class="small">${sub}</span></div><div class="actions">${notesBtn}<button data-ghchoose="${m.id}">Choose version</button>${l?.available?`<button class="primary" data-modupdate="${m.id}">${isExe?'Download update':'Update'+(m.installations.length?' everywhere':'')}</button>`:`<button data-modcheck="${m.id}">Check for updates</button>`}</div></div>`;
 }
 if(hasSite){
  const sub=l?.checked?(l.note?esc(l.note):l.available?'A newer release is available on Browse Mods.':'Up to date · Last checked '+esc(new Date(l.checked).toLocaleString([], {dateStyle:'medium',timeStyle:'short'}))):'Checks the Browse Mods page and any GitHub link in its description.';
  return `<div class="row"><div><strong>${relHeading}</strong><span class="small">${sub}</span></div><div class="actions">${notesBtn}<button data-ghconnect="${m.id}" data-ghurl="${esc(l?.url||'')}">Connect to GitHub</button>${l?.available?`<button class="primary" data-modupdate="${m.id}">Update</button>`:`<button data-modcheck="${m.id}">Check for updates</button>`}</div></div>`;
 }
 return `<div class="row"><div><strong>${cur?'Current release: '+esc(cur):'Mod updates'}</strong><span class="small">Check for updates to auto-identify known mods, or connect this mod to its GitHub repository.</span></div><div class="actions"><button data-modcheck="${m.id}">Identify & check</button><button data-ghchoose="${m.id}">Connect to GitHub</button></div></div>`;
}
// Opening the library checks for updates at most every 6 hours. Nothing is installed until you press Update.
async function ghAutoCheck(){const mods=checkableMods();if(ghChecking||busy||!mods.length||mods.every(m=>Date.now()-Date.parse(m.latest?.checked||0)<6*3600e3))return;ghChecking=true;
 try{const r=await fetch('/api/mod-check',{method:'POST',headers:{'Content-Type':'application/json','X-Hub-Token':state.token},body:'{}'});const d=await r.json();if(r.ok&&!busy){state=d;if(page==='mods'&&document.activeElement?.id!=='librarySearch')renderLibrary()}}catch(e){}finally{setTimeout(()=>ghChecking=false,60000)}}
document.addEventListener('click',async e=>{const b=e.target.closest('button');if(!b)return;
 if(b.id==='addGithub')ghOpen(null,'','','',browseImportTarget());
 if(b.dataset.ghchoose)ghOpen(state.packages.find(m=>m.id===b.dataset.ghchoose));
 if(b.dataset.ghconnect)ghOpen(state.packages.find(m=>m.id===b.dataset.ghconnect),b.dataset.ghurl||'');
 if(b.dataset.ghbrowse)ghOpen(null,b.dataset.ghbrowse,detailPage?.name||'',detailPage?.url||'',browseImportTarget());
 if(b.dataset.ghquick){
  const target=browseImportTarget();
  const ok=await ghPost('mod-github-add',{url:b.dataset.ghquick,name:detailPage?.name||'',source:detailPage?.url||''},'Installing from GitHub…');
  if(ok&&target)await target(state.added);else if(ok){page='mods';librarySelected=state.added||null;render()}
 }
 if('modcheck' in b.dataset){
  const only=b.dataset.modcheck||'';
  if(await ghPost('mod-check',only?{mod:only}:{},'Checking for updates…')){
   const ready=allModUpdates(),notes=checkableMods().some(m=>m.latest?.note);
   toast(ready.length?ready.length+' update'+(ready.length===1?'':'s')+' available.':notes?'Some mods need attention. Open them for details.':checkableMods().length?'Every tracked mod is up to date.':'No mods are linked to Browse Mods or GitHub yet.');
  }
 }
 if('modupdateall' in b.dataset){
  const ready=allModUpdates();
  const hasInstalled=ready.some(m=>m.kind!=='installer'&&m.installations.length&&m.latest?.autoUpdate!==false);
  if(!hasInstalled||confirm('Close the game and launcher first. Update these mods in every launcher where they are installed?')){
   await ghPost('mod-update',{},'Updating mods…');
  }
 }
 if(b.dataset.modupdate){
  const m=state.packages.find(p=>p.id===b.dataset.modupdate);if(!m)return;
  if(m.latest?.autoUpdate===false){
   if(m.latest?.via==='site-github'&&m.latest?.url){ghOpen(m,m.latest.url);return}
   if(m.latest?.sourceUrl){openModPage(m.latest.sourceUrl);return}
  }
  if(m.kind==='installer'||!m.installations.length||confirm('Close the game and launcher first. Update '+m.name+' in every launcher where it is installed?')){
   await ghPost('mod-update',{mod:m.id},m.kind==='installer'?'Downloading '+m.name+' installer…':'Updating '+m.name+'…');
  }
 }
 if('ghcheck' in b.dataset)await ghPost('mod-check',{},'Checking for updates…');
 if((b.dataset.ghupdate||'ghupdateall' in b.dataset)&&confirm('Close the game and launcher first. Update '+(b.dataset.ghupdate?'this mod':'these mods')+' in every launcher where '+(b.dataset.ghupdate?'it is':'they are')+' installed?'))await ghPost('mod-update',b.dataset.ghupdate?{mod:b.dataset.ghupdate}:{},'Downloading and updating…');
 if(b.dataset.patchnotes)openPatchNotes(b.dataset.patchnotes);
});

// Small Markdown popup window for mod update patch notes.
const patchNotesDialog=document.createElement('dialog');
patchNotesDialog.id='patchNotesDialog';
patchNotesDialog.style.cssText='width:min(640px,94vw);max-height:82vh;padding:22px 24px';
patchNotesDialog.innerHTML=`<div style="display:flex;align-items:flex-start;justify-content:space-between;gap:14px;margin-bottom:8px"><div style="min-width:0"><h2 id="pnTitle" style="margin:0;font-size:19px">Patch notes</h2><p id="pnMeta" class="small" style="margin:4px 0 0"></p></div><button type="button" id="pnClose" aria-label="Close patch notes" style="padding:5px 11px;font-size:16px;line-height:1">×</button></div><div id="pnBody" class="mod-article" style="max-height:54vh;overflow:auto;padding:12px 14px;margin:10px 0 14px;border:1px solid var(--line);border-radius:10px;background:#0d1216;font-size:13.5px;line-height:1.65"></div><div class="actions" style="margin-top:0;justify-content:flex-end;flex-wrap:wrap"><a id="pnExtLink" href="#" target="_blank" rel="noopener noreferrer" style="margin-right:auto;align-self:center;font-size:12.5px;display:none">View on website ↗</a><button type="button" id="pnUpdateBtn" class="primary" style="display:none">Update now</button><button type="button" id="pnDone">Close</button></div>`;
document.body.append(patchNotesDialog);
let pnModId='';
$('#pnClose').onclick=()=>patchNotesDialog.close();
$('#pnDone').onclick=()=>patchNotesDialog.close();
$('#pnUpdateBtn').onclick=()=>{const id=pnModId;patchNotesDialog.close();if(id){const btn=document.createElement('button');btn.dataset.modupdate=id;document.body.append(btn);btn.click();btn.remove()}};
function renderPatchNotesMd(raw,isHtml){
 if(!raw)return '<p class="small">No patch notes were published for this release.</p>';
 if(isHtml)return typeof formatModArticleHtml==='function'?formatModArticleHtml(raw):raw;
 const escaped=esc(raw);
 if(typeof formatModMdBlockHtml==='function')return formatModMdBlockHtml(escaped);
 return '<pre style="white-space:pre-wrap;margin:0">'+escaped+'</pre>';
}
async function openPatchNotes(modId){
 const m=(state.packages||[]).find(x=>x.id===modId);
 pnModId=modId;
 $('#pnTitle').textContent=(m?.name||'Mod')+' · Patch notes';
 $('#pnMeta').textContent='Loading release notes…';
 $('#pnBody').innerHTML='<p class="small">Fetching patch notes…</p>';
 $('#pnExtLink').style.display='none';
 $('#pnUpdateBtn').style.display=m?.latest?.available?'':'none';
 $('#pnUpdateBtn').textContent=m?.kind==='installer'?'Download update':'Update now';
 if(!patchNotesDialog.open)patchNotesDialog.showModal();
 try{
  const r=await fetch('/api/mod-patchnotes?'+new URLSearchParams({mod:modId}));
  const d=await r.json();if(!r.ok)throw Error(d.error);
  const ver=d.currentTag&&d.tag&&d.currentTag!==d.tag?`${d.currentTag} → ${d.tag}`:(d.tag||'Latest release');
  const pub=d.published?ghDate(d.published):'';
  $('#pnMeta').textContent=[ver,pub,d.repo||''].filter(Boolean).join(' · ');
  $('#pnBody').innerHTML=renderPatchNotesMd(d.notes,!!d.isHtml);
  if(d.url){$('#pnExtLink').href=d.url;$('#pnExtLink').textContent=d.repo?(/gtahub\.st/i.test(d.url)?'Open release on GTAHub ↗':'Open release on GitHub ↗'):'Open mod page ↗';$('#pnExtLink').style.display=''}
 }catch(e){
  $('#pnMeta').textContent='Could not load patch notes';
  $('#pnBody').innerHTML=`<div class="notice" style="margin:0">${esc(e.message)}</div>`;
 }
}
