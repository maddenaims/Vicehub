// Hub settings: theme, colors, layout, launcher photos, wallpaper, official GTA VI artwork themes, and hub name.
// Self-contained: adds a sidebar button, a settings dialog, a welcome/post-update artwork theme picker, and decorates launcher cards.
(function(){
const THEMES={
 classic:{label:'Classic',accent:'#bded94',bg:'#101318',panel:'#191e25',side:'#13171d',text:'#edf0ed',muted:'#9ca9ad',line:'#303741',exact:{btn:'#252c34',input:'#11161b',nav:'#293326',ink:'#182414',noticeBg:'#232b21',noticeLine:'#405038',noticeText:'#c4d5ba',toastBg:'#273323',toastLine:'#627d55'}},
 glass:{label:'Liquid glass',accent:'#9fdcff',bg:'#0b0f1a',panel:'#1c2433',side:'#121826',text:'#f4f7fb',muted:'#aab5c7',line:'#3a4558'},
 vice:{label:'Vice neon',accent:'#ff5fa2',bg:'#140f1c',panel:'#1f1729',side:'#170f20',text:'#f6eefa',muted:'#b4a2c0',line:'#3b2d4a'},
 sunset:{label:'Sunset',accent:'#ffa24c',bg:'#17110e',panel:'#221915',side:'#1a1310',text:'#f7eee8',muted:'#bba79a',line:'#43342b'},
 ocean:{label:'Ocean',accent:'#5cc8ff',bg:'#0d131a',panel:'#152029',side:'#0f1820',text:'#e9f2f7',muted:'#93a9b8',line:'#2a3a48'},
 midnight:{label:'Midnight',accent:'#a98bff',bg:'#0f0f17',panel:'#181826',side:'#12121c',text:'#eeeefa',muted:'#a3a3bd',line:'#31314a'},
 jungle:{label:'Jungle',accent:'#4fd18b',bg:'#0c1511',panel:'#14211a',side:'#0f1a14',text:'#e8f4ec',muted:'#98b3a3',line:'#2a3f33'},
 mono:{label:'Mono',accent:'#e6e6e6',bg:'#111111',panel:'#1b1b1b',side:'#151515',text:'#f0f0f0',muted:'#a0a0a0',line:'#333333'}};
const ART_THEMES=[
 {id:'jason-lucia-01',label:'Jason & Lucia',subtitle:'Liquid glass over the Vice City key art',theme:'glass',artPreset:'default',wallDim:66,wallBlur:0,clarity:95},
 {id:'jason-lucia-02',label:'Vice Nights',subtitle:'Jason & Lucia in neon Vice City tones',theme:'vice',artPreset:'jason-lucia-02',wallDim:62,wallBlur:0},
 {id:'jason-lucia-beach',label:'Vice Beach',subtitle:'Coastal turquoise along the shoreline',theme:'ocean',artPreset:'jason-lucia-beach',wallDim:62,wallBlur:0},
 {id:'jason-lucia-motel',label:'Motel Sunset',subtitle:'Warm golden hour outside the motel',theme:'sunset',artPreset:'jason-lucia-motel',wallDim:64,wallBlur:0},
 {id:'jason-lucia-robbery',label:'Heist Night',subtitle:'High-stakes neon robbery in motion',theme:'vice',artPreset:'jason-lucia-robbery',wallDim:64,wallBlur:0},
 {id:'jason-lucia-lock-and-load',label:'Lock & Load',subtitle:'Crisp monochrome over heavy firepower',theme:'mono',artPreset:'jason-lucia-lock-and-load',wallDim:66,wallBlur:0},
 {id:'jason-lucia-rooftop',label:'Rooftop View',subtitle:'Frosted glass over the Vice City skyline',theme:'glass',artPreset:'jason-lucia-rooftop',wallDim:66,wallBlur:0,clarity:92},
 {id:'boobie-ike',label:'Boobie Ike',subtitle:'Vice City nightlife & magenta club glow',theme:'vice',artPreset:'boobie-ike',wallDim:64,wallBlur:0},
 {id:'brian-heder',label:'Brian Heder',subtitle:'Deep ocean blue from the Keys boatyard',theme:'ocean',artPreset:'brian-heder',wallDim:64,wallBlur:0},
 {id:'cal-hampton',label:'Cal Hampton',subtitle:'Emerald coastal greens of Leonida',theme:'jungle',artPreset:'cal-hampton',wallDim:64,wallBlur:0},
 {id:'drequan-priest',label:"Dre'Quan Priest",subtitle:'Midnight indigo from Only Raw Records',theme:'midnight',artPreset:'drequan-priest',wallDim:64,wallBlur:0},
 {id:'raul-bautista',label:'Raul Bautista',subtitle:'Warm amber tones for the veteran heist',theme:'sunset',artPreset:'raul-bautista',wallDim:64,wallBlur:0},
 {id:'real-dimez',label:'Real Dimez',subtitle:'Electric violet & Vice City starlight',theme:'midnight',artPreset:'real-dimez',wallDim:64,wallBlur:0}];
const COLORS=[['accent','Accent'],['bg','Background'],['panel','Cards & panels'],['side','Sidebar'],['text','Text'],['muted','Secondary text'],['line','Borders']];
const DEFAULTS={theme:'glass',font:'sf',colors:{},photoStyle:'thumb',photoFit:'cover',density:'compact',brand:'',tagline:'',artPreset:'default',welcomeVersion:'',fontScale:100,radius:12,wallDim:70,wallBlur:0,photoDim:45,clarity:100};
let saved=load(),draft=null,photos={},artPresets={},gallery=[],appVersion='',isFirstRun=false,welcomeShown=false,online=false;
const hesc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function load(){try{return Object.assign({},DEFAULTS,JSON.parse(localStorage.getItem('hubCustom')||'{}'))}catch(e){return Object.assign({},DEFAULTS)}}
function cur(){return draft||saved}
function palette(c){return Object.assign({},THEMES[c.theme]||THEMES.glass,c.colors||{})}
function derived(c,p){const x=!Object.keys(c.colors||{}).length&&(THEMES[c.theme]||{}).exact;if(x)return x;return {btn:mix(p.panel,p.text,.07),input:mix(p.bg,'#000000',.25),nav:mix(p.side,p.accent,.16),ink:lum(p.accent)>.35?mix(p.bg,'#000000',.3):'#ffffff',noticeBg:mix(p.panel,p.accent,.08),noticeLine:mix(p.panel,p.accent,.3),noticeText:mix(p.text,p.accent,.25),toastBg:mix(p.panel,p.accent,.12),toastLine:mix(p.panel,p.accent,.45)}}
function rgb(h){h=h.replace('#','');return [0,2,4].map(i=>parseInt(h.substr(i,2),16))}
function hex(a){return '#'+a.map(v=>Math.round(Math.max(0,Math.min(255,v))).toString(16).padStart(2,'0')).join('')}
function mix(a,b,t){const x=rgb(a),y=rgb(b);return hex(x.map((v,i)=>v+(y[i]-v)*t))}
function rgba(h,a){return 'rgba('+rgb(h).join(',')+','+a+')'}
function lum(h){const [r,g,b]=rgb(h).map(v=>{v/=255;return v<=.03928?v/12.92:Math.pow((v+.055)/1.055,2.4)});return .2126*r+.7152*g+.0722*b}
const style=document.createElement('style');style.id='hubCustomStyle';
const base=document.createElement('style');base.textContent=`
#hubSettings{width:620px;max-height:92vh;overflow:auto;margin:4vh 24px 4vh auto;padding:0}
#hubSettings::backdrop{background:#0003;backdrop-filter:none}
#hubSettings .hs-head{position:sticky;top:0;z-index:2;background:var(--panel);padding:24px 28px 14px;border-bottom:1px solid var(--line);display:flex;justify-content:space-between;align-items:center;gap:12px}
#hubSettings .hs-foot{position:sticky;bottom:0;z-index:2;background:var(--panel);padding:14px 28px 20px;border-top:1px solid var(--line);display:flex;gap:8px;align-items:center}
#hubSettings .hs-foot .grow{flex:1}
#hubSettings section{padding:6px 28px 18px;border-bottom:1px solid var(--line)}
#hubSettings section:last-of-type{border-bottom:0}
#hubSettings h3{margin:18px 0 6px;font-size:15px}
#hubSettings .hs-rowhead{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:18px 0 6px}
#hubSettings .hs-rowhead h3{margin:0}
#hubSettings .hs-rowhead button{padding:6px 11px;font-size:12.5px}
#hubSettings .hs-themes{display:grid;grid-template-columns:repeat(auto-fill,minmax(120px,1fr));gap:8px;margin-top:10px}
#hubSettings .hs-theme{padding:10px;text-align:left;display:flex;flex-direction:column;gap:8px}
#hubSettings .hs-theme.on{outline:2px solid var(--accent);outline-offset:1px}
#hubSettings .hs-sw{display:flex;height:22px;border-radius:5px;overflow:hidden;border:1px solid #ffffff22}
#hubSettings .hs-sw i{flex:1}
#hubSettings .hs-colors{display:grid;grid-template-columns:repeat(2,1fr);gap:4px 18px}
#hubSettings .hs-colors label{display:flex;align-items:center;justify-content:space-between;gap:10px;margin:8px 0}
#hubSettings input[type=color]{width:46px;height:30px;padding:2px;border:1px solid var(--line);border-radius:6px;background:transparent;cursor:pointer}
#hubSettings input[type=range]{width:100%;accent-color:var(--accent)}
#hubSettings .hs-two{display:grid;grid-template-columns:1fr 1fr;gap:0 18px}
#hubSettings .hs-launcher{display:flex;align-items:center;gap:14px;padding:10px 0;border-bottom:1px dashed var(--line)}
#hubSettings .hs-launcher:last-child{border-bottom:0}
#hubSettings .hs-launcher strong{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#hubSettings .hs-thumb{width:96px;height:54px;border-radius:7px;border:1px solid var(--line);background:#0006 center/cover no-repeat;flex:none;display:grid;place-items:center;font-size:11px;color:var(--muted)}
#hubSettings .hs-artstrip{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:10px 0 4px}
#hubSettings .hs-artbtn{padding:0;overflow:hidden;border-radius:8px;border:1px solid var(--line);background:#0006;text-align:left;display:flex;flex-direction:column}
#hubSettings .hs-artbtn.on{outline:2px solid var(--accent);outline-offset:1px}
#hubSettings .hs-artbtn span.img{display:block;width:100%;aspect-ratio:16/9;background:#0006 center/cover no-repeat}
#hubSettings .hs-artbtn span.lbl{display:block;padding:5px 7px;font-size:11.5px;color:var(--text);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#hubSettings .hs-wall{width:100%;height:110px}
#hubSettings .hs-note{font-size:12px;color:var(--muted);margin:8px 0 0}
#hubSettings .hs-warn{background:#3a2a1c;border:1px solid #6a4a2a;color:#f1d2a8;border-radius:8px;padding:10px 14px;font-size:13px;margin:14px 28px 0}
#hubSettingsOpen{margin-top:14px;border-top:1px solid var(--line)!important;border-radius:0!important;padding-top:20px!important}
.launcher-grid .card.hub-thumb{display:grid;grid-template-columns:var(--hub-thumb-w,190px) minmax(0,1fr)}
.launcher-grid .card .hub-photo{background:center/cover no-repeat;min-height:100%;border-right:1px solid var(--line);position:relative}
.launcher-grid .card .hub-photo.contain{background-size:contain;background-color:#0008}
.launcher-grid .card button.hub-photo{border:0;border-right:1px solid var(--line);border-radius:0;padding:0;display:grid;place-items:center;color:var(--muted);font-size:12px;letter-spacing:1px;background:linear-gradient(135deg,var(--hub-ph1),var(--hub-ph2))}
.launcher-grid .card button.hub-photo b{display:block;font-size:26px;letter-spacing:-1px;color:var(--text);opacity:.85;margin-bottom:2px}
.launcher-grid .card button.hub-photo:hover{color:var(--accent)}
.launcher-grid .card.hub-banner{background-size:cover;background-position:center;background-repeat:no-repeat}
@media(max-width:650px){.launcher-grid .card.hub-thumb{grid-template-columns:1fr}.launcher-grid .card .hub-photo{min-height:120px;border-right:0;border-bottom:1px solid var(--line)}}
/* Welcome / Post-Update Official Artwork Theme Picker */
#themeWelcome{width:780px;max-width:94vw;max-height:92vh;overflow:auto;padding:0}
#themeWelcome::backdrop{background:rgba(0,0,0,.52);backdrop-filter:blur(4px)}
#themeWelcome .wt-head{position:sticky;top:0;z-index:2;background:var(--panel);padding:20px 28px 14px;border-bottom:1px solid var(--line);display:flex;justify-content:space-between;align-items:flex-start;gap:14px}
#themeWelcome .wt-head h2{margin:4px 0 6px;font-size:22px}
#themeWelcome .wt-head p{margin:0;font-size:13.5px;color:var(--muted);line-height:1.5}
#themeWelcome .wt-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;padding:20px 28px}
@media(max-width:720px){#themeWelcome .wt-grid{grid-template-columns:repeat(2,1fr)}}
@media(max-width:480px){#themeWelcome .wt-grid{grid-template-columns:1fr}}
#themeWelcome .wt-card{position:relative;padding:0;overflow:hidden;border-radius:12px;border:1px solid var(--line);background:rgba(0,0,0,.22);text-align:left;display:flex;flex-direction:column;cursor:pointer}
#themeWelcome .wt-card:hover{border-color:var(--accent);transform:translateY(-2px)}
#themeWelcome .wt-card.on{border-color:var(--accent);box-shadow:0 0 0 2px var(--accent),0 10px 26px rgba(0,0,0,.38)}
#themeWelcome .wt-art{width:100%;aspect-ratio:16/9;background:#0e1218 center/cover no-repeat;position:relative}
#themeWelcome .wt-art::after{content:'';position:absolute;inset:0;background:linear-gradient(180deg,transparent 45%,rgba(0,0,0,.55) 100%)}
#themeWelcome .wt-check{position:absolute;top:8px;right:8px;width:24px;height:24px;border-radius:999px;background:var(--accent);color:var(--accent-ink,#111);font-size:13px;font-weight:800;display:none;align-items:center;justify-content:center;z-index:1;box-shadow:0 2px 8px rgba(0,0,0,.4)}
#themeWelcome .wt-card.on .wt-check{display:flex}
#themeWelcome .wt-sw{position:absolute;left:8px;bottom:8px;display:flex;gap:4px;z-index:1}
#themeWelcome .wt-sw i{width:14px;height:14px;border-radius:999px;border:1px solid rgba(255,255,255,.45);display:block;box-shadow:0 1px 4px rgba(0,0,0,.45)}
#themeWelcome .wt-info{padding:11px 12px 12px;display:flex;flex-direction:column;gap:3px}
#themeWelcome .wt-info strong{font-size:14px;color:var(--text)}
#themeWelcome .wt-info span{font-size:12px;color:var(--muted);line-height:1.35}
#themeWelcome .wt-foot{position:sticky;bottom:0;z-index:2;background:var(--panel);padding:14px 28px 18px;border-top:1px solid var(--line);display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
#themeWelcome .wt-foot .small{margin:0}
#themeWelcome .wt-actions{display:flex;gap:8px;align-items:center}
/* Home card photo button & Launcher Photo Picker modal */
.home-card-photo-btn{position:absolute;top:10px;right:46px;z-index:4;width:30px;height:30px;padding:0!important;border-radius:8px!important;display:inline-flex!important;align-items:center;justify-content:center;background:rgba(10,14,20,.56)!important;backdrop-filter:blur(10px);border:1px solid rgba(255,255,255,.12)!important;color:rgba(255,255,255,.78)!important;opacity:.52;transition:opacity .16s ease,color .16s ease,border-color .16s ease,background .16s ease}
.home-launcher-grid .card:hover .home-card-photo-btn{opacity:.88}
.home-card-photo-btn:hover,.home-card-photo-btn:focus-visible{opacity:1!important;color:var(--accent)!important;background:rgba(16,24,34,.82)!important;border-color:rgba(189,237,148,.5)!important}
.home-card-photo-btn svg{width:14px;height:14px;display:block}
.home-card-photo-btn::after{content:attr(data-tip);position:absolute;right:calc(100% + 8px);top:50%;transform:translateY(-50%) translateX(4px);padding:5px 9px;border-radius:7px;background:rgba(10,14,20,.92);border:1px solid rgba(189,237,148,.35);color:var(--text);font-size:11.5px;font-weight:600;white-space:nowrap;pointer-events:none;opacity:0;transition:opacity .15s ease,transform .15s ease;box-shadow:0 6px 18px rgba(0,0,0,.45)}
.home-card-photo-btn:hover::after,.home-card-photo-btn:focus-visible::after{opacity:1;transform:translateY(-50%) translateX(0)}
#hubPhotoPicker{width:760px;max-width:94vw;max-height:90vh;overflow:auto;padding:0}
#hubPhotoPicker::backdrop{background:rgba(0,0,0,.55);backdrop-filter:blur(4px)}
#hubPhotoPicker .hp-head{position:sticky;top:0;z-index:2;background:var(--panel);padding:18px 24px 14px;border-bottom:1px solid var(--line);display:flex;justify-content:space-between;align-items:center;gap:12px}
#hubPhotoPicker .hp-head h2{margin:2px 0 0;font-size:20px}
#hubPhotoPicker .hp-bar{padding:14px 24px;border-bottom:1px solid var(--line);display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
#hubPhotoPicker .hp-bar-actions{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
#hubPhotoPicker .hp-body{padding:16px 24px 22px}
#hubPhotoPicker .hp-sec{margin:0 0 10px;font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);font-weight:700}
#hubPhotoPicker .hp-sec:not(:first-child){margin-top:18px}
#hubPhotoPicker .hp-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:11px}
@media(max-width:640px){#hubPhotoPicker .hp-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
#hubPhotoPicker .hp-item{padding:0;overflow:hidden;border-radius:10px;border:1px solid var(--line);background:rgba(0,0,0,.24);text-align:left;display:flex;flex-direction:column;cursor:pointer}
#hubPhotoPicker .hp-item:hover{border-color:var(--accent);transform:translateY(-2px)}
#hubPhotoPicker .hp-img{display:block;width:100%;aspect-ratio:16/9;background:#0e1218 center/cover no-repeat}
#hubPhotoPicker .hp-lbl{display:block;padding:6px 8px;font-size:12px;color:var(--text);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
`;
document.head.append(base,style);
function apply(c){
 const p=palette(c),dv=derived(c,p),ink=dv.ink,wall=photos.wallpaper;
 const r=c.radius,rs=Math.max(0,Math.round(r*.75)),rr=r!==DEFAULTS.radius;
 const panelA=wall?rgba(p.panel,.9):p.panel,sideA=wall?rgba(p.side,.82):p.side;
 style.textContent=`:root{--bg:${p.bg};--panel:${p.panel};--line:${p.line};--text:${p.text};--muted:${p.muted};--accent:${p.accent};--side:${p.side};--accent-ink:${ink};--hub-radius:${r}px;--hub-ph1:${mix(p.panel,p.accent,.22)};--hub-ph2:${mix(p.panel,p.bg,.6)}}
body{background:${p.bg};color:${p.text}}
aside{background:${sideA};${wall?'backdrop-filter:blur(8px);':''}}
button{background:${dv.btn};color:${p.text};border-color:${p.line}}
button.primary{background:${p.accent};color:${ink}}
nav button{background:transparent}
nav button.active{background:${dv.nav};color:${p.accent}}
input:not([type=checkbox]):not([type=color]):not([type=range]),select,textarea{background:${dv.input};color:${p.text};border-color:${p.line}}
input[type=checkbox]{accent-color:${p.accent}}
${rr?`button,input:not([type=checkbox]):not([type=range]),select,textarea,#toast{border-radius:${rs}px}.card,dialog{border-radius:${r+2}px}.stat,.empty{border-radius:${r}px}.row,.notice{border-radius:${Math.max(0,r-2)}px}`:''}
${wall?`.card,.row,dialog,.stat{background:${panelA}}`:''}
.notice{background:${dv.noticeBg};border-color:${dv.noticeLine};color:${dv.noticeText}}
#toast{background:${dv.toastBg};border-color:${dv.toastLine}}
a{color:${p.accent}}
${wall?`body::before{content:'';position:fixed;inset:-${c.wallBlur*2}px;z-index:-1;background:linear-gradient(${rgba(p.bg,c.wallDim/100)},${rgba(p.bg,c.wallDim/100)}),url("${wall}") center/cover no-repeat;${c.wallBlur?`filter:blur(${c.wallBlur}px);`:''}pointer-events:none}body{background:${p.bg}}`:''}
${c.density==='comfortable'?`body .launcher-grid .body{padding:22px 26px}body .stat{padding:20px 22px}body .row{padding:20px 22px}body .grid{gap:20px}body .stats{margin:30px 0}body .launcher-grid .path{margin:9px 0}body .launcher-grid .status{margin:8px 0}`:''}
.launcher-grid .card.hub-banner{background-image:linear-gradient(90deg,${rgba(p.panel,.97)} 0%,${rgba(p.panel,Math.min(.97,c.photoDim/100+.35))} 45%,${rgba(p.panel,c.photoDim/100)} 100%),var(--hub-img)}
:root{--hub-thumb-w:${c.density==='comfortable'?220:190}px}
${fontCss(c)}
${glassCss(c,p,wall)}`;
 document.documentElement.style.zoom=c.fontScale===100?'':String(c.fontScale/100);
 const brand=document.querySelector('aside .brand'),tag=document.querySelector('aside .tag');
 if(brand){if(!brand.dataset.orig)brand.dataset.orig=brand.innerHTML;if(c.brand){const w=c.brand.split(' '),last=w.length>1?w.pop():'';brand.innerHTML=hesc(w.join(' '))+(last?' <b>'+hesc(last)+'</b>':'')+'<span style="color:var(--accent)"> ↗</span>'}else brand.innerHTML=brand.dataset.orig}
 if(tag){if(!tag.dataset.orig)tag.dataset.orig=tag.textContent;tag.textContent=c.tagline?c.tagline.toUpperCase():tag.dataset.orig}
 decorate();try{modBackdrop()}catch(e){}
 frameColors(p);
}
// Desktop window: ask Vicehub.exe to paint its title bar and border in the theme colors.
function frameColors(p){try{const w=window.chrome&&window.chrome.webview;if(!w)return;const key=p.bg+p.text+p.line;if(frameColors.last===key)return;frameColors.last=key;w.postMessage({type:'hub-theme',caption:p.bg,text:p.text,border:p.line})}catch(e){}}
// Apple-style font: SF Pro when it is installed on this PC, otherwise Inter (bundled, SIL Open Font License).
function fontCss(c){if(c.font!=='sf')return '';const f=`"SF Pro Text","SF Pro Display","SF Pro",-apple-system,BlinkMacSystemFont,"Hub Inter","Segoe UI",sans-serif`;
 return `@font-face{font-family:"Hub Inter";src:url("/hub-art/inter.woff2") format("woff2");font-weight:100 900;font-display:swap}
body,button,input,select,textarea{font-family:${f}}body{-webkit-font-smoothing:antialiased;letter-spacing:-.01em}h1,h2,.brand{letter-spacing:-.02em}`}
// Liquid glass theme: see-through, blurred panels. Clarity 0 = frosted and tinted, 100 = nearly clear.
function glassCss(c,p,wall){
 if(c.theme!=='glass')return '';
 const k=c.clarity/100,t=(.78-.66*k).toFixed(3),bl=Math.round(30-20*k),hi=(.12-.06*k).toFixed(3),gr=Math.round(c.radius*.9);
 const sel='.mod-article,.mod-download-panel,.notice,#toast,.file-list,.mod-article pre,.card,.row,.stat,.mod-tile,.empty,aside,.sg-launcher,.rec-item,.rec-settings,.rec-pill:not(.on),.settings-categories,.settings-file';
 const glow=wall?'':`body::before{content:'';position:fixed;inset:0;z-index:-1;pointer-events:none;background:radial-gradient(42vw 42vw at 88% 8%,${rgba(p.accent,.30)},transparent 70%),radial-gradient(48vw 48vw at 18% 92%,rgba(120,80,255,.26),transparent 70%),radial-gradient(34vw 34vw at 58% 52%,rgba(255,90,170,.16),transparent 70%),radial-gradient(30vw 30vw at 10% 15%,rgba(40,200,190,.16),transparent 70%)}`;
 const glassBg=a=>`linear-gradient(135deg,rgba(255,255,255,${hi}),rgba(255,255,255,.02) 45%,rgba(255,255,255,${(hi*.6).toFixed(3)})),${rgba(p.panel,a)}`;
 return `${glow}
:is(${sel}){background:${glassBg(t)}!important;-webkit-backdrop-filter:blur(${bl}px) saturate(180%);backdrop-filter:blur(${bl}px) saturate(180%);border:1px solid rgba(255,255,255,.14)!important;box-shadow:inset 0 1px 0 rgba(255,255,255,.22),inset 0 -1px 0 rgba(255,255,255,.05),0 10px 34px rgba(0,0,0,.30)}
aside{border-width:0 1px 0 0!important;box-shadow:none}
.mod-article{padding:22px 28px!important;border-radius:${gr+4}px;margin-top:16px}
.mod-article p,.mod-article li{color:${mix(p.text,p.muted,.3)}}
.mod-article pre,.file-list{border-radius:${gr}px}.file-list{padding:12px 16px}
dialog{background:${glassBg(Math.max(+t,.6))}!important;-webkit-backdrop-filter:blur(${bl+6}px) saturate(180%);backdrop-filter:blur(${bl+6}px) saturate(180%);border:1px solid rgba(255,255,255,.16)!important}
#hubSettings .hs-head,#hubSettings .hs-foot,#themeWelcome .wt-head,#themeWelcome .wt-foot{background:${rgba(p.panel,.55)};-webkit-backdrop-filter:blur(${bl}px);backdrop-filter:blur(${bl}px)}
button{background:rgba(255,255,255,.07);border-color:rgba(255,255,255,.14)}
input:not([type=checkbox]):not([type=color]):not([type=range]),select,textarea,.option-row textarea,.rec-noteedit textarea{background:rgba(0,0,0,.24);border-color:rgba(255,255,255,.12)}
:is(.rec-cap,.rec-note,.rec-edit,.rec-base,.preset-preview pre){background:rgba(0,0,0,.22);border-color:rgba(255,255,255,.09)}
:is(.rec-tools button.sel,.settings-categories button.selected){background:${rgba(p.accent,.16)};border-color:${rgba(p.accent,.35)}}
:is(.sg-count,.sg-bar,.rec-edit-bar){background:rgba(255,255,255,.09)}
.mod-cover{background:rgba(0,0,0,.25)}
nav button:not(.active){background:transparent;border-color:transparent}nav button.active{background:rgba(255,255,255,.1);box-shadow:inset 0 1px 0 rgba(255,255,255,.18)}
body.hub-modbg main::before{content:'';position:fixed;inset:-60px;z-index:-1;pointer-events:none;background:var(--hub-modbg) center/cover no-repeat;filter:blur(30px) brightness(.5) saturate(1.4)}`;
}
// Mod pages: put the mod's own picture behind the page so the glass has something to blur.
function modBackdrop(){const hero=cur().theme==='glass'&&document.querySelector('#content .mod-hero'),src=hero&&(hero.currentSrc||hero.src);
 if(src&&/^(https?:|\/)/.test(src)){const v=`url("${src.replace(/["\\\n]/g,encodeURIComponent)}")`;if(document.body.style.getPropertyValue('--hub-modbg')!==v)document.body.style.setProperty('--hub-modbg',v);document.body.classList.add('hub-modbg')}
 else document.body.classList.remove('hub-modbg')}
new MutationObserver(()=>{clearTimeout(modBackdrop.t);modBackdrop.t=setTimeout(modBackdrop,60)}).observe(document.getElementById('content')||document.body,{childList:true,subtree:true,attributes:true,attributeFilter:['src']});
const PHOTO_SVG='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="8.5" cy="10.5" r="1.5"/><path d="M21 16l-5-5-6 6-3-3-4 4"/></svg>';
function initials(n){const w=String(n||'?').replace(/[^\p{L}\p{N} ]/gu,' ').split(/\s+/).filter(Boolean);return ((w[0]||'?')[0]+(w[1]?w[1][0]:(w[0]||'')[1]||'')).toUpperCase()}
function decorate(){
 const c=cur();if(typeof page!=='undefined'&&page!=='launchers')return;
 document.querySelectorAll('#content .launcher-grid article.card[data-profile-id]').forEach(card=>{
  const id=card.dataset.profileId||card.querySelector('[data-action][data-id]')?.dataset.id;if(!id)return;
  const url=photos[id],prof=(typeof state!=='undefined'&&state?.profiles||[]).find(p=>p.id===id);
  card.querySelector(':scope>.hub-photo')?.remove();
  card.querySelector(':scope>.home-card-photo-btn')?.remove();
  card.classList.remove('hub-thumb','hub-banner');card.style.removeProperty('--hub-img');
  if(card.closest('.home-launcher-grid')){
   const pb=document.createElement('button');pb.type='button';pb.className='home-card-photo-btn';pb.dataset.hubphotoPicker=id;
   const tip=url?'Change launcher photo':'Set launcher photo';
   pb.dataset.tip=tip;pb.title=tip;pb.setAttribute('aria-label',tip);pb.innerHTML=PHOTO_SVG;
   card.appendChild(pb);
  }
  if(c.photoStyle==='thumb'){
   card.classList.add('hub-thumb');let el;
   if(url){el=document.createElement('div');el.className='hub-photo'+(c.photoFit==='contain'?' contain':'');el.style.backgroundImage=`url("${url}")`;el.title=prof?prof.name:''}
   else{el=document.createElement('button');el.type='button';el.className='hub-photo';el.dataset.hubphotoPicker=id;el.title='Choose a photo for this launcher';el.innerHTML='<span><b>'+hesc(initials(prof?.name))+'</b>+ CHOOSE PHOTO</span>'}
   card.prepend(el)}
  else if(c.photoStyle==='banner'&&url){card.classList.add('hub-banner');card.style.setProperty('--hub-img',`url("${url}")`)}
 });
}
// Wrap the hub's render so photos are re-applied whenever the launcher page is redrawn.
if(typeof window.render==='function'&&!window.render.hubWrapped){const inner=window.render;window.render=function(){const r=inner.apply(this,arguments);try{decorate()}catch(e){console.error(e)}return r};window.render.hubWrapped=true}
function syncMeta(d){
 photos=d.photos||{};
 artPresets=Object.fromEntries((d.artPresets||[]).map(x=>[x.id,x.url]));
 if(Array.isArray(d.gallery))gallery=d.gallery;
 if(d.appVersion!==undefined)appVersion=d.appVersion||'';
 if(d.isFirstRun!==undefined)isFirstRun=!!d.isFirstRun;
 localStorage.setItem('hubPhotos',JSON.stringify(photos));
 const {photos:_,themes:__,artPresets:___,gallery:____g,appVersion:____,isFirstRun:_____,needsThemePrompt:______,...rest}=d;
 saved=Object.assign({},DEFAULTS,rest);
 localStorage.setItem('hubCustom',JSON.stringify(saved));
}
async function fetchCustom(){
 let shouldPrompt=false;
 try{const r=await fetch('/api/hub-custom',{cache:'no-store'});if(!r.ok)throw Error('offline');const d=await r.json();online=true;syncMeta(d);shouldPrompt=!!d.needsThemePrompt}
 catch(e){online=false}
 if(!draft&&!welcomeDlg.open)apply(saved);
 if(shouldPrompt&&!welcomeShown&&!dlg.open&&!welcomeDlg.open&&Object.keys(artPresets).length){
  welcomeShown=true;
  setTimeout(()=>{if(!dlg.open&&!welcomeDlg.open)openWelcome(true)},320);
 }
}
try{photos=JSON.parse(localStorage.getItem('hubPhotos')||'{}')}catch(e){photos={}}
// ---------- dialogs ----------
const dlg=document.createElement('dialog');dlg.id='hubSettings';document.body.append(dlg);
const welcomeDlg=document.createElement('dialog');welcomeDlg.id='themeWelcome';document.body.append(welcomeDlg);
const photoDlg=document.createElement('dialog');photoDlg.id='hubPhotoPicker';document.body.append(photoDlg);
const picker=document.createElement('input');picker.type='file';picker.accept='image/png,image/jpeg,image/webp,image/gif';picker.hidden=true;document.body.append(picker);
let pickTarget='',welcomeSelected='',welcomeBackup=null,welcomeAuto=false;
const nav=document.querySelector('aside nav');
if(nav&&!document.getElementById('hubSettingsOpen')){const b=document.createElement('button');b.id='hubSettingsOpen';b.type='button';b.innerHTML='✎ &nbsp; Hub settings';nav.append(b)}
function token(){return typeof state!=='undefined'&&state?state.token:''}
async function post(path,body,type){const r=await fetch(path,{method:'POST',headers:{'Content-Type':type||'application/json','X-Hub-Token':token()},body});let d={};try{d=await r.json()}catch(e){}if(!r.ok)throw Error(d.error||(r.status===404?'Restart the hub to turn on Hub settings saving.':'Request failed ('+r.status+')'));return d}
function note(s){if(typeof toast==='function')toast(s)}
function syncFrom(d){syncMeta(d)}

// ---------- Official GTA VI Artwork Theme Picker ----------
function availableArtThemes(){
 return ART_THEMES.filter(t=>artPresets[t.artPreset]);
}
function matchCurrentPreset(){
 const list=availableArtThemes();
 const hit=list.find(t=>t.theme===saved.theme&&t.artPreset===saved.artPreset)||list.find(t=>t.artPreset===saved.artPreset)||list[0];
 return hit?hit.id:'';
}
function previewPreset(id){
 const pr=ART_THEMES.find(t=>t.id===id);if(!pr)return;
 welcomeSelected=pr.id;
 const cfg=Object.assign({},saved,{theme:pr.theme,colors:{},artPreset:pr.artPreset,wallDim:pr.wallDim,wallBlur:pr.wallBlur});
 if(pr.clarity!==undefined)cfg.clarity=pr.clarity;
 if(artPresets[pr.artPreset])photos.wallpaper=artPresets[pr.artPreset];
 apply(cfg);
 welcomeDlg.querySelectorAll('.wt-card').forEach(el=>el.classList.toggle('on',el.dataset.wtpreset===pr.id));
}
async function openWelcome(auto=false){
 if(welcomeDlg.open)return;
 if(!Object.keys(artPresets).length)await fetchCustom();
 const list=availableArtThemes();if(!list.length)return;
 welcomeAuto=!!auto;
 welcomeBackup={wall:photos.wallpaper||''};
 welcomeSelected=matchCurrentPreset();
 const eyebrow=auto?(isFirstRun?'Initial setup':`Updated to v${appVersion||'2.0.0'}`):'Official GTA VI artwork';
 const title=auto?(isFirstRun?'Choose your ViceHub look':'Pick a new artwork theme'):'Official GTA VI artwork themes';
 const desc=auto
  ?(isFirstRun?'Pick a theme paired with official Grand Theft Auto VI artwork. Click any card to preview it live — you can customize or switch anytime in Hub settings.':'Fresh official Grand Theft Auto VI artwork themes are ready. Click any card to preview it live, or keep your current setup.')
  :'Click any official Grand Theft Auto VI artwork theme to preview it live behind this window.';
 const skipLabel=auto?(isFirstRun?'Skip for now':'Keep current'):'Cancel';
 welcomeDlg.innerHTML=`<div class="wt-head"><div><div class="eyebrow">${hesc(eyebrow)}</div><h2>${hesc(title)}</h2><p>${hesc(desc)}</p></div><button type="button" data-wt="dismiss" title="Close">✕</button></div>
 <div class="wt-grid">${list.map(pr=>{const t=THEMES[pr.theme]||THEMES.glass,u=artPresets[pr.artPreset];
  return `<button type="button" class="wt-card${welcomeSelected===pr.id?' on':''}" data-wtpreset="${pr.id}"><div class="wt-art" style="background-image:url('${u}')"><span class="wt-check">✓</span><span class="wt-sw"><i style="background:${t.bg}"></i><i style="background:${t.panel}"></i><i style="background:${t.accent}"></i></span></div><div class="wt-info"><strong>${hesc(pr.label)}</strong><span>${hesc(pr.subtitle)}</span></div></button>`}).join('')}</div>
 <div class="wt-foot"><span class="small">Official Grand Theft Auto VI artwork · Change anytime in Hub settings</span><div class="wt-actions"><button type="button" data-wt="dismiss">${hesc(skipLabel)}</button><button type="button" class="primary" data-wt="apply">Apply theme</button></div></div>`;
 welcomeDlg.showModal();
 if(auto&&isFirstRun&&welcomeSelected)previewPreset(welcomeSelected);
}
async function dismissWelcome(){
 if(welcomeBackup){photos.wallpaper=welcomeBackup.wall;welcomeBackup=null}
 apply(saved);
 if(welcomeDlg.open)welcomeDlg.close();
 if(welcomeAuto&&appVersion&&saved.welcomeVersion!==appVersion){
  try{syncFrom(await post('/api/hub-custom-save',JSON.stringify(Object.assign({},saved,{welcomeVersion:appVersion}))))}catch(e){}
 }
}
welcomeDlg.addEventListener('cancel',e=>{e.preventDefault();dismissWelcome()});
welcomeDlg.addEventListener('click',async e=>{
 const card=e.target.closest('[data-wtpreset]');
 if(card){previewPreset(card.dataset.wtpreset);return}
 const b=e.target.closest('button');if(!b)return;
 if(b.dataset.wt==='dismiss'){await dismissWelcome()}
 else if(b.dataset.wt==='apply'){
  const pr=ART_THEMES.find(t=>t.id===welcomeSelected);if(!pr)return;
  b.disabled=true;
  const payload=Object.assign({},saved,{theme:pr.theme,colors:{},artPreset:pr.artPreset,wallDim:pr.wallDim,wallBlur:pr.wallBlur,wallpaperRemoved:false,clearCustomWallpaper:true});
  if(pr.clarity!==undefined)payload.clarity=pr.clarity;
  if(appVersion)payload.welcomeVersion=appVersion;
  try{
   const r=await post('/api/hub-custom-save',JSON.stringify(payload));
   syncFrom(r);welcomeBackup=null;apply(saved);welcomeDlg.close();
   if(dlg.open){draft=JSON.parse(JSON.stringify(saved));draw()}
   note('Theme applied: '+pr.label);
  }catch(err){note(err.message);b.disabled=false}
 }
});

// ---------- Hub settings dialog ----------
async function open(){if(dlg.open)return;await fetchCustom();draft=JSON.parse(JSON.stringify(saved));draw();dlg.showModal()}
function rangeRow(key,label,min,max,unit){const c=draft;return `<label>${label} <span class="small" data-out="${key}">${c[key]}${unit}</span></label><input type="range" min="${min}" max="${max}" value="${c[key]}" data-hsnum="${key}" data-unit="${unit}">`}
function sel(key,opts){return `<select data-hssel="${key}">${opts.map(([v,l])=>`<option value="${v}"${draft[key]===v?' selected':''}>${l}</option>`).join('')}</select>`}
function draw(){
 const c=draft,p=palette(c),profs=(typeof state!=='undefined'&&state?.profiles)||[],arts=availableArtThemes();
 dlg.innerHTML=`<div class="hs-head"><div><div class="eyebrow">Personalize</div><h2>Hub settings</h2></div><button type="button" data-hs="close" title="Close">✕</button></div>
 ${online?'':'<div class="hs-warn">Changes preview here but can’t be saved until the hub restarts. Close the hub window and open it again (not while a game is running or recording).</div>'}
 <section><div class="hs-rowhead"><h3>Theme</h3>${arts.length?'<button type="button" data-hs="openwelcome">GTA VI Artwork Themes…</button>':''}</div><div class="hs-themes">${Object.entries(THEMES).map(([k,t])=>`<button type="button" class="hs-theme${c.theme===k?' on':''}" data-hstheme="${k}"><span class="hs-sw">${['bg','panel','accent','text'].map(x=>`<i style="background:${t[x]}"></i>`).join('')}</span>${t.label}</button>`).join('')}</div>
 ${c.theme==='glass'?`<div style="margin-top:6px">${rangeRow('clarity','Clarity (frosted ↔ clear)',0,100,'%')}</div>`:''}
 <h3>Colors</h3><div class="hs-colors">${COLORS.map(([k,l])=>`<label>${l}<input type="color" value="${p[k]}" data-hscolor="${k}"></label>`).join('')}</div>
 <p class="hs-note">${Object.keys(c.colors).length?`${Object.keys(c.colors).length} color${Object.keys(c.colors).length>1?'s':''} changed from the ${THEMES[c.theme].label} theme. <button type="button" data-hs="resetcolors">Use theme colors</button>`:'Pick a theme, then fine-tune any color.'}</p></section>
 <section><h3>Layout</h3><div class="hs-two"><div>${rangeRow('fontScale','Text & interface size',85,130,'%')}</div><div>${rangeRow('radius','Corner roundness',0,24,'px')}</div></div><div class="hs-two"><div><label>Spacing</label>${sel('density',[['compact','Compact'],['comfortable','Comfortable']])}</div><div><label>Font</label>${sel('font',[['sf','Apple style (SF Pro, or Inter)'],['segoe','Windows (Segoe UI)']])}</div></div></section>
 <section><h3>Launcher photos</h3><div class="hs-two"><div><label>Show photos as</label>${sel('photoStyle',[['thumb','Picture beside each launcher'],['banner','Background of each launcher card'],['off','Hidden']])}</div><div>${c.photoStyle==='banner'?rangeRow('photoDim','Photo darkness',0,90,'%'):`<label>Picture fit</label>${sel('photoFit',[['cover','Fill the frame (crop)'],['contain','Show the whole picture']])}`}</div></div>
 <div style="margin-top:10px">${profs.map(pr=>{const u=photos[pr.id];return `<div class="hs-launcher"><div class="hs-thumb" ${u?`style="background-image:url('${u}')"`:''}>${u?'':'No photo'}</div><strong title="${hesc(pr.name)}">${hesc(pr.name)}</strong><button type="button" data-hsphoto="${pr.id}">${u?'Change…':'Choose photo…'}</button>${u?`<button type="button" data-hsremove="${pr.id}">Remove</button>`:''}</div>`}).join('')||'<p class="small">Add a launcher first.</p>'}</div>
 <p class="hs-note">Photos are saved in the hub’s data folder right away. Large pictures are resized automatically.</p></section>
 <section><h3>Wallpaper</h3><div class="hs-launcher"><div class="hs-thumb" ${photos.wallpaper?`style="background-image:url('${photos.wallpaper}')"`:''}>${photos.wallpaper?'':'None'}</div><strong>Hub background picture</strong><button type="button" data-hsphoto="wallpaper">${photos.wallpaper?'Change…':'Choose picture…'}</button>${photos.wallpaper?'<button type="button" data-hsremove="wallpaper">Remove</button>':''}</div>
 ${arts.length?`<label>Official GTA VI artwork</label><div class="hs-artstrip">${arts.map(pr=>`<button type="button" class="hs-artbtn${c.artPreset===pr.artPreset&&!c.wallpaperRemoved?' on':''}" data-hsart="${pr.artPreset}"><span class="img" style="background-image:url('${artPresets[pr.artPreset]}')"></span><span class="lbl">${hesc(pr.label)}</span></button>`).join('')}</div>`:''}
 ${photos.wallpaper?`<div class="hs-two"><div>${rangeRow('wallDim','Darkness',0,95,'%')}</div><div>${rangeRow('wallBlur','Blur',0,20,'px')}</div></div>`:''}</section>
 <section><h3>Recording</h3><div class="hs-rowhead"><span class="small">Recorder hotkeys, replay length, quality and microphone.</span><button type="button" data-hs="recorder">Recorder settings…</button></div></section>
 <section><h3>Name</h3><div class="hs-two"><div><label>Hub name</label><input data-hstext="brand" maxlength="24" placeholder="VICEHUB" value="${hesc(c.brand)}"></div><div><label>Tagline</label><input data-hstext="tagline" maxlength="40" placeholder="YOUR PLAYGROUND" value="${hesc(c.tagline)}"></div></div><p class="hs-note">The last word of the name is shown in your accent color.</p></section>
 <div class="hs-foot"><button type="button" data-hs="reset">Reset to defaults</button><span class="grow"></span><button type="button" data-hs="close">Cancel</button><button type="button" class="primary" data-hs="save">Save</button></div>`;
}
function live(){apply(draft)}
dlg.addEventListener('input',e=>{const t=e.target;
 if(t.dataset.hscolor){draft.colors[t.dataset.hscolor]=t.value.toLowerCase();live()}
 else if(t.dataset.hsnum){draft[t.dataset.hsnum]=Number(t.value);const o=dlg.querySelector(`[data-out="${t.dataset.hsnum}"]`);if(o)o.textContent=t.value+t.dataset.unit;live()}
 else if(t.dataset.hstext){draft[t.dataset.hstext]=t.value;live()}});
dlg.addEventListener('change',e=>{const t=e.target;if(t.dataset.hssel){draft[t.dataset.hssel]=t.value;live();draw()}else if(t.dataset.hscolor)draw()});
dlg.addEventListener('cancel',e=>{draft=null;fetchCustom()});
dlg.addEventListener('click',async e=>{const b=e.target.closest('button');if(!b)return;const d=b.dataset;
 if(d.hstheme){draft.theme=d.hstheme;draft.colors={};live();draw()}
 else if(d.hsart){draft.artPreset=d.hsart;draft.wallpaperRemoved=false;draft.clearCustomWallpaper=true;if(artPresets[d.hsart])photos.wallpaper=artPresets[d.hsart];live();draw()}
 else if(d.hs==='recorder'){if(typeof openRecorderSettings==='function')openRecorderSettings()}
 else if(d.hs==='openwelcome'){draft=null;apply(saved);dlg.close();openWelcome(false)}
 else if(d.hs==='resetcolors'){draft.colors={};live();draw()}
 else if(d.hs==='reset'){draft=JSON.parse(JSON.stringify(DEFAULTS));draft.welcomeVersion=saved.welcomeVersion;draft.clearCustomWallpaper=true;if(artPresets.default)photos.wallpaper=artPresets.default;live();draw()}
 else if(d.hs==='close'){draft=null;dlg.close();fetchCustom()}
 else if(d.hs==='save'){b.disabled=true;try{const r=await post('/api/hub-custom-save',JSON.stringify(draft));syncFrom(r);draft=null;apply(saved);dlg.close();note('Hub settings saved.')}catch(err){note(err.message);b.disabled=false}}
 else if(d.hsphoto){if(d.hsphoto==='wallpaper'){pickTarget='wallpaper';picker.value='';picker.click()}else{openPhotoPicker(d.hsphoto)}}
 else if(d.hsremove){try{syncFrom(await post('/api/hub-photo-remove',JSON.stringify({id:d.hsremove})));if(draft&&d.hsremove==='wallpaper'){draft.wallpaperRemoved=true;delete draft.clearCustomWallpaper}apply(draft||saved);draw();note('Photo removed.')}catch(err){note(err.message)}}
});
async function openPhotoPicker(profileId){
 if(!profileId)return;
 pickTarget=profileId;
 if(!gallery.length)await fetchCustom();
 const prof=(typeof state!=='undefined'&&state?.profiles||[]).find(p=>p.id===profileId);
 const hasPhoto=Boolean(photos[profileId]);
 const savedItems=gallery.filter(g=>g.group==='saved');
 const builtinItems=gallery.filter(g=>g.group==='builtin');
 const renderItems=arr=>`<div class="hp-grid">${arr.map(it=>`<button type="button" class="hp-item" data-hp-source="${hesc(it.source)}"><span class="hp-img" style="background-image:url('${hesc(it.url)}')"></span><span class="hp-lbl" title="${hesc(it.label)}">${hesc(it.label)}</span></button>`).join('')}</div>`;
 photoDlg.innerHTML=`<div class="hp-head"><div><div class="eyebrow">Launcher photo</div><h2>${hesc(prof?.name||'Choose photo')}</h2></div><button type="button" data-hp="close" title="Close">✕</button></div>
 <div class="hp-bar"><span class="small">Pick from ViceHub artwork &amp; saved photos, or upload your own image file.</span><div class="hp-bar-actions"><button type="button" class="primary" data-hp="upload">Choose image file…</button>${hasPhoto?'<button type="button" data-hp="remove">Remove photo</button>':''}</div></div>
 <div class="hp-body">${savedItems.length?`<div class="hp-sec">Your saved photos</div>${renderItems(savedItems)}`:''}${builtinItems.length?`<div class="hp-sec">ViceHub artwork</div>${renderItems(builtinItems)}`:'<p class="small">No built-in artwork found. Use Choose image file… above.</p>'}</div>`;
 photoDlg.showModal();
}
photoDlg.addEventListener('click',async e=>{
 const item=e.target.closest('[data-hp-source]');
 if(item){
  item.disabled=true;
  try{
   syncFrom(await post('/api/hub-photo-preset',JSON.stringify({id:pickTarget,source:item.dataset.hpSource})));
   online=true;apply(draft||saved);if(dlg.open)draw();photoDlg.close();note('Launcher photo updated.');
  }catch(err){note(err.message);item.disabled=false}
  return;
 }
 const b=e.target.closest('button');if(!b)return;
 if(b.dataset.hp==='close'){photoDlg.close()}
 else if(b.dataset.hp==='upload'){picker.value='';picker.click()}
 else if(b.dataset.hp==='remove'){
  b.disabled=true;
  try{
   syncFrom(await post('/api/hub-photo-remove',JSON.stringify({id:pickTarget})));
   apply(draft||saved);if(dlg.open)draw();photoDlg.close();note('Photo removed.');
  }catch(err){note(err.message);b.disabled=false}
 }
});
document.addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;
 if(b.id==='hubSettingsOpen')open();
 else if(b.dataset.hubphotoPicker){openPhotoPicker(b.dataset.hubphotoPicker)}
 else if(b.dataset.hubphoto){pickTarget=b.dataset.hubphoto;picker.value='';picker.click()}});
async function shrink(file,max){
 if(file.type==='image/gif'||!window.createImageBitmap)return file;
 let bmp;try{bmp=await createImageBitmap(file)}catch(e){throw Error('That picture could not be read. Use a PNG, JPG, WEBP or GIF.')}
 const s=Math.min(1,max/Math.max(bmp.width,bmp.height));if(s===1&&file.size<3*1024*1024&&/image\/(png|jpeg|webp)/.test(file.type)){bmp.close?.();return file}
 const cv=document.createElement('canvas');cv.width=Math.round(bmp.width*s);cv.height=Math.round(bmp.height*s);cv.getContext('2d').drawImage(bmp,0,0,cv.width,cv.height);bmp.close?.();
 return await new Promise(res=>cv.toBlob(b=>res(b||file),'image/webp',.9));
}
picker.addEventListener('change',async()=>{const f=picker.files[0];if(!f||!pickTarget)return;const target=pickTarget;
 try{if(f.size>40*1024*1024)throw Error('Choose a picture smaller than 40 MB.');const blob=await shrink(f,target==='wallpaper'?2560:1600);if(blob.size>15*1024*1024)throw Error('That picture is still larger than 15 MB after resizing.');
  syncFrom(await post('/api/hub-photo?id='+encodeURIComponent(target),blob,blob.type||'application/octet-stream'));online=true;if(draft&&target==='wallpaper'){draft.wallpaperRemoved=false;delete draft.clearCustomWallpaper}apply(draft||saved);if(dlg.open)draw();if(photoDlg.open)photoDlg.close();note(target==='wallpaper'?'Wallpaper updated.':'Launcher photo updated.')}
 catch(err){note(err.message)}picker.value=''});
apply(saved);fetchCustom();
window.hubCustomize={apply:()=>apply(cur()),open,openThemes:()=>openWelcome(false),openPhotoPicker};
})();
