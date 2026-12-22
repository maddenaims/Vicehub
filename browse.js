let browseResults=null,browseQuery='',browseLoading=false,packageSource='',detailPage=null,detailLoading=false,detailTab='Description',browsePosition=0;
let detailLoadSeq=0,detailAbortCtrl=null,detailOriginTile=null,detailLoaderEl=null,detailClosingTimer=null;
let librarySearch='',libraryLauncher='',libraryStatus='all',libraryFramework='all',libraryOrder='newest',librarySelected=null;
let discoveredMods=null,discoveringMods=false;
async function refreshDiscoveredMods(){discoveringMods=true;try{const r=await fetch("/api/mod-discover");const d=await r.json();if(!r.ok)throw Error(d.error);discoveredMods=d.mods}catch(e){discoveredMods=[];toast(e.message)}finally{discoveringMods=false;if(page==='mods')renderLibrary()}}
const zipPicker=document.createElement('input');zipPicker.type='file';zipPicker.accept='.zip,.exe';zipPicker.hidden=true;document.body.append(zipPicker);
zipPicker.onchange=async()=>{const f=zipPicker.files[0];if(!f)return;if(f.size>16*1024**3){toast('Mod file limit is 16 GB.');return}const isExe=/\.exe$/i.test(f.name);const name=prompt('Mod name:',detailPage?.name||f.name.replace(/\.(zip|exe)$/i,''));if(!name)return;try{const r=await fetch('/api/mod-upload?'+new URLSearchParams({name,filename:f.name,source:packageSource}),{method:'POST',headers:{'X-Hub-Token':state.token},body:f});const d=await r.json();if(!r.ok)throw Error(d.error);state=d;closeModDetail(true);page='mods';librarySelected=d.packages.at(-1)?.id||null;render();toast(isExe?'Added EXE installer to your mod library. Click Run installer when ready.':'Added to your mod library. Review it and choose a launcher to install.')}catch(e){toast(e.message)}finally{zipPicker.value=''}};
function pickZIP(source=''){packageSource=source;zipPicker.click()}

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

function renderBrowse(){
 const result=browseResults||{items:[],categories:[],pages:[]};
 $('#content').innerHTML=`<div class="catalogue-toolbar"><input id="browseQuery" placeholder="Search mods by name…" value="${esc(browseQuery)}"><button id="searchMods" class="primary">Search</button><button id="allMods">All mods</button><button id="uploadMod">Import ZIP / EXE</button><button id="addGithub">Add from GitHub</button></div><div class="sectionhead"><select id="modCategory" style="max-width:380px"><option value="">Browse categories</option>${(result.categories||[]).map(c=>`<option value="${esc(c.url)}">${esc(c.url.includes('/jsf/')?c.url.split('/categories/')[1].split('/')[0]+' / ':'')}${esc(c.name)}</option>`).join('')}</select><a href="https://gta6-mods.fr/en/mods/" target="_blank" rel="noopener noreferrer">Website ↗</a></div>${result.message?`<div class="notice">${esc(result.message)}</div>`:''}<div class="pagination" id="modPager"></div><div class="mod-grid">${browseLoading?'<div class="empty">Loading catalogue…</div>':''}</div><p class="small" id="modFoot"><span id="modCount"></span> · Select a mod to read its description, installation instructions and download options.</p>`;
 $('#browseQuery').onkeydown=e=>{if(e.key==='Enter')searchMods()};$('#modCategory').onchange=e=>{if(e.target.value)searchMods(e.target.value)};modFill();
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
 const ghBox=ghPrimary?`<div class="download-option"><strong>GitHub · <a href="${esc(ghPrimary.url)}" target="_blank" rel="noopener noreferrer">${esc(ghPrimary.repo)} ↗</a></strong>${ghExisting?`<p class="small">Already in your library (${esc(ghExisting.github.tag)})${ghExisting.latest?.available?' · Update '+esc(ghExisting.latest.tag)+' available':' · Tracking updates'}.</p><div class="actions" style="margin-top:4px"><button data-openlib="${ghExisting.id}">Manage in library →</button>${ghExisting.latest?.available?`<button class="primary" data-modupdate="${ghExisting.id}">Update</button>`:''}</div>`:`<p class="small">1-click install from GitHub. Adds the latest release to your library and tracks future updates.</p><button class="primary" data-ghquick="${esc(ghPrimary.link||ghPrimary.url)}">Install from GitHub</button><button data-ghbrowse="${esc(ghPrimary.url)}">Choose version</button>`}</div>`:'';
 modModalBody.innerHTML=`<div class="mod-detail-heading"><div><h1 id="modModalTitle">${esc(d.name)}</h1><p>${esc(d.author?'By '+d.author:'')}${d.published?' · Published '+esc(d.published):''}</p></div><a href="${esc(d.url)}" target="_blank" rel="noopener noreferrer">Original website ↗</a></div>${d.message?`<div class="notice">${esc(d.message)}</div>`:''}<div class="mod-detail-layout"><div>${(d.images||[]).length?`<img class="mod-hero" id="modHero" src="${esc(d.images[0])}" alt="${esc(d.name)}" referrerpolicy="no-referrer"><div class="mod-thumbs">${d.images.length>1?d.images.map(src=>`<button data-modimage="${esc(src)}"><img src="${esc(src)}" alt="View screenshot" loading="lazy"></button>`).join(''):''}</div>`:''}<div class="mod-tabs">${(d.tabs||[]).map(t=>`<button class="${t.name===detailTab?'primary':''}" data-detailtab="${esc(t.name)}">${esc(t.name)}</button>`).join('')}</div><article class="mod-article">${tab?.available?formatModArticleHtml(tab.html):'<p>This section is loaded dynamically by the website. Use Original website to read it there.</p>'}</article><section class="mod-comments" id="modComments"></section></div><aside class="mod-download-panel"><h2>Get this mod</h2><p class="small">Read Installation before choosing a download. Some mods have different packages for different launchers.</p>${ghBox}${(d.downloads||[]).map((f,i)=>`<div class="download-option"><strong>${esc(f.name.replace(/\s+\d[\d,.]* downloads.*$/i,''))}</strong>${(f.external||f.page)?`<p class="small">${f.external?"The website sends this download to the author's release page.":"Continue through the website's download page, then import the downloaded ZIP or EXE."}</p><a class="button-link" href="${esc(f.url)}" target="_blank" rel="noopener noreferrer">${f.external?'Open author downloads ↗':'Open download page ↗'}</a>`:`<button data-detaildownload="${i}" class="primary">Download ${f.exe?'EXE':'ZIP'} to hub</button><a href="${esc(f.url)}" target="_blank" rel="noopener noreferrer">Open download ↗</a>`}</div>`).join('')||'<p class="small">Open the original page for download options.</p>'}<button id="importDetailZIP" style="width:100%;margin-top:18px">Import downloaded ZIP / EXE</button><p class="small">ZIPs and EXE installers are retained in your library. Installing into a launcher is a separate step.</p><button data-page="mods" style="width:100%">Go to my library →</button></aside></div>`;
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
function renderModLoadoutsPanel(){
 const profiles=state.profiles||[];
 if(!profiles.length)return '';
 const allLoadouts=state.modLoadouts||[];
 const loadouts=libraryLauncher?allLoadouts.filter(l=>l.profile===libraryLauncher):allLoadouts;
 const activeProfileId=libraryLauncher||profiles[0]?.id||'';
 return `<details class="card" style="padding:16px 18px;margin:14px 0" ${loadouts.length?'open':''}><summary style="display:flex;align-items:center;justify-content:space-between;gap:12px;cursor:pointer;list-style:none"><span><strong>Mod Loadouts (Profiles)</strong> <span class="small" style="margin-left:8px">${loadouts.length} saved · switch full mod sets in one click</span></span></summary><div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:12px 0"><select id="loadoutCaptureProfile" style="width:auto;min-width:160px">${profiles.map(p=>`<option value="${p.id}" ${p.id===activeProfileId?'selected':''}>${esc(p.name)}</option>`).join('')}</select><button type="button" id="saveCurrentLoadout" class="primary">+ Save current mods as loadout</button><button type="button" id="saveCleanLoadout">+ Save clean (no mods) loadout</button></div>${loadouts.length?loadouts.map(l=>`<div class="row"><div><div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap"><strong>${esc(l.name)}</strong><span class="small">${esc(l.launcher)}</span>${l.active?'<span class="fw-pill fw-any">Active</span>':''}${l.missingCount?`<span class="fw-pill fw-conflict" title="Some mods in this loadout were deleted from the hub">${l.missingCount} missing</span>`:''}</div><span class="small">${l.count?l.count+' mod'+(l.count===1?'':'s')+' · '+l.mods.slice(0,5).map(x=>esc(x.name)).join(', ')+(l.mods.length>5?'…':''):'Clean / Vanilla (0 hub mods)'}</span></div><div class="actions"><button type="button" class="${l.active?'':'primary'}" data-applyloadout="${l.id}" ${!l.profileExists?'disabled':''}>${l.active?'Re-apply':'Switch to loadout'}</button><button type="button" data-renameloadout="${l.id}" data-loadoutname="${esc(l.name)}">Rename</button><button type="button" data-deleteloadout="${l.id}" data-loadoutname="${esc(l.name)}">Delete</button></div></div>`).join(''):'<p class="small" style="margin:6px 0 0">No loadouts saved yet. Save your current setup (or a Clean / FasterMP loadout) to switch mod sets in one click without losing your edited mod configs.</p>'}</details>`;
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
 $('#content').innerHTML=`<div class="library-summary"><div><strong>${all.length}</strong><span>Stored mods</span></div><div><strong>${all.filter(m=>m.installations.length).length}</strong><span>Installed somewhere</span></div><div><strong>${(state.modLoadouts||[]).length}</strong><span>Mod loadouts</span></div><div><strong>${(all.reduce((s,m)=>s+m.bytes,0)/1048576).toFixed(1)} MB</strong><span>Retained packages</span></div></div>${libraryConflictBanners()}${renderModLoadoutsPanel()}${renderFileConflictsPanel()}<div class="catalogue-toolbar"><input id="librarySearch" placeholder="Search name, source or files…" value="${esc(librarySearch)}"><select id="libraryLauncher"><option value="">Every launcher</option>${state.profiles.map(p=>`<option value="${p.id}" ${p.id===libraryLauncher?'selected':''}>${esc(p.name)}</option>`).join('')}</select><select id="libraryFramework"><option value="all">All frameworks</option><option value="vicehook">ViceHook compatible</option><option value="vise">VISE compatible</option><option value="any">Universal only</option></select><select id="libraryStatus"><option value="all">All packages</option><option value="installed">Installed</option><option value="stored">Stored only</option></select><select id="libraryOrder"><option value="newest">Newest first</option><option value="name">Name A–Z</option></select><button id="openModsFolder" title="Every mod ZIP or EXE under its own name, ready to copy and send">Open mods folder ↗</button><button id="scanExistingMods">Refresh installed mods</button><button id="uploadMod">+ Import ZIP / EXE</button><button id="addGithub">+ Add from GitHub</button></div>${ghLibraryBar()}<div class="sectionhead"><span class="small">${items.length} packages shown</span><button data-page="browse">Discover mods ↗</button></div><div class="mod-grid">${items.map(m=>{const isExe=m.kind==='installer';return `<article class="card"><div class="body"><div class="package-badge" style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap"><span>${isExe?'EXE INSTALLER · ':''}${m.installations.length?'● Installed':'○ Stored in hub'}${m.pendingRun?' · <span style="color:var(--text)">Run update</span>':''}${ghBadge(m)}</span>${modCompatPill(m)}</div><button class="title-button" data-librarymod="${m.id}">${esc(m.name)}</button>${ghReleaseLine(m)}<p class="small">${isExe?esc(m.installer||m.files[0]||'installer.exe'):m.files.length+' files'} · ${(m.bytes/1048576).toFixed(1)} MB</p><p class="small">${m.installations.length?m.installations.map(i=>esc(i.launcher)).join('<br>'):isExe?'Run installer to install or update':'Ready to install into a launcher'}</p><div class="actions"><button data-librarymod="${m.id}">Manage mod →</button>${ghCardUpdateBtn(m)}${isExe?`<button data-runinstaller="${m.id}" ${m.latest?.available?'':'class="primary"'}>Run installer</button>`:`<button data-installmod="${m.id}" ${m.latest?.available?'':'class="primary"'}>Install</button>`}</div></div></article>`}).join('')||`<div class="empty">${all.length?'No mods match these filters.':'Your mod library is ready.<br>Browse the catalogue or import a mod ZIP or EXE to begin.'}</div>`}</div>${discoveredMods?`<details class="card" style="padding:18px;margin:20px 0" ${discoveredMods.length?'open':''}><summary>Installed mods found in launchers · ${discoveredMods.length}</summary><p class="small">Track captures each mod and its matching data folder into the hub without changing installed files, identifies its version, and checks for updates. Shared loader DLLs stay outside the package.</p>${discoveredMods.map(m=>`<div class="row"><div><strong>${esc(m.name)}</strong><span class="small">${esc(m.launcher)} · ${esc(m.file)}${m.version?' · Current release: '+esc(m.version):''}${m.repo?' · GitHub: '+esc(m.repo):m.source?' · Browse Mods':''}</span></div><button class="primary" data-adoptfile="${esc(m.file)}" data-profile="${m.profile}">Track &amp; check updates</button></div>`).join('')||'<p class="small">No untracked mods were found in configured mod folders.</p>'}</details>`:''}<div class="notice">Removing a mod from a launcher keeps its ZIP or EXE here for later. Deleting a hub copy is available after all tracked installations have been removed.</div>`;
 if(discoveredMods===null&&!discoveringMods)refreshDiscoveredMods();ghAutoCheck();
 $('#libraryStatus').value=libraryStatus;$('#libraryFramework').value=libraryFramework;$('#libraryOrder').value=libraryOrder;
 $('#librarySearch').oninput=e=>{const cursor=e.target.selectionStart;librarySearch=e.target.value;renderLibrary();$('#librarySearch').focus();$('#librarySearch').setSelectionRange(cursor,cursor)};
 for(const [id,set]of [['libraryLauncher',v=>libraryLauncher=v],['libraryFramework',v=>libraryFramework=v],['libraryStatus',v=>libraryStatus=v],['libraryOrder',v=>libraryOrder=v]])$('#'+id).onchange=e=>{set(e.target.value);renderLibrary()};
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
function invalidatePlan(){planned=false;$('#confirmInstall').disabled=true;updateInstallCompatBanner();$('#installPreview').textContent=$('#previewInstall').disabled?'Resolve the framework compatibility issue above to install.':'Preview the files before installing.'}
for(const id of ['installProfile','installMode','installPrefix','installAllowOverrides'])$('#'+id).oninput=invalidatePlan;
$('#installAllowOverrides').onchange=invalidatePlan;
$('#previewInstall').onclick=async()=>{invalidatePlan();if($('#previewInstall').disabled)return;try{const r=await fetch('/api/mod-plan?'+new URLSearchParams(installArgs()));const d=await r.json();if(!r.ok)throw Error(d.error);if(d.dependencies)renderInstallDeps(d.dependencies);const skipHtml=(d.skipped&&d.skipped.length)?`<div class="notice" style="margin:8px 0;padding:10px 12px">${d.skipped.map(s=>`Skipped ${esc(s.relative)} (${esc(s.reason)})`).join('<br>')}</div>`:'';$('#installPreview').innerHTML=`<p>${d.files.length} files · ${d.files.filter(f=>f.exists).length} replacements (backed up)</p>${skipHtml}`+d.files.map(f=>`<div class="small" style="padding:5px;overflow-wrap:anywhere">${f.exists?'Replace':'Add'}${f.conflictOwner?` · <span style="color:#ffbe76">Overrides ${esc(f.conflictOwner.name)}</span>`:''}${f.routed==='plugins'||f.routed==='scripts'?` · <span style="color:var(--accent)">→ ${esc(f.routed)}\\</span>`:''} · ${esc(f.target)}</div>`).join('');planned=true;$('#confirmInstall').disabled=false}catch(e){$('#installPreview').textContent=e.message}};
$('#confirmInstall').onclick=async()=>{if(planned&&await api('mod-install',{...installArgs(),allowOverrides:Boolean($('#installAllowOverrides')?.checked)}))modDialog.close()};$('#cancelInstall').onclick=()=>modDialog.close();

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
   if(await api('mod-install-dep',{dep,profile:pid,packageId:pkg})){
    const res=state.depInstall||{};
    toast(`Installed ${res.name||dep} into ${res.launcher||'launcher'} (${res.source||'hub'}).`);
    invalidatePlan();
   }
  }finally{b.disabled=false;b.textContent=orig}
  return;
 }
 if(b.id==='saveCurrentLoadout'||b.id==='saveCleanLoadout'){
  const pid=$('#loadoutCaptureProfile')?.value||libraryLauncher||state.profiles[0]?.id;if(!pid)return;
  const isClean=b.id==='saveCleanLoadout';
  const name=prompt(isClean?'Name for clean (0-mod) loadout:':'Name for current mod loadout:',isClean?'Clean / FasterMP':'My Mod Loadout');
  if(!name)return;
  if(await api('mod-loadout-save',{profile:pid,name:name.trim(),empty:isClean}))toast('Saved loadout "'+name.trim()+'".');
  return;
 }
 if(b.dataset.applyloadout){
  const lid=b.dataset.applyloadout;
  try{
   const r=await fetch('/api/mod-loadout-preview?'+new URLSearchParams({id:lid}));
   const d=await r.json();if(!r.ok)throw Error(d.error);
   const msg=`Switch ${d.launcher} to "${d.name}"?\n\n• Install (${d.toInstall.length}): ${d.toInstall.map(x=>x.name).join(', ')||'None'}\n• Remove (${d.toRemove.length}): ${d.toRemove.map(x=>x.name).join(', ')||'None'}\n• Keep (${d.kept.length}): ${d.kept.map(x=>x.name).join(', ')||'None'}`+(d.missing.length?`\n• Missing from hub: ${d.missing.map(x=>x.name).join(', ')}`:'')+(d.incompatible.length?`\n• Incompatible (skipped): ${d.incompatible.map(x=>x.name).join(', ')}`:'');
   if(!confirm(msg))return;
   if(await api('mod-loadout-apply',{loadout:lid})){
    const res=state.loadoutResult||{};
    toast(`Switched to "${res.name||d.name}": +${(res.installed||[]).length} installed, -${(res.removed||[]).length} removed.`);
   }
  }catch(err){toast(err.message)}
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
 if(b.id==='uploadMod')pickZIP();if(b.id==='importDetailZIP')pickZIP(detailPage?.url||'');
 if(b.dataset.detail)openModPage(b.dataset.detail,b.closest('.mod-tile'));
 if(b.id==='backCatalogue')closeModDetail();
 if(b.dataset.detailtab){detailTab=b.dataset.detailtab;renderModPage()}
 if(b.dataset.modimage){const hero=modModalBody.querySelector('#modHero')||$('#modHero');if(hero)hero.src=b.dataset.modimage}
 if(b.dataset.detaildownload!==undefined){const download=detailPage.downloads[Number(b.dataset.detaildownload)];toast('Downloading package…');await api('mod-download',{url:download.url,name:detailPage.name,source:detailPage.url})}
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
 if(b.dataset.deletemod&&confirm('Permanently delete this mod’s retained hub files?')){if(await api('mod-delete',{mod:b.dataset.deletemod})){librarySelected=null;renderLibrary()}}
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
let modFeed=null,modHubPage=null,modBodyH=0;
function modFeedInit(d){const i=modSiteInfo(d),per=Math.max(1,d.items.length);modFeed={tpl:i.tpl,max:i.max,per,pages:{[i.cur]:d.items},loading:{},first:(i.cur-1)*per,exact:i.cur>=i.max?(i.cur-1)*per+d.items.length:null,cap:0};modHubPage=null}
function modTile(m){return `<article class="mod-tile"><button class="mod-cover" data-detail="${esc(m.url)}" aria-label="View ${esc(m.name)}">${m.image?`<img src="${esc(m.image)}" alt="${esc(m.name)}" loading="lazy" referrerpolicy="no-referrer">`:'<span>◈</span>'}</button><div class="body"><button class="title-button" data-detail="${esc(m.url)}" title="${esc(m.name)}">${esc(m.name)}</button><p class="small">${esc(m.author?'By '+m.author:'GTA6-Mods')}${m.version?' · '+esc(m.version):''}</p><button data-detail="${esc(m.url)}">View mod page →</button></div></article>`}
function modFetchPage(f,n){if(f.pages[n])return Promise.resolve();if(f.loading[n])return f.loading[n];
 return f.loading[n]=fetch('/api/browse?'+new URLSearchParams({url:f.tpl.replace('{n}',n)})).then(r=>r.json().then(d=>{if(!r.ok)throw Error(d.error);f.pages[n]=d.items||[];
  if(n>=f.max||f.pages[n].length<f.per)f.exact=(n-1)*f.per+f.pages[n].length;const i=modSiteInfo(d);if(i.max>f.max&&!f.exact)f.max=i.max})).catch(e=>{f.pages[n]=[];toast(e.message)}).finally(()=>{delete f.loading[n]})}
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
