// Vicehub's own version, in the footer, and the bar that offers an update.
let appInfo=null,appUpdating=false;
const appBar=document.createElement('div');appBar.id='appUpdate';document.getElementById('content').before(appBar);
const appFoot=document.createElement('span');document.querySelector('footer').prepend(appFoot);
let deferredVersion='';
const updatePrompt=document.createElement('dialog');
updatePrompt.setAttribute('aria-labelledby','updatePromptTitle');
updatePrompt.addEventListener('cancel',event=>event.preventDefault());
document.body.append(updatePrompt);

// Patch notes are a few plain bullets. Their "More details: <release page>" line becomes a link.
const patchNotesHtml=text=>esc(text.replace(/\[([^\]]+)\]\(https?:\/\/[^)]+\)/g,'$1'))
 .replace(/More details: (https:\/\/github\.com\/maddenaims\/Vicehub\/releases\/tag\/v[\d.]+)/g,'<a href="$1" target="_blank" rel="noopener noreferrer">See more details ↗</a>');

function showUpdatePrompt(){
 const info=appInfo;
 if(!info?.available||info.blocked||appUpdating||deferredVersion===info.latest)return;
 updatePrompt.innerHTML=`<h2 id="updatePromptTitle">ViceHub ${esc(info.latest)} is available</h2>
  <p>You have ${esc(info.version)}. Finish any recording before restarting.</p>
  <h3>Patch notes</h3>
  <div tabindex="0" aria-label="Patch notes" style="max-height:35vh;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere">${info.patchNotes?patchNotesHtml(info.patchNotes):'Patch notes are unavailable for this version.'}</div>
  <div class="actions"><button data-applater>Update later</button>
  <button class="primary" data-appinstall>Update and restart</button></div>`;
 if(!updatePrompt.open)updatePrompt.showModal();
}

function renderAppVersions(){
 const info=appInfo;
 if(!info)return '<p>Checking available ViceHub versions…</p>';
 const choices=(info.versions||[]).filter(v=>v!==info.version);
 const reason=info.blocked||info.error;
 return `<section class="card" style="padding:20px;margin-bottom:16px"><h3>ViceHub version</h3>
  <p>Installed version: ${esc(info.version)}</p>
  ${reason?`<p class="small">${esc(reason)}</p>`:''}
  ${choices.length?`<label for="appVersionChoice">Switch to version</label><div class="actions">
   <select id="appVersionChoice">${choices.map(v=>`<option>${esc(v)}</option>`).join('')}</select>
   <button data-appswitch ${info.blocked||appUpdating?'disabled':''}>Switch and restart</button></div>`:'<p class="small">No other versions available.</p>'}
  <button data-appcheck>Check for updates</button></section>`;
}
function drawAppUpdate(){const i=appInfo;if(!i)return;
 appFoot.innerHTML=`Vicehub ${esc(i.version)} · <button data-appcheck style="padding:3px 9px;font-size:12px">Check for updates</button>`;
 const r=i.result||{};let html='';
 if(appUpdating)html=`<div><strong>Updating Vicehub…</strong><span class="small">It will close and open again by itself. This takes about a minute.</span></div>`;
 else if(r.ok===false)html=`<div><strong>The update didn't finish, so your previous version was restored</strong><span class="small">${esc(r.error||'')}</span></div><div class="actions"><button data-appdismiss>Dismiss</button></div>`;
 else if(r.ok&&r.version===i.version)html=`<div><strong>Vicehub was updated to ${esc(i.version)}</strong><span class="small"><a href="${esc(i.changes)}" target="_blank" rel="noopener noreferrer">See more details ↗</a></span></div><div class="actions"><button data-appdismiss>Dismiss</button></div>`;
 else if(i.available)html=`<div><strong>Vicehub ${esc(i.latest)} is available</strong><span class="small">${i.blocked?esc(i.blocked):`You have ${esc(i.version)}. Your saves, mods and settings are kept.`} <a href="${esc(i.changes)}" target="_blank" rel="noopener noreferrer">See more details ↗</a></span></div>${i.blocked?'':'<div class="actions"><button class="primary" data-appinstall>Update and restart</button></div>'}`;
 appBar.innerHTML=html?`<div class="row">${html}</div>`:''}
async function appCheck(force=false){try{const r=await fetch('/api/app-update'+(force?'?refresh=1':''));const d=await r.json();if(!r.ok)throw Error(d.error);appInfo=d;drawAppUpdate();const panel=document.getElementById('appVersionsPanel');if(panel)panel.innerHTML=renderAppVersions();if(force)deferredVersion='';showUpdatePrompt();if(force)toast(d.error||(d.available?`Vicehub ${d.latest} is available.`:'Vicehub is up to date.'))}catch(e){if(force)toast(e.message)}}
async function appPost(action,args={}){const r=await fetch('/api/'+action,{method:'POST',headers:{'Content-Type':'application/json','X-Hub-Token':state.token},body:JSON.stringify(args)});const d=await r.json();if(!r.ok)throw Error(d.error);return d}
document.addEventListener('click',async e=>{const b=e.target.closest('button');if(!b)return;
 if('appcheck' in b.dataset)appCheck(true);
 if('appdismiss' in b.dataset){try{await appPost('app-update-dismiss');await appCheck()}catch(x){toast(x.message)}}
 if('applater' in b.dataset){deferredVersion=appInfo.latest;updatePrompt.close();return}
 if(('appinstall' in b.dataset||'appswitch' in b.dataset)&&!appUpdating){
  const version='appswitch' in b.dataset?document.getElementById('appVersionChoice').value:appInfo.latest;
  if('appswitch' in b.dataset&&!confirm(`Switch to ViceHub ${version} and restart now?`))return;
  if(updatePrompt.open)updatePrompt.close();
  appUpdating=true;drawAppUpdate();
  try{await appPost('app-update-install',{version});
   // The desktop window closes itself, which also stops the service. In a browser, stop the service directly.
   if(window.chrome?.webview)window.chrome.webview.postMessage({type:'hub-close'});else{await appPost('shutdown');appBar.innerHTML='<div class="row"><div><strong>Vicehub is updating</strong><span class="small">It will open in its own window. You can close this tab.</span></div></div>'}}
  catch(x){appUpdating=false;drawAppUpdate();showUpdatePrompt();toast(x.message)}}
});
// Keep the invitation local to this installation, even if the desktop port changes.
let introShown=false;
window.offerLoadoutIntro=function(){
 if(introShown||!state?.loadoutIntroPending||page!=='launchers'||busy||state.runningGame?.running||document.querySelector('dialog[open]'))return;
 const dialog=document.createElement('dialog');
 dialog.setAttribute('aria-labelledby','loadoutIntroTitle');
 dialog.style.cssText='width:min(460px,90vw);padding:24px';
 dialog.innerHTML=`<form method="dialog">
  <h2 id="loadoutIntroTitle" style="margin:0">Create a mod loadout</h2>
  <p>Pick any mods from your library and save them together as a named list. You can also add mods from Browse Mods.</p>
  <p>Choose a launcher when you apply the list. ViceHub checks dependencies automatically, shows you what’s missing, and asks before installing fixes. You’ll see any conflicts that need your attention.</p>
  <div class="actions" style="justify-content:flex-end;margin-top:20px">
   <button value="skip">Maybe later</button>
   <button value="create" class="primary">Create loadout</button>
  </div></form>`;
 dialog.addEventListener('close',()=>{
  dialog.remove();
  appPost('loadout-intro-seen').catch(()=>toast('Could not save your preference. This tip may appear again.'));
  if(dialog.returnValue==='create'){
   page='mods';libraryView='loadouts';render();openLoadoutBuilder();
  }
 },{once:true});
 document.body.append(dialog);
 dialog.showModal();
 introShown=true;
};
if(typeof state!=='undefined'&&state)window.offerLoadoutIntro();
appCheck();setInterval(appCheck,6*3600e3);
