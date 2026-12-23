// Clip sharing: adds "Send to friend" to the open recording and "Receive a clip" next to the Recordings tabs.
(()=>{
const style=document.createElement('style');style.textContent=`#shareDialog{max-width:460px;width:92vw}#shareDialog .share-code{font-size:26px;font-weight:700;letter-spacing:.02em;margin:14px 0;user-select:all;word-break:break-all}#shareDialog progress{width:100%;height:12px;margin:12px 0}#shareDialog input{width:100%}`;document.head.append(style);
const dlg=document.createElement('dialog');dlg.id='shareDialog';document.body.append(dlg);
let mode=null,clipId=null,st=null,timer=null,shown='';
const mb=n=>(n/1048576).toFixed(n<10485760?1:0)+' MB';
async function call(action,args){const r=await fetch('/api/'+action,{method:'POST',headers:{'Content-Type':'application/json','X-Hub-Token':state.token},body:JSON.stringify(args||{})});const d=await r.json();if(!r.ok)throw Error(d.error);st=d;draw()}
async function poll(){try{const r=await fetch('/api/share-status');if(r.ok){st=await r.json();draw()}}catch(e){}}
const act=(a,args)=>call(a,args).catch(e=>toast(e.message));
const btn=(id,text,primary)=>`<button type="button" data-share="${id}" class="${primary?'primary':''}">${text}</button>`;
function view(){
 const title=mode==='send'?'Send a clip':'Receive a clip';
 if(!st)return [title,'<p>Loading…</p>',btn('close','Close')];
 if(!st.installed){const i=st.install;return [title,i&&i.phase==='working'?'<p>Setting up sharing. This downloads a few small packages and takes a minute or two.</p><progress></progress>':`<p>Sharing needs a one-time download of the open-source <b>magic-wormhole</b> package.</p>${i?`<div class="notice">${esc(i.message)}</div>`:''}`,(i&&i.phase==='working'?'':btn('install','Download and set up',true))+btn('close','Close')]}
 const j=st[mode];
 const privacy='<p class="small">Your friend never sees your IP address: the clip goes through a relay server, encrypted. The relay’s operator can see IP addresses, not the clip.</p>';
 if(!j){return mode==='send'?[title,'<p>Vicehub makes a smaller copy and gives you a one-time code. You both need to keep Vicehub open until it finishes.</p>'+privacy,btn('send','Get a code',true)+btn('close','Close')]
   :[title,'<p>Type the code your friend sent you.</p><input id="shareCode" placeholder="7-crossover-clockwork" autocomplete="off" spellcheck="false">'+privacy+'<p class="small">Only accept clips from people you trust.</p>',btn('receive','Connect',true)+btn('close','Close')]}
 const stop=btn('cancel','Cancel')+btn('close','Hide'),bar=`<progress max="${j.size||1}" value="${j.done||0}"></progress><p class="small">${mb(j.done||0)} of ${mb(j.size||0)}</p>`;
 if(j.phase==='preparing')return [title,'<p>Making a smaller copy…</p><progress></progress>',stop];
 if(j.phase==='waiting'&&j.code)return [title,`<p>Send your friend this code. It works once.</p><div class="share-code">${esc(j.code)}</div>${j.original?'<p class="small">ffmpeg was not found, so the original file will be sent.</p>':''}<p class="small">Waiting for them to enter it…</p>`,btn('copy','Copy code',true)+stop];
 if(j.phase==='asking')return [title,'<p>Your friend joined. Waiting for them to accept…</p>',stop];
 if(j.phase==='offer')return [title,`<p>Your friend wants to send <b>${esc(j.name)}</b> (${mb(j.size)}).</p>`,btn('accept','Accept',true)+btn('reject','Decline')];
 if(j.phase==='connecting'||j.phase==='waiting'||j.phase==='declining')return [title,'<p>Connecting…</p><progress></progress>',stop];
 if(j.phase==='transferring')return [title,`<p>${mode==='send'?'Sending':'Receiving'}…</p>`+bar,stop];
 if(j.phase==='done')return [title,mode==='send'?'<p>Sent. Your friend has the clip.</p>':`<p>Saved <b>${esc(j.file)}</b> in the Received folder of your recordings library.</p>`,btn('finish','Done',true)];
 return [title,`<div class="notice">${esc(j.message||'Sharing failed.')}</div>`,btn('retry','Try again',true)+btn('finish','Close')]}
function draw(){if(!dlg.open)return;const [t,body,buttons]=view();const html=`<h2>${t}</h2>${body}<div class="actions">${buttons}</div>`;if(html===shown)return;const typed=$('#shareCode')?.value;shown=html;dlg.innerHTML=html;if(typed&&$('#shareCode'))$('#shareCode').value=typed}
function open(m,id){mode=m;clipId=id||null;shown='';dlg.showModal();draw();poll();clearInterval(timer);timer=setInterval(poll,700)}
dlg.addEventListener('close',()=>clearInterval(timer));
dlg.addEventListener('keydown',e=>{if(e.key==='Enter'&&e.target.id==='shareCode'){e.preventDefault();dlg.querySelector('[data-share="receive"]').click()}});
dlg.addEventListener('click',async e=>{const b=e.target.closest('button[data-share]');if(!b)return;const a=b.dataset.share;
 if(a==='close')dlg.close();
 if(a==='install')act('share-install');
 if(a==='send')act('share-send',{id:clipId});
 if(a==='receive'){const code=$('#shareCode').value;if(!code.trim())return;act('share-receive',{code}).then(()=>{if(st?.receive)draw()})}
 if(a==='accept'||a==='reject')act('share-answer',{accept:a==='accept'});
 if(a==='cancel'||a==='retry')act('share-cancel',{kind:mode});
 if(a==='finish'){const got=mode==='receive'&&st?.receive?.phase==='done';await act('share-cancel',{kind:mode});dlg.close();if(got&&typeof loadRecordings==='function')loadRecordings()}
 if(a==='copy'){try{await navigator.clipboard.writeText(st.send.code);toast('Code copied.')}catch(x){toast('Select the code and copy it.')}}});
function decorate(){
 const actions=document.querySelector('.rec-watch .rec-actions'),open_=actions?.querySelector('[data-recopen]');
 if(open_&&!actions.querySelector('[data-sharesend]')){const b=document.createElement('button');b.dataset.sharesend=open_.dataset.recopen;b.textContent='⇪ Send to friend';open_.before(b)}
 const nav=document.querySelector('.rec-subnav');
 if(nav&&!nav.querySelector('[data-sharereceive]')){const b=document.createElement('button');b.dataset.sharereceive='1';b.textContent='⇩ Receive a clip';nav.append(b)}}
document.addEventListener('click',e=>{const s=e.target.closest('[data-sharesend]');if(s){open('send',s.dataset.sharesend);return}if(e.target.closest('[data-sharereceive]'))open('receive')});
new MutationObserver(decorate).observe(document.getElementById('content'),{childList:true,subtree:true});decorate();
})();
