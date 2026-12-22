// Global Command Palette (Ctrl+K) and WebView2 Gamepad / Controller Navigation.
(()=>{
const pal=document.createElement('dialog');
pal.id='cmdPalette';
pal.style.cssText='width:min(640px,92vw);padding:0;border-radius:14px;overflow:hidden;border:1px solid var(--line);background:var(--panel);color:var(--text)';
pal.innerHTML=`<div style="padding:14px 16px;border-bottom:1px solid var(--line);display:flex;align-items:center;gap:10px"><span style="color:var(--accent);font-weight:700">⌘</span><input id="cmdInput" placeholder="Search launchers, mods, loadouts, saves, or actions… (Esc to close)" autocomplete="off" style="border:0;background:transparent;padding:4px 0;margin:0;flex:1;font-size:15px;outline:none"><span class="small">↑↓ Enter</span></div><div id="cmdList" style="max-height:52vh;overflow:auto;padding:8px"></div>`;
document.body.appendChild(pal);

let cmdItems=[],cmdIdx=0;
function buildCommands(){
 const items=[];
 const running=state?.runningGame?.running;
 if(running){
  items.push({label:'Stop running game ('+(state.runningGame.title||state.runningGame.process||'Game')+')',meta:'Action',run:()=>api('stop-game',{})});
 }
 for(const p of (state?.profiles||[])){
  items.push({label:`Play ${p.name}`,meta:'Launch',run:()=>api('launch',{id:p.id,direct:true})});
  items.push({label:`Launch ${p.name} in Safe Mode (No Mods)`,meta:'Safe Mode',run:()=>api('launch',{id:p.id,direct:true,safeMode:true})});
 }
 for(const l of (state?.modLoadouts||[])){
  items.push({label:`Switch loadout: ${l.name} (${l.launcher})`,meta:'Mod Loadout',run:async()=>{if(confirm(`Switch ${l.launcher} to loadout "${l.name}"?`))await api('mod-loadout-apply',{loadout:l.id})}});
 }
 for(const [pg,lbl] of [['home','Go to Home'],['saves','Go to Saves'],['mods','Go to Mod Library'],['browse','Go to Browse Mods'],['settings','Go to Settings'],['recordings','Go to Recordings'],['fastermp','Go to FasterMP'],['tools','Go to Tools, Health & Benchmarks']]){
  items.push({label:lbl,meta:'Page',run:()=>{page=pg;render()}});
 }
 items.push({label:'Run System Health Check (Doctor)',meta:'Tools',run:()=>{page='tools';render();const b=document.querySelector('[data-diag-tab="doctor"]');if(b)b.click()}});
 items.push({label:'Open Crash Drawer & Logs',meta:'Tools',run:()=>{if(typeof openCrashDrawer==='function')openCrashDrawer()}});
 items.push({label:'Compare CapFrameX Benchmarks',meta:'Tools',run:()=>{page='tools';render();const b=document.querySelector('[data-diag-tab="bench"]');if(b)b.click()}});
 items.push({label:'Hub Backup & Restore Wizard',meta:'Tools',run:()=>{page='tools';render();const b=document.querySelector('[data-diag-tab="backup"]');if(b)b.click()}});
 for(const m of (state?.packages||[]).slice(0,40)){
  items.push({label:`Mod: ${m.name}`,meta:'Mod Library',run:()=>{page='mods';librarySelected=m.id;render()}});
 }
 return items;
}

function renderCmdList(){
 const q=($('#cmdInput')?.value||'').trim().toLowerCase();
 const all=buildCommands();
 cmdItems=q?all.filter(x=>(x.label+' '+x.meta).toLowerCase().includes(q)):all;
 cmdIdx=Math.min(cmdIdx,Math.max(0,cmdItems.length-1));
 const box=$('#cmdList');
 if(!box)return;
 box.innerHTML=cmdItems.slice(0,30).map((it,i)=>`<button type="button" data-cmd-idx="${i}" style="width:100%;display:flex;justify-content:space-between;align-items:center;text-align:left;padding:10px 12px;border-radius:8px;border:0;margin:2px 0;background:${i===cmdIdx?'rgba(189,237,148,.16)':'transparent'};color:var(--text)"><span>${esc(it.label)}</span><span class="small" style="color:${i===cmdIdx?'var(--accent)':'var(--muted)'}">${esc(it.meta)}</span></button>`).join('')||'<div class="small" style="padding:14px">No matching commands.</div>';
}

window.openCommandPalette=function(){
 if(!pal.open){pal.showModal();$('#cmdInput').value='';cmdIdx=0;renderCmdList();setTimeout(()=>$('#cmdInput').focus(),10)}
 else pal.close();
};

$('#cmdInput').addEventListener('input',()=>{cmdIdx=0;renderCmdList()});
$('#cmdInput').addEventListener('keydown',e=>{
 if(e.key==='ArrowDown'){e.preventDefault();cmdIdx=Math.min(cmdIdx+1,Math.max(0,cmdItems.length-1));renderCmdList()}
 else if(e.key==='ArrowUp'){e.preventDefault();cmdIdx=Math.max(0,cmdIdx-1);renderCmdList()}
 else if(e.key==='Enter'){e.preventDefault();const it=cmdItems[cmdIdx];if(it){pal.close();it.run()}}
});
$('#cmdList').addEventListener('click',e=>{
 const b=e.target.closest('button[data-cmd-idx]');if(!b)return;
 const it=cmdItems[+b.dataset.cmdIdx];if(it){pal.close();it.run()}
});
document.addEventListener('keydown',e=>{
 if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();window.openCommandPalette()}
});

// ---- Native WebView2 Gamepad / Controller Navigation ----
let gpFocusIdx=0,gpLastMove=0,gpPrevBtns=[],gpBadge=null;
function ensureGpBadge(connected){
 if(connected&&!gpBadge){
  gpBadge=document.createElement('div');
  gpBadge.style.cssText='position:fixed;bottom:14px;right:16px;z-index:900;background:rgba(16,22,28,.9);border:1px solid var(--accent);color:var(--accent);padding:5px 11px;border-radius:999px;font-size:12px;pointer-events:none';
  gpBadge.textContent='🎮 Controller · D-Pad Move · A Play · X Safe Mode · Y Search';
  document.body.appendChild(gpBadge);
 }else if(!connected&&gpBadge){gpBadge.remove();gpBadge=null}
}
function gpCards(){return [...document.querySelectorAll('.home-launcher-card')]}
function highlightGpCard(){
 const cards=gpCards();
 cards.forEach((c,i)=>{c.style.outline=i===gpFocusIdx?'2px solid var(--accent)':'';c.style.outlineOffset=i===gpFocusIdx?'3px':''});
 if(cards[gpFocusIdx])cards[gpFocusIdx].scrollIntoView({block:'nearest',behavior:'smooth'});
}
function pollGamepad(){
 const enabled=state?.desktopPrefs?.gamepadEnabled!==false;
 const pads=enabled&&navigator.getGamepads?[...navigator.getGamepads()].filter(Boolean):[];
 ensureGpBadge(pads.length>0);
 if(pads.length>0){
  const gp=pads[0],now=performance.now();
  const btns=gp.buttons.map(b=>!!b.pressed);
  const justPressed=i=>btns[i]&&!gpPrevBtns[i];
  const ax=gp.axes[0]||0,ay=gp.axes[1]||0;
  const moveRight=btns[15]||ax>0.6,moveLeft=btns[14]||ax<-0.6,moveDown=btns[13]||ay>0.6,moveUp=btns[12]||ay<-0.6;
  const cards=gpCards();
  if(cards.length&&(moveRight||moveLeft||moveDown||moveUp)&&now-gpLastMove>190){
   gpLastMove=now;
   if(moveRight||moveDown)gpFocusIdx=(gpFocusIdx+1)%cards.length;
   else gpFocusIdx=(gpFocusIdx-1+cards.length)%cards.length;
   highlightGpCard();
  }
  if(justPressed(0)&&cards[gpFocusIdx]){ // A button -> Play
   const playBtn=cards[gpFocusIdx].querySelector('button.primary, button[data-launch]');
   if(playBtn)playBtn.click();
  }
  if(justPressed(2)&&cards[gpFocusIdx]){ // X button -> Safe Mode
   const pid=cards[gpFocusIdx].dataset.profileId;
   if(pid&&confirm('Launch in Safe Mode (No Mods)?'))api('launch',{id:pid,direct:true,safeMode:true});
  }
  if(justPressed(3)){window.openCommandPalette()} // Y button -> Command Palette
  if(justPressed(1)&&pal.open){pal.close()} // B button -> Close Palette
  gpPrevBtns=btns;
 }
 requestAnimationFrame(pollGamepad);
}
if(typeof requestAnimationFrame==='function')requestAnimationFrame(pollGamepad);
})();
