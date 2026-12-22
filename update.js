// Vicehub's own version, in the footer, and the bar that offers an update.
let appInfo=null,appUpdating=false;
const appBar=document.createElement('div');appBar.id='appUpdate';document.getElementById('content').before(appBar);
const appFoot=document.createElement('span');document.querySelector('footer').prepend(appFoot);
function drawAppUpdate(){const i=appInfo;if(!i)return;
 appFoot.innerHTML=`Vicehub ${esc(i.version)} · <button data-appcheck style="padding:3px 9px;font-size:12px">Check for updates</button>`;
 const r=i.result||{};let html='';
 if(appUpdating)html=`<div><strong>Updating Vicehub…</strong><span class="small">It will close and open again by itself. This takes about a minute.</span></div>`;
 else if(r.ok===false)html=`<div><strong>The update didn't finish, so your previous version was restored</strong><span class="small">${esc(r.error||'')}</span></div><div class="actions"><button data-appdismiss>Dismiss</button></div>`;
 else if(r.ok&&r.version===i.version)html=`<div><strong>Vicehub was updated to ${esc(i.version)}</strong><span class="small"><a href="${esc(i.changes)}" target="_blank" rel="noopener noreferrer">See what changed ↗</a></span></div><div class="actions"><button data-appdismiss>Dismiss</button></div>`;
 else if(i.available)html=`<div><strong>Vicehub ${esc(i.latest)} is available</strong><span class="small">${i.blocked?esc(i.blocked):`You have ${esc(i.version)}. Your saves, mods and settings are kept.`} <a href="${esc(i.changes)}" target="_blank" rel="noopener noreferrer">See what changed ↗</a></span></div>${i.blocked?'':'<div class="actions"><button class="primary" data-appinstall>Update and restart</button></div>'}`;
 appBar.innerHTML=html?`<div class="row">${html}</div>`:''}
async function appCheck(force=false){try{const r=await fetch('/api/app-update'+(force?'?refresh=1':''));const d=await r.json();if(!r.ok)throw Error(d.error);appInfo=d;drawAppUpdate();if(force)toast(d.error||(d.available?`Vicehub ${d.latest} is available.`:'Vicehub is up to date.'))}catch(e){if(force)toast(e.message)}}
async function appPost(action){const r=await fetch('/api/'+action,{method:'POST',headers:{'Content-Type':'application/json','X-Hub-Token':state.token},body:'{}'});const d=await r.json();if(!r.ok)throw Error(d.error);return d}
document.addEventListener('click',async e=>{const b=e.target.closest('button');if(!b)return;
 if('appcheck' in b.dataset)appCheck(true);
 if('appdismiss' in b.dataset){try{await appPost('app-update-dismiss');await appCheck()}catch(x){toast(x.message)}}
 if('appinstall' in b.dataset&&!appUpdating&&confirm('Vicehub will close, update and open again. Finish any recording first. Continue?')){appUpdating=true;drawAppUpdate();
  try{await appPost('app-update-install');
   // The desktop window closes itself, which also stops the service. In a browser, stop the service directly.
   if(window.chrome?.webview)window.chrome.webview.postMessage({type:'hub-close'});else{await appPost('shutdown');appBar.innerHTML='<div class="row"><div><strong>Vicehub is updating</strong><span class="small">It will open in its own window. You can close this tab.</span></div></div>'}}
  catch(x){appUpdating=false;drawAppUpdate();toast(x.message)}}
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
