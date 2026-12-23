/* My mods: one switch per mod per launcher, one tick box per trainer. A click changes the launcher right away. */
let switchStyleDone=false;
function switchStyle(){
 if(switchStyleDone)return;switchStyleDone=true;
 const st=document.createElement('style');
 st.textContent=`
.sw-wrap{overflow-x:auto;border:1px solid var(--line);border-radius:14px;background:var(--panel);margin-bottom:18px}
.sw-table{width:100%;border-collapse:collapse;table-layout:fixed;min-width:520px}
.sw-table th,.sw-table td{padding:13px 14px;border-bottom:1px solid var(--line);text-align:center;vertical-align:middle}
.sw-table tr:last-child td{border-bottom:0}
.sw-table th:first-child,.sw-table td:first-child{text-align:left;width:38%;overflow-wrap:anywhere}
.sw-table thead th{font-size:15px}
.sw-table thead small,.sw-cell small{display:block;margin-top:5px;font-weight:400;font-size:12px;color:var(--muted)}
.sw-switch{width:56px;height:30px;border-radius:30px;border:1px solid var(--line);background:#0b0e12;position:relative;padding:0;cursor:pointer}
.sw-switch:after{content:"";position:absolute;top:3px;left:3px;width:22px;height:22px;border-radius:50%;background:var(--muted);transition:left .15s}
.sw-switch[aria-checked="true"]{background:var(--accent);border-color:var(--accent)}
.sw-switch[aria-checked="true"]:after{left:29px;background:#101318}
.sw-switch:disabled,.sw-tick:disabled{opacity:.35;cursor:not-allowed}
.sw-tick{width:26px!important;height:26px;margin:0!important;accent-color:var(--accent);cursor:pointer}
.sw-bar{display:flex;gap:10px;flex-wrap:wrap;justify-content:space-between;align-items:center;margin-bottom:14px}
.sw-bar h2{margin:0}`;
 document.head.appendChild(st);
}
function switchHead(first,launchers){
 return `<thead><tr><th scope="col">${first}</th>${launchers.map(l=>`<th scope="col">${esc(l.name)}<small>${esc(l.problem||l.label)}</small></th>`).join('')}</tr></thead>`;
}
function renderSwitches(){
 switchStyle();
 const d=state.modSwitches||{launchers:[],mods:[],trainers:[]};
 if(!d.launchers.length){
  $('#content').innerHTML='<div class="empty">Add a launcher on Home first. Then your mods show up here.</div>';
  return;
 }
 const running=state.runningGame?.running;
 const off=l=>running||Boolean(l.problem);
 const trainers=d.trainers.map(t=>`<tr><td><strong>${esc(t.name)}</strong></td>${d.launchers.map(l=>{
  const c=t.cells[l.id];
  return `<td class="sw-cell"><input type="checkbox" class="sw-tick" data-trainer="${esc(t.id)}" data-profile="${esc(l.id)}" aria-label="${esc(t.name)} on ${esc(l.name)}" ${c.on?'checked':''} ${off(l)?'disabled':''}>${c.on?`<small>Press ${esc(c.key)} in game</small>`:''}${c.note?`<small>${esc(c.note)}</small>`:''}</td>`}).join('')}</tr>`).join('');
 const mods=d.mods.map(m=>`<tr><td><strong>${esc(m.name)}</strong></td>${d.launchers.map(l=>{
  const c=m.cells[l.id];
  return `<td class="sw-cell"><button type="button" class="sw-switch" role="switch" aria-checked="${c.on}" data-mod="${esc(m.id)}" data-profile="${esc(l.id)}" aria-label="${esc(m.name)} on ${esc(l.name)}" ${off(l)?'disabled':''}></button>${c.note?`<small>${esc(c.note)}</small>`:''}</td>`}).join('')}</tr>`).join('');
 $('#content').innerHTML=(running?'<div class="notice">The game is open. Close it to change mods.</div>':'')+
  `<div class="sw-bar"><h2>Trainers</h2></div><div class="sw-wrap"><table class="sw-table">${switchHead('Tick to use',d.launchers)}<tbody>${trainers}</tbody></table></div>`+
  `<div class="sw-bar"><h2>Mods</h2><div><button type="button" id="swSets">Saved sets</button> <button type="button" data-page="browse">Get more mods</button> <button type="button" class="primary" id="swAdd">+ Add a mod file</button></div></div>`+
  (d.mods.length?`<div class="sw-wrap"><table class="sw-table">${switchHead('On or off',d.launchers)}<tbody>${mods}</tbody></table></div>`:'<div class="empty">No mods yet. Press “Add a mod file” and pick the ZIP you downloaded.</div>');
 $('#swAdd').onclick=()=>pickZIP('',async()=>{render();toast('Added. Now flip its switch on.')});
 $('#swSets').onclick=()=>{libraryView='loadouts';page='mods';render()};
 document.querySelectorAll('.sw-switch').forEach(b=>b.onclick=()=>flipSwitch('mod-toggle',{profile:b.dataset.profile,mod:b.dataset.mod,on:b.getAttribute('aria-checked')!=='true'}));
 document.querySelectorAll('.sw-tick').forEach(b=>b.onchange=()=>flipSwitch('mod-trainer',{profile:b.dataset.profile,trainer:b.dataset.trainer,on:b.checked}));
}
async function flipSwitch(action,args){
 const ok=await api(action,args);
 if(!ok){render();return}
 const result=state.switchResult;
 delete state.switchResult;
 if(!result)return;
 if(!result.choice){toast(result.message);return}
 const c=result.choice;
 const yes=await modReview(c.title,c.text,c.turnsOff.map(name=>[name,'Turns off',true]),c.button);
 if(yes)await flipSwitch(action,{...args,confirm:true});else render();
}
