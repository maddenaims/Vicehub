// Mods from GitHub & Browse Mods: 1-click add by link, unified update checks, and updates.
const GH_ORIGIN='https://'+'github.com/';
const ghDialog=document.createElement('dialog');ghDialog.id='githubDialog';ghDialog.style.width='680px';
ghDialog.innerHTML=`<h2 id="ghTitle">Add a mod from GitHub</h2><p>Mods run inside your game, so only add ones from authors you trust.</p><form id="ghFind"><label for="ghUrl">GitHub link</label><div style="display:flex;gap:8px"><input id="ghUrl" required placeholder="github.com/owner/mod"><button class="primary" style="white-space:nowrap">Find files</button></div></form><div id="ghResult"></div><div class="actions"><button type="button" id="ghCancel">Cancel</button><button type="button" id="ghAdd" class="primary" disabled>Add to library</button></div>`;
document.body.append(ghDialog);
let ghInfo=null,ghMod=null,ghChecking=false,ghPresetName='',ghPresetSource='';
const ghDate=s=>{const t=Date.parse(s);return isNaN(t)?'':new Date(t).toLocaleDateString([], {year:'numeric',month:'short',day:'numeric'})};
function ghOpen(mod=null,presetUrl='',presetName='',presetSource=''){
 ghMod=mod;ghInfo=null;ghPresetName=presetName||'';ghPresetSource=presetSource||'';
 $('#ghTitle').textContent=mod?'Choose version · '+mod.name:'Add a mod from GitHub';
 $('#ghAdd').textContent=mod?'Use this version':'Add to library';$('#ghAdd').disabled=true;$('#ghResult').innerHTML='';
 $('#ghUrl').value=presetUrl||(mod?.github?GH_ORIGIN+mod.github.repo:mod?.latest?.url||((mod?.source||'').startsWith(GH_ORIGIN)?mod.source:''));
 ghDialog.showModal();if($('#ghUrl').value)ghFind()}
async function ghFind(){const box=$('#ghResult');ghInfo=null;$('#ghAdd').disabled=true;box.innerHTML='<p>Reading GitHub…</p>';
 try{const r=await fetch('/api/mod-github?'+new URLSearchParams({url:$('#ghUrl').value.trim()}));const d=await r.json();if(!r.ok)throw Error(d.error);ghInfo=d;
  const size=c=>c.bytes?' · '+(c.bytes/1048576).toFixed(1)+' MB':'';
  box.innerHTML=`<label for="ghChoice">File</label><select id="ghChoice">${d.choices.map(c=>`<option value="${esc(c.id)}" ${c.id===d.selected?'selected':''}>${esc(c.tag)} · ${esc(c.file)}${size(c)} · ${esc(ghDate(c.published))}${c.prerelease?' · pre-release':''}${ghMod?.github?.id===c.id?' · in hub':''}</option>`).join('')}</select>${d.choices[0].kind==='source'?'<p class="small">This repository has no release with a ZIP or ASI file, so the hub will use its current source files.</p>':''}${ghMod?`<p class="small">${ghMod.installations.length?'Also updates it in: '+ghMod.installations.map(i=>esc(i.launcher)).join(', ')+'. Close the game and launcher first. Settings files you edited are kept.':'Replaces the copy in your library.'}</p>`:`<label for="ghName">Mod name</label><input id="ghName" maxlength="150" value="${esc(ghPresetName||d.name)}">`}`;$('#ghAdd').disabled=false}
 catch(e){box.innerHTML=`<div class="notice">${esc(e.message)}</div>`}}
$('#ghFind').onsubmit=e=>{e.preventDefault();ghFind()};
$('#ghUrl').oninput=()=>{ghInfo=null;$('#ghAdd').disabled=true};
$('#ghCancel').onclick=()=>ghDialog.close();
async function ghPost(action,args,working){toast(working);if(!await api(action,args))return false;toast((state.report||[]).join('\n')||'Done');return true}
$('#ghAdd').onclick=async()=>{if(!ghInfo)return;const adding=!ghMod,args={url:ghInfo.url,choice:$('#ghChoice').value};
 if(adding){args.name=$('#ghName').value.trim();if(ghPresetSource)args.source=ghPresetSource}else args.mod=ghMod.id;
 $('#ghAdd').disabled=true;const ok=await ghPost('mod-github-add',args,'Downloading from GitHub…');$('#ghAdd').disabled=!ghInfo;
 if(!ok){$('#ghError')?.remove();$('#ghResult').insertAdjacentHTML('beforeend',`<div class="notice" id="ghError">${esc($('#toast').textContent)}</div>`)}
 if(ok){ghDialog.close();page='mods';if(adding)librarySelected=state.added||null;render()}};

const ghMods=()=>(state.packages||[]).filter(m=>m.github);
const checkableMods=()=>(state.packages||[]).filter(m=>m.github||(m.source||'').includes('gta6-mods.fr/'));
const allModUpdates=()=>(state.packages||[]).filter(m=>m.latest?.available);
function ghLibraryBar(){
 const all=state.packages||[];if(!all.length)return '';
 const ready=allModUpdates(),trackable=checkableMods();
 const last=all.map(m=>m.latest?.checked||'').sort().at(-1);
 if(ready.length){
  return `<div class="row"><div><strong>${ready.length} mod update${ready.length===1?'':'s'} available</strong><span class="small">${ready.map(m=>esc(m.name)+(m.latest.tag?' ('+esc(m.latest.tag)+')':'')).join(' · ')}</span><span class="small" style="display:block;margin-top:4px">Or update individual mods using the Update button on any mod below.</span></div><div class="actions"><button data-modcheck>Check for updates</button><button class="primary" data-modupdateall>Update all</button></div></div>`;
 }
 return `<div class="row"><div><strong>Mod updates</strong><span class="small">${last?'Last checked '+esc(new Date(last).toLocaleString([], {dateStyle:'medium',timeStyle:'short'})):trackable.length?'Check Browse Mods and GitHub mods for newer versions.':'Connect a mod to GitHub or Browse Mods to check for updates.'}</span></div><div class="actions"><button data-modcheck>Check for updates</button></div></div>`;
}
function ghBadge(m){return m.latest?.available?` · <span style="color:var(--text)">Update ${esc(m.latest.tag||'available')}</span>`:''}
function ghCardUpdateBtn(m){return m.latest?.available?`<button class="primary" data-modupdate="${m.id}">Update</button>`:''}
function ghDetail(m){
 const g=m.github,l=m.latest,hasSite=(m.source||'').includes('gta6-mods.fr/');
 if(g){
  return `<div class="row"><div><strong>${l?.available?'Update available · '+esc(l.tag):'Version '+esc(g.tag)}</strong><span class="small">${l?.available?'You have '+esc(g.tag)+' · ':''}<a href="${GH_ORIGIN+esc(g.repo)}" target="_blank" rel="noopener noreferrer">${esc(g.repo)} ↗</a> · ${esc(g.file)}${l?'<br>'+(l.note?esc(l.note):l.available?'Settings files you edited are kept.':'Up to date'):''}</span></div><div class="actions"><button data-ghchoose="${m.id}">Choose version</button>${l?.available?`<button class="primary" data-modupdate="${m.id}">Update${m.installations.length?' everywhere':''}</button>`:`<button data-modcheck="${m.id}">Check for updates</button>`}</div></div>`;
 }
 if(hasSite){
  const viaGh=l?.via==='site-github'&&l?.repo;
  const heading=l?.available?'Update available'+(l.tag?' · '+esc(l.tag):''):'Browse Mods updates';
  const sub=viaGh?`<a href="${GH_ORIGIN+esc(l.repo)}" target="_blank" rel="noopener noreferrer">${esc(l.repo)} ↗</a> (linked on Browse Mods)${l.note?'<br>'+esc(l.note):l.available?'<br>Settings files you edited are kept.':'<br>Up to date'}`
   :(l?.checked?(l.note?esc(l.note):l.available?'A newer version is available on Browse Mods.':'Up to date · Last checked '+esc(new Date(l.checked).toLocaleString([], {dateStyle:'medium',timeStyle:'short'}))):'Checks the Browse Mods page and any GitHub link in its description.');
  return `<div class="row"><div><strong>${heading}</strong><span class="small">${sub}</span></div><div class="actions"><button data-ghconnect="${m.id}" data-ghurl="${esc(l?.url||'')}">${viaGh?'Choose version':'Connect to GitHub'}</button>${l?.available?`<button class="primary" data-modupdate="${m.id}">Update</button>`:`<button data-modcheck="${m.id}">Check for updates</button>`}</div></div>`;
 }
 return `<div class="row"><div><strong>Mod updates</strong><span class="small">Connect this mod to its GitHub repository to check for and install updates automatically.</span></div><button data-ghchoose="${m.id}">Connect to GitHub</button></div>`;
}
// Opening the library checks for updates at most every 6 hours. Nothing is installed until you press Update.
async function ghAutoCheck(){const mods=checkableMods();if(ghChecking||busy||!mods.length||mods.every(m=>Date.now()-Date.parse(m.latest?.checked||0)<6*3600e3))return;ghChecking=true;
 try{const r=await fetch('/api/mod-check',{method:'POST',headers:{'Content-Type':'application/json','X-Hub-Token':state.token},body:'{}'});const d=await r.json();if(r.ok&&!busy){state=d;if(page==='mods'&&document.activeElement?.id!=='librarySearch')renderLibrary()}}catch(e){}finally{setTimeout(()=>ghChecking=false,60000)}}
document.addEventListener('click',async e=>{const b=e.target.closest('button');if(!b)return;
 if(b.id==='addGithub')ghOpen();
 if(b.dataset.ghchoose)ghOpen(state.packages.find(m=>m.id===b.dataset.ghchoose));
 if(b.dataset.ghconnect)ghOpen(state.packages.find(m=>m.id===b.dataset.ghconnect),b.dataset.ghurl||'');
 if(b.dataset.ghbrowse)ghOpen(null,b.dataset.ghbrowse,detailPage?.name||'',detailPage?.url||'');
 if(b.dataset.ghquick){
  const ok=await ghPost('mod-github-add',{url:b.dataset.ghquick,name:detailPage?.name||'',source:detailPage?.url||''},'Installing from GitHub…');
  if(ok){page='mods';librarySelected=state.added||null;render()}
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
  const hasInstalled=ready.some(m=>m.installations.length&&m.latest?.autoUpdate!==false);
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
  if(!m.installations.length||confirm('Close the game and launcher first. Update '+m.name+' in every launcher where it is installed?')){
   await ghPost('mod-update',{mod:m.id},'Updating '+m.name+'…');
  }
 }
 if('ghcheck' in b.dataset)await ghPost('mod-check',{},'Checking for updates…');
 if((b.dataset.ghupdate||'ghupdateall' in b.dataset)&&confirm('Close the game and launcher first. Update '+(b.dataset.ghupdate?'this mod':'these mods')+' in every launcher where '+(b.dataset.ghupdate?'it is':'they are')+' installed?'))await ghPost('mod-update',b.dataset.ghupdate?{mod:b.dataset.ghupdate}:{},'Downloading and updating…');
});
