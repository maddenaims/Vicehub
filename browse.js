let browseResults=null,browseQuery='',browseLoading=false,packageSource='',detailPage=null,detailLoading=false,detailTab='Description',browsePosition=0;
let detailLoadSeq=0,detailAbortCtrl=null,detailOriginTile=null,detailLoaderEl=null,detailClosingTimer=null;
let librarySearch='',libraryLauncher='',libraryStatus='all',libraryFramework='all',libraryOrder='newest',librarySelected=null,libraryView='mods';
let discoveredMods=null,discoveringMods=false;
async function refreshDiscoveredMods(){discoveringMods=true;try{const r=await fetch("/api/mod-discover");const d=await r.json();if(!r.ok)throw Error(d.error);discoveredMods=d.mods}catch(e){discoveredMods=[];toast(e.message)}finally{discoveringMods=false;if(page==='mods')renderLibrary()}}
const zipPicker=document.createElement('input');zipPicker.type='file';zipPicker.accept='.zip,.exe';zipPicker.hidden=true;document.body.append(zipPicker);
zipPicker.onchange=async()=>{const f=zipPicker.files[0];if(!f)return;if(f.size>16*1024**3){toast('Mod file limit is 16 GB.');return}const isExe=/\.exe$/i.test(f.name);const name=prompt('Mod name:',detailPage?.name||f.name.replace(/\.(zip|exe)$/i,''));if(!name)return;try{const r=await fetch('/api/mod-upload?'+new URLSearchParams({name,filename:f.name,source:packageSource}),{method:'POST',headers:{'X-Hub-Token':state.token},body:f});const d=await r.json();if(!r.ok)throw Error(d.error);state=d;if(zipAdded&&!isExe){await zipAdded(d.added);return}closeModDetail(true);page='mods';librarySelected=d.added||null;render();toast(isExe?'Added EXE installer to your mod library. Click Run installer when ready.':'Added to your mod library. Review it and choose a launcher to install.')}catch(e){toast(e.message)}finally{zipPicker.value=''}};
async function removeMasterDownload(args){
 const pkg=state.packages.find(p=>p.id===args.mod);
 if(pkg?.installations?.length){toast('Remove this mod from its launchers before deleting the download.');return false}
 if(pkg&&!confirm('Remove '+pkg.name+' from the Master Mod List and delete its downloaded files from ViceHub?'))return false;
 return api('mod-master-remove',args);
}
async function downloadBrowseZip(primary,name,source){
 // Site links end in "#actuelle". That fragment is not part of the address the download window needs.
 const url=String(primary.url).split('#')[0], bridge=window.chrome?.webview;
 const args={url,name,source,browseZip:true};
 if(bridge&&/^https:\/\/gta6-mods\.fr\/.*\/(download|telechargement)\/\d+\/?$/i.test(url)){
  const id=crypto.randomUUID();
  const result=await new Promise(resolve=>{
   const receive=e=>{
    if(e.data?.type!=='hub-site-result'||e.data.request!==id)return;
    bridge.removeEventListener('message',receive);
    clearTimeout(timeout);
    resolve(e.data);
   };
   const timeout=setTimeout(()=>{bridge.removeEventListener('message',receive);resolve({code:2})},3600000);
   bridge.addEventListener('message',receive);
   bridge.postMessage({type:'hub-site-download',id,url});
  });
  if(result.code)throw Error(({1:'Download cancelled.',2:'GTA6-Mods verification timed out.',3:'Unsupported download host or file size.',4:'Download interrupted.'})[result.code]||'Could not open the download window.');
  args.stage=result.stage;
  toast('Importing '+name+'…');
 }
 return api('mod-download',args);
}
// One tap: after a mod lands in the library, turn it on for the launcher that Play uses.
async function installToPlayLauncher(id){
 const launcher=getActiveProfile(), pkg=(state.packages||[]).find(x=>x.id===id);
 if(!pkg)return;
 if(!launcher){toast('Added to your library. Add a launcher on Home, then turn it on in My mods.');return}
 if(pkg.kind==='installer'){toast('Added. This one is an installer: run it from your library.');return}
 const row=(state.modSwitches?.mods||[]).find(x=>x.id===id);
 if(!row){toast('Added. Loaders and trainers are managed on My mods.');return}
 if(row.installer)await flipSwitch('mod-own-installer',{mod:id});
 else if(row.cells[launcher.id]?.on)toast(pkg.name+' is already on for '+launcher.name+'.');
 else await flipSwitch('mod-toggle',{profile:launcher.id,mod:id,on:true});
 if(detailPage&&!modDetailOverlay.hidden)renderModPage();
}
async function downloadFromModPage(download,install){
 const page=detailPage, target=browseImportTarget();
 const known=(state.packages||[]).find(x=>x.kind!=='installer'&&normModUrl(x.source)===normModUrl(page.url));
 if(install&&known&&!target){await installToPlayLauncher(known.id);return}
 toast('Downloading '+page.name+'…');
 const ok=download.exe?await api('mod-download',{url:download.url,name:page.name,source:page.url})
  :await downloadBrowseZip(download,page.name,page.url);
 if(!ok)return;
 if(target)await target(state.added);
 else if(install)await installToPlayLauncher(state.added);
 else toast('Added '+page.name+' to your library.');
}
let zipAdded=null;
function pickZIP(source='',onAdded=null){packageSource=source;zipAdded=onAdded;zipPicker.value='';zipPicker.click()}

// Apple-style 12-spoke radial preloader + expanding hovering mod detail panel
function appleSpinnerHtml(){return `<span class="apple-spinner" aria-hidden="true">${Array.from({length:12},(_,i)=>`<i style="--i:${i}"></i>`).join('')}</span>`}
const modDetailOverlay=document.createElement('div');
modDetailOverlay.id='modDetailOverlay';
modDetailOverlay.className='mod-modal-backdrop';
modDetailOverlay.hidden=true;
modDetailOverlay.innerHTML=`<div class="mod-modal-panel" role="dialog" aria-modal="true" aria-labelledby="modModalTitle"><button type="button" class="mod-modal-close" id="closeModModal" aria-label="Close mod details" title="Close (Esc)">×</button><div class="mod-modal-scroll" id="modModalBody"></div></div>`;
document.body.append(modDetailOverlay);
const modModalPanel=modDetailOverlay.querySelector('.mod-modal-panel');
const modModalBody=modDetailOverlay.querySelector('#modModalBody');
modDetailOverlay.addEventListener('click',e=>{if(e.target===modDetailOverlay)closeModDetail()});
modDetailOverlay.querySelector('#closeModModal').onclick=()=>closeModDetail();

function clearModDetailSpinner(){
 if(detailLoaderEl){detailLoaderEl.remove();detailLoaderEl=null}
 document.querySelectorAll('.mod-tile.is-loading').forEach(el=>el.classList.remove('is-loading'));
}
function showModDetailSpinner(tile){
 clearModDetailSpinner();
 const el=document.createElement('div');
 el.setAttribute('role','status');
 el.setAttribute('aria-label','Loading mod details');
 el.innerHTML=`<div class="apple-spinner-pill">${appleSpinnerHtml()}</div>`;
 if(tile&&tile.isConnected){
  el.className='mod-card-loader';
  tile.classList.add('is-loading');
  tile.append(el);
 }else{
  el.className='mod-screen-loader';
  document.body.append(el);
 }
 detailLoaderEl=el;
}
function cancelModDetailLoad(){
 detailLoadSeq++;
 if(detailAbortCtrl){try{detailAbortCtrl.abort()}catch(e){}detailAbortCtrl=null}
 detailLoading=false;
 clearModDetailSpinner();
}
function preloadModHero(src){
 if(!src)return Promise.resolve();
 return new Promise(resolve=>{
  let settled=false;
  const done=()=>{if(settled)return;settled=true;clearTimeout(timer);resolve()};
  const timer=setTimeout(done,2500);
  const img=new Image();
  img.referrerPolicy='no-referrer';
  img.onload=()=>{if(typeof img.decode==='function')img.decode().then(done,done);else done()};
  img.onerror=done;
  img.src=src;
 });
}
function computeCardFlipTransform(tile){
 if(!tile||!tile.isConnected)return null;
 const from=tile.getBoundingClientRect();
 const to=modModalPanel.getBoundingClientRect();
 if(!from.width||!from.height||!to.width||!to.height)return null;
 if(from.bottom<0||from.top>window.innerHeight||from.right<0||from.left>window.innerWidth)return null;
 const dx=(from.left+from.width/2)-(to.left+to.width/2);
 const dy=(from.top+from.height/2)-(to.top+to.height/2);
 const sx=Math.max(0.16,Math.min(1,from.width/to.width));
 const sy=Math.max(0.16,Math.min(1,from.height/to.height));
 return `translate3d(${dx.toFixed(1)}px,${dy.toFixed(1)}px,0) scale(${sx.toFixed(4)},${sy.toFixed(4)})`;
}
function openModDetailModal(originTile){
 if(detailClosingTimer){clearTimeout(detailClosingTimer);detailClosingTimer=null}
 detailOriginTile=originTile&&originTile.isConnected?originTile:null;
 renderModPage();
 modModalBody.scrollTop=0;
 document.body.classList.add('mod-modal-open');
 modDetailOverlay.hidden=false;
 modDetailOverlay.classList.remove('open');
 modModalPanel.style.transition='none';
 modModalPanel.style.transform='none';
 modModalPanel.style.opacity='1';
 const flip=computeCardFlipTransform(detailOriginTile);
 modModalPanel.style.transform=flip||'translate3d(0,18px,0) scale(0.93)';
 modModalPanel.style.opacity=flip?'0.35':'0';
 void modModalPanel.offsetWidth;
 requestAnimationFrame(()=>{
  modDetailOverlay.classList.add('open');
  modModalPanel.style.transition='transform .34s cubic-bezier(.22,1,.36,1), opacity .24s ease';
  modModalPanel.style.transform='translate3d(0,0,0) scale(1,1)';
  modModalPanel.style.opacity='1';
 });
}
function closeModDetail(immediate=false){
 cancelModDetailLoad();
 if(detailClosingTimer){clearTimeout(detailClosingTimer);detailClosingTimer=null}
 const finish=()=>{
  modDetailOverlay.hidden=true;
  modDetailOverlay.classList.remove('open');
  modModalPanel.style.transition='';
  modModalPanel.style.transform='';
  modModalPanel.style.opacity='';
  document.body.classList.remove('mod-modal-open');
  detailPage=null;
  detailOriginTile=null;
 };
 if(immediate||modDetailOverlay.hidden){finish();return}
 const flip=computeCardFlipTransform(detailOriginTile);
 modDetailOverlay.classList.remove('open');
 modModalPanel.style.transition='transform .24s cubic-bezier(.4,0,.2,1), opacity .2s ease';
 modModalPanel.style.transform=flip||'translate3d(0,14px,0) scale(0.94)';
 modModalPanel.style.opacity='0';
 detailClosingTimer=setTimeout(()=>{detailClosingTimer=null;finish()},250);
}

let browseTargetLoadout='';
function browseTargetObj(){
 return browseTargetLoadout?(state.modLoadouts||[]).find(l=>l.id===browseTargetLoadout)||null:null;
}
function isUrlInLoadout(lo,url){
 const nu=normModUrl(url);if(!lo||!nu)return false;
 return (lo.mods||[]).some(m=>normModUrl(m.url)===nu);
}
function detectBrowseFrameworks(m){
 if(Array.isArray(m?.frameworks)&&m.frameworks.length)return m.frameworks;
 const txt=[m?.name||'',m?.version||''].join(' ');
 const out=[];
 if(/\bvice[\s_-]*hook\b/i.test(txt))out.push('vicehook');
 if(/\bVISE\b/.test(txt)||/\bvise\s+(?:loader|framework|mod|script|sdk|plugin)\b/i.test(txt))out.push('vise');
 return out;
}
function browseFwPillHtml(m,overlay=false){
 const fws=detectBrowseFrameworks(m);
 if(!fws.length)return '';
 const code=(fws.includes('vicehook')&&fws.includes('vise'))?'both':fws[0];
 const lbl=code==='both'?'ViceHook + VISE':code==='vise'?'VISE':'ViceHook';
 return `<span class="fw-pill fw-${code}${overlay?' mod-fw-badge':''}" title="Mentions ${esc(lbl)}">${esc(lbl)}</span>`;
}
function renderBrowse(){
 const result=browseResults||{items:[],categories:[],pages:[]};
 const loadouts=state.modLoadouts||[];
 if(browseTargetLoadout&&!loadouts.some(l=>l.id===browseTargetLoadout))browseTargetLoadout='';
 $('#content').innerHTML=`<div class="catalogue-toolbar"><input id="browseQuery" placeholder="Search mods by name…" value="${esc(browseQuery)}"><button id="searchMods" class="primary">Search</button><button id="allMods">All mods</button><button id="uploadMod">Import ZIP / EXE</button><button id="addGithub">Add from GitHub</button></div><div class="sectionhead" style="gap:10px;flex-wrap:wrap"><div style="display:flex;gap:10px;flex-wrap:wrap;align-items:center"><select id="modCategory" style="max-width:300px"><option value="">Browse categories</option>${(result.categories||[]).map(c=>`<option value="${esc(c.url)}">${esc(c.url.includes('/jsf/')?c.url.split('/categories/')[1].split('/')[0]+' / ':'')}${esc(c.name)}</option>`).join('')}</select><select id="modSort" aria-label="Sort mods by" style="width:auto;min-width:165px"><option value="latest">Sort: Latest updates</option><option value="rating">Sort: Best rated</option><option value="likes">Sort: Most liked</option><option value="downloads">Sort: Downloads</option></select><select id="browseAddTarget" aria-label="Target for plus button" style="width:auto;min-width:195px" title="Choose where the plus button and imports add mods"><option value="">+ Add to: Master Mod List</option>${loadouts.map(l=>`<option value="${esc(l.id)}">+ Add to: ${esc(l.name)}</option>`).join('')}</select><button id="browseNewLoadout">New loadout</button><button id="browseApply" class="primary" ${browseTargetLoadout?'':'hidden'}>Review &amp; apply</button></div><a href="https://gta6-mods.fr/en/mods/" target="_blank" rel="noopener noreferrer">Website ↗</a></div>${result.message?`<div class="notice">${esc(result.message)}</div>`:''}<div class="pagination" id="modPager"></div><div class="mod-grid">${browseLoading?'<div class="empty">Loading catalogue…</div>':''}</div><p class="small" id="modFoot"><span id="modCount"></span> · Select a mod to read its description, installation instructions and download options.</p>`;
 $('#modSort').value=modSort;
 $('#browseAddTarget').value=browseTargetLoadout;
 $('#browseNewLoadout').onclick=()=>openLoadoutBuilder();
 $('#browseApply').onclick=()=>reviewLoadout(browseTargetLoadout);
 $('#browseQuery').onkeydown=e=>{if(e.key==='Enter')searchMods()};$('#modCategory').onchange=e=>{if(e.target.value)searchMods(e.target.value)};$('#modSort').onchange=e=>{modSort=e.target.value;modHubPage=1;modFill()};$('#browseAddTarget').onchange=e=>{browseTargetLoadout=e.target.value;$('#browseApply').hidden=!browseTargetLoadout;modFill();if(detailPage&&!modDetailOverlay.hidden)renderModPage()};modFill();
 if(!browseResults&&!browseLoading)searchMods('https://gta6-mods.fr/en/mods/');
 if(detailPage&&!modDetailOverlay.hidden)renderModPage();
}
async function searchMods(url=''){cancelModDetailLoad();closeModDetail(true);browseQuery=url?'':($('#browseQuery')?.value||'');browseLoading=true;renderBrowse();try{const r=await fetch('/api/browse?'+new URLSearchParams(url?{url}:{q:browseQuery}));const d=await r.json();if(!r.ok)throw Error(d.error);browseResults=d;modFeedInit(d)}catch(e){browseResults={items:[],categories:[],pages:[],message:e.message};modFeed=null}finally{browseLoading=false;if(page==='browse')renderBrowse()}}
async function openModPage(url,originTile=null){
 cancelModDetailLoad();
 const seq=++detailLoadSeq;
 const ctrl=typeof AbortController==='function'?new AbortController():null;
 detailAbortCtrl=ctrl;
 detailLoading=true;
 showModDetailSpinner(originTile);
 let loaded=null;
 try{
  const r=await fetch('/api/mod-detail?'+new URLSearchParams({url}),ctrl?{signal:ctrl.signal}:undefined);
  const d=await r.json();
  if(!r.ok)throw Error(d.error);
  loaded=d;
 }catch(e){
  if(e&&e.name==='AbortError')return;
  loaded={url,name:'Mod page unavailable',tabs:[],downloads:[],images:[],message:e.message};
 }
 if(seq!==detailLoadSeq)return;
 if(loaded?.images?.[0])await preloadModHero(loaded.images[0]);
 if(seq!==detailLoadSeq)return;
 detailAbortCtrl=null;
 detailLoading=false;
 clearModDetailSpinner();
 detailPage=loaded;
 detailTab=loaded.tabs?.[0]?.name||'Description';
 modCommentsFor=null;
 modCommentsData=null;
 openModDetailModal(originTile);
}
// Render Markdown syntax embedded inside gta6-mods.fr HTML tabs (headings, lists, bold/italic, code, links).
function formatModInlineMd(htmlStr){
 let s=String(htmlStr||'');
 const hSlots=[],tSlots=[],cSlots=[],lSlots=[];
 s=s.replace(/<(a|code|pre)\b[^>]*>[\s\S]*?<\/\1>/gi,m=>{const i=hSlots.length;hSlots.push(m);return `\x00H${i}\x00`});
 s=s.replace(/<[^>]+>/g,m=>{const i=tSlots.length;tSlots.push(m);return `\x00T${i}\x00`});
 s=s.replace(/`([^`\n]+)`/g,(_,code)=>{const i=cSlots.length;cSlots.push('<code>'+code+'</code>');return `\x00C${i}\x00`});
 s=s.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,(_,label,url)=>{const i=lSlots.length;lSlots.push(`<a href="${url}" target="_blank" rel="noopener noreferrer">${label}</a>`);return `\x00L${i}\x00`});
 s=s.replace(/\*\*\*([^*\n]+?)\*\*\*/g,'<strong><em>$1</em></strong>');
 s=s.replace(/\*\*([^*\n]+?)\*\*/g,'<strong>$1</strong>');
 s=s.replace(/~~([^~\n]+?)~~/g,'<del>$1</del>');
 s=s.replace(/(^|[\s(>\[—–-])\*([^*\s\n](?:[^*\n]*?[^*\s\n])?)\*(?=$|[\s.,;:!?)\]<—–-])/g,'$1<em>$2</em>');
 s=s.replace(/(https?:\/\/[^\s<>"')\]]+)/g,m=>{const clean=m.replace(/[.,;:!?]+$/,'');const trail=m.slice(clean.length);const i=lSlots.length;lSlots.push(`<a href="${clean}" target="_blank" rel="noopener noreferrer">${clean}</a>`);return `\x00L${i}\x00${trail}`});
 s=s.replace(/\x00L(\d+)\x00/g,(_,i)=>lSlots[Number(i)]);
 s=s.replace(/\x00C(\d+)\x00/g,(_,i)=>cSlots[Number(i)]);
 s=s.replace(/\x00T(\d+)\x00/g,(_,i)=>tSlots[Number(i)]);
 s=s.replace(/\x00H(\d+)\x00/g,(_,i)=>hSlots[Number(i)]);
 return s;
}
function formatModMdBlockHtml(innerHtml){
 const rawLines=String(innerHtml||'').split(/<br\s*\/?>|\r?\n/i);
 const out=[];
 let i=0;
 const isUl=l=>{const t=l.trim();if(/^[-*+•]\s+/.test(t))return true;if(/^\u2013\s+/.test(t)&&!/\s\u2013$/.test(t))return true;return false};
 const stripUl=l=>l.trim().replace(/^(?:[-*+•]|\u2013)\s+/,'');
 const isOl=l=>/^\d+\.\s+/.test(l.trim());
 const isHeading=l=>/^(#{1,4})\s+(.+)$/.test(l.trim());
 const isHr=l=>/^(-{3,}|\*{3,}|_{3,})$/.test(l.trim());
 const isQuote=l=>/^(&gt;|>)\s?/.test(l.trim());
 while(i<rawLines.length){
  const line=rawLines[i],trimmed=line.trim();
  if(!trimmed||trimmed==='&nbsp;'||trimmed==='\u00a0'){i++;continue}
  if(/^```/.test(trimmed)){
   i++;const code=[];
   while(i<rawLines.length&&!/^```/.test(rawLines[i].trim())){code.push(rawLines[i]);i++}
   if(i<rawLines.length)i++;
   out.push('<pre><code>'+code.join('\n')+'</code></pre>');
   continue;
  }
  if(isHr(trimmed)){out.push('<hr>');i++;continue}
  const hm=trimmed.match(/^(#{1,4})\s+(.+)$/);
  if(hm){const lvl=Math.min(4,Math.max(2,hm[1].length));out.push(`<h${lvl}>${formatModInlineMd(hm[2].replace(/\s+#+$/,''))}</h${lvl}>`);i++;continue}
  if(isQuote(trimmed)){
   const q=[];
   while(i<rawLines.length&&isQuote(rawLines[i])){q.push(formatModInlineMd(rawLines[i].trim().replace(/^(&gt;|>)\s?/,'')));i++}
   out.push('<blockquote>'+q.join('<br>')+'</blockquote>');
   continue;
  }
  if(isUl(trimmed)){
   const items=[];
   while(i<rawLines.length&&isUl(rawLines[i])){items.push('<li>'+formatModInlineMd(stripUl(rawLines[i]))+'</li>');i++}
   out.push('<ul>'+items.join('')+'</ul>');
   continue;
  }
  if(isOl(trimmed)){
   const items=[];
   while(i<rawLines.length&&isOl(rawLines[i])){items.push('<li>'+formatModInlineMd(rawLines[i].trim().replace(/^\d+\.\s+/,''))+'</li>');i++}
   out.push('<ol>'+items.join('')+'</ol>');
   continue;
  }
  const para=[];
  while(i<rawLines.length){
   const cur=rawLines[i].trim();
   if(!cur||cur==='&nbsp;'||cur==='\u00a0'||/^```/.test(cur)||isHr(cur)||isHeading(cur)||isQuote(cur)||isUl(cur)||isOl(cur))break;
   para.push(formatModInlineMd(cur));
   i++;
  }
  if(para.length)out.push('<p>'+para.join('<br>')+'</p>');
 }
 return out.join('');
}
function formatModArticleHtml(rawHtml){
 if(!rawHtml)return '';
 const root=document.createElement('div');
 root.innerHTML=rawHtml;
 const blockSel='p,div,ul,ol,h1,h2,h3,h4,h5,h6,table,blockquote,pre,hr';
 const walk=el=>{
  for(const child of [...el.children]){
   const tag=child.tagName.toLowerCase();
   if(tag==='pre'||tag==='code')continue;
   if(tag==='p'||(tag==='div'&&!child.querySelector(blockSel))){
    const converted=formatModMdBlockHtml(child.innerHTML);
    const frag=document.createRange().createContextualFragment(converted);
    child.replaceWith(frag);
   }else if(tag==='li'||tag==='td'||tag==='th'||tag==='blockquote'){
    if(!child.querySelector(blockSel))child.innerHTML=formatModInlineMd(child.innerHTML);
    else walk(child);
   }else{
    walk(child);
   }
  }
 };
 walk(root);
 return root.innerHTML;
}
function renderModPage(){
 const d=detailPage;if(!d)return;
 const tab=(d.tabs||[]).find(t=>t.name===detailTab),ghPrimary=(d.github||[])[0],ghExisting=ghPrimary?(state.packages||[]).find(p=>p.github?.repo?.toLowerCase()===ghPrimary.repo.toLowerCase()):null;
 const tgtLo=browseTargetObj();
 const inTarget=tgtLo?isUrlInLoadout(tgtLo,d.url):(typeof masterEntryForUrl==='function'?!!masterEntryForUrl(d.url):false);
 const mlEntry=typeof masterEntryForUrl==='function'?masterEntryForUrl(d.url):null;
 const addBtnLabel=tgtLo
  ?(inTarget?`✓ In "${tgtLo.name}" — Remove`:`+ Add to "${tgtLo.name}"`)
  :(mlEntry?(mlEntry.loadoutCount?`✓ In Master List (${mlEntry.loadoutCount} loadout${mlEntry.loadoutCount===1?'':'s'})`:'✓ In Master Mod List — Remove'):'+ Add to Master Mod List');
 const mlBtn=d.url?`<button type="button" class="${inTarget?'':'primary'}" data-master-toggle="${esc(d.url)}" data-master-name="${esc(d.name||'')}" data-master-author="${esc(d.author||'')}" data-master-version="${esc(d.version||'')}" data-master-image="${esc((d.images||[])[0]||'')}" style="width:100%;margin-top:8px">${esc(addBtnLabel)}</button>`:'';
 const fwBadge=browseFwPillHtml(d,false);
 const playOn=getActiveProfile(),installLabel=tgtLo?`Download into "${tgtLo.name}"`:playOn?`Install on ${playOn.name}`:'';
 const ghBox=ghPrimary?`<div class="download-option"><strong>GitHub · <a href="${esc(ghPrimary.url)}" target="_blank" rel="noopener noreferrer">${esc(ghPrimary.repo)} ↗</a></strong>${ghExisting?`<p class="small">Already in your library (${esc(ghExisting.github.tag)})${ghExisting.latest?.available?' · Update '+esc(ghExisting.latest.tag)+' available':' · Tracking updates'}.</p><div class="actions" style="margin-top:4px"><button data-openlib="${ghExisting.id}">Manage in library →</button>${ghExisting.latest?.available?`<button class="primary" data-modupdate="${ghExisting.id}">Update</button>`:''}</div>`:`<p class="small">Gets the latest release, turns it on for your Play launcher and tracks future updates.</p><button class="primary" data-ghquick="${esc(ghPrimary.link||ghPrimary.url)}">${esc(installLabel||'Install')} from GitHub</button><button data-ghbrowse="${esc(ghPrimary.url)}">Choose version</button>`}</div>`:'';
 modModalBody.innerHTML=`<div class="mod-detail-heading"><div><div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap"><h1 id="modModalTitle">${esc(d.name)}</h1>${fwBadge}</div><p>${esc(d.author?'By '+d.author:'')}${d.published?' · Published '+esc(d.published):''}</p></div><a href="${esc(d.url)}" target="_blank" rel="noopener noreferrer">Original website ↗</a></div>${d.message?`<div class="notice">${esc(d.message)}</div>`:''}<div class="mod-detail-layout"><div>${(d.images||[]).length?`<img class="mod-hero" id="modHero" src="${esc(d.images[0])}" alt="${esc(d.name)}" referrerpolicy="no-referrer"><div class="mod-thumbs">${d.images.length>1?d.images.map(src=>`<button data-modimage="${esc(src)}"><img src="${esc(src)}" alt="View screenshot" loading="lazy"></button>`).join(''):''}</div>`:''}<div class="mod-tabs">${(d.tabs||[]).map(t=>`<button class="${t.name===detailTab?'primary':''}" data-detailtab="${esc(t.name)}">${esc(t.name)}</button>`).join('')}</div><article class="mod-article">${tab?.available?formatModArticleHtml(tab.html):'<p>This section is loaded dynamically by the website. Use Original website to read it there.</p>'}</article><section class="mod-comments" id="modComments"></section></div><aside class="mod-download-panel"><h2>Get this mod</h2><p class="small">Read Installation before choosing a download. Some mods have different packages for different launchers.</p>${mlBtn}${ghBox}${(d.downloads||[]).map((f,i)=>`<div class="download-option"><strong>${esc(f.name.replace(/\s+\d[\d,.]* downloads.*$/i,''))}</strong>${f.external?`<p class="small">The website sends this download to the author's release page.</p><a class="button-link" href="${esc(f.url)}" target="_blank" rel="noopener noreferrer">Open author downloads ↗</a>`:`${installLabel&&!f.exe?`<button data-detailinstall="${i}" class="primary">${esc(installLabel)}</button>`:''}<button data-detaildownload="${i}" ${installLabel&&!f.exe?'':'class="primary"'}>${installLabel&&!f.exe?'Download only':`Download ${f.exe?'EXE':'ZIP'} to hub`}</button>${f.page?'<p class="small">A GTA6-Mods window opens. Tick “Verify you are human” if it asks.</p>':''}<a href="${esc(f.url)}" target="_blank" rel="noopener noreferrer">Open download ↗</a>`}</div>`).join('')||'<p class="small">Open the original page for download options.</p>'}<button id="importDetailZIP" style="width:100%;margin-top:18px">Import downloaded ZIP / EXE</button><p class="small">ZIPs and EXE installers are retained in your library.</p><button data-page="mods" style="width:100%">Go to my library →</button></aside></div>`;
 loadModComments();
}
function modCompatInfo(m){return m?.compatibility||{compat:['any'],isLoader:false,loaderFramework:'',bundlesViceHook:false,reason:'Universal',manualOverride:false}}
function modCompatCode(m){const c=modCompatInfo(m).compat||['any'];if(c.includes('any'))return 'any';if(c.includes('vicehook')&&c.includes('vise'))return 'both';return c[0]||'any'}
function modCompatPill(m){const info=modCompatInfo(m),code=modCompatCode(m);const labels={vicehook:'ViceHook',vise:'VISE',both:'ViceHook + VISE',any:'Universal'};const lbl=(info.isLoader?'Loader · ':'')+(labels[code]||'Universal');return `<span class="fw-pill fw-${code}" title="${esc(info.reason||lbl)}">${esc(lbl)}</span>`}
function evalModCompat(m,profileId){
 const p=(state.profiles||[]).find(x=>x.id===profileId);if(!p)return {compatible:true,status:'ok',reason:'',fw:{framework:'none',label:'No framework'}};
 const fw=(state.frameworks||{})[profileId]||{framework:'none',label:'No framework',detail:''};
 const info=modCompatInfo(m),compat=info.compat||['any'],lf=fw.framework;
 if(lf==='conflict')return {compatible:false,status:'conflict',reason:`${p.name} has both ViceHook and VISE installed (conflict). Fix the conflict first.`,fw};
 if(info.isLoader){
  if(info.loaderFramework==='vicehook'&&lf==='vise')return {compatible:false,status:'switch_required',requiredFramework:'vicehook',reason:`Incompatible: this is the ViceHook loader, but ${p.name} uses VISE.`,fw};
  if(info.loaderFramework==='vise'&&lf==='vicehook')return {compatible:false,status:'switch_required',requiredFramework:'vise',reason:`Incompatible: this is the VISE loader, but ${p.name} uses ViceHook.`,fw};
  return {compatible:true,status:'ok',reason:`Installs ${info.loaderFramework==='vise'?'VISE':'ViceHook'} loader into ${p.name}.`,fw};
 }
 if(compat.includes('any'))return {compatible:true,status:'ok',reason:'Universal mod — compatible with any launcher setup.',fw};
 if(lf==='vicehook'){
  if(compat.includes('vicehook'))return {compatible:true,status:'ok',reason:'Compatible with ViceHook.'+(info.bundlesViceHook?' Bundled ViceHook.dll will be auto-skipped.':''),fw};
  return {compatible:false,status:'blocked',requiredFramework:'vise',reason:`Incompatible: requires VISE, but ${p.name} uses ViceHook.`,fw};
 }
 if(lf==='vise'){
  if(compat.includes('vise'))return {compatible:true,status:'ok',reason:'Compatible with VISE (auto-routed to plugins\\ / scripts\\).'+(info.bundlesViceHook?' Bundled ViceHook.dll will be auto-skipped.':''),fw};
  return {compatible:false,status:'blocked',requiredFramework:'vicehook',reason:`Incompatible: requires ViceHook, but ${p.name} uses VISE.`,fw};
 }
 const reqLabel=(compat.includes('vicehook')&&compat.includes('vise'))?'ViceHook or VISE':(compat.includes('vicehook')?'ViceHook':'VISE');
 return {compatible:true,status:'needs_framework',reason:`No mod framework detected on ${p.name} yet — install ${reqLabel} so this mod can load.`,fw};
}
function libraryConflictBanners(){
 const profiles=state.profiles||[],fws=state.frameworks||{};
 return profiles.filter(p=>fws[p.id]?.framework==='conflict').map(p=>`<div class="fw-conflict-banner"><div><strong>⚠ Framework conflict on ${esc(p.name)}</strong><div class="small" style="color:#ffd4d4;margin-top:2px">${esc(fws[p.id].detail)}</div></div><button type="button" class="danger" data-fix-conflict="${p.id}">Fix conflict (remove duplicate ViceHook.dll)</button></div>`).join('');
}
function libraryMatches(m){
 const c=modCompatInfo(m).compat||['any'];
 const fwOk=libraryFramework==='all'||(libraryFramework==='any'?c.includes('any'):(c.includes(libraryFramework)||c.includes('any')));
 return fwOk&&(!librarySearch||(m.name+' '+m.source+' '+m.files.join(' ')).toLowerCase().includes(librarySearch.toLowerCase()))&&(!libraryLauncher||m.installations.some(i=>i.profile===libraryLauncher))&&(libraryStatus==='all'||(libraryStatus==='installed'?m.installations.length>0:m.installations.length===0));
}
function installerSessionBanner(m){
 const sessions=(state.installerSessions||[]).filter(s=>s.mod===m.id);
 if(!sessions.length)return '';
 return sessions.map(s=>`<div class="row"><div><strong>${s.running?'Installer running':'Installer finished'}${s.launcher?' · '+esc(s.launcher):''}</strong><span class="small">${s.running?(s.profile?'Finish installing or updating in the installer window. When it closes, click Scan & save changes to track installed files.':'Finish in the installer window.'):(s.profile?`Installer exited (code ${s.exitCode??0}). Scan ${esc(s.launcher)}’s mods folder to record added, updated, or removed files.`:`Installer exited (code ${s.exitCode??0}).`)}</span></div><div class="actions">${s.profile?`<button class="${s.running?'':'primary'}" data-finishinstaller="${s.id}">${s.running?'Scan changes now':'Scan & save changes'}</button><button data-discardinstaller="${s.id}">${s.running?'Cancel tracking':'Discard'}</button>`:`<button data-discardinstaller="${s.id}">Dismiss</button>`}</div></div>`).join('');
}
let installerPollTimer=null;
function syncInstallerPoll(){
 const active=(state.installerSessions||[]).some(s=>s.running);
 if(active&&!installerPollTimer){
  installerPollTimer=setInterval(async()=>{
   try{
    const r=await fetch('/api/mod-installer-status');if(!r.ok)return;
    const d=await r.json();const prev=JSON.stringify(state.installerSessions||[]),next=JSON.stringify(d.sessions||[]);
    state.installerSessions=d.sessions||[];
    if(prev!==next&&page==='mods')renderLibrary();
    if(!state.installerSessions.some(s=>s.running)){clearInterval(installerPollTimer);installerPollTimer=null}
   }catch(e){}
  },2000);
 }else if(!active&&installerPollTimer){clearInterval(installerPollTimer);installerPollTimer=null}
}
function normModUrl(u){return String(u||'').trim().replace(/\/+$/,'').toLowerCase()}
function masterEntryForUrl(url){
 const nu=normModUrl(url);if(!nu)return null;
 return (state.masterModList||[]).find(x=>normModUrl(x.url)===nu)||null;
}
function masterItemKey(e){
 if(e?.mod)return 'pkg:'+e.mod;
 if(e?.url)return 'url:'+normModUrl(e.url);
 return 'name:'+String(e?.name||'').trim().toLowerCase();
}
let masterListSearch='';
function renderModLoadoutsPanel(){
 const profiles=state.profiles||[];
 const allLoadouts=state.modLoadouts||[];

 const activeProfileId=libraryLauncher||profiles[0]?.id||'';
 const loadouts=allLoadouts.map(l=>({...l,active:l.matchingProfiles?.includes(activeProfileId)}));
 const fwBadge=l=>l.framework==='vise'?'<span class="fw-pill fw-vise">VISE</span>':l.framework==='vicehook'?'<span class="fw-pill fw-vh">ViceHook</span>':l.framework==='mixed'?'<span class="fw-pill fw-conflict" title="Mixes VISE-only and ViceHook-only mods">Mixed</span>':'';
 return `<div class="lib-toolbar"><label for="loadoutCaptureProfile">Apply to / copy from</label><select id="loadoutCaptureProfile">${profiles.map(p=>`<option value="${p.id}" ${p.id===activeProfileId?'selected':''}>${esc(p.name)}</option>`).join('')}</select><button type="button" id="newLoadoutBtn" class="primary">+ New loadout</button><button type="button" id="saveCurrentLoadout">Save current mods</button><button type="button" id="saveCleanLoadout">Save clean (0-mod)</button></div>${loadouts.length?`<div class="lib-list">${loadouts.map(l=>`<article class="lib-tile"><div class="lib-tile-main"><div class="lib-tile-top"><span class="lib-tile-dot${l.active?' is-installed':''}"></span><strong>${esc(l.name)}</strong>${fwBadge(l)}${l.active?'<span class="fw-pill fw-any">Active</span>':''}${l.pendingCount?`<span class="fw-pill fw-vise" title="Queued from Browse Mods">${l.pendingCount} queued</span>`:''}${l.missingCount?`<span class="fw-pill fw-conflict">${l.missingCount} missing</span>`:''}</div><div class="lib-tile-meta"><span>${l.count?l.count+' mod'+(l.count===1?'':'s')+' · '+l.mods.slice(0,5).map(x=>esc(x.name)).join(', ')+(l.mods.length>5?'…':''):'Vanilla / Clean (0 hub mods)'}</span></div></div><div class="lib-tile-actions"><button type="button" class="${l.active?'':'primary'}" data-applyloadout="${l.id}">${l.active?'Re-apply':'Apply'}</button><button type="button" data-editloadout="${l.id}">Edit</button><button type="button" data-renameloadout="${l.id}" data-loadoutname="${esc(l.name)}">Rename</button><button type="button" data-deleteloadout="${l.id}" data-loadoutname="${esc(l.name)}">Delete</button></div></article>`).join('')}</div>`:'<div class="empty">No loadouts saved yet. Click <strong>+ New loadout</strong> or save your currently installed setup.</div>'}`;
}
function renderMasterModListPanel(){
 const all=state.masterModList||[];
 const q=masterListSearch.trim().toLowerCase();
 const list=q?all.filter(x=>(x.name+' '+(x.author||'')+' '+(x.url||'')).toLowerCase().includes(q)):all;
 return `<div class="lib-toolbar"><input id="masterListSearch" placeholder="Filter master mod list…" value="${esc(masterListSearch)}"><button type="button" id="masterBrowseBtn" class="primary">Browse mods to add ↗</button><button type="button" id="masterNewLoadoutBtn">+ Build loadout</button></div>${list.length?`<div class="lib-list">${list.map(x=>{const compat=x.compatibility?modCompatPill(x):'';const badge=x.loadoutCount?`<span class="fw-pill fw-any" title="${esc(x.loadouts.map(l=>l.name).join(', '))}">In ${x.loadoutCount} loadout${x.loadoutCount===1?'':'s'}</span>`:`<span class="fw-pill fw-vise">Queued</span>`;const dlPill=!x.downloaded&&!x.missing?'<span class="fw-pill fw-any">Not downloaded</span>':x.missing?'<span class="fw-pill fw-conflict">Missing</span>':'';return `<article class="lib-tile"><div class="lib-tile-main"><div class="lib-tile-top"><strong>${esc(x.name)}</strong>${compat}${badge}${dlPill}</div>${x.author?`<div class="lib-tile-meta"><span>by ${esc(x.author)}</span></div>`:''}</div><div class="lib-tile-actions">${x.mod?`<button type="button" data-librarymod="${esc(x.mod)}">Manage</button>`:x.url?`<button type="button" data-detail="${esc(x.url)}">View / DL</button>`:''}${x.staged&&!x.loadoutCount?`<button type="button" data-master-remove-id="${esc(x.stagedId||'')}" data-master-remove-mod="${esc(x.mod||'')}" data-master-remove-url="${esc(x.url||'')}" title="Remove from Master Mod List and delete the ViceHub download">×</button>`:''}</div></article>`}).join('')}</div>`:`<div class="empty">${all.length?'No mods match your filter.':'Your Master Mod List is empty. Mods added to any loadout appear here automatically, or click <strong>Browse mods to add</strong>.'}</div>`}`;
}

// ------------------------------------------------------------------ Loadout Builder / Editor (Drag & Drop Master Mod List)
const lbDialog=document.createElement('dialog');
lbDialog.id='loadoutBuilderDialog';
lbDialog.style.cssText='width:min(1040px,96vw);max-height:90vh;padding:22px 24px';
lbDialog.innerHTML=`<div style="display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:14px"><div><h2 id="lbTitle" style="margin:0">New Mod Loadout</h2><p class="small" style="margin:3px 0 0">Add mods from your library. Choose a launcher when you apply this loadout.</p></div><button type="button" id="lbClose" aria-label="Close loadout builder" style="padding:5px 11px;font-size:16px;line-height:1">×</button></div><div class="lb-layout"><section class="lb-col"><div class="lb-fields"><div style="flex:1;min-width:160px"><label for="lbName" style="margin:0 0 4px">Loadout name</label><input id="lbName" maxlength="80" placeholder="e.g. Story Enhanced, Clean RP"></div></div><div class="lb-quickbar"><span id="lbCount" class="small" style="font-weight:600">0 mods</span><div style="display:flex;gap:6px"><button type="button" id="lbFillInstalled">Copy installed</button><button type="button" id="lbClearAll">Clear (Vanilla)</button></div></div><div id="lbDropZone" class="lb-dropzone" aria-label="Loadout mods drop zone"></div><div class="actions" style="margin-top:12px;justify-content:flex-end"><button type="button" id="lbCancel">Cancel</button><button type="button" id="lbSave" class="primary">Save loadout</button></div></section><section class="lb-col"><div class="lb-tabs"><button type="button" class="lb-tab active" data-lbtab="master">Master Mod List</button><button type="button" class="lb-tab" data-lbtab="library">All Library Mods</button><button type="button" id="lbBrowseMods" style="margin-left:auto;padding:5px 10px;font-size:12px">Browse mods ↗</button></div><input id="lbSourceSearch" placeholder="Search mods to drag or add…" style="margin:8px 0"><div id="lbSourceList" class="lb-sourcelist"></div></section></div>`;
document.body.append(lbDialog);
let lbState={id:'',name:'',framework:'',mods:[],tab:'library',search:''};
let lbDragItem=null;
function openLoadoutBuilder(existingLoadoutId=''){
 const lo=existingLoadoutId?(state.modLoadouts||[]).find(x=>x.id===existingLoadoutId):null;
 lbState={
  id:lo?.id||'',
  name:lo?.name||'',
  framework:lo?.framework||'',
  mods:lo?(lo.mods||[]).map(e=>({mod:e.mod||'',name:e.name||'Mod',url:e.url||'',author:e.author||'',image:e.image||'',mode:e.mode||'mods',prefix:e.prefix||'',pendingDownload:!!e.pendingDownload,missing:!!e.missing})):[],
  tab:'library',
  search:'',
 };
 $('#lbTitle').textContent=lo?'Edit Loadout · '+lo.name:'New Mod Loadout';
 $('#lbName').value=lbState.name;
 $('#lbSourceSearch').value='';
 lbDialog.querySelectorAll('.lb-tab').forEach(t=>t.classList.toggle('active',t.dataset.lbtab===lbState.tab));
 renderLoadoutBuilder();
 if(!lbDialog.open)lbDialog.showModal();
}
function lbHasMod(item){
 const k=masterItemKey(item);
 return lbState.mods.some(x=>masterItemKey(x)===k);
}
function lbAddMod(item){
 if(!item||lbHasMod(item))return;
 const pkg=item.mod?(state.packages||[]).find(p=>p.id===item.mod):null;
 lbState.mods.push({
  mod:item.mod||'',
  name:pkg?.name||item.name||'Mod',
  url:item.url||pkg?.source||'',
  author:item.author||'',
  image:item.image||'',
  mode:'mods',
  prefix:'',
  pendingDownload:!item.mod&&!pkg,
  missing:false,
 });
 renderLoadoutBuilder();
}
function lbRemoveMod(idx){
 lbState.mods.splice(idx,1);
 renderLoadoutBuilder();
}
function renderLoadoutBuilder(){
 const zone=$('#lbDropZone'),srcBox=$('#lbSourceList');if(!zone||!srcBox)return;
 const pkgsById=Object.fromEntries((state.packages||[]).map(p=>[p.id,p]));
 const hasViseOnly=lbState.mods.some(m=>{const c=m.mod&&pkgsById[m.mod]?modCompatCode(pkgsById[m.mod]):'';return c==='vise'});
 const hasVhOnly=lbState.mods.some(m=>{const c=m.mod&&pkgsById[m.mod]?modCompatCode(pkgsById[m.mod]):'';return c==='vicehook'});
 const mixedFw=hasViseOnly&&hasVhOnly;
 const fwHint=lbState.mods.length?(mixedFw?' · <span class="fw-pill fw-conflict" title="Mixes VISE-only and ViceHook-only mods">Mixed framework</span>':hasVhOnly?' · <span class="fw-pill fw-vicehook">ViceHook</span>':' · <span class="fw-pill fw-vise" title="VISE runs both VISE and ViceHook (.asi) mods via its built-in bridge">VISE (all mods)</span>'):'';
 $('#lbCount').innerHTML=`${lbState.mods.length} mod${lbState.mods.length===1?'':'s'} in loadout${fwHint}`;
 if(lbState.mods.length){
  zone.innerHTML=lbState.mods.map((m,idx)=>{
   const pkg=m.mod?pkgsById[m.mod]:null;
   const compat=pkg?modCompatPill(pkg):'';
   const code=pkg?modCompatCode(pkg):'';
   const warn=(mixedFw&&(code==='vise'||code==='vicehook'))?`<span class="fw-pill fw-conflict" title="This loadout mixes strictly VISE-only and ViceHook-only mods — split into separate loadouts so ViceHub can auto-swap frameworks cleanly.">Mixed framework</span>`:'';
   const status=m.pendingDownload?'<span class="fw-pill fw-vise" title="Not downloaded yet — download from Browse Mods to install">Queued</span>':m.missing?'<span class="fw-pill fw-conflict">Missing</span>':'';
   return `<div class="lb-item"><div class="lb-item-main"><strong>${esc(m.name)}</strong><div style="display:flex;gap:5px;flex-wrap:wrap;margin-top:2px">${compat}${warn}${status}</div></div><div class="lb-item-acts">${m.pendingDownload&&m.url?`<button type="button" data-lb-openurl="${esc(m.url)}" style="padding:3px 8px;font-size:11.5px">View</button>`:''}<button type="button" data-lb-remove="${idx}" title="Remove from loadout" aria-label="Remove ${esc(m.name)}">×</button></div></div>`;
  }).join('');
 }else{
  zone.innerHTML=`<div class="lb-empty"><strong>Vanilla / Empty loadout</strong><span>Drag mods here from the right panel, or click <strong>+</strong> on any mod to add it.</span></div>`;
 }
 const q=lbState.search.trim().toLowerCase();
 let pool=[];
 if(lbState.tab==='master'){
  pool=(state.masterModList||[]).map(x=>({...x}));
 }else{
  pool=(state.packages||[]).filter(p=>p.kind!=='installer').map(p=>({
   key:'pkg:'+p.id,mod:p.id,name:p.name,url:p.source||'',downloaded:true,compatibility:p.compatibility,
   loadoutCount:(state.modLoadouts||[]).filter(l=>(l.mods||[]).some(m=>m.mod===p.id)).length,
  }));
 }
 if(q)pool=pool.filter(x=>(x.name+' '+(x.author||'')+' '+(x.url||'')).toLowerCase().includes(q));
 if(pool.length){
  srcBox.innerHTML=pool.map((x,idx)=>{
   const added=lbHasMod(x);
   const pkg=x.mod?pkgsById[x.mod]:null;
   const compat=pkg?modCompatPill(pkg):'';
   const loBadge=x.loadoutCount?`<span class="fw-pill fw-any">In ${x.loadoutCount}</span>`:(lbState.tab==='master'?'<span class="fw-pill fw-vise">Queued</span>':'');
   const dlBadge=!x.downloaded&&lbState.tab==='master'?'<span class="fw-pill fw-any">Not downloaded</span>':'';
   return `<div class="lb-src-item${added?' is-added':''}" draggable="${added?'false':'true'}" data-lb-srcidx="${idx}"><span class="lb-grip" title="Drag into loadout">⋮⋮</span><div class="lb-item-main"><strong>${esc(x.name)}</strong><div style="display:flex;gap:5px;flex-wrap:wrap;margin-top:2px">${loBadge}${compat}${dlBadge}</div></div><div class="lb-item-acts">${added?'<span class="small" style="color:var(--accent);font-weight:600">Added</span>':`<button type="button" class="primary" data-lb-addidx="${idx}" title="Add to loadout" style="padding:4px 9px;font-size:12px">+</button>`}${lbState.tab==='master'&&x.staged&&!x.loadoutCount?`<button type="button" data-master-remove-id="${esc(x.stagedId||'')}" data-master-remove-mod="${esc(x.mod||'')}" data-master-remove-url="${esc(x.url||'')}" title="Remove from Master Mod List and delete the ViceHub download" style="padding:4px 8px;font-size:12px">×</button>`:''}</div></div>`;
  }).join('');
  srcBox.querySelectorAll('.lb-src-item').forEach(el=>{
   const item=pool[Number(el.dataset.lbSrcidx)];
   el.ondragstart=e=>{
    lbDragItem=item;
    el.classList.add('is-dragging');
    try{e.dataTransfer.effectAllowed='copy';e.dataTransfer.setData('text/plain',item.name)}catch{}
   };
   el.ondragend=()=>{el.classList.remove('is-dragging');zone.classList.remove('is-dragover');lbDragItem=null};
   const addBtn=el.querySelector('[data-lb-addidx]');
   if(addBtn)addBtn.onclick=()=>lbAddMod(item);
  });
 }else{
  srcBox.innerHTML=`<div class="lb-empty"><span>${lbState.tab==='master'?'No mods in Master Mod List yet. Add mods to a loadout or click <strong>Browse mods ↗</strong> to queue new ones.':'No matching library mods found.'}</span></div>`;
 }
}
$('#lbClose').onclick=()=>lbDialog.close();
$('#lbCancel').onclick=()=>lbDialog.close();
$('#lbName').oninput=e=>{lbState.name=e.target.value};
$('#lbSourceSearch').oninput=e=>{lbState.search=e.target.value;renderLoadoutBuilder()};
$('#lbBrowseMods').textContent='Save & browse mods';
$('#lbBrowseMods').onclick=()=>saveBuilder(true);
$('#lbClearAll').onclick=()=>{lbState.mods=[];renderLoadoutBuilder()};
$('#lbFillInstalled').onclick=()=>{
 const pid=$('#loadoutCaptureProfile')?.value||libraryLauncher;
 if(!pid){toast('Select a launcher in Loadouts to copy installed mods.');return}
 const inst=(state.packages||[]).filter(p=>p.kind!=='installer'&&(p.installations||[]).some(i=>i.profile===pid));
 lbState.mods=inst.map(p=>({mod:p.id,name:p.name,url:p.source||'',mode:'mods',prefix:'',pendingDownload:false,missing:false}));
 renderLoadoutBuilder();
 toast(`Copied ${inst.length} installed mod${inst.length===1?'':'s'} into loadout.`);
};
lbDialog.querySelectorAll('.lb-tab').forEach(btn=>{
 btn.onclick=()=>{
  lbState.tab=btn.dataset.lbtab;
  lbDialog.querySelectorAll('.lb-tab').forEach(t=>t.classList.toggle('active',t===btn));
  renderLoadoutBuilder();
 };
});
const lbZone=$('#lbDropZone');
lbZone.addEventListener('dragover',e=>{if(!lbDragItem)return;e.preventDefault();try{e.dataTransfer.dropEffect='copy'}catch{};lbZone.classList.add('is-dragover')});
lbZone.addEventListener('dragleave',e=>{if(!lbZone.contains(e.relatedTarget))lbZone.classList.remove('is-dragover')});
lbZone.addEventListener('drop',e=>{e.preventDefault();lbZone.classList.remove('is-dragover');if(lbDragItem){lbAddMod(lbDragItem);lbDragItem=null}});
lbZone.addEventListener('click',e=>{
 const rm=e.target.closest('[data-lb-remove]');if(rm){lbRemoveMod(Number(rm.dataset.lbRemove));return}
 const vw=e.target.closest('[data-lb-openurl]');if(vw)saveBuilder(true).then(ok=>{if(ok)openModPage(vw.dataset.lbOpenurl)})
});
$('#lbSave').onclick=()=>saveBuilder(false);
async function saveBuilder(browse){
 const name=$('#lbName').value.trim();
 if(!name){toast('Give the loadout a name.');$('#lbName').focus();return}
 const existing=(state.modLoadouts||[]).find(l=>l.name.trim().toLowerCase()===name.toLowerCase());
 const payload={name,mods:lbState.mods,framework:lbState.framework};
 if(lbState.id)payload.id=lbState.id;
 if(await api('mod-loadout-save',payload)){
  toast((lbState.id||existing?'Updated':'Created')+' loadout "'+name+'".');
  lbDialog.close();
  if(browse||page==='browse'){
   browseTargetLoadout=state.savedLoadoutId;
   page='browse';render();
  }
  return true;
 }
}

function renderFileConflictsPanel(){
 const all=state.modConflicts||[];
 const list=libraryLauncher?all.filter(c=>c.profile===libraryLauncher):all;
 if(!list.length)return '';
 const activeCount=list.filter(c=>c.severity==='active').length;
 return `<details class="card" style="padding:16px 18px;margin:14px 0;${activeCount?'border-color:rgba(255,107,107,.5)':''}" ${activeCount?'open':''}><summary style="display:flex;align-items:center;justify-content:space-between;gap:12px;cursor:pointer;list-style:none"><span><strong>File-Level Conflict Inspector</strong> <span class="small" style="margin-left:8px">${list.length} overlapping file${list.length===1?'':'s'}${activeCount?` · <span style="color:#ff9e9e">${activeCount} active</span>`:''}</span></span></summary><p class="small" style="margin:8px 0 12px">When two mods ship the same file, pick which installed mod should own it on disk. Losing mods are marked overridden so removing them will not clobber the winner.</p>${list.map(c=>`<div class="row" style="align-items:flex-start"><div style="min-width:0;flex:1"><div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap"><strong>${esc(c.relative)}</strong><span class="small">${esc(c.launcher)}</span><span class="fw-pill ${c.severity==='active'?'fw-conflict':c.severity==='warning'?'fw-vise':'fw-any'}">${c.severity==='active'?'Active override':c.severity==='warning'?'1 installed':'Potential'}</span></div><span class="small">Owner: ${c.owner?`<strong>${esc(c.owner.name)}</strong>`:'Not installed yet'} · Claimants: ${c.claimants.map(x=>esc(x.name)+(x.isOwner?' ★':x.installed?' (installed)':' (stored)')).join(', ')}</span></div><div class="actions" style="flex-wrap:wrap;justify-content:flex-end">${c.claimants.filter(x=>x.installed&&!x.isOwner).map(x=>`<button type="button" class="primary" data-resolveconflict="${esc(c.target)}" data-conflictprofile="${c.profile}" data-conflictwinner="${x.mod}">Use ${esc(x.name)}</button>`).join('')||'<span class="small">Owner active</span>'}</div></div>`).join('')}</details>`;
}

let modConfigsCache={mod:null,items:null,loading:false};
async function loadModConfigs(modId){
 modConfigsCache={mod:modId,items:null,loading:true};
 try{
  const r=await fetch('/api/mod-configs?'+new URLSearchParams({mod:modId}));
  const d=await r.json();
  if(!r.ok)throw Error(d.error);
  if(modConfigsCache.mod===modId)modConfigsCache={mod:modId,items:d.configs||[],loading:false};
 }catch(e){
  if(modConfigsCache.mod===modId)modConfigsCache={mod:modId,items:[],loading:false,error:e.message};
 }
 if(page==='mods'&&librarySelected===modId)renderModConfigsBox(modId);
}
function renderModConfigsBox(modId){
 const box=$('#modConfigsBox');if(!box)return;
 if(modConfigsCache.mod!==modId||modConfigsCache.loading){box.innerHTML='<p class="small">Scanning mod config files…</p>';return}
 const items=modConfigsCache.items||[];
 if(!items.length){box.innerHTML='<p class="small">No editable config files (.ini, .toml, .json, .xml, .cfg) found in this mod’s current installations.</p>';return}
 box.innerHTML=items.map(c=>`<div class="row"><div><div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap"><strong>${esc(c.relative)}</strong><span class="small">${esc(c.launcher)}</span>${c.modified?'<span class="fw-pill fw-vise">Modified</span>':''}${!c.tracked?'<span class="fw-pill fw-any" title="Generated at runtime in the mod folder">Runtime</span>':''}</div><span class="small">${esc(c.path)}</span></div><div class="actions"><button type="button" class="primary" data-editmodcfg="${esc(c.relative)}" data-cfgmod="${c.mod}" data-cfgprofile="${c.profile}">Edit config</button>${c.canReset&&c.modified?`<button type="button" data-resetmodcfg="${esc(c.relative)}" data-cfgmod="${c.mod}" data-cfgprofile="${c.profile}">Reset default</button>`:''}</div></div>`).join('');
}

const modCfgDialog=document.createElement('dialog');
modCfgDialog.id='modCfgEditor';
modCfgDialog.style.width='820px';
modCfgDialog.innerHTML=`<div style="display:flex;align-items:center;justify-content:space-between;gap:12px"><h2 id="modCfgTitle" style="margin:0">Edit Mod Config</h2><span id="modCfgStatus" class="small"></span></div><p id="modCfgPath" class="small" style="margin:6px 0 12px;overflow-wrap:anywhere"></p><textarea id="modCfgText" spellcheck="false" style="width:100%;min-height:380px;font:13px/1.55 Consolas,monospace;background:#0d1216;color:var(--text);border:1px solid var(--line);border-radius:8px;padding:12px;resize:vertical"></textarea><div class="actions" style="margin-top:14px"><button type="button" id="modCfgSave" class="primary">Save config</button><button type="button" id="modCfgReset" style="display:none">Reset to package default</button><button type="button" id="modCfgClose">Close</button></div>`;
document.body.append(modCfgDialog);
let activeModCfg=null;
async function openModConfigEditor(modId,profileId,relative){
 try{
  const r=await fetch('/api/mod-config-read?'+new URLSearchParams({mod:modId,profile:profileId,relative}));
  const d=await r.json();if(!r.ok)throw Error(d.error);
  activeModCfg=d;
  $('#modCfgTitle').textContent=d.relative+' · '+d.launcher;
  $('#modCfgPath').textContent=d.path;
  $('#modCfgText').value=d.content;
  $('#modCfgStatus').textContent=d.modified?'Modified from default':'Matches default';
  $('#modCfgReset').style.display=d.canReset?'':'none';
  modCfgDialog.showModal();
 }catch(e){toast(e.message)}
}
$('#modCfgText').oninput=()=>{if(activeModCfg)$('#modCfgStatus').textContent='Unsaved changes'};
$('#modCfgSave').onclick=async()=>{
 if(!activeModCfg)return;
 const ok=await api('mod-config-save',{mod:activeModCfg.mod,profile:activeModCfg.profile,relative:activeModCfg.relative,content:$('#modCfgText').value,revision:activeModCfg.revision});
 if(ok&&state.configResult){
  activeModCfg=state.configResult;
  $('#modCfgText').value=activeModCfg.content;
  $('#modCfgStatus').textContent='Saved';
  toast('Saved '+activeModCfg.relative);
  loadModConfigs(activeModCfg.mod);
 }
};
$('#modCfgReset').onclick=async()=>{
 if(!activeModCfg)return;
 if(!confirm('Reset '+activeModCfg.relative+' back to the original file from the mod package? Your current copy will be backed up first.'))return;
 const ok=await api('mod-config-reset',{mod:activeModCfg.mod,profile:activeModCfg.profile,relative:activeModCfg.relative});
 if(ok&&state.configResult){
  activeModCfg=state.configResult;
  $('#modCfgText').value=activeModCfg.content;
  $('#modCfgStatus').textContent='Reset to default';
  toast('Reset '+activeModCfg.relative+' to default.');
  loadModConfigs(activeModCfg.mod);
 }
};
$('#modCfgClose').onclick=()=>modCfgDialog.close();

function renderLibrary(){
 const all=state.packages||[],m=all.find(p=>p.id===librarySelected);syncInstallerPoll();if(m){renderLibraryDetail(m);return}
 let items=all.filter(libraryMatches);items.sort(libraryOrder==='name'?(a,b)=>a.name.localeCompare(b.name):(a,b)=>b.created.localeCompare(a.created));
 const instCnt=all.filter(x=>x.installations.length).length;
 const loCnt=(state.modLoadouts||[]).length;
 const mlCnt=(state.masterModList||[]).length;
 const totalMb=(all.reduce((s,x)=>s+x.bytes,0)/1048576).toFixed(1);
 const headerHtml=`<div class="lib-head"><div class="lib-head-left"><h1>Mod Library</h1><span class="small">${all.length} stored · ${instCnt} installed · ${loCnt} loadout${loCnt===1?'':'s'} · ${totalMb} MB</span></div><div class="lib-head-actions"><button type="button" id="newLoadoutBtn" class="primary">+ New loadout</button><button type="button" id="uploadMod">+ Import ZIP / EXE</button><button type="button" id="addGithub">+ GitHub / GTAHub</button><button type="button" data-page="browse">Browse mods ↗</button></div></div>`;
 const tabsHtml=`<div class="lib-tabs"><button type="button" class="lib-tab${libraryView==='mods'?' active':''}" data-libview="mods">Mods (${all.length})</button><button type="button" class="lib-tab${libraryView==='loadouts'?' active':''}" data-libview="loadouts">Loadouts (${loCnt})</button><button type="button" class="lib-tab${libraryView==='master'?' active':''}" data-libview="master">Master List (${mlCnt})</button><div class="lib-tab-util"><button type="button" id="scanExistingMods" title="Scan launcher folders for untracked mods">Refresh</button><button type="button" id="openModsFolder" title="Open hub mods folder">Mods folder ↗</button></div></div>`;
 let bodyHtml='';
 if(libraryView==='loadouts'){
  bodyHtml=renderModLoadoutsPanel();
 }else if(libraryView==='master'){
  bodyHtml=renderMasterModListPanel();
 }else{
  const tilesHtml=items.length?`<div class="lib-list">${items.map(x=>{const isExe=x.kind==='installer';const installed=x.installations.length>0;const chips=installed?`<span class="lib-tile-launchers">${x.installations.map(i=>`<span class="lib-chip">${esc(i.launcher)}</span>`).join('')}</span>`:'';return `<article class="lib-tile"><div class="lib-tile-main"><div class="lib-tile-top"><span class="lib-tile-dot${installed?' is-installed':''}" title="${installed?'Installed':'Stored in hub'}"></span><button type="button" class="lib-tile-title" data-librarymod="${x.id}">${esc(x.name)}</button>${modCompatPill(x)}${isExe?'<span class="lib-chip">EXE</span>':''}${ghBadge(x)}${x.pendingRun?'<span class="fw-pill fw-vise">Run update</span>':''}</div><div class="lib-tile-meta"><span>${isExe?esc(x.installer||x.files[0]||'installer.exe'):x.files.length+' files'} · ${(x.bytes/1048576).toFixed(1)} MB</span>${chips}</div></div><div class="lib-tile-actions">${ghCardUpdateBtn(x)}${isExe?`<button type="button" data-runinstaller="${x.id}" ${x.latest?.available?'':'class="primary"'}>Run</button>`:`<button type="button" data-installmod="${x.id}" ${x.latest?.available?'':'class="primary"'}>Install</button>`}<button type="button" data-librarymod="${x.id}">Manage →</button></div></article>`}).join('')}</div>`:`<div class="empty">${all.length?'No mods match these filters.':'Your mod library is ready.<br>Browse mods or import a ZIP / EXE to begin.'}</div>`;
  const untrackedHtml=(discoveredMods&&discoveredMods.length)?`<details class="card" style="padding:14px 16px;margin-top:14px"><summary style="cursor:pointer"><strong>Untracked mods found in launchers</strong> <span class="small">(${discoveredMods.length})</span></summary><div class="lib-list" style="margin-top:10px">${discoveredMods.map(x=>`<article class="lib-tile"><div class="lib-tile-main"><div class="lib-tile-top"><strong>${esc(x.name)}</strong><span class="lib-chip">${esc(x.launcher)}</span></div><div class="lib-tile-meta"><span>${esc(x.file)}${x.version?' · '+esc(x.version):''}${x.repo?' · '+esc(x.repo):''}</span></div></div><div class="lib-tile-actions"><button type="button" class="primary" data-adoptfile="${esc(x.file)}" data-profile="${x.profile}">Track</button></div></article>`).join('')}</div></details>`:'';
  bodyHtml=`${renderFileConflictsPanel()}<div class="lib-toolbar"><input id="librarySearch" placeholder="Search mods…" value="${esc(librarySearch)}"><select id="libraryLauncher"><option value="">All launchers</option>${state.profiles.map(p=>`<option value="${p.id}" ${p.id===libraryLauncher?'selected':''}>${esc(p.name)}</option>`).join('')}</select><select id="libraryFramework"><option value="all">All frameworks</option><option value="vicehook">ViceHook</option><option value="vise">VISE</option><option value="any">Universal</option></select><select id="libraryStatus"><option value="all">All status</option><option value="installed">Installed</option><option value="stored">Stored only</option></select><select id="libraryOrder"><option value="newest">Newest</option><option value="name">Name A–Z</option></select></div>${ghLibraryBar()}${tilesHtml}${untrackedHtml}`;
 }
 $('#content').innerHTML=`${headerHtml}${libraryConflictBanners()}${tabsHtml}${bodyHtml}`;
 if(discoveredMods===null&&!discoveringMods)refreshDiscoveredMods();ghAutoCheck();
 if($('#libraryStatus'))$('#libraryStatus').value=libraryStatus;
 if($('#libraryFramework'))$('#libraryFramework').value=libraryFramework;
 if($('#libraryOrder'))$('#libraryOrder').value=libraryOrder;
 if($('#librarySearch'))$('#librarySearch').oninput=e=>{const cursor=e.target.selectionStart;librarySearch=e.target.value;renderLibrary();const el=$('#librarySearch');if(el){el.focus();el.setSelectionRange(cursor,cursor)}};
 if($('#masterListSearch'))$('#masterListSearch').oninput=e=>{const cursor=e.target.selectionStart;masterListSearch=e.target.value;renderLibrary();const el=$('#masterListSearch');if(el){el.focus();el.setSelectionRange(cursor,cursor)}};
 for(const [id,set]of [['loadoutCaptureProfile',v=>libraryLauncher=v],['libraryLauncher',v=>libraryLauncher=v],['libraryFramework',v=>libraryFramework=v],['libraryStatus',v=>libraryStatus=v],['libraryOrder',v=>libraryOrder=v]]){const el=$('#'+id);if(el)el.onchange=e=>{set(e.target.value);renderLibrary()}}
}
function renderLibraryDetail(m){
 const isExe=m.kind==='installer',comp=modCompatInfo(m),curOverride=comp.manualOverride?modCompatCode(m):'auto';
 $('#content').innerHTML=`<button id="backLibrary">← Back to library</button><div class="mod-detail-heading"><div><div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap"><h1>${esc(m.name)}</h1>${modCompatPill(m)}</div><p>${isExe?'EXE installer · '+esc(m.installer||m.files[0]||'installer.exe'):m.files.length+' files'} · ${(m.bytes/1048576).toFixed(1)} MB · Added ${esc(m.created)}</p></div><div style="display:flex;gap:8px;flex-wrap:wrap"><button data-sharemod="${m.id}">Show ${isExe?'EXE':'ZIP'} in folder ↗</button>${isExe?`<button data-runinstaller="${m.id}" class="primary">Run installer</button>`:`<button data-installmod="${m.id}" class="primary">Install into launcher</button>`}</div></div>${m.source.startsWith('https://gta6-mods.fr/')?`<button data-detail="${esc(m.source)}">View source mod page →</button>`:''}${isExe&&m.pendingRun?'<div class="notice">A newer version of this installer was downloaded. Click Run installer to apply the update to your launchers.</div>':''}${isExe?installerSessionBanner(m):''}${ghDetail(m)}<div class="row" style="margin-top:16px"><div><strong>Framework compatibility</strong><span class="small">${esc(comp.reason||'Universal')}</span></div><div class="actions"><select id="modCompatOverride" data-compatmod="${m.id}" style="width:auto;min-width:170px" aria-label="Override framework compatibility"><option value="auto">Auto-detect</option><option value="vicehook">ViceHook only</option><option value="vise">VISE only</option><option value="both">ViceHook + VISE</option><option value="any">Universal</option></select></div></div><div class="sectionhead"><h2>Launcher installations</h2></div>${state.profiles.map(p=>{const ins=m.installations.find(i=>i.profile===p.id),fwPill=typeof frameworkPillHtml==='function'?frameworkPillHtml(p.id,true):'',chk=evalModCompat(m,p.id);if(isExe){return `<div class="row"><div><div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap"><strong>${esc(p.name)}</strong>${fwPill}</div><span class="small">${ins?'Installed via EXE · '+ins.files.length+' tracked file'+(ins.files.length===1?'':'s'):'Not tracked yet'}</span></div><div class="actions"><button data-runinstaller="${m.id}" data-targetprofile="${p.id}">${ins?'Run installer / update':'Run installer here'}</button>${ins?`<button data-untrackmod="${m.id}" data-profile="${p.id}" title="Stop tracking without deleting files">Untrack</button><button data-removemod="${m.id}" data-profile="${p.id}">Remove files</button>`:''}</div></div>`}let actionHtml='';if(ins){actionHtml=`<button data-removemod="${m.id}" data-profile="${p.id}">Remove from launcher</button>`}else if(!chk.compatible){if(chk.status==='conflict')actionHtml=`<button class="danger" data-fix-conflict="${p.id}">Fix conflict</button>`;else if(chk.status==='switch_required')actionHtml=`<button data-switch-fw="${p.id}" data-switch-target="${esc(chk.requiredFramework)}">Switch to ${chk.requiredFramework==='vise'?'VISE':'ViceHook'}</button>`;else actionHtml=`<button disabled title="${esc(chk.reason)}">Incompatible</button>`}else{actionHtml=`<button data-installmod="${m.id}" data-targetprofile="${p.id}">Install here</button>`}const subText=ins?('Installed · '+ins.files.length+' tracked files'):(!chk.compatible?`<span style="color:#ffaaaa">${esc(chk.reason)}</span>`:(chk.status==='needs_framework'?esc(chk.reason):'Not installed'));return `<div class="row"><div><div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap"><strong>${esc(p.name)}</strong>${fwPill}</div><span class="small">${subText}</span></div><div class="actions">${actionHtml}</div></div>`}).join('')}<div class="sectionhead" style="margin-top:24px"><h2>Mod config files</h2></div><div id="modConfigsBox"></div><details class="card" style="padding:20px;margin:24px 0"><summary>${isExe?'Installer details':'Package contents · '+m.files.length+' files'}</summary><div class="file-list">${isExe?`<div>Executable: ${esc(m.installer||m.files[0]||'')}</div>${m.sha256?`<div>SHA-256: ${esc(m.sha256)}</div>`:''}${m.installations.map(i=>`<div style="margin-top:8px"><strong>${esc(i.launcher)}</strong> (${i.files.length} tracked)</div>`+i.files.map(f=>`<div>  ${esc(f.relative)}</div>`).join('')).join('')}`:m.files.map(f=>`<div>${esc(f)}</div>`).join('')}</div></details><div class="row"><div><strong>Delete retained hub copy</strong><span class="small">${m.installations.length?'Remove or untrack all launcher installations first.':'Permanently removes the retained package from the hub.'}</span></div><button data-deletemod="${m.id}" ${m.installations.length?'disabled':''}>Delete from hub</button></div>`;
 const ov=$('#modCompatOverride');if(ov){ov.value=curOverride;ov.onchange=async()=>{await api('mod-set-compat',{mod:m.id,compat:ov.value})}}
 if(modConfigsCache.mod===m.id&&!modConfigsCache.loading)renderModConfigsBox(m.id);
 else loadModConfigs(m.id);
}

const modDialog=document.createElement('dialog');modDialog.id='modInstaller';modDialog.style.width='800px';modDialog.innerHTML=`<h2 id="installTitle">Install mod</h2><p>Close the game and launcher first. Match the ZIP layout to the mod author's instructions.</p><label>Launcher</label><select id="installProfile"></select><div id="installCompatNote" style="margin-top:10px"></div><div id="installDepsBox" style="margin-top:8px"></div><label>Destination</label><select id="installMode"><option value="mods">Configured mod folder · bare ASI/DLL files and mod folders</option><option value="root">Launcher installation folder · ZIP already contains mods/ or bin/</option></select><label>ZIP subfolder to install · optional</label><input id="installPrefix" placeholder="e.g. Kerosene-larp, or mods"><label style="display:flex;align-items:center;gap:8px;margin-top:10px;cursor:pointer"><input type="checkbox" id="installAllowOverrides" style="width:auto"><span>Allow overwriting files owned by other hub mods (manage winner in Conflict Inspector)</span></label><p id="archiveHint" class="small"></p><div class="actions"><button id="previewInstall">Preview files</button><button id="confirmInstall" class="primary" disabled>Install these files</button><button id="cancelInstall">Cancel</button></div><div id="installPreview" style="max-height:38vh;overflow:auto;margin-top:18px"></div>`;document.body.append(modDialog);
let installMod='',planned=false,depsReqSeq=0;
function installArgs(){return {mod:installMod,profile:$('#installProfile').value,mode:$('#installMode').value,prefix:$('#installPrefix').value.trim(),allowOverrides:$('#installAllowOverrides')?.checked?1:0}}
function renderInstallDeps(d){
 const box=$('#installDepsBox');if(!box)return;
 if(!d||(!d.missing?.length&&!d.satisfied?.length)){box.innerHTML='';return}
 if(!d.missing?.length){
  box.innerHTML=`<div class="small" style="color:var(--accent)">✓ Prerequisites satisfied: ${d.satisfied.map(s=>esc(s.name)).join(', ')}</div>`;
  return;
 }
 box.innerHTML=`<div class="fw-conflict-banner" style="margin:0;flex-direction:column;align-items:stretch;gap:8px;background:rgba(255,190,118,.1);border-color:rgba(255,190,118,.45)"><strong style="color:#ffbe76">⚠ Missing prerequisites detected</strong>${d.missing.map(dep=>`<div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;padding:6px 0;border-top:1px solid rgba(255,255,255,.08)"><div><strong>${esc(dep.name)}</strong><div class="small">${esc(dep.reason)}</div></div><div class="actions" style="margin:0">${dep.libraryId?`<button type="button" class="primary" data-install-dep="${esc(dep.id)}" data-dep-pkg="${esc(dep.libraryId)}">Install from Library</button>`:(dep.githubRepo?`<button type="button" class="primary" data-install-dep="${esc(dep.id)}">Install from GitHub</button>`:'')}${dep.url?`<a href="${esc(dep.url)}" target="_blank" rel="noopener"><button type="button">GitHub ↗</button></a>`:''}</div></div>`).join('')}</div>`;
}
async function refreshInstallDeps(){
 const pid=$('#installProfile')?.value,box=$('#installDepsBox');
 if(!installMod||!pid||!box){if(box)box.innerHTML='';return}
 const seq=++depsReqSeq;
 try{
  const r=await fetch('/api/mod-deps?'+new URLSearchParams({mod:installMod,profile:pid}));
  const d=await r.json();
  if(seq!==depsReqSeq)return;
  if(r.ok)renderInstallDeps(d); else box.innerHTML='';
 }catch{if(seq===depsReqSeq)box.innerHTML=''}
}
function updateInstallCompatBanner(){
 const m=(state.packages||[]).find(x=>x.id===installMod),pid=$('#installProfile').value,box=$('#installCompatNote'),prevBtn=$('#previewInstall');
 if(!m||!pid||!box){if(box)box.innerHTML='';if($('#installDepsBox'))$('#installDepsBox').innerHTML='';return}
 const chk=evalModCompat(m,pid);
 if(!chk.compatible){
  prevBtn.disabled=true;
  let btn='';
  if(chk.status==='conflict')btn=`<button type="button" class="danger" data-fix-conflict="${pid}" data-reopen-install="1">Fix conflict</button>`;
  else if(chk.status==='switch_required')btn=`<button type="button" class="primary" data-switch-fw="${pid}" data-switch-target="${esc(chk.requiredFramework)}" data-reopen-install="1">Switch launcher to ${chk.requiredFramework==='vise'?'VISE':'ViceHook'}</button>`;
  box.innerHTML=`<div class="fw-conflict-banner" style="margin:0"><span>${esc(chk.reason)}</span>${btn}</div>`;
 }else if(chk.status==='needs_framework'){
  prevBtn.disabled=false;
  box.innerHTML=`<div class="notice" style="margin:0;padding:10px 14px">${esc(chk.reason)}</div>`;
 }else{
  prevBtn.disabled=false;
  box.innerHTML=chk.reason?`<p class="small" style="margin:0;color:var(--accent)">${esc(chk.reason)}</p>`:'';
 }
 refreshInstallDeps();
}
let previewVersion=0,plannedFixes=[];
function invalidatePlan(){previewVersion++;plannedFixes=[];planned=false;$('#confirmInstall').disabled=true;updateInstallCompatBanner();$('#installPreview').textContent=$('#previewInstall').disabled?'Resolve the framework compatibility issue above to install.':'Preview the files before installing.'}
for(const id of ['installProfile','installMode','installPrefix','installAllowOverrides'])$('#'+id).oninput=invalidatePlan;
$('#installAllowOverrides').onchange=invalidatePlan;
$('#previewInstall').onclick=async()=>{invalidatePlan();if($('#previewInstall').disabled)return;const version=previewVersion;try{const r=await fetch('/api/mod-plan?'+new URLSearchParams(installArgs()));const d=await r.json();if(!r.ok)throw Error(d.error);if(version!==previewVersion)return;plannedFixes=d.fixes||[];if(d.dependencies)renderInstallDeps(d.dependencies);const skipHtml=(d.skipped&&d.skipped.length)?`<div class="notice" style="margin:8px 0;padding:10px 12px">${d.skipped.map(s=>`Skipped ${esc(s.relative)} (${esc(s.reason)})`).join('<br>')}</div>`:'';$('#installPreview').innerHTML=`<p>${d.files.length} files · ${d.files.filter(f=>f.exists).length} replacements (backed up)</p>${skipHtml}`+d.files.map(f=>`<div class="small" style="padding:5px;overflow-wrap:anywhere">${f.exists?'Replace':'Add'}${f.conflictOwner?` · <span style="color:#ffbe76">Overrides ${esc(f.conflictOwner.name)}</span>`:''}${f.routed==='plugins'||f.routed==='scripts'?` · <span style="color:var(--accent)">→ ${esc(f.routed)}\\</span>`:''} · ${esc(f.target)}</div>`).join('');planned=true;$('#confirmInstall').disabled=false}catch(e){$('#installPreview').textContent=e.message}};
$('#confirmInstall').onclick=async()=>{if(!planned)return;
 if(plannedFixes.length&&!confirm('Install these required components with this mod?\n\n'+plannedFixes.map(x=>x.name+' ('+x.source+')').join('\n')))return;
 if(await api('mod-install',{...installArgs(),installFixes:plannedFixes.length>0,allowOverrides:Boolean($('#installAllowOverrides')?.checked)}))modDialog.close()};$('#cancelInstall').onclick=()=>modDialog.close();

const exeDialog=document.createElement('dialog');exeDialog.id='exeInstaller';exeDialog.style.width='680px';exeDialog.innerHTML=`<h2 id="exeTitle">Run mod installer</h2><p>Close the game and launcher first. Executables run directly on your PC — only run installers from authors you trust.</p><label for="exeProfile">Track changes in launcher</label><select id="exeProfile"></select><div id="exeModsPathRow" style="display:flex;gap:8px;align-items:center;margin-top:8px"><span id="exeModsPath" class="small" style="flex:1;overflow-wrap:anywhere"></span><button type="button" id="exeCopyPath" style="white-space:nowrap">Copy mods path</button></div><details style="margin-top:14px"><summary class="small" style="cursor:pointer">Advanced: command-line arguments (optional)</summary><input id="exeArgs" placeholder='Leave blank for normal window, e.g. --install --mods "{mods}"' style="margin-top:8px"><p class="small">Optional placeholders: <code>{mods}</code> (launcher mods folder) and <code>{launcher}</code> (launcher folder).</p></details><div class="actions"><button type="button" id="exeCancel">Cancel</button><button type="button" id="exeLaunch" class="primary">Run installer</button></div>`;document.body.append(exeDialog);
let exeModId='';
function updateExePathHint(){const p=(state.profiles||[]).find(x=>x.id===$('#exeProfile').value);const row=$('#exeModsPathRow');if(p&&p.mods){row.style.display='flex';$('#exeModsPath').textContent='Mods folder: '+p.mods}else{row.style.display='none';$('#exeModsPath').textContent=''}}
$('#exeProfile').onchange=updateExePathHint;
$('#exeCopyPath').onclick=async()=>{const p=(state.profiles||[]).find(x=>x.id===$('#exeProfile').value);if(!p?.mods)return;try{await navigator.clipboard.writeText(p.mods);toast('Copied mods folder path.')}catch(e){toast(p.mods)}};
$('#exeCancel').onclick=()=>exeDialog.close();
$('#exeLaunch').onclick=async()=>{if(!exeModId)return;const ok=await api('mod-run-installer',{mod:exeModId,profile:$('#exeProfile').value,args:$('#exeArgs').value.trim()});if(ok){exeDialog.close();page='mods';librarySelected=exeModId;render();toast('Installer launched. Finish in the installer window, then click Scan & save changes.')}};

document.addEventListener('click',async e=>{const b=e.target.closest('button');if(!b)return;
 if(b.dataset.installDep){
  const dep=b.dataset.installDep,pkg=b.dataset.depPkg||'',pid=$('#installProfile')?.value||'';
  if(!pid)return;
  const orig=b.textContent;b.disabled=true;b.textContent='Installing…';
  try{
   if(await api('mod-install-dep',{dep,profile:pid,packageId:pkg,requiredBy:installMod})){
    const res=state.depInstall||{};
    toast(`Installed ${res.name||dep} into ${res.launcher||'launcher'} (${res.source||'hub'}).`);
    invalidatePlan();
   }
  }finally{b.disabled=false;b.textContent=orig}
  return;
 }
 if(b.id==='newLoadoutBtn'||b.id==='masterNewLoadoutBtn'){openLoadoutBuilder('');return}
 if(b.id==='masterBrowseBtn'){page='browse';render();return}
 if(b.dataset.editloadout){openLoadoutBuilder(b.dataset.editloadout);return}
 if(b.dataset.masterToggle){
  const url=b.dataset.masterToggle,name=b.dataset.masterName||'Mod',author=b.dataset.masterAuthor||'',version=b.dataset.masterVersion||'',image=b.dataset.masterImage||'';
  const tgtLo=browseTargetObj();
  const nu=normModUrl(url);
  const findLibPkg=()=>((state.packages||[]).find(m=>m.kind!=='installer'&&normModUrl(m.source)===nu))||null;
  const refreshBrowseUi=()=>{if(page==='browse'&&!modDetailOverlay.hidden&&detailPage)renderModPage();if(page==='browse')modFill();if(lbDialog.open)renderLoadoutBuilder();};
  const addPkgToLo=(lo,pkg)=>api('mod-loadout-member',{loadout:lo.id,mod:pkg.id,author,image});
  const finishImport=browseImportTarget();
  const promptSource=(downloadUrl='')=>{
   let dlg=document.getElementById('browseSourceDialog');
   if(!dlg){
    dlg=document.createElement('dialog');dlg.id='browseSourceDialog';dlg.style.width='520px';
    dlg.innerHTML=`<h2 id="bsTitle"></h2><p id="bsMsg" class="small" style="line-height:1.5;margin:10px 0 18px"></p><div class="actions" style="display:flex;gap:8px;justify-content:flex-end;flex-wrap:wrap"><button type="button" id="bsCancel">Cancel</button><button type="button" id="bsZip">Import ZIP</button><button type="button" id="bsGit" class="primary">Link Git / GTAHub (recommended)</button></div>`;
    document.body.append(dlg);
   }
   dlg.querySelector('#bsTitle').textContent=`Add "${name}"`;
   const msg=dlg.querySelector('#bsMsg');
   msg.textContent='No supported download was found. Import a ZIP or link a repository.';
   if(downloadUrl){
    msg.textContent='ViceHub could not retrieve the ZIP. Download it in your browser, then choose Import ZIP. ';
    const link=document.createElement('a');
    link.href=downloadUrl;link.target='_blank';link.rel='noopener noreferrer';
    link.textContent='Open GTA6-Mods download';
    msg.append(link);
   }
   dlg.querySelector('#bsGit').hidden=!!downloadUrl;
   dlg.querySelector('#bsCancel').onclick=()=>dlg.close();
   dlg.querySelector('#bsZip').onclick=()=>{dlg.close();pickZIP(url,finishImport);};
   dlg.querySelector('#bsGit').onclick=()=>{
    dlg.close();
    ghOpen(null,'',name,url,finishImport);
   };
   dlg.showModal();
  };
  if(tgtLo&&isUrlInLoadout(tgtLo,url)){
   if(await api('mod-loadout-member',{loadout:tgtLo.id,url,remove:true})){
    toast(`Removed "${name}" from "${tgtLo.name}".`);
    refreshBrowseUi();
   }
   return;
  }
  const existingPkg=findLibPkg();
  if(existingPkg){
   if(tgtLo){
    if(await addPkgToLo(tgtLo,existingPkg)){toast(`Added "${existingPkg.name||name}" to "${tgtLo.name}".`);refreshBrowseUi();}
    return;
   }
   const existing=masterEntryForUrl(url);
   if(existing){
    if(existing.loadoutCount){toast('This mod is in '+existing.loadoutCount+' loadout(s). Remove it from those loadouts to remove it from the Master Mod List.');return}
    if(existing.staged&&await removeMasterDownload({id:existing.stagedId||'',mod:existing.mod||'',url})){toast('Removed "'+name+'" from Master Mod List.');refreshBrowseUi();}
   }else if(await api('mod-master-add',{mod:existingPkg.id,url,name:existingPkg.name||name,author,version,image})){
    toast('Added "'+name+'" to Master Mod List.');refreshBrowseUi();
   }
   return;
  }
  const existing=masterEntryForUrl(url);
  if(!tgtLo&&existing&&existing.staged){
   if(await removeMasterDownload({id:existing.stagedId||'',mod:existing.mod||'',url})){toast('Removed "'+name+'" from Master Mod List.');refreshBrowseUi();}
   return;
  }
  b.disabled=true;
  let gitPreset='';
  try{
   toast(`Checking download for "${name}"…`);
   const response=await fetch('/api/mod-detail?'+new URLSearchParams({url}));
   const d=response.ok?await response.json():(normModUrl(detailPage?.url||'')===nu?detailPage:null);
   const repo=d?.github?.[0];
   gitPreset=repo?.link||repo?.url||(typeof repo==='string'?repo:'');
   const primary=d?.downloads?.[0];
   const site=primary&&!primary.exe&&new URL(primary.url).hostname==='gta6-mods.fr';
   const direct=primary&&!primary.exe&&!primary.page&&!primary.external;
   let added=false;
   if(gitPreset){
    try{
     const r=await fetch('/api/mod-github?'+new URLSearchParams({url:gitPreset}));
     if(r.ok){
      const info=await r.json(), selected=info.choices.find(c=>c.id===info.selected);
      const files=info.choices.filter(c=>c.tag===selected?.tag&&c.kind==='release'&&/\.zip$/i.test(c.file)&&!/(?:^|[-_. ])(?:source|src|symbols|debug|linux|macos|sdk)(?:[-_. ]|$)/i.test(c.file));
      const exact=files.find(c=>c.url===gitPreset);
      const normalize=x=>x.toLowerCase().replace(/[^a-z0-9]/g,'');
      const matches=normalize(name).includes(normalize(info.name))||normalize(info.name).includes(normalize(name));
      const pick=exact||(files.length===1&&matches?files[0]:null);
      if(pick)added=await ghPost('mod-github-add',{url:gitPreset,choice:pick.id,name,source:url},'Downloading '+name+'…');
     }
    }catch(error){console.warn('Repository download failed',error)}
   }
   if(!added&&(site||direct)){
    toast('Downloading '+name+'…');
    added=await downloadBrowseZip(primary,name,url);
   }
   if(added){
    if(finishImport)await finishImport(state.added);
    else toast('Added '+name+' to your library.');
    refreshBrowseUi();
   }else if(gitPreset)ghOpen(null,gitPreset,name,url,finishImport);
   else promptSource(site?primary.url:'');
  }catch(error){toast(error.message)}
  finally{b.disabled=false}
  return;
 }
 if('masterRemoveId' in b.dataset||'masterRemoveUrl' in b.dataset||'masterRemoveMod' in b.dataset){
  if(b.dataset.masterRemoveId||b.dataset.masterRemoveUrl||b.dataset.masterRemoveMod){
   if(await removeMasterDownload({id:b.dataset.masterRemoveId||'',mod:b.dataset.masterRemoveMod||'',url:b.dataset.masterRemoveUrl||''})){
    toast('Removed from Master Mod List.');
    if(lbDialog.open)renderLoadoutBuilder();
   }
   return;
  }
 }
 if(b.id==='saveCurrentLoadout'||b.id==='saveCleanLoadout'){
  const isClean=b.id==='saveCleanLoadout';
  const pid=isClean?'':$('#loadoutCaptureProfile')?.value;
  if(!isClean&&!pid){toast('Choose a launcher to copy installed mods.');return}
  const name=prompt(isClean?'Name for clean (0-mod) loadout:':'Name for current mod loadout:',isClean?'Clean / FasterMP':'My Mod Loadout');
  if(!name)return;
  if(await api('mod-loadout-save',{profile:pid,name:name.trim(),empty:isClean}))toast('Saved loadout "'+name.trim()+'".');
  return;
 }
 if(b.dataset.libview){libraryView=b.dataset.libview;renderLibrary();return}
 if(b.dataset.applyloadout){
  const lo=state.modLoadouts.find(x=>x.id===b.dataset.applyloadout);
  const pid=$('#loadoutCaptureProfile')?.value;
  if(!pid){toast('Choose a launcher to apply this loadout.');return}
  await reviewLoadout(lo.id,pid);
  return;
 }
 if(b.dataset.renameloadout){
  const name=prompt('New loadout name:',b.dataset.loadoutname||'');
  if(name&&name.trim())await api('mod-loadout-rename',{loadout:b.dataset.renameloadout,name:name.trim()});
  return;
 }
 if(b.dataset.deleteloadout){
  if(confirm('Delete mod loadout "'+(b.dataset.loadoutname||'Loadout')+'"? Installed mods are not affected.'))await api('mod-loadout-delete',{loadout:b.dataset.deleteloadout});
  return;
 }
 if(b.dataset.resolveconflict){
  if(await api('mod-conflict-resolve',{profile:b.dataset.conflictprofile,target:b.dataset.resolveconflict,winner:b.dataset.conflictwinner})){
   const cr=state.conflictResult||{};toast((cr.winnerName||'Selected mod')+' now owns that file.');
  }
  return;
 }
 if(b.dataset.editmodcfg){openModConfigEditor(b.dataset.cfgmod,b.dataset.cfgprofile,b.dataset.editmodcfg);return}
 if(b.dataset.resetmodcfg){
  if(confirm('Reset '+b.dataset.resetmodcfg+' to package default?')){
   if(await api('mod-config-reset',{mod:b.dataset.cfgmod,profile:b.dataset.cfgprofile,relative:b.dataset.resetmodcfg})){
    toast('Reset '+b.dataset.resetmodcfg+' to default.');loadModConfigs(b.dataset.cfgmod);
   }
  }
  return;
 }
 if(b.id==='scanExistingMods'){try{const r=await fetch('/api/mod-discover');const d=await r.json();if(!r.ok)throw Error(d.error);discoveredMods=d.mods;renderLibrary()}catch(e){toast(e.message)}}
 if(b.dataset.adoptfile){if(await api('mod-adopt',{file:b.dataset.adoptfile,profile:b.dataset.profile})){const r=await fetch('/api/mod-discover');discoveredMods=(await r.json()).mods;await api('mod-check',{});renderLibrary()}}
 if(b.id==='searchMods')searchMods();if(b.id==='allMods'){browseQuery='';searchMods('https://gta6-mods.fr/en/mods/')}if(b.dataset.catalogue)searchMods(b.dataset.catalogue);
 if(b.id==='uploadMod')pickZIP('',browseImportTarget());if(b.id==='importDetailZIP')pickZIP(detailPage?.url||'',browseImportTarget());
 if(b.dataset.detail)openModPage(b.dataset.detail,b.closest('.mod-tile'));
 if(b.id==='backCatalogue')closeModDetail();
 if(b.dataset.detailtab){detailTab=b.dataset.detailtab;renderModPage()}
 if(b.dataset.modimage){const hero=modModalBody.querySelector('#modHero')||$('#modHero');if(hero)hero.src=b.dataset.modimage}
 if(b.dataset.detaildownload!==undefined||b.dataset.detailinstall!==undefined){
  const install=b.dataset.detailinstall!==undefined,download=detailPage.downloads[Number(install?b.dataset.detailinstall:b.dataset.detaildownload)];
  b.disabled=true;try{await downloadFromModPage(download,install)}catch(error){toast(error.message)}finally{b.disabled=false}
 }
 if(b.dataset.librarymod){librarySelected=b.dataset.librarymod;modConfigsCache={mod:null,items:null,loading:false};renderLibrary()}
 if(b.dataset.openlib){closeModDetail(true);page='mods';librarySelected=b.dataset.openlib;modConfigsCache={mod:null,items:null,loading:false};render()}
 if(b.dataset.page){closeModDetail(true)}
 if(b.id==='backLibrary'){librarySelected=null;renderLibrary()}
 if(b.dataset.runinstaller){exeModId=b.dataset.runinstaller;const m=state.packages.find(x=>x.id===exeModId);if(!m)return;$('#exeTitle').textContent='Run installer · '+m.name;$('#exeProfile').innerHTML=state.profiles.map(p=>`<option value="${p.id}">${esc(p.name)}</option>`).join('')+'<option value="">Just run EXE (no folder tracking)</option>';if(b.dataset.targetprofile)$('#exeProfile').value=b.dataset.targetprofile;$('#exeArgs').value='';updateExePathHint();exeDialog.showModal()}
 if(b.dataset.finishinstaller){if(await api('mod-finish-installer',{session:b.dataset.finishinstaller})){const r=state.installerResult||{};toast(`Saved changes for ${r.launcher||'launcher'}: +${r.added||0} added, ${r.modified||0} updated, ${r.removed||0} removed (${r.total||0} tracked).`)};renderLibrary()}
 if(b.dataset.discardinstaller){await api('mod-finish-installer',{session:b.dataset.discardinstaller,discard:true});renderLibrary()}
 if(b.dataset.untrackmod&&confirm('Stop tracking this EXE mod in '+state.profiles.find(p=>p.id===b.dataset.profile)?.name+'? Installed files on disk will not be deleted.'))await api('mod-remove',{mod:b.dataset.untrackmod,profile:b.dataset.profile,untrackOnly:true});
 if(b.dataset.switchFw){const p=(state.profiles||[]).find(x=>x.id===b.dataset.switchFw),tgt=b.dataset.switchTarget,lbl=tgt==='vise'?'VISE':'ViceHook';if(confirm(`Switch ${p?.name||'this launcher'} to ${lbl}? Existing conflicting loader files will be backed up and removed first.`)){const ok=await api('mod-switch-framework',{profile:b.dataset.switchFw,target:tgt});if(ok){toast(`Ready for ${lbl} — old loader files backed up and removed.`);if(b.dataset.reopenInstall&&modDialog.open)invalidatePlan()}}return}
 if(b.dataset.installmod){installMod=b.dataset.installmod;const m=state.packages.find(m=>m.id===installMod);$('#installTitle').textContent='Install · '+m.name;let firstOk='';$('#installProfile').innerHTML=state.profiles.map(p=>{const chk=evalModCompat(m,p.id),fwLbl=chk.fw.framework==='none'?'':(' · '+chk.fw.label),tag=chk.compatible?'':' [Incompatible]';if(chk.compatible&&!firstOk)firstOk=p.id;return `<option value="${p.id}">${esc(p.name+fwLbl+tag)}</option>`}).join('');if(b.dataset.targetprofile)$('#installProfile').value=b.dataset.targetprofile;else if(firstOk)$('#installProfile').value=firstOk;const roots=new Set(m.files.map(f=>f.split('/')[0]));$('#installPrefix').value=m.github?.kind==='source'&&roots.size===1?[...roots][0]:'';if($('#installAllowOverrides'))$('#installAllowOverrides').checked=false;$('#archiveHint').textContent='ZIP contents: '+m.files.slice(0,12).join(', ')+(m.files.length>12?'…':'');invalidatePlan();modDialog.showModal()}
 if(b.dataset.removemod&&confirm('Remove this mod’s tracked files from '+state.profiles.find(p=>p.id===b.dataset.profile)?.name+'? Original replaced files will be restored; the hub copy stays retained.'))await api('mod-remove',{mod:b.dataset.removemod,profile:b.dataset.profile});
 if(b.dataset.deletemod&&confirm((state.packages.find(m=>m.id===b.dataset.deletemod)?.installerRan?'You ran this mod’s own installer. Deleting it here does not undo that. If you have not run its uninstaller yet, press Cancel and use “Run its uninstaller” in My mods first.\n\n':'')+'Permanently delete this mod’s retained hub files?')){if(await api('mod-delete',{mod:b.dataset.deletemod})){librarySelected=null;renderLibrary()}}
});
document.addEventListener('keydown',e=>{
 if(e.key!=='Escape')return;
 if(document.querySelector('dialog[open]'))return;
 if(detailLoading){e.preventDefault();cancelModDetailLoad();return}
 if(detailPage&&!modDetailOverlay.hidden){e.preventDefault();closeModDetail()}
});
const modStyle=document.createElement('style');modStyle.textContent=`.catalogue-toolbar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:25px 0}.catalogue-toolbar input{flex:1;min-width:180px}.catalogue-toolbar select{width:auto;max-width:240px}.mod-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(255px,1fr));gap:18px}.mod-tile{position:relative;border:1px solid var(--line);border-radius:12px;overflow:hidden;background:var(--panel);transition:transform .2s ease}.mod-tile.is-loading .mod-cover img{filter:brightness(.68);transform:scale(1.02)}.mod-cover{display:block;width:100%;padding:0;border:0;border-radius:0;aspect-ratio:16/9;background:#26312f;overflow:hidden}.mod-cover img{width:100%;height:100%;object-fit:cover;transition:transform .2s,filter .2s}.mod-cover:hover img{transform:scale(1.04)}.mod-cover span{font-size:52px;color:var(--accent)}.title-button{font-size:18px;font-weight:650;background:none;border:0;padding:0;text-align:left;line-height:1.4}.title-button:hover{color:var(--accent)}.pagination{display:flex;gap:8px;justify-content:center;margin:25px}.mod-detail-heading{display:flex;align-items:center;justify-content:space-between;gap:22px;margin:0 0 22px;padding-right:46px}.mod-detail-heading h1{margin:0 0 4px}.mod-detail-heading p{margin:0;color:var(--muted)}.mod-detail-layout{display:grid;grid-template-columns:minmax(0,1fr) 290px;gap:28px}.mod-hero{display:block;width:100%;max-height:480px;object-fit:contain;background:#090c10;border-radius:12px}.mod-thumbs{display:flex;overflow:auto;gap:8px;margin:12px 0}.mod-thumbs button{padding:0;width:95px;flex-shrink:0}.mod-thumbs img{width:100%;display:block}.mod-tabs{display:flex;gap:8px;flex-wrap:wrap;margin:22px 0 0;padding-bottom:14px;border-bottom:1px solid var(--line)}.mod-article{font-size:15px;line-height:1.8;overflow-wrap:anywhere;padding:15px 0}.mod-article p,.mod-article li{color:#c0cbcd}.mod-article strong{color:var(--text,#f1f5f6);font-weight:650}.mod-article ul,.mod-article ol{margin:8px 0 14px;padding-left:22px}.mod-article li{margin:4px 0}.mod-article code{font:13px/1.4 Consolas,monospace;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.08);padding:1px 6px;border-radius:5px;color:#e4eef0}.mod-article pre{white-space:pre-wrap;background:var(--panel);padding:16px;border-radius:8px;border:1px solid var(--line);overflow:auto}.mod-article pre code{background:none;border:0;padding:0;font-size:13px}.mod-article blockquote{margin:12px 0;padding:8px 14px;border-left:3px solid var(--accent);background:rgba(255,255,255,.04);border-radius:0 8px 8px 0}.mod-article hr{border:0;border-top:1px solid var(--line);margin:18px 0}.mod-article h2,.mod-article h3,.mod-article h4{margin:22px 0 10px;color:var(--text,#f1f5f6)}.mod-article h2{font-size:19px}.mod-article h3{font-size:16.5px}.mod-article h4{font-size:15px}.mod-article a{color:var(--accent);text-decoration:underline;text-underline-offset:2px}.mod-download-panel{position:static;inset:auto;width:auto;padding:22px;border:1px solid var(--line);border-radius:12px;background:var(--panel);align-self:start}.download-option{padding:15px 0;border-bottom:1px solid var(--line);display:grid;gap:12px}.button-link{display:block;text-align:center;background:var(--accent);color:#172412;padding:11px;border-radius:8px;text-decoration:none;font-weight:600}.library-summary{display:flex;gap:36px;padding:22px 0}.library-summary strong{font-size:28px;display:block}.library-summary span{font-size:12px;color:var(--muted)}.package-badge{color:var(--accent);font-size:11px;text-transform:uppercase;letter-spacing:1px;margin-bottom:15px}.file-list{font:12px Consolas,monospace;line-height:2;max-height:350px;overflow:auto;margin-top:15px;overflow-wrap:anywhere}body.mod-modal-open{overflow:hidden}.mod-modal-backdrop{position:fixed;inset:0;z-index:900;display:flex;align-items:center;justify-content:center;padding:28px;background:rgba(7,10,14,.56);backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);opacity:0;transition:opacity .26s cubic-bezier(.22,1,.36,1)}.mod-modal-backdrop.open{opacity:1}.mod-modal-backdrop[hidden]{display:none!important}.mod-modal-panel{position:relative;width:min(1140px,calc(100vw - 56px));max-height:calc(100vh - 56px);display:flex;flex-direction:column;background:var(--bg,#0e1318);border:1px solid rgba(255,255,255,.12);border-radius:18px;box-shadow:0 28px 80px rgba(0,0,0,.65),0 0 0 1px rgba(255,255,255,.04) inset;overflow:hidden;transform-origin:center center;will-change:transform,opacity}.mod-modal-close{position:absolute;top:14px;right:14px;z-index:5;width:36px;height:36px;padding:0;border-radius:50%;display:grid;place-items:center;font-size:22px;line-height:1;background:rgba(16,20,24,.78);backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);border:1px solid rgba(255,255,255,.15);color:var(--text,#f1f5f6);cursor:pointer;transition:background .15s ease,transform .15s ease}.mod-modal-close:hover{background:rgba(255,255,255,.16);transform:scale(1.06)}.mod-modal-scroll{overflow:auto;padding:26px 28px 30px;flex:1;min-height:0}.mod-card-loader{position:absolute;inset:0;z-index:4;display:grid;place-items:center;pointer-events:none;animation:applePillIn .16s ease}.mod-screen-loader{position:fixed;inset:0;z-index:910;display:grid;place-items:center;pointer-events:none;animation:applePillIn .16s ease}.apple-spinner-pill{width:54px;height:54px;border-radius:50%;display:grid;place-items:center;background:rgba(16,20,24,.72);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);border:1px solid rgba(255,255,255,.15);box-shadow:0 10px 28px rgba(0,0,0,.45)}.apple-spinner{position:relative;display:block;width:26px;height:26px}.apple-spinner i{position:absolute;left:50%;top:50%;width:2.4px;height:6.8px;margin-left:-1.2px;margin-top:-13px;border-radius:2px;background:#fff;transform-origin:1.2px 13px;transform:rotate(calc(var(--i) * 30deg));opacity:.18;animation:appleSpokeFade .96s linear infinite;animation-delay:calc((var(--i) - 12) * 0.08s)}@keyframes appleSpokeFade{0%{opacity:.95}100%{opacity:.14}}@keyframes applePillIn{from{opacity:0;transform:scale(.88)}to{opacity:1;transform:scale(1)}}@media(max-width:1000px){.mod-detail-layout{grid-template-columns:minmax(0,1fr)}.mod-detail-layout>div,.mod-download-panel{min-width:0}.mod-download-panel{order:-1}.catalogue-toolbar select{max-width:100%}.mod-modal-backdrop{padding:12px}.mod-modal-panel{width:calc(100vw - 24px);max-height:calc(100vh - 24px);border-radius:14px}.mod-modal-scroll{padding:18px 16px 22px}}`;document.head.append(modStyle);

// Browse Mods: use the whole window and fit every mod on the page without scrolling.
const modFitStyle=document.createElement('style');modFitStyle.textContent=`main:has(.mod-grid){max-width:none}.mod-grid ~ .small{margin:8px 0 0}main:has(.mod-grid) .catalogue-toolbar{margin:14px 0}main:has(.mod-grid) .sectionhead{margin:10px 0}main:has(.mod-grid) .pagination{margin:8px 0 12px;flex-wrap:wrap}.mod-grid{gap:12px}.mod-grid .mod-tile .body{padding:8px 11px}.mod-grid .mod-tile .body>button:last-child{display:none}.mod-grid .title-button{display:block;max-width:100%;font-size:15px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.mod-grid .mod-tile .small{margin:2px 0 0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}`;document.head.append(modFitStyle);
function fitModGrid(){modFill()}
let modFitTimer=null;window.addEventListener('resize',()=>{clearTimeout(modFitTimer);modFitTimer=setTimeout(()=>{if(page==='browse')fitModGrid()},80)});

// Page buttons: only the English site's page links (the site's language menu, login and cookie links also match), with the current page shown.
function modSiteInfo(result){let tpl='',max=0;for(const p of result.pages||[]){let u;try{u=new URL(p.url)}catch(e){continue}const m=u.pathname.match(/\/pagenum\/(\d+)\/?$/);
 if(!m||!u.pathname.startsWith('/en/')||p.url.includes('#'))continue;if(!tpl)tpl=p.url.replace(/\/pagenum\/\d+\/?$/,'/pagenum/{n}/');max=Math.max(max,+m[1])}
 const cur=+(String(result.url||'').match(/pagenum\/(\d+)/)?.[1]||1);return {tpl,cur,max:tpl?Math.max(max,cur):cur}}
// The hub pages through the site's catalogue itself: as many tiles as fit the window, fetching site pages as needed.
let modFeed=null,modHubPage=null,modBodyH=0,modSort='latest',modSortLoading=false;
function parseModStat(val){
 const s=String(val||'').trim().replace(/,/g,'');if(!s)return 0;
 const m=s.match(/(\d+(?:\.\d+)?)\s*([kKmM])?/);if(!m)return 0;
 let n=parseFloat(m[1]);if(isNaN(n))return 0;
 const u=(m[2]||'').toLowerCase();
 if(u==='k')n*=1000;else if(u==='m')n*=1000000;
 return n;
}
function modStatSummary(m){
 const st=m?.stats||{};
 const parts=[];
 if(st.rating!=null&&String(st.rating).trim()&&parseModStat(st.rating)>0)parts.push('★ '+String(st.rating).trim());
 if(st.likes!=null&&String(st.likes).trim())parts.push('♥ '+String(st.likes).trim());
 if(st.downloads!=null&&String(st.downloads).trim())parts.push('↓ '+String(st.downloads).trim());
 return parts.join(' · ');
}
function modFeedInit(d){const i=modSiteInfo(d),per=Math.max(1,d.items.length);modFeed={tpl:i.tpl,max:i.max,per,pages:{[i.cur]:d.items},loading:{},first:(i.cur-1)*per,exact:i.cur>=i.max?(i.cur-1)*per+d.items.length:null,cap:0,allLoaded:i.cur>=i.max||!i.tpl};modHubPage=null}
const MOD_STAT_ICO={
 star:'<svg viewBox="0 0 16 16" width="12" height="12" aria-hidden="true"><path fill="currentColor" d="M8 1.2l2 4.1 4.5.6-3.25 3.16.77 4.48L8 11.4l-4.02 2.14.77-4.48L1.5 5.9l4.5-.6L8 1.2z"/></svg>',
 heart:'<svg viewBox="0 0 16 16" width="12" height="12" aria-hidden="true"><path fill="currentColor" d="M8 13.7l-1.1-1C3 9.2 1 7.3 1 4.9 1 3 2.5 1.5 4.4 1.5c1.1 0 2.2.5 2.9 1.4l.7.8.7-.8c.7-.9 1.8-1.4 2.9-1.4 1.9 0 3.4 1.5 3.4 3.4 0 2.4-2 4.3-5.9 7.8L8 13.7z"/></svg>',
 dl:'<svg viewBox="0 0 16 16" width="12" height="12" aria-hidden="true"><path fill="currentColor" d="M7.25 1.5h1.5v6.4l2.2-2.2 1.06 1.06L8 10.77 3.99 6.76l1.06-1.06 2.2 2.2V1.5zM2.5 12h11v1.5h-11V12z"/></svg>'
};
function modStatHtml(m){
 const st=m?.stats||{};
 const rating=(st.rating!=null&&String(st.rating).trim()!=='')?String(st.rating).trim():'0';
 const likes=(st.likes!=null&&String(st.likes).trim()!=='')?String(st.likes).trim():'0';
 const downloads=(st.downloads!=null&&String(st.downloads).trim()!=='')?String(st.downloads).trim():'0';
 return `<span class="mod-tile-stats" aria-label="Rating ${esc(rating)}, ${esc(likes)} likes, ${esc(downloads)} downloads"><span title="Rating">${MOD_STAT_ICO.star}${esc(rating)}</span><span title="Likes">${MOD_STAT_ICO.heart}${esc(likes)}</span><span title="Downloads">${MOD_STAT_ICO.dl}${esc(downloads)}</span></span>`;
}
function modTile(m){const tgtLo=browseTargetObj();const inTarget=m.url?(tgtLo?isUrlInLoadout(tgtLo,m.url):!!masterEntryForUrl(m.url)):false;const tip=tgtLo?(inTarget?`In "${tgtLo.name}" — click to remove`:`Add to "${tgtLo.name}" (and Master List)`):(inTarget?'In Master Mod List — click to remove':'Add to Master Mod List');const ver=m.version?`<span class="mod-ver-pill">${esc(m.version)}</span>`:'';const fwBadge=browseFwPillHtml(m,true);const mlBtn=m.url?`<button type="button" class="mod-master-chip${inTarget?' is-in':''}" data-master-toggle="${esc(m.url)}" data-master-name="${esc(m.name||'')}" data-master-author="${esc(m.author||'')}" data-master-version="${esc(m.version||'')}" data-master-image="${esc(m.image||'')}" title="${esc(tip)}" aria-label="${esc(tip)}">${inTarget?'✓':'+'}</button>`:'';return `<article class="mod-tile"><button class="mod-cover" data-detail="${esc(m.url)}" aria-label="View ${esc(m.name)}">${m.image?`<img src="${esc(m.image)}" alt="${esc(m.name)}" loading="lazy" referrerpolicy="no-referrer">`:'<span>◈</span>'}</button>${fwBadge}${mlBtn}<div class="body"><div class="mod-tile-top"><button class="title-button" data-detail="${esc(m.url)}" title="${esc(m.name)}">${esc(m.name)}</button>${ver}</div><div class="mod-tile-meta"><span class="mod-author">${m.author?`By <b>${esc(m.author)}</b>`:'GTA6-Mods'}</span>${modStatHtml(m)}</div><button data-detail="${esc(m.url)}">View mod page →</button></div></article>`}
function modFetchPage(f,n){if(f.pages[n])return Promise.resolve();if(f.loading[n])return f.loading[n];
 return f.loading[n]=fetch('/api/browse?'+new URLSearchParams({url:f.tpl.replace('{n}',n)})).then(r=>r.json().then(d=>{if(!r.ok)throw Error(d.error);f.pages[n]=d.items||[];
  if(n>=f.max||f.pages[n].length<f.per)f.exact=(n-1)*f.per+f.pages[n].length;const i=modSiteInfo(d);if(i.max>f.max&&!f.exact)f.max=i.max})).catch(e=>{f.pages[n]=[];toast(e.message)}).finally(()=>{delete f.loading[n]})}
async function modEnsureAllPages(f){
 if(!f||f.allLoaded||!f.tpl||modSortLoading)return;
 modSortLoading=true;
 const maxPages=Math.min(f.max||1,20);
 try{
  const missing=[];for(let n=1;n<=maxPages;n++)if(!f.pages[n])missing.push(n);
  for(let i=0;i<missing.length;i+=4){
   if(modFeed!==f)return;
   await Promise.all(missing.slice(i,i+4).map(n=>modFetchPage(f,n)));
  }
  f.allLoaded=true;
 }finally{modSortLoading=false}
}
function modCollectSorted(f){
 const seen=new Set(),all=[];
 for(let n=1;n<=Math.max(f.max,1);n++){
  for(const it of (f.pages[n]||[])){
   const k=it.url||it.name;
   if(seen.has(k))continue;
   seen.add(k);all.push(it);
  }
 }
 if(modSort==='rating')all.sort((a,b)=>(parseModStat(b.stats?.rating)-parseModStat(a.stats?.rating))||(parseModStat(b.stats?.likes)-parseModStat(a.stats?.likes))||(parseModStat(b.stats?.downloads)-parseModStat(a.stats?.downloads)));
 else if(modSort==='likes')all.sort((a,b)=>(parseModStat(b.stats?.likes)-parseModStat(a.stats?.likes))||(parseModStat(b.stats?.rating)-parseModStat(a.stats?.rating))||(parseModStat(b.stats?.downloads)-parseModStat(a.stats?.downloads)));
 else if(modSort==='downloads')all.sort((a,b)=>(parseModStat(b.stats?.downloads)-parseModStat(a.stats?.downloads))||(parseModStat(b.stats?.likes)-parseModStat(a.stats?.likes))||(parseModStat(b.stats?.rating)-parseModStat(a.stats?.rating)));
 return all;
}
function modPagerHtml(cur,total){const b=(n,label)=>n===cur&&!label?`<button class="sel" disabled aria-current="page">${n}</button>`:`<button data-modpage="${n}">${label||n}</button>`;
 let nums=[];for(let n=1;n<=total;n++)nums.push(n);if(total>21)nums=nums.filter(n=>n<=2||n>total-2||Math.abs(n-cur)<=4);
 let out=cur>1?b(cur-1,'◄'):'',last=0;for(const n of nums){if(n-last>1)out+='<span class="small" style="align-self:center">…</span>';out+=b(n);last=n}
 return total>1?out+(cur<total?b(cur+1,'►'):''):''}
async function modFill(){const g=document.querySelector('.mod-grid'),f=modFeed;if(!g||!f||browseLoading||page!=='browse')return;
 const gap=12,W=g.clientWidth;if(!W)return;
 if(!modBodyH){g.style.gridTemplateColumns='repeat(5,minmax(0,1fr))';g.innerHTML=modTile({name:'Probe',url:'',author:'x'});const t=g.firstElementChild;modBodyH=t.offsetHeight-t.querySelector('.mod-cover').offsetHeight||56}
 const foot=$('#modFoot'),top=g.getBoundingClientRect().top+window.scrollY,avail=window.innerHeight-top-(foot?foot.offsetHeight+8:24)-14;
 // Show as many mods as fit with tiles at least 230 px wide; among equal counts, use the biggest tiles.
 let best=null;for(let c=1;c<=Math.max(1,Math.floor((W+gap)/(230+gap)));c++){const w=(W-gap*(c-1))/c,r=Math.max(1,Math.floor((avail+gap)/(w*9/16+modBodyH+gap)));if(!best||c*r>best.c*best.r)best={c,r}}
 const cols=best.c,rows=best.r,cap=cols*rows;
 if(modSort!=='latest'){
  g.style.gridTemplateColumns=`repeat(${cols},minmax(0,1fr))`;
  if(!f.allLoaded&&f.tpl){
   g.innerHTML='<div class="empty">Loading catalogue pages to sort all mods…</div>';
   await modEnsureAllPages(f);
   if(modFeed!==f||page!=='browse')return;
  }
  const sorted=modCollectSorted(f);
  const total=sorted.length,pages=Math.max(1,Math.ceil(total/cap));
  if(modHubPage==null)modHubPage=1;
  modHubPage=Math.min(Math.max(1,modHubPage),pages);
  const start=(modHubPage-1)*cap,end=Math.min(start+cap,total);
  $('#modPager').innerHTML=modPagerHtml(modHubPage,pages);
  const items=sorted.slice(start,end);
  g.innerHTML=items.map(modTile).join('')||'<div class="empty">No mods found.</div>';
  const lbl={rating:'Best rated',likes:'Most liked',downloads:'Downloads'}[modSort]||'Sorted';
  const c=$('#modCount');if(c)c.textContent=items.length?`Mods ${start+1}–${start+items.length} of ${total} (${lbl})`:'0 mods';
  return;
 }
 if(modHubPage==null)modHubPage=Math.floor(f.first/cap)+1;else if(f.cap&&f.cap!==cap)modHubPage=Math.floor((modHubPage-1)*f.cap/cap)+1;f.cap=cap;
 const total=f.exact??f.max*f.per,pages=Math.max(1,Math.ceil(total/cap));modHubPage=Math.min(Math.max(1,modHubPage),pages);
 const start=(modHubPage-1)*cap,end=Math.min(start+cap,total);g.style.gridTemplateColumns=`repeat(${cols},minmax(0,1fr))`;
 const need=[];for(let n=Math.floor(start/f.per)+1;n<=Math.floor((end-1)/f.per)+1&&n<=f.max;n++)if(!f.pages[n])need.push(n);
 $('#modPager').innerHTML=modPagerHtml(modHubPage,pages);
 if(need.length){g.innerHTML='<div class="empty">Loading mods…</div>';const want=modHubPage;await Promise.all(need.map(n=>modFetchPage(f,n)));if(modFeed===f&&modHubPage===want)modFill();return}
 const items=[];for(let i=start;i<end;i++){const it=f.pages[Math.floor(i/f.per)+1]?.[i%f.per];if(it)items.push(it)}
 g.innerHTML=items.map(modTile).join('')||'<div class="empty">No mods found.</div>';
 const c=$('#modCount');if(c)c.textContent=items.length?`Mods ${start+1}–${start+items.length} of ${f.exact!=null?'':'about '}${total}`:'0 mods';
 for(const n of [Math.floor(end/f.per)+1])if(n<=f.max&&f.tpl)modFetchPage(f,n)}
document.addEventListener('click',e=>{const b=e.target.closest('button[data-modpage]');if(!b||page!=='browse')return;modHubPage=+b.dataset.modpage;modFill();window.scrollTo(0,0)});
const modPageStyle=document.createElement('style');modPageStyle.textContent=`.pagination button.sel{background:var(--accent);color:var(--bg);border-color:var(--accent);font-weight:700;opacity:1;cursor:default}`;document.head.append(modPageStyle);

// Mods to share: open the folder of named mod ZIPs (or select one mod's ZIP) to copy and send.
document.addEventListener('click',async e=>{const b=e.target.closest('button');if(!b)return;if(b.id==='openModsFolder')await api('mod-share-folder');if(b.dataset.sharemod)await api('mod-share-folder',{mod:b.dataset.sharemod})});

// Mod page comments (fetched by the hub from the site's on-demand comments section).
const modCommentCss=document.createElement('style');modCommentCss.textContent=`.mod-comments{margin-top:28px}.mod-comments h2{display:flex;gap:12px;align-items:baseline}.mod-comment{display:grid;grid-template-columns:44px minmax(0,1fr);gap:12px;padding:14px 0;border-top:1px solid var(--line)}.mod-comment img,.mod-comment .ph{width:44px;height:44px;border-radius:9px;object-fit:cover;background:var(--panel)}.mod-comment .who{font-weight:650}.mod-comment .who a{color:var(--text);text-decoration:none}.mod-comment .meta{font-size:12px;color:var(--muted);margin-left:8px;font-weight:400}.mod-comment .txt{margin-top:5px;white-space:pre-wrap;word-break:break-word;color:#c0cbcd}.mod-comment .re{font-size:12px;color:var(--accent);margin-top:3px}`;document.head.append(modCommentCss);
let modCommentsFor=null,modCommentsData=null;
async function loadModComments(force=false){const d=detailPage;if(!d||!d.url)return;const url=d.url;
 if(!force&&modCommentsFor===url&&modCommentsData){drawModComments();return}
 modCommentsFor=url;modCommentsData={loading:true};drawModComments();
 try{const r=await fetch('/api/mod-comments?'+new URLSearchParams(force?{url,refresh:'1'}:{url}));const j=await r.json();if(!r.ok)throw Error(j.error);if(modCommentsFor===url)modCommentsData=j}
 catch(e){if(modCommentsFor===url)modCommentsData={error:e.message}}
 if(modCommentsFor===url)drawModComments()}
function drawModComments(){const box=$('#modComments'),c=modCommentsData;if(!box||!c)return;
 const head=n=>`<h2>Comments${n!=null?` <span class="small">${n}</span>`:''}<button data-refreshcomments style="margin-left:auto;padding:5px 10px;font-size:12px">Refresh</button></h2>`;
 if(c.loading){box.innerHTML=head()+'<p class="small">Loading comments…</p>';return}
 if(c.error){box.innerHTML=head()+`<p class="small">Comments couldn't be loaded: ${esc(c.error)}. Use Original website ↗ to read them.</p>`;return}
 const date=x=>{const t=Date.parse(x.date);return isNaN(t)?esc(x.ago):new Date(t).toLocaleString([], {year:'numeric',month:'short',day:'numeric',hour:'numeric',minute:'2-digit'})};
 box.innerHTML=head(c.total)+(c.comments.length?c.comments.map(x=>`<div class="mod-comment">${x.avatar?`<img src="${esc(x.avatar)}" alt="" loading="lazy" referrerpolicy="no-referrer">`:'<span class="ph"></span>'}<div><div class="who">${x.profile?`<a href="${esc(x.profile)}" target="_blank" rel="noopener noreferrer">${esc(x.author)}</a>`:esc(x.author)}<span class="meta">${date(x)}${x.rating?` · ${'★'.repeat(Math.max(0,Math.min(5,+x.rating||0)))}`:''}${+x.likes?` · ♥ ${esc(x.likes)}`:''}</span></div>${x.replyTo?`<div class="re">↪ Reply to @${esc(x.replyTo)}</div>`:''}<div class="txt">${esc(x.text)}</div></div></div>`).join(''):'<p class="small">No comments yet.</p>')+(c.total>c.comments.length?`<p class="small">Showing the newest ${c.comments.length} of ${c.total}. Older comments are on the Original website ↗.</p>`:'')+(c.message?`<p class="small">${esc(c.message)}</p>`:'')+`<p class="small">To post or reply, use Original website ↗ (you need to be signed in there).</p>`}
document.addEventListener('click',e=>{const b=e.target.closest('button[data-refreshcomments]');if(b&&detailPage)loadModComments(true)});

// Loadout Builder, Master Mod List & Browse tile Master chip styles.
const lbMasterCss=document.createElement('style');
lbMasterCss.textContent=`.mod-tile-top{display:flex;align-items:center;justify-content:space-between;gap:8px;min-width:0}.mod-tile-top .title-button{flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-size:14.5px;line-height:1.3}.mod-ver-pill{flex:0 0 auto;font-size:11px;font-weight:700;padding:2px 7px;border-radius:6px;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.1);color:var(--text);font-family:ui-monospace,Consolas,monospace;line-height:1.25}.mod-tile-meta{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:4px;font-size:11.5px;color:var(--muted);min-width:0}.mod-author{min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.mod-author b{font-weight:600;color:#b7c9d4}.mod-tile-stats{display:inline-flex;align-items:center;gap:8px;flex:0 0 auto;font-variant-numeric:tabular-nums}.mod-tile-stats span{display:inline-flex;align-items:center;gap:3px;white-space:nowrap}.mod-tile-stats svg{opacity:.72;flex:0 0 auto}.mod-fw-badge{position:absolute;top:9px;left:9px;z-index:3;backdrop-filter:blur(8px);box-shadow:0 4px 12px rgba(0,0,0,.35)}.mod-master-chip{position:absolute;top:8px;right:8px;z-index:3;width:36px!important;height:36px!important;padding:0!important;display:grid!important;place-items:center;font-size:22px!important;font-weight:700;line-height:1!important;border-radius:50%!important;background:rgba(12,16,22,.82)!important;backdrop-filter:blur(8px);border:1.5px solid rgba(255,255,255,.22)!important;color:var(--text)!important;box-shadow:0 4px 14px rgba(0,0,0,.38)}.mod-master-chip:hover{border-color:var(--accent)!important;color:var(--accent)!important;transform:scale(1.06)!important}.mod-master-chip.is-in{background:rgba(189,237,148,.95)!important;color:#142010!important;border-color:transparent!important;font-size:18px!important}.ml-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(275px,1fr));gap:10px}.ml-card{display:flex;align-items:center;gap:10px;padding:10px 12px;border:1px solid var(--line);border-radius:10px;background:#131820}.ml-card img,.ml-ico{width:46px;height:36px;border-radius:7px;object-fit:cover;flex:0 0 auto;background:#1e2630;display:grid;place-items:center;color:var(--accent);font-size:18px}.ml-info{min-width:0;flex:1}.ml-info strong{display:block;font-size:13.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.ml-actions{display:flex;gap:6px;flex:0 0 auto}.ml-actions button{padding:5px 9px;font-size:12px}.lb-layout{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:18px;align-items:stretch}@media(max-width:780px){.lb-layout{grid-template-columns:1fr}}.lb-col{display:flex;flex-direction:column;min-width:0;background:#12171e;border:1px solid var(--line);border-radius:12px;padding:14px}.lb-fields{display:flex;gap:10px;flex-wrap:wrap}.lb-quickbar{display:flex;align-items:center;justify-content:space-between;gap:8px;margin:12px 0 8px}.lb-quickbar button{padding:5px 10px;font-size:12px}.lb-dropzone{flex:1;min-height:280px;max-height:48vh;overflow:auto;padding:8px;border:2px dashed rgba(255,255,255,.14);border-radius:10px;background:#0d1218;display:flex;flex-direction:column;gap:7px;transition:border-color .15s ease,background .15s ease}.lb-dropzone.is-dragover{border-color:var(--accent);background:rgba(189,237,148,.07)}.lb-empty{margin:auto;text-align:center;color:var(--muted);font-size:13px;padding:24px 16px;display:flex;flex-direction:column;gap:5px}.lb-empty strong{color:var(--text)}.lb-item,.lb-src-item{display:flex;align-items:center;gap:9px;padding:8px 10px;border:1px solid var(--line);border-radius:8px;background:var(--panel)}.lb-src-item{cursor:grab}.lb-src-item:active{cursor:grabbing}.lb-src-item.is-added{opacity:.6;cursor:default}.lb-src-item.is-dragging{opacity:.4}.lb-grip{color:var(--muted);font-size:14px;line-height:1;user-select:none;flex:0 0 auto}.lb-item-main{min-width:0;flex:1}.lb-item-main strong{display:block;font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.lb-item-acts{display:flex;align-items:center;gap:6px;flex:0 0 auto}.lb-item-acts button{padding:3px 9px;font-size:13px;line-height:1.2}.lb-tabs{display:flex;align-items:center;gap:6px;flex-wrap:wrap}.lb-tab{padding:6px 12px;font-size:12.5px}.lb-tab.active{background:var(--accent);color:#142010;border-color:transparent;font-weight:700}.lb-sourcelist{flex:1;min-height:280px;max-height:48vh;overflow:auto;display:flex;flex-direction:column;gap:7px;padding-right:2px}`;
document.head.append(lbMasterCss);


function modReview(title,subtitle,rows,action='',other='',extras=[]){
 const dlg=document.createElement('dialog');
 dlg.className='mod-review';
 dlg.innerHTML=`<form method="dialog">
  <header><h2>${esc(title)}</h2><p class="small">${esc(subtitle)}</p></header>
  <div class="mod-review-list">${rows.map(([label,value,warn])=>`<div ${warn?'class="needs-attention"':''}><strong>${esc(label)}</strong><span>${esc(value)}</span></div>`).join('')}</div>
  <footer><button value="cancel">${action?'Cancel':'Close'}</button>${other?`<button value="other">${esc(other)}</button>`:''}${action?`<button class="primary" value="apply">${esc(action)}</button>`:''}</footer>
 </form>`;
 const footer=dlg.querySelector('footer');
 extras.forEach((item,index)=>{
  const b=document.createElement('button');
  b.textContent=item.label;b.value='extra-'+index;
  if(item.danger)b.className='danger';
  footer.append(b);
 });
 document.body.append(dlg);
 return new Promise(resolve=>{
  dlg.onclose=()=>{
   dlg.remove();
   const extra=extras.find((_,index)=>dlg.returnValue==='extra-'+index);
   if(extra){resolve(false);extra.run().catch(e=>toast(e.message));return}
   resolve(dlg.returnValue==='other'?'other':dlg.returnValue==='apply')
  };
  dlg.showModal();
 });
}

function removeOptions(loadout,profile,items){
 const lo=state.modLoadouts.find(x=>x.id===loadout);
 return items.flatMap(item=>{
  const member=lo?.mods.find(m=>item.mod?m.mod===item.mod:item.url&&m.url===item.url);
  if(member)return [{label:'Remove '+member.name+' from loadout',danger:true,run:async()=>{
   if(!await modReview('Remove '+member.name+'?',lo.name,[['Library','Your package stays in the library. Review and apply the edited loadout to change installed files.']],'Remove from loadout'))return;
   if(await api('mod-loadout-member',{loadout,mod:member.mod,url:member.url,remove:true}))await reviewLoadout(loadout,profile);
  }}];
  const pkg=state.packages.find(m=>m.id===item.mod&&m.installations.some(i=>i.profile===profile));
  if(!pkg||pkg.compatibility?.isLoader)return [];
  const launcher=state.profiles.find(p=>p.id===profile)?.name;
  return [{label:'Remove '+pkg.name+' from launcher',danger:true,run:async()=>{
   if(await modReview('Remove '+pkg.name+'?',launcher,[['Scope','Uninstall on this launcher only. Saved lists and the library copy stay intact.']],'Remove mod')){
    if(await api('mod-remove',{profile,mod:pkg.id}))await verifyMods(profile,loadout);
   }
  }}];
 });
}

async function dependencyHelp(data,args){
 const dep=data.dependency;
 const rows=[['Problem',data.error,true],['Repository',dep.repo||'No repository configured']];
 const action=await modReview('Could not install '+dep.name,'Choose the release containing '+dep.name+'.',rows,
  'Enter GitHub link','Import ZIP',removeOptions(args.loadout,args.profile,dep.requiredBy));
 if(!action)return;
 const retry=async id=>{
  if(args.loadout)return reviewLoadout(args.loadout,args.profile);
  if(await api('mod-install-dep',{profile:args.profile,dep:dep.id,packageId:id})){
   if(modDialog.open)invalidatePlan();
   toast(dep.name+' installed. Preview your mod again.');
  }
 };
 if(action==='other'){pickZIP('',retry);return}
 ghOpen(null,'',dep.name,'',retry);
 $('#ghTitle').textContent='Find '+dep.name+' on GitHub or GTAHub';
 $('#ghUrl').value=dep.repo?'https://github.com/'+dep.repo:'';
 $('#ghUrl').focus();$('#ghUrl').select();
}

async function reviewLoadout(id,profile=''){
 const vanilla=id==='__vanilla__';
 try{
  const r=await fetch('/api/mod-loadout-preview?'+new URLSearchParams({id,profile}));
  const plan=await r.json();
  if(!r.ok)throw Error(plan.error);
  if(plan.alternatives){
   const current=state.frameworks[plan.profile]?.framework;
   const options=plan.alternatives.sort((a,b)=>Number(b.framework===current)-Number(a.framework===current)||b.mods.length-a.mods.length);
   const rows=options.map(x=>[x.label+' · '+x.mods.length+' mods','Leaves out '+x.excluded.join(', '),true]);
   const choice=await modReview('Two loaders required','Save or update a compatible copy for '+plan.launcher+'. The original stays unchanged.',rows,options[0].label+' copy',options[1].label+' copy',removeOptions(id,plan.profile,state.modLoadouts.find(x=>x.id===id).mods.filter(m=>options.some(x=>x.excluded.includes(m.name)))));
   if(!choice)return false;
   const part=options[choice==='other'?1:0];
   const name=plan.name.slice(0,65)+' · '+part.label;
   if(!await api('mod-loadout-save',{name,mods:part.mods,framework:part.framework}))return false;
   return reviewLoadout(state.savedLoadoutId,plan.profile);
  }
  const problems=[...plan.missing,...plan.pendingDownload,...plan.incompatible];
  if(problems.length){
   const edit=await modReview('Review '+plan.name,'Nothing changed on '+plan.launcher+'.',
    problems.map(x=>[x.name,x.reason||'Import the package or remove it from this loadout.',true]),'Edit loadout','',removeOptions(id,plan.profile,problems));
   if(edit)openLoadoutBuilder(id);
   return false;
  }
  const swap=plan.frameworkSwap,rows=[];
  if(swap.willSwap)rows.push(['Loader',swap.fromLabel+' → '+swap.toLabel]);
  for(const [label,items] of [['Install or repair',plan.toInstall],['Remove',plan.toRemove],['Keep',plan.kept]]){
   if(items.length)rows.push([label,items.map(x=>x.name).join(', '),label==='Remove']);
  }
  const libraryCount=Object.keys(plan.viseLibrary||{}).length;
  if(libraryCount)rows.push(['Repair VISE','Restore '+libraryCount+' missing script library files from the matching local bundle.']);
  for(const fix of plan.fixes){
   const src=fix.source==='library'?'Use local package':fix.source==='stash'?'Restore saved files':'Download from GitHub · '+fix.source;
   rows.push([fix.name,src+(fix.requiredBy?.length?' · Required by '+fix.requiredBy.map(x=>x.name).join(', '):'')]);
  }
  if(['vise','vicehook'].includes(plan.frameworkSwap.toFramework)){
   rows.push(['Automatic updates','ViceHub checks managed dependencies every 6 hours when you apply a loadout. Shared packages update through Mod Library.']);
  }
  rows.push(['Existing files','Replacements are backed up. Unmanaged mods can remain active.']);
  if(!await modReview(plan.name,'Apply to '+plan.launcher,rows,(libraryCount||plan.fixes.length)?'Install fixes and apply':'Apply loadout'))return false;
  if(!await api('mod-loadout-apply',{profile:plan.profile,loadout:id,vanilla,revision:plan.revision,installFixes:true}))return false;
  try{localStorage.setItem('vh_home_loadout_'+plan.profile,id)}catch{}
  render();
  toast(plan.name+' applied to '+plan.launcher+'.');
  return true;
 }catch(e){await modReview('Switch paused','No loadout applied.',[['Check setup',e.message,true]]);return false}
}

async function verifyMods(profile,loadout){
 try{
  const r=await fetch('/api/mod-health?'+new URLSearchParams({profile}));
  const d=await r.json();
  if(!r.ok)throw Error(d.error);
  const conflict=d.framework.framework==='conflict';
  const rows=[['Loader',conflict?d.framework.detail:d.framework.label,conflict]];
  for(const row of d.rows)rows.push([row.name,row.issues.join(', ')||'✓ Files and known requirements checked',row.issues.length]);
  if(d.external.length)rows.push(['Outside Vicehub',d.external.join(', ')]);
  const repair=d.rows.some(x=>x.issues.length)&&state.modLoadouts.find(x=>x.id===loadout);
  const name=state.profiles.find(p=>p.id===profile)?.name||'Launcher';
  const files=conflict?[]:d.repairs||[];
  if(files.length)rows.push(['Repair',files.map(x=>x.relative).join(', ')+'. Restore from your library and back up changed files first.']);
  const actions=removeOptions(loadout,profile,d.rows.filter(x=>x.issues.length));
  const seen=new Set();
  if(!conflict&&!files.length&&!repair)for(const row of d.rows)for(const dep of row.missing||[]){
   if(seen.has(dep.id))continue;
   seen.add(dep.id);
   actions.push({label:'Install '+dep.name,run:async()=>{
    if(await api('mod-install-dep',{dep:dep.id,profile,packageId:dep.libraryId,requiredBy:row.mod}))await verifyMods(profile,loadout);
   }});
  }
  const go=await modReview('Mod check · '+name,'This checks files on disk. Confirm behavior in game.',rows,
    conflict?'Resolve loader conflict':files.length?'Repair files ('+files.length+')':repair?'Review repair · '+repair.name:'','',actions);
  if(go&&conflict){
   if(await api('mod-fix-conflict',{profile}))await verifyMods(profile,loadout);
  }else if(go&&files.length){
   if(await api('mod-repair-files',{profile,repairs:files}))await verifyMods(profile,loadout);
  }else if(go&&repair)await reviewLoadout(loadout,profile);
 }catch(e){toast(e.message)}
}

function browseImportTarget(){
 const target=page==='browse'?browseTargetObj():null;
 if(!target)return null;
 return async id=>{
  const pkg=state.packages.find(x=>x.id===id);
  if(!pkg||pkg.kind==='installer'){toast('Run installers manually from Mod Library.');return}
  if(await api('mod-loadout-member',{loadout:target.id,mod:id})){
   toast('Added '+pkg.name+' to '+target.name+'.');
   if(detailPage&&!modDetailOverlay.hidden)renderModPage();
  }
 };
}

const checkingPlay=new Set();
async function reviewBeforePlay(profile){
 if(checkingPlay.has(profile))return false;
 checkingPlay.add(profile);
 try{
  const r=await fetch('/api/mod-health?'+new URLSearchParams({profile,quick:'1'}));
  const d=await r.json();
  if(!r.ok)throw Error(d.error);
  const rows=d.rows.filter(x=>x.issues.length).map(x=>[x.name,x.issues.join(', '),true]);
  if(d.framework.framework==='conflict')rows.unshift(['Loader',d.framework.detail,true]);
  if(!rows.length)return true;
  const choice=await modReview('Check mods before playing','Some mods may not load. You can review them or continue.',rows,'Review mods','Play anyway');
  if(choice==='other')return true;
  if(choice){
   let last='';
   try{last=localStorage.getItem('vh_home_loadout_'+profile)}catch{}
   await verifyMods(profile,last);
  }
  return false;
 }catch(e){
  return Boolean(await modReview('Mod check unavailable','Checks could not finish.',[['Details',e.message,true]],'Play anyway'));
 }finally{checkingPlay.delete(profile)}
}
