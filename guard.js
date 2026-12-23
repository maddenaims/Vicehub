/* Vicehub click guard: makes it obvious when the hub is working and stops spam clicks from starting the same thing twice.
 *  - An identical POST to /api/ that is already running is not sent again; the second caller gets the first one's answer.
 *  - The button you pressed shows a spinner and ignores clicks until its action finishes.
 *  - A slim bar and a "Working..." note show whenever an action is running.
 */
(function(){
'use strict';
if(window.__vhGuard)return;
const nativeFetch=window.fetch.bind(window);
// Background saves and settings tweaks stay quiet: no bar, no busy button.
const QUIET=/^\/api\/(hub-|proj-save-editor|loadout-intro-seen|app-update-dismiss|launcher-open-folder|pick-path)/;
const LABELS={
 'launch':'Starting the game','save-launch':'Starting the game','stop-game':'Closing the game',
 'mod-install':'Installing mod','mod-remove':'Removing mod','mod-delete':'Deleting mod','mod-download':'Downloading mod','mod-upload':'Adding mod',
 'mod-loadout-apply':'Applying loadout','mod-toggle':'Switching the mod','mod-trainer':'Setting up the trainer','mod-repair-files':'Repairing mod files','mod-install-dep':'Installing requirement',
 'mod-github-add':'Adding mod from GitHub','mod-github-check':'Checking for updates','mod-github-update':'Updating mod','mod-check':'Checking for updates','mod-update':'Updating mods',
 'launcher-update':'Updating launcher','launcher-rollback':'Rolling back launcher','launcher-check-updates':'Checking for updates',
 'launcher-install-start':'Installing launcher','find-launchers':'Looking for launchers','profile':'Saving launcher',
 'profile-delete':'Removing launcher','profile-remove':'Removing launcher','restore':'Restoring save','snapshot':'Capturing save',
 'app-update-install':'Updating Vicehub','import-zip':'Importing','image-inpaint':'Editing image','image-gen-inpaint':'Generating image'
};
let active=0;const labels=new Map();   // id -> label
const inflight=new Map();             // request key -> shared fetch promise
const busySigs=new Map();             // button signature -> count of running actions
let seq=0,lastBtn=null,noteTimer=0,bar=null,note=null;

function ensureUi(){
 if(bar||!document.body)return;
 const st=document.createElement('style');
 st.textContent=
  '#vhWorkBar{position:fixed;left:0;right:0;top:0;height:3px;z-index:99999;pointer-events:none;opacity:0;transition:opacity .15s;overflow:hidden}'+
  'html.vh-working #vhWorkBar{opacity:1}'+
  '#vhWorkBar:after{content:"";position:absolute;top:0;bottom:0;width:35%;background:var(--accent,#bded94);box-shadow:0 0 10px var(--accent,#bded94);animation:vhWorkSlide 1.1s ease-in-out infinite}'+
  '@keyframes vhWorkSlide{from{left:-35%}to{left:100%}}'+
  '#vhWorkNote{position:fixed;left:18px;bottom:18px;z-index:99999;display:flex;gap:9px;align-items:center;padding:9px 14px;border-radius:10px;background:rgba(18,23,30,.94);border:1px solid var(--line,#303741);color:var(--text,#edf0ed);font-size:13px;box-shadow:0 8px 24px rgba(0,0,0,.4);opacity:0;transform:translateY(8px);pointer-events:none;transition:opacity .18s,transform .18s}'+
  '#vhWorkNote.show{opacity:1;transform:none}'+
  '#vhWorkNote.nudge{animation:vhWorkNudge .35s}'+
  '@keyframes vhWorkNudge{30%{transform:translateX(5px)}60%{transform:translateX(-4px)}}'+
  '#vhWorkNote i{width:13px;height:13px;border-radius:50%;border:2px solid rgba(255,255,255,.25);border-top-color:var(--accent,#bded94);animation:vhSpin .7s linear infinite}'+
  '@keyframes vhSpin{to{transform:rotate(360deg)}}'+
  'html.vh-working button:not(:disabled){cursor:progress}'+
  '.vh-busy{pointer-events:none!important;opacity:.7;position:relative}'+
  '.vh-busy:before{content:"";display:inline-block;width:11px;height:11px;margin-right:7px;vertical-align:-1px;border-radius:50%;border:2px solid rgba(255,255,255,.3);border-top-color:currentColor;animation:vhSpin .7s linear infinite}'+
  '@media(prefers-reduced-motion:reduce){#vhWorkBar:after,#vhWorkNote i,.vh-busy:before{animation-duration:3s}}';
 document.head.appendChild(st);
 bar=document.createElement('div');bar.id='vhWorkBar';bar.setAttribute('aria-hidden','true');
 note=document.createElement('div');note.id='vhWorkNote';note.setAttribute('role','status');note.setAttribute('aria-live','polite');
 note.innerHTML='<i></i><span></span>';
 document.body.append(bar,note);
}
function refresh(){
 ensureUi();
 if(!note)return;
 document.documentElement.classList.toggle('vh-working',active>0);
 clearTimeout(noteTimer);
 if(!active){note.classList.remove('show');return}
 // Short actions finish before the note would appear, so it never flashes.
 noteTimer=setTimeout(()=>{if(!active)return;const first=[...labels.values()][0]||'Working';note.lastChild.textContent=first+'…'+(active>1?' (+'+(active-1)+' more)':'')+' Please wait.';note.classList.add('show')},450);
}
function nudge(msg){
 ensureUi();
 if(!note)return;
 if(msg)note.lastChild.textContent=msg;
 note.classList.add('show');note.classList.remove('nudge');void note.offsetWidth;note.classList.add('nudge');
 clearTimeout(noteTimer);if(!active)noteTimer=setTimeout(()=>note.classList.remove('show'),1800);
}
const BTN='button,[role="button"],input[type="button"],input[type="submit"],a.btn,.btn';
function sigOf(el){
 if(!el)return '';
 if(el.id)return '#'+el.id;
 // Text, data attributes and position, so the same button is still recognised after the page redraws, but a different row's button is not.
 let path='',n=el;
 for(let i=0;i<6&&n&&n.parentElement;i++,n=n.parentElement)path+=Array.prototype.indexOf.call(n.parentElement.children,n)+'.';
 return el.tagName+'|'+(el.textContent||'').trim().slice(0,60)+'|'+JSON.stringify(Object.assign({},el.dataset))+'|'+path;
}
document.addEventListener('click',e=>{
 const b=e.target&&e.target.closest?e.target.closest(BTN):null;
 if(!b)return;
 if(busySigs.has(sigOf(b))){
  // Same button as a running action (even after the page redrew): swallow the click.
  e.preventDefault();e.stopImmediatePropagation();nudge('Still working on that — one moment.');return;
 }
 lastBtn={el:b,t:performance.now()};
},true);

function actionOf(url){
 try{const u=new URL(url,location.href);if(u.origin!==location.origin||!u.pathname.startsWith('/api/'))return null;return u}catch(_){return null}
}
function labelFor(path){const a=path.replace(/^\/api\//,'');return LABELS[a]||(a.startsWith('proj-')?'Working on your project':a.startsWith('rec-')?'Updating recordings':'Working')}
function claimButton(){
 const lb=lastBtn;lastBtn=null;
 if(!lb||!lb.el.isConnected||performance.now()-lb.t>2500)return null;
 const sig=sigOf(lb.el);if(!sig||busySigs.has(sig))return null;
 busySigs.set(sig,1);lb.el.classList.add('vh-busy');lb.el.setAttribute('aria-busy','true');
 return {el:lb.el,sig};
}
function releaseButton(c){
 if(!c)return;
 busySigs.delete(c.sig);
 if(c.el.isConnected){c.el.classList.remove('vh-busy');c.el.removeAttribute('aria-busy')}
}
function keyOf(u,init){
 const b=init&&init.body;
 if(typeof b==='string')return u.pathname+u.search+'|'+b;
 if(b&&typeof b.size==='number')return u.pathname+u.search+'|'+b.size+'|'+(b.name||'');
 return null;
}
window.fetch=function(input,init){
 const method=String((init&&init.method)||(input&&input.method)||'GET').toUpperCase();
 const url=typeof input==='string'?input:(input&&input.url)||String(input);
 const u=actionOf(url);
 if(method!=='POST'||!u)return nativeFetch(input,init);
 const key=typeof input==='string'?keyOf(u,init):null;
 const quiet=QUIET.test(u.pathname);
 if(key&&inflight.has(key)){
  if(!quiet)nudge('That is already running — one moment.');
  return inflight.get(key).then(r=>r.clone());
 }
 const id=++seq,btn=quiet?null:claimButton();
 if(!quiet){active++;labels.set(id,labelFor(u.pathname));refresh()}
 const p=nativeFetch(input,init);
 if(key)inflight.set(key,p);
 const done=()=>{
  if(key&&inflight.get(key)===p)inflight.delete(key);
  releaseButton(btn);
  if(!quiet){active=Math.max(0,active-1);labels.delete(id);refresh()}
 };
 p.then(done,done);
 return key?p.then(r=>r.clone()):p;
};
window.__vhGuard={nudge,isBusy:()=>active>0};
window.vhBusyNudge=()=>nudge('Still working on the last action — one moment.');
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',ensureUi);else ensureUi();
})();
