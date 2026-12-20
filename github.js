// Mods from GitHub: add by link, check for newer releases, update installed copies.
const ghDialog=document.createElement('dialog');ghDialog.id='githubDialog';ghDialog.style.width='680px';
ghDialog.innerHTML=`<h2 id="ghTitle">Add a mod from GitHub</h2><p>Mods run inside your game, so only add ones from authors you trust.</p><form id="ghFind"><label for="ghUrl">GitHub link</label><div style="display:flex;gap:8px"><input id="ghUrl" required placeholder="https://github.com/owner/mod"><button class="primary" style="white-space:nowrap">Find files</button></div></form><div id="ghResult"></div><div class="actions"><button type="button" id="ghCancel">Cancel</button><button type="button" id="ghAdd" class="primary" disabled>Add to library</button></div>`;
document.body.append(ghDialog);
let ghInfo=null,ghMod=null,ghChecking=false;
const ghDate=s=>{const t=Date.parse(s);return isNaN(t)?'':new Date(t).toLocaleDateString([], {year:'numeric',month:'short',day:'numeric'})};
function ghOpen(mod=null){ghMod=mod;ghInfo=null;$('#ghTitle').textContent=mod?'Choose version · '+mod.name:'Add a mod from GitHub';$('#ghAdd').textContent=mod?'Use this version':'Add to library';$('#ghAdd').disabled=true;$('#ghResult').innerHTML='';
 $('#ghUrl').value=mod?.github?'https://github.com/'+mod.github.repo:(mod?.source||'').startsWith('https://github.com/')?mod.source:'';ghDialog.showModal();if(mod&&$('#ghUrl').value)ghFind()}
async function ghFind(){const box=$('#ghResult');ghInfo=null;$('#ghAdd').disabled=true;box.innerHTML='<p>Reading GitHub…</p>';
 try{const r=await fetch('/api/mod-github?'+new URLSearchParams({url:$('#ghUrl').value.trim()}));const d=await r.json();if(!r.ok)throw Error(d.error);ghInfo=d;
  const size=c=>c.bytes?' · '+(c.bytes/1048576).toFixed(1)+' MB':'';
  box.innerHTML=`<label for="ghChoice">File</label><select id="ghChoice">${d.choices.map(c=>`<option value="${esc(c.id)}" ${c.id===d.selected?'selected':''}>${esc(c.tag)} · ${esc(c.file)}${size(c)} · ${esc(ghDate(c.published))}${c.prerelease?' · pre-release':''}${ghMod?.github?.id===c.id?' · in hub':''}</option>`).join('')}</select>${d.choices[0].kind==='source'?'<p class="small">This repository has no release with a ZIP or ASI file, so the hub will use its current source files.</p>':''}${ghMod?`<p class="small">${ghMod.installations.length?'Also updates it in: '+ghMod.installations.map(i=>esc(i.launcher)).join(', ')+'. Close the game and launcher first. Settings files you edited are kept.':'Replaces the copy in your library.'}</p>`:`<label for="ghName">Mod name</label><input id="ghName" maxlength="150" value="${esc(d.name)}">`}`;$('#ghAdd').disabled=false}
 catch(e){box.innerHTML=`<div class="notice">${esc(e.message)}</div>`}}
$('#ghFind').onsubmit=e=>{e.preventDefault();ghFind()};
$('#ghUrl').oninput=()=>{ghInfo=null;$('#ghAdd').disabled=true};
$('#ghCancel').onclick=()=>ghDialog.close();
async function ghPost(action,args,working){toast(working);if(!await api(action,args))return false;toast((state.report||[]).join('\n')||'Done');return true}
$('#ghAdd').onclick=async()=>{if(!ghInfo)return;const adding=!ghMod,args={url:ghInfo.url,choice:$('#ghChoice').value};if(adding)args.name=$('#ghName').value.trim();else args.mod=ghMod.id;
 $('#ghAdd').disabled=true;const ok=await ghPost('mod-github-add',args,'Downloading from GitHub…');$('#ghAdd').disabled=!ghInfo;
 if(!ok){$('#ghError')?.remove();$('#ghResult').insertAdjacentHTML('beforeend',`<div class="notice" id="ghError">${esc($('#toast').textContent)}</div>`)}
 if(ok){ghDialog.close();page='mods';if(adding)librarySelected=state.added||null;render()}};

const ghMods=()=>(state.packages||[]).filter(m=>m.github),ghUpdates=()=>ghMods().filter(m=>m.latest?.available);
function ghLibraryBar(){const mods=ghMods(),ready=ghUpdates();if(!mods.length)return '';
 const last=mods.map(m=>m.latest?.checked||'').sort().at(-1);
 return `<div class="row"><div><strong>${ready.length?ready.length+' mod update'+(ready.length===1?'':'s')+' available':'GitHub mods'}</strong><span class="small">${ready.length?ready.map(m=>esc(m.name)+' '+esc(m.latest.tag)).join(' · '):last?'Last checked '+esc(new Date(last).toLocaleString([], {dateStyle:'medium',timeStyle:'short'})):'Not checked yet'}</span></div><div class="actions"><button data-ghcheck>Check for updates</button>${ready.length?'<button class="primary" data-ghupdateall>Update all</button>':''}</div></div>`}
function ghBadge(m){return m.latest?.available?` · <span style="color:var(--text)">Update ${esc(m.latest.tag)}</span>`:''}
function ghDetail(m){const g=m.github,l=m.latest;
 if(!g)return `<div class="row"><div><strong>GitHub updates</strong><span class="small">Connect this mod to its GitHub repository to get updates. You'll choose the version to use.</span></div><button data-ghchoose="${m.id}">Connect to GitHub</button></div>`;
 return `<div class="row"><div><strong>${l?.available?'Update available · '+esc(l.tag):'Version '+esc(g.tag)}</strong><span class="small">${l?.available?'You have '+esc(g.tag)+' · ':''}<a href="https://github.com/${esc(g.repo)}" target="_blank" rel="noopener noreferrer">${esc(g.repo)} ↗</a> · ${esc(g.file)}${l?'<br>'+(l.note?esc(l.note):l.available?'Settings files you edited are kept.':'Up to date'):''}</span></div><div class="actions"><button data-ghchoose="${m.id}">Choose version</button>${l?.available?`<button class="primary" data-ghupdate="${m.id}">Update${m.installations.length?' everywhere':''}</button>`:'<button data-ghcheck>Check for updates</button>'}</div></div>`}
// Opening the library looks for updates at most every 6 hours. Nothing is installed until you press Update.
async function ghAutoCheck(){const mods=ghMods();if(ghChecking||busy||!mods.length||mods.every(m=>Date.now()-Date.parse(m.latest?.checked||0)<6*3600e3))return;ghChecking=true;
 try{const r=await fetch('/api/mod-github-check',{method:'POST',headers:{'Content-Type':'application/json','X-Hub-Token':state.token},body:'{}'});const d=await r.json();if(r.ok&&!busy){state=d;if(page==='mods'&&document.activeElement?.id!=='librarySearch')renderLibrary()}}catch(e){}finally{setTimeout(()=>ghChecking=false,60000)}}
document.addEventListener('click',async e=>{const b=e.target.closest('button');if(!b)return;
 if(b.id==='addGithub')ghOpen();
 if(b.dataset.ghchoose)ghOpen(state.packages.find(m=>m.id===b.dataset.ghchoose));
 if('ghcheck' in b.dataset)await ghPost('mod-github-check',{},'Checking GitHub…')&&toast(ghUpdates().length?ghUpdates().length+' update'+(ghUpdates().length===1?'':'s')+' available.':ghMods().some(m=>m.latest?.note)?'Some mods need attention. Open them for details.':'Every GitHub mod is up to date.');
 if((b.dataset.ghupdate||'ghupdateall' in b.dataset)&&confirm('Close the game and launcher first. Update '+(b.dataset.ghupdate?'this mod':'these mods')+' in every launcher where '+(b.dataset.ghupdate?'it is':'they are')+' installed?'))await ghPost('mod-github-update',b.dataset.ghupdate?{mod:b.dataset.ghupdate}:{},'Downloading and updating…');
});
