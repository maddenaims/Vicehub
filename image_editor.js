/* Experimental Image Edit / Screenshot & Thumbnail Studio for ViceHub */
const IMG_ED_W=1920,IMG_ED_H=1080;
let imgEdState={
  bgMode:'image', // 'image' | 'solid' | 'gradient'
  bgSrc:null,
  bgImg:null,
  bgColor1:'#141821',
  bgColor2:'#2b193d',
  bgFilter:{brightness:100,contrast:100,saturate:100,blur:0,vignette:0},
  layers:[],
  selId:null,
  undo:[],
  clipId:null,
  saveName:'thumbnail',
  alsoAddToBin:true,
  saving:false,
};
let imgEdDrag=null;
let imgEdNextId=1;

const imgEdCss=document.createElement('style');
imgEdCss.textContent=`
.rec-exp-tag{display:inline-block;font-size:9px;font-weight:800;letter-spacing:.08em;padding:2px 6px;border-radius:999px;background:rgba(245,180,75,.18);border:1px solid rgba(245,180,75,.55);color:#f7c96e;margin-left:6px;vertical-align:middle}
.ie-grid{display:grid;grid-template-columns:minmax(230px,280px) minmax(420px,1fr) minmax(240px,290px);gap:12px;align-items:start}
@media(max-width:1180px){.ie-grid{grid-template-columns:1fr}}
.ie-panel{background:var(--tl-glass-bg);border:1px solid var(--tl-glass-border);box-shadow:var(--tl-glass-shadow);-webkit-backdrop-filter:blur(var(--tl-glass-blur)) saturate(170%);backdrop-filter:blur(var(--tl-glass-blur)) saturate(170%);border-radius:12px;padding:12px 14px;display:flex;flex-direction:column;gap:10px;min-width:0}
.ie-panel h3{margin:0;font-size:14px;display:flex;justify-content:space-between;align-items:center;gap:6px}
.ie-sec{display:flex;flex-direction:column;gap:7px;padding-top:8px;border-top:1px solid var(--tl-glass-border)}
.ie-sec:first-child{padding-top:0;border-top:0}
.ie-video{width:100%;aspect-ratio:16/9;background:#000;border-radius:8px;display:block}
.ie-canvas-bar{display:flex;gap:6px;flex-wrap:wrap;align-items:center}
.ie-canvas-bar button{padding:5px 9px;font-size:12px}
.ie-canvas-wrap{position:relative;width:100%;aspect-ratio:16/9;background:#0b0d12;border-radius:10px;overflow:hidden;border:1px solid var(--tl-glass-border);box-shadow:0 8px 26px rgba(0,0,0,.38);user-select:none;touch-action:none}
.ie-canvas-wrap canvas{width:100%;height:100%;display:block;cursor:default}
.ie-media-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:7px;max-height:240px;overflow-y:auto;padding-right:2px}
.ie-media-card{border:1px solid var(--tl-glass-border);border-radius:8px;background:var(--tl-glass-inner);padding:6px;display:flex;flex-direction:column;gap:5px}
.ie-media-thumb{width:100%;aspect-ratio:16/10;border-radius:5px;background:repeating-conic-gradient(rgba(255,255,255,.08) 0% 25%,rgba(0,0,0,.18) 0% 50%) 50% / 14px 14px;display:flex;align-items:center;justify-content:center;overflow:hidden}
.ie-media-thumb img{max-width:100%;max-height:100%;object-fit:contain;display:block}
.ie-media-name{font-size:11px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ie-media-btns{display:flex;gap:4px}
.ie-media-btns button{flex:1;padding:3px 5px;font-size:10px}
.ie-row{display:flex;gap:7px;align-items:center;flex-wrap:wrap}
.ie-row label{font-size:11px;color:var(--muted);margin:0;min-width:66px}
.ie-row input[type=range]{flex:1;min-width:80px;accent-color:var(--accent)}
.ie-row input[type=color]{width:34px;height:26px;padding:1px;border-radius:5px;border:1px solid var(--tl-glass-border);background:transparent;cursor:pointer}
.ie-row select,.ie-row input[type=text],.ie-row input[type=number],.ie-row textarea{flex:1;min-width:0;padding:5px 7px;font-size:12px}
.ie-val{font:11px Consolas,monospace;min-width:38px;text-align:right;color:var(--muted)}
.ie-layer-list{display:flex;flex-direction:column;gap:4px;max-height:150px;overflow-y:auto}
.ie-layer-item{display:flex;justify-content:space-between;align-items:center;gap:6px;padding:5px 8px;border-radius:7px;border:1px solid var(--tl-glass-border);background:var(--tl-glass-inner);font-size:12px;cursor:pointer}
.ie-layer-item.sel{border-color:var(--accent);background:rgba(189,237,148,.16)}
.ie-thumb-list{display:flex;flex-direction:column;gap:5px;max-height:150px;overflow-y:auto}
.ie-thumb-row{display:flex;justify-content:space-between;align-items:center;gap:6px;padding:5px 8px;border-radius:7px;border:1px solid var(--tl-glass-border);background:var(--tl-glass-inner);font-size:11px}
.ie-thumb-row button{padding:3px 6px;font-size:10px}
`;
document.head.append(imgEdCss);

function imgEdCloneLayers(){
  return imgEdState.layers.map(l=>({...l,_img:undefined}));
}
function imgEdPushUndo(){
  imgEdState.undo.push({
    bgMode:imgEdState.bgMode,bgSrc:imgEdState.bgSrc,bgColor1:imgEdState.bgColor1,bgColor2:imgEdState.bgColor2,
    bgFilter:{...imgEdState.bgFilter},
    layers:imgEdCloneLayers(),
    selId:imgEdState.selId,
  });
  if(imgEdState.undo.length>25)imgEdState.undo.shift();
}
function imgEdLoadImage(src,cb){
  const im=new Image();
  im.crossOrigin='anonymous';
  im.onload=()=>cb(im);
  im.onerror=()=>toast('Could not load image.');
  im.src=src;
}
function imgEdSetBgSrc(src){
  imgEdPushUndo();
  imgEdState.bgMode='image';
  imgEdState.bgSrc=src;
  imgEdLoadImage(src,im=>{imgEdState.bgImg=im;imgEdDraw();});
}
function imgEdAddLayer(layer){
  imgEdPushUndo();
  layer.id='lyr_'+(imgEdNextId++);
  if(layer.opacity==null)layer.opacity=1;
  if(layer.rotation==null)layer.rotation=0;
  imgEdState.layers.push(layer);
  imgEdState.selId=layer.id;
  if(layer.type==='image'&&layer.src&&!layer._img){
    imgEdLoadImage(layer.src,im=>{
      layer._img=im;
      if(!layer._sized){
        const maxW=IMG_ED_W*0.42,maxH=IMG_ED_H*0.52;
        const r=Math.min(maxW/Math.max(1,im.naturalWidth),maxH/Math.max(1,im.naturalHeight),1);
        layer.w=Math.round(im.naturalWidth*r);
        layer.h=Math.round(im.naturalHeight*r);
        layer.x=Math.round((IMG_ED_W-layer.w)/2);
        layer.y=Math.round((IMG_ED_H-layer.h)/2);
        layer._sized=true;
      }
      imgEdDraw();
      renderImageEditorProps();
    });
  }
  renderImageEditorProps();
  imgEdDraw();
}
function imgEdSelected(){
  return imgEdState.layers.find(l=>l.id===imgEdState.selId)||null;
}

function imgEdOpenWithFrame(projId,dataUrl){
  if(projId)projSelectedId=projId;
  imgEdSetBgSrc(dataUrl);
  recSubTab='image';
  renderRecordings();
  toast('Frame loaded into Image Edit / Screenshot studio.');
}
function imgEdOpenWithMedia(projId,mediaId){
  if(projId)projSelectedId=projId;
  const proj=(typeof projData!=='undefined'&&projData?.projects||[]).find(p=>p.id===projSelectedId);
  const m=proj?.mediaClips?.find(x=>x.id===mediaId);
  imgEdAddLayer({type:'image',name:m?.name||'Image',src:'/media/'+mediaId,x:620,y:280,w:680,h:440,radius:0,shadow:true,flipX:false});
  recSubTab='image';
  renderRecordings();
  toast('Added image layer to Image Edit / Screenshot studio.');
}

function imgEdRoundRectPath(ctx,x,y,w,h,r){
  r=Math.max(0,Math.min(r,Math.min(w,h)/2));
  ctx.beginPath();
  ctx.moveTo(x+r,y);
  ctx.arcTo(x+w,y,x+w,y+h,r);
  ctx.arcTo(x+w,y+h,x,y+h,r);
  ctx.arcTo(x,y+h,x,y,r);
  ctx.arcTo(x,y,x+w,y,r);
  ctx.closePath();
}

function imgEdRenderToContext(ctx,withHandles){
  ctx.save();
  ctx.clearRect(0,0,IMG_ED_W,IMG_ED_H);
  // 1. Background
  const f=imgEdState.bgFilter;
  if(imgEdState.bgMode==='solid'){
    ctx.fillStyle=imgEdState.bgColor1;
    ctx.fillRect(0,0,IMG_ED_W,IMG_ED_H);
  }else if(imgEdState.bgMode==='gradient'){
    const g=ctx.createLinearGradient(0,0,IMG_ED_W,IMG_ED_H);
    g.addColorStop(0,imgEdState.bgColor1);
    g.addColorStop(1,imgEdState.bgColor2);
    ctx.fillStyle=g;
    ctx.fillRect(0,0,IMG_ED_W,IMG_ED_H);
  }else if(imgEdState.bgImg){
    ctx.save();
    ctx.filter=`brightness(${f.brightness}%) contrast(${f.contrast}%) saturate(${f.saturate}%) blur(${f.blur}px)`;
    const im=imgEdState.bgImg;
    const scale=Math.max(IMG_ED_W/Math.max(1,im.naturalWidth),IMG_ED_H/Math.max(1,im.naturalHeight));
    const dw=im.naturalWidth*scale,dh=im.naturalHeight*scale;
    ctx.drawImage(im,(IMG_ED_W-dw)/2,(IMG_ED_H-dh)/2,dw,dh);
    ctx.restore();
  }else{
    const g=ctx.createLinearGradient(0,0,IMG_ED_W,IMG_ED_H);
    g.addColorStop(0,'#171a22');
    g.addColorStop(1,'#0d1016');
    ctx.fillStyle=g;
    ctx.fillRect(0,0,IMG_ED_W,IMG_ED_H);
    if(withHandles){
      ctx.fillStyle='rgba(255,255,255,0.28)';
      ctx.font='600 36px "Segoe UI",sans-serif';
      ctx.textAlign='center';ctx.textBaseline='middle';
      ctx.fillText('Capture a video frame on the left or import PNG layers to start',IMG_ED_W/2,IMG_ED_H/2);
    }
  }
  if(f.vignette>0){
    const vg=ctx.createRadialGradient(IMG_ED_W/2,IMG_ED_H/2,IMG_ED_W*0.24,IMG_ED_W/2,IMG_ED_H/2,IMG_ED_W*0.68);
    vg.addColorStop(0,'rgba(0,0,0,0)');
    vg.addColorStop(1,`rgba(0,0,0,${(f.vignette/100*0.85).toFixed(3)})`);
    ctx.fillStyle=vg;
    ctx.fillRect(0,0,IMG_ED_W,IMG_ED_H);
  }

  // 2. Layers
  for(const l of imgEdState.layers){
    ctx.save();
    ctx.globalAlpha=Math.max(0.05,Math.min(1,l.opacity??1));
    const cx=l.x+l.w/2,cy=l.y+l.h/2;
    ctx.translate(cx,cy);
    if(l.rotation)ctx.rotate(l.rotation*Math.PI/180);
    const lx=-l.w/2,ly=-l.h/2;

    if(l.shadow){
      ctx.shadowColor='rgba(0,0,0,0.65)';
      ctx.shadowBlur=22;
      ctx.shadowOffsetX=0;
      ctx.shadowOffsetY=8;
    }

    if(l.type==='image'){
      if(l._img){
        ctx.save();
        if(l.radius>0){imgEdRoundRectPath(ctx,lx,ly,l.w,l.h,l.radius);ctx.clip();}
        if(l.flipX){ctx.scale(-1,1);}
        ctx.drawImage(l._img,lx,ly,l.w,l.h);
        ctx.restore();
      }else{
        ctx.fillStyle='rgba(255,255,255,0.08)';
        ctx.fillRect(lx,ly,l.w,l.h);
      }
    }else if(l.type==='rect'||l.type==='roundrect'){
      const rad=l.type==='roundrect'?(l.radius??24):0;
      imgEdRoundRectPath(ctx,lx,ly,l.w,l.h,rad);
      if(l.fill&&l.fill!=='transparent'){ctx.fillStyle=l.fill;ctx.fill();}
      if((l.strokeWidth||0)>0){ctx.shadowColor='transparent';ctx.strokeStyle=l.stroke||'#ffffff';ctx.lineWidth=l.strokeWidth;ctx.stroke();}
    }else if(l.type==='circle'){
      ctx.beginPath();
      ctx.ellipse(0,0,Math.max(4,l.w/2),Math.max(4,l.h/2),0,0,Math.PI*2);
      if(l.fill&&l.fill!=='transparent'){ctx.fillStyle=l.fill;ctx.fill();}
      if((l.strokeWidth||0)>0){ctx.shadowColor='transparent';ctx.strokeStyle=l.stroke||'#ffffff';ctx.lineWidth=l.strokeWidth;ctx.stroke();}
    }else if(l.type==='arrow'){
      const hw=l.w/2,hh=l.h/2,headW=Math.min(l.w*0.38,l.h*0.9),shaftH=l.h*0.36;
      ctx.beginPath();
      ctx.moveTo(-hw,-shaftH/2);
      ctx.lineTo(hw-headW,-shaftH/2);
      ctx.lineTo(hw-headW,-hh);
      ctx.lineTo(hw,0);
      ctx.lineTo(hw-headW,hh);
      ctx.lineTo(hw-headW,shaftH/2);
      ctx.lineTo(-hw,shaftH/2);
      ctx.closePath();
      ctx.fillStyle=l.fill||'#ff4757';
      ctx.fill();
      if((l.strokeWidth||0)>0){ctx.shadowColor='transparent';ctx.strokeStyle=l.stroke||'#ffffff';ctx.lineWidth=l.strokeWidth;ctx.stroke();}
    }else if(l.type==='badge'){
      const rad=l.radius??22;
      imgEdRoundRectPath(ctx,lx,ly,l.w,l.h,rad);
      ctx.fillStyle=l.fill||'#e63946';
      ctx.fill();
      if((l.strokeWidth||0)>0){ctx.shadowColor='transparent';ctx.strokeStyle=l.stroke||'#ffffff';ctx.lineWidth=l.strokeWidth;ctx.stroke();}
      ctx.shadowColor='transparent';
      ctx.fillStyle=l.textColor||'#ffffff';
      const fs=Math.max(18,Math.min(l.h*0.56,l.fontSize||56));
      ctx.font=`800 ${fs}px "${l.font||'Segoe UI'}",sans-serif`;
      ctx.textAlign='center';ctx.textBaseline='middle';
      ctx.fillText(l.text||'NEW',0,2);
    }else if(l.type==='text'){
      const lines=String(l.text||'TITLE').split('\n');
      const fs=l.fontSize||112;
      const weight=l.bold!==false?'800':'400';
      const italic=l.italic?'italic ':'';
      ctx.font=`${italic}${weight} ${fs}px "${l.font||'Impact'}","Segoe UI",sans-serif`;
      ctx.textAlign='center';ctx.textBaseline='middle';
      const lh=fs*1.12;
      const startY=-((lines.length-1)*lh)/2;
      lines.forEach((line,idx)=>{
        const yy=startY+idx*lh;
        if((l.strokeWidth||0)>0){
          ctx.lineJoin='round';
          ctx.strokeStyle=l.stroke||'#000000';
          ctx.lineWidth=l.strokeWidth;
          ctx.strokeText(line,0,yy);
        }
        ctx.fillStyle=l.fill||'#ffffff';
        ctx.fillText(line,0,yy);
      });
    }
    ctx.restore();

    // Selection overlay (only in preview)
    if(withHandles&&l.id===imgEdState.selId){
      ctx.save();
      ctx.translate(cx,cy);
      if(l.rotation)ctx.rotate(l.rotation*Math.PI/180);
      ctx.strokeStyle='#bded94';
      ctx.lineWidth=3;
      ctx.setLineDash([10,6]);
      ctx.strokeRect(lx,ly,l.w,l.h);
      ctx.setLineDash([]);
      const hs=18;
      [[lx,ly],[lx+l.w,ly],[lx,ly+l.h],[lx+l.w,ly+l.h]].forEach(([hx,hy])=>{
        ctx.fillStyle='#bded94';
        ctx.strokeStyle='#14181e';
        ctx.lineWidth=3;
        ctx.fillRect(hx-hs/2,hy-hs/2,hs,hs);
        ctx.strokeRect(hx-hs/2,hy-hs/2,hs,hs);
      });
      ctx.restore();
    }
  }
  ctx.restore();
}

function imgEdDraw(){
  const cv=$('#ieCanvas');
  if(!cv)return;
  const ctx=cv.getContext('2d');
  imgEdRenderToContext(ctx,true);
}

function imgEdExportDataUrl(){
  const off=document.createElement('canvas');
  off.width=IMG_ED_W;off.height=IMG_ED_H;
  const ctx=off.getContext('2d');
  imgEdRenderToContext(ctx,false);
  return off.toDataURL('image/png');
}

function imgEdCanvasPt(e,cv){
  const r=cv.getBoundingClientRect();
  return {x:(e.clientX-r.left)/r.width*IMG_ED_W,y:(e.clientY-r.top)/r.height*IMG_ED_H};
}

function imgEdHitTest(pt){
  const sel=imgEdSelected();
  // Check resize handles of selected layer first
  if(sel){
    const cx=sel.x+sel.w/2,cy=sel.y+sel.h/2;
    const ang=-(sel.rotation||0)*Math.PI/180;
    const dx=pt.x-cx,dy=pt.y-cy;
    const rx=dx*Math.cos(ang)-dy*Math.sin(ang);
    const ry=dx*Math.sin(ang)+dy*Math.cos(ang);
    const lx=-sel.w/2,ly=-sel.h/2,tol=24;
    const corners=[['nw',lx,ly],['ne',lx+sel.w,ly],['sw',lx,ly+sel.h],['se',lx+sel.w,ly+sel.h]];
    for(const [h,hx,hy] of corners){
      if(Math.abs(rx-hx)<=tol&&Math.abs(ry-hy)<=tol)return {layer:sel,handle:h};
    }
  }
  // Check layers top-to-bottom
  for(let i=imgEdState.layers.length-1;i>=0;i--){
    const l=imgEdState.layers[i];
    const cx=l.x+l.w/2,cy=l.y+l.h/2;
    const ang=-(l.rotation||0)*Math.PI/180;
    const dx=pt.x-cx,dy=pt.y-cy;
    const rx=dx*Math.cos(ang)-dy*Math.sin(ang);
    const ry=dx*Math.sin(ang)+dy*Math.cos(ang);
    if(rx>=-l.w/2&&rx<=l.w/2&&ry>=-l.h/2&&ry<=l.h/2)return {layer:l,handle:'move'};
  }
  return null;
}

function renderImageEditorProps(){
  const box=$('#ieProps');
  if(!box)return;
  const l=imgEdSelected();
  const f=imgEdState.bgFilter;
  const layerListHtml=imgEdState.layers.length?`<div class="ie-layer-list">${[...imgEdState.layers].reverse().map(it=>`<div class="ie-layer-item ${it.id===imgEdState.selId?'sel':''}" data-iesel="${it.id}"><span>${esc(it.type==='text'?(it.text||'Text').slice(0,22):it.name||it.type)}</span><span class="small">${esc(it.type)}</span></div>`).join('')}</div>`:'<div class="small">No layers yet. Add text, shapes, or PNGs from the toolbar or bin.</div>';

  let selHtml='';
  if(l){
    selHtml=`<div class="ie-sec">
      <h3>Selected: ${esc(l.name||l.type)} <button data-iedel style="padding:3px 7px;font-size:11px">Delete</button></h3>
      ${l.type==='text'||l.type==='badge'?`<div class="ie-row"><label>Text</label><textarea rows="2" data-ieprop="text">${esc(l.text||'')}</textarea></div>`:''}
      ${l.type==='text'||l.type==='badge'?`<div class="ie-row"><label>Font</label><select data-ieprop="font">${['Impact','Segoe UI','Arial Black','Georgia','Consolas','Trebuchet MS'].map(fn=>`<option value="${fn}" ${(l.font||'Impact')===fn?'selected':''}>${fn}</option>`).join('')}</select></div>`:''}
      ${l.type==='text'||l.type==='badge'?`<div class="ie-row"><label>Size</label><input type="range" min="24" max="240" step="2" value="${l.fontSize||96}" data-ieprop="fontSize"><span class="ie-val">${l.fontSize||96}px</span></div>`:''}
      ${l.type==='text'?`<div class="ie-row"><label class="check" style="margin:0"><input type="checkbox" data-ieprop="bold" ${l.bold!==false?'checked':''}> Bold</label><label class="check" style="margin:0"><input type="checkbox" data-ieprop="italic" ${l.italic?'checked':''}> Italic</label></div>`:''}
      ${l.type!=='image'?`<div class="ie-row"><label>Fill</label><input type="color" value="${l.fill||'#ffffff'}" data-ieprop="fill"><label style="min-width:46px">Stroke</label><input type="color" value="${l.stroke||'#000000'}" data-ieprop="stroke"></div>
      <div class="ie-row"><label>Stroke W</label><input type="range" min="0" max="28" step="1" value="${l.strokeWidth||0}" data-ieprop="strokeWidth"><span class="ie-val">${l.strokeWidth||0}px</span></div>`:''}
      ${l.type==='badge'?`<div class="ie-row"><label>Text Col</label><input type="color" value="${l.textColor||'#ffffff'}" data-ieprop="textColor"></div>`:''}
      ${l.type==='roundrect'||l.type==='badge'||l.type==='image'?`<div class="ie-row"><label>Radius</label><input type="range" min="0" max="140" step="2" value="${l.radius||0}" data-ieprop="radius"><span class="ie-val">${l.radius||0}px</span></div>`:''}
      ${l.type==='image'?`<div class="ie-row"><label class="check" style="margin:0"><input type="checkbox" data-ieprop="flipX" ${l.flipX?'checked':''}> Flip H</label><button data-ieresetaspect style="padding:4px 8px;font-size:11px">Reset aspect</button></div>`:''}
      <div class="ie-row"><label class="check" style="margin:0"><input type="checkbox" data-ieprop="shadow" ${l.shadow?'checked':''}> Drop shadow</label></div>
      <div class="ie-row"><label>Opacity</label><input type="range" min="5" max="100" step="1" value="${Math.round((l.opacity??1)*100)}" data-ieprop="opacity"><span class="ie-val">${Math.round((l.opacity??1)*100)}%</span></div>
      <div class="ie-row"><label>Rotate</label><input type="range" min="-180" max="180" step="1" value="${Math.round(l.rotation||0)}" data-ieprop="rotation"><span class="ie-val">${Math.round(l.rotation||0)}°</span></div>
    </div>`;
  }

  box.innerHTML=`
    <div class="ie-sec">
      <h3>Background &amp; Filters</h3>
      <div class="ie-row">
        <label>Mode</label>
        <select data-iebgmode>
          <option value="image" ${imgEdState.bgMode==='image'?'selected':''}>Captured Frame / Image</option>
          <option value="solid" ${imgEdState.bgMode==='solid'?'selected':''}>Solid Color</option>
          <option value="gradient" ${imgEdState.bgMode==='gradient'?'selected':''}>Gradient</option>
        </select>
      </div>
      ${imgEdState.bgMode!=='image'?`<div class="ie-row"><label>Colors</label><input type="color" value="${imgEdState.bgColor1}" data-iebgcol="1">${imgEdState.bgMode==='gradient'?`<input type="color" value="${imgEdState.bgColor2}" data-iebgcol="2">`:''}</div>`:''}
      <div class="ie-row"><label>Brightness</label><input type="range" min="40" max="180" value="${f.brightness}" data-iebgf="brightness"><span class="ie-val">${f.brightness}%</span></div>
      <div class="ie-row"><label>Contrast</label><input type="range" min="40" max="180" value="${f.contrast}" data-iebgf="contrast"><span class="ie-val">${f.contrast}%</span></div>
      <div class="ie-row"><label>Saturate</label><input type="range" min="0" max="200" value="${f.saturate}" data-iebgf="saturate"><span class="ie-val">${f.saturate}%</span></div>
      <div class="ie-row"><label>Blur</label><input type="range" min="0" max="20" value="${f.blur}" data-iebgf="blur"><span class="ie-val">${f.blur}px</span></div>
      <div class="ie-row"><label>Vignette</label><input type="range" min="0" max="100" value="${f.vignette}" data-iebgf="vignette"><span class="ie-val">${f.vignette}%</span></div>
      <div class="ie-row"><button data-iebgreset style="padding:4px 8px;font-size:11px">Reset BG Filters</button></div>
    </div>
    ${selHtml}
    <div class="ie-sec">
      <h3>Layers (${imgEdState.layers.length})</h3>
      ${layerListHtml}
    </div>`;
}

function renderImageEditorView(){
  const box=$('#recList');if(!box)return;
  if(!projData){if(!projLoading)loadProjects();box.innerHTML='<div class="empty">Loading projects…</div>';return}
  const projs=projData.projects||[];
  const proj=activeProject();
  if(!proj){
    box.innerHTML=`<div class="tl-root" id="tlRoot"><div class="tl-bar"><span class="small">Create a project in <b>Projects &amp; Timeline</b> first to grab screenshots and save thumbnails or PNGs into your Project Bin.</span><button class="primary" data-recsubtab="projects">Go to Projects &amp; Timeline</button></div></div>`;
    if(typeof tlApplyGlass==='function')tlApplyGlass();
    return;
  }
  const clips=proj.clips||[];
  if(!imgEdState.clipId||!clips.some(c=>c.id===imgEdState.clipId)){
    imgEdState.clipId=clips[0]?.id||null;
  }
  const media=proj.mediaClips||[];
  const thumbs=proj.thumbnails||[];

  box.innerHTML=`<div class="tl-root" id="tlRoot">
    <div class="tl-bar">
      <span class="small">Project</span>
      <select id="ieProjSel">${projs.map(p=>`<option value="${p.id}" ${p.id===proj.id?'selected':''}>${esc(p.name)}</option>`).join('')}</select>
      <span class="rec-exp-tag" style="margin-left:0">EXPERIMENTAL</span>
      <input id="ieSaveName" value="${esc(imgEdState.saveName)}" placeholder="Output PNG name">
      <button class="primary" data-iesave="media" ${imgEdState.saving?'disabled':''}>Save PNG to Project Bin</button>
      <button class="primary" data-iesave="thumbnail" ${imgEdState.saving?'disabled':''}>Export Thumbnail PNG</button>
      <label class="check" style="margin:0;font-size:12px"><input type="checkbox" id="ieAlsoBin" ${imgEdState.alsoAddToBin?'checked':''}> Also add to Bin</label>
      <div class="tl-glass-ctrl">
        <div class="tl-glass-seg"><button type="button" data-tlglass="grey" class="${tlGlass.mode==='grey'?'active':''}">Grey Glass</button><button type="button" data-tlglass="white" class="${tlGlass.mode==='white'?'active':''}">White Glass</button></div>
        <label class="tl-glass-op">Opacity <input type="range" id="tlGlassOp" min="5" max="90" step="1" value="${tlGlass.opacity}"><span id="tlGlassPct">${tlGlass.opacity}%</span></label>
      </div>
    </div>

    <div class="ie-grid">
      <div class="ie-panel">
        <div class="ie-sec">
          <h3>Video Frame Grabber</h3>
          ${clips.length?`
            <select id="ieClipSel">${clips.map(c=>`<option value="${c.id}" ${c.id===imgEdState.clipId?'selected':''}>${esc(c.name)} (${recClock(c.duration)})</option>`).join('')}</select>
            <video id="ieGrabVideo" class="ie-video" controls preload="metadata" crossorigin="anonymous" src="/media/${imgEdState.clipId}"></video>
            <button class="primary" data-iecapture>📸 Capture Frame as Background</button>
          `:`<div class="small">No video clips in this project yet. Import a recording or clip in Projects &amp; Timeline.</div>`}
        </div>

        <div class="ie-sec">
          <h3>Project Bin Images (${media.length}) <button data-ieimport style="padding:4px 8px;font-size:11px">+ Import PNG</button></h3>
          ${media.length?`<div class="ie-media-grid">${media.map(m=>`<div class="ie-media-card">
            <div class="ie-media-thumb"><img src="/media/${m.id}" alt="${esc(m.name)}"></div>
            <div class="ie-media-name" title="${esc(m.name)}">${esc(m.name)}</div>
            <div class="ie-media-btns"><button data-ieaddimg="${m.id}">+ Layer</button><button data-iesetbg="${m.id}">Set BG</button></div>
          </div>`).join('')}</div>`:'<div class="small">No PNG/image assets yet. Click <b>+ Import PNG</b> or save a canvas to the Project Bin.</div>'}
        </div>

        <div class="ie-sec">
          <h3>Saved Thumbnails (${thumbs.length})</h3>
          ${thumbs.length?`<div class="ie-thumb-list">${thumbs.map(t=>`<div class="ie-thumb-row"><span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${esc(t.name)}">${esc(t.name)}</span><div style="display:flex;gap:4px;flex-shrink:0"><button data-iesetbg="${t.id}">Load</button><button data-recopen="${t.id}">Open ↗</button><button data-recreveal="${t.id}">Show</button></div></div>`).join('')}</div>`:'<div class="small">Exported thumbnails save to <code>thumbnails/</code> in your project folder.</div>'}
        </div>
      </div>

      <div class="ie-panel">
        <div class="ie-canvas-bar">
          <button data-ieadd="text">+ Text</button>
          <button data-ieadd="rect">+ Rect</button>
          <button data-ieadd="roundrect">+ Rounded Box</button>
          <button data-ieadd="circle">+ Circle</button>
          <button data-ieadd="arrow">+ Arrow</button>
          <button data-ieadd="badge">+ Badge</button>
          <span style="width:1px;height:18px;background:var(--tl-glass-border);margin:0 2px"></span>
          <button data-iez="up" title="Bring forward">↑ Forward</button>
          <button data-iez="down" title="Send backward">↓ Back</button>
          <button data-iedup>Duplicate</button>
          <button data-ieundo>Undo</button>
          <button data-ieclear>Clear Layers</button>
          <span class="small" style="margin-left:auto">1920 × 1080 PNG</span>
        </div>
        <div class="ie-canvas-wrap">
          <canvas id="ieCanvas" width="${IMG_ED_W}" height="${IMG_ED_H}"></canvas>
        </div>
        <div class="small">Click any layer to select, drag to move, or drag the green corner handles to resize. Saved PNGs in your Project Bin can be dropped straight onto <b>Track OV1</b> in Projects &amp; Timeline.</div>
      </div>

      <div class="ie-panel" id="ieProps"></div>
    </div>
  </div>`;

  if(typeof tlApplyGlass==='function')tlApplyGlass();
  renderImageEditorProps();
  // Re-hydrate image objects if needed
  if(imgEdState.bgSrc&&!imgEdState.bgImg){
    imgEdLoadImage(imgEdState.bgSrc,im=>{imgEdState.bgImg=im;imgEdDraw();});
  }
  imgEdState.layers.forEach(l=>{
    if(l.type==='image'&&l.src&&!l._img){
      imgEdLoadImage(l.src,im=>{l._img=im;imgEdDraw();});
    }
  });
  imgEdDraw();

  const cv=$('#ieCanvas');
  if(cv){
    cv.onpointerdown=e=>{
      const pt=imgEdCanvasPt(e,cv);
      const hit=imgEdHitTest(pt);
      if(!hit){
        if(imgEdState.selId){imgEdState.selId=null;renderImageEditorProps();imgEdDraw();}
        return;
      }
      imgEdState.selId=hit.layer.id;
      imgEdPushUndo();
      imgEdDrag={
        id:hit.layer.id,handle:hit.handle,
        startX:pt.x,startY:pt.y,
        origX:hit.layer.x,origY:hit.layer.y,origW:hit.layer.w,origH:hit.layer.h,
      };
      cv.setPointerCapture(e.pointerId);
      renderImageEditorProps();
      imgEdDraw();
    };
    cv.onpointermove=e=>{
      if(!imgEdDrag)return;
      const l=imgEdState.layers.find(x=>x.id===imgEdDrag.id);
      if(!l)return;
      const pt=imgEdCanvasPt(e,cv);
      const dx=pt.x-imgEdDrag.startX,dy=pt.y-imgEdDrag.startY;
      if(imgEdDrag.handle==='move'){
        l.x=Math.round(imgEdDrag.origX+dx);
        l.y=Math.round(imgEdDrag.origY+dy);
      }else{
        let nx=imgEdDrag.origX,ny=imgEdDrag.origY,nw=imgEdDrag.origW,nh=imgEdDrag.origH;
        if(imgEdDrag.handle.includes('e'))nw=Math.max(40,imgEdDrag.origW+dx);
        if(imgEdDrag.handle.includes('s'))nh=Math.max(40,imgEdDrag.origH+dy);
        if(imgEdDrag.handle.includes('w')){nw=Math.max(40,imgEdDrag.origW-dx);nx=imgEdDrag.origX+(imgEdDrag.origW-nw);}
        if(imgEdDrag.handle.includes('n')){nh=Math.max(40,imgEdDrag.origH-dy);ny=imgEdDrag.origY+(imgEdDrag.origH-nh);}
        if(e.shiftKey&&imgEdDrag.origH>0){
          const ratio=imgEdDrag.origW/imgEdDrag.origH;
          nh=Math.max(40,Math.round(nw/ratio));
        }
        l.x=Math.round(nx);l.y=Math.round(ny);l.w=Math.round(nw);l.h=Math.round(nh);
      }
      imgEdDraw();
    };
    cv.onpointerup=()=>{imgEdDrag=null;};
    cv.onpointercancel=()=>{imgEdDrag=null;};
  }
}

document.addEventListener('click',async e=>{
  if(page!=='recordings'||recSubTab!=='image')return;
  const selItem=e.target.closest('[data-iesel]');
  if(selItem){
    imgEdState.selId=selItem.dataset.iesel;
    renderImageEditorProps();
    imgEdDraw();
    return;
  }
  const b=e.target.closest('button');if(!b)return;
  const d=b.dataset;
  const proj=activeProject();

  if(d.iecapture!==undefined){
    const v=$('#ieGrabVideo');
    if(!v||!v.videoWidth){toast('Play or seek the video clip until a frame loads first.');return;}
    const off=document.createElement('canvas');
    off.width=v.videoWidth;off.height=v.videoHeight;
    off.getContext('2d').drawImage(v,0,0,off.width,off.height);
    imgEdSetBgSrc(off.toDataURL('image/png'));
    toast('Captured video frame as canvas background.');
    return;
  }
  if(d.ieimport!==undefined&&proj){
    const chosen=await pickPath({kind:'file',title:'Choose PNG or image for Project Bin',filter:'Image files (*.png;*.jpg;*.jpeg;*.webp)|*.png;*.jpg;*.jpeg;*.webp|All files (*.*)|*.*'});
    if(!chosen)return;
    if(await projPost('proj-add-media',{project:proj.id,path:chosen,addToTimeline:false})){
      renderImageEditorView();
      toast('Imported image into Project Bin.');
    }
    return;
  }
  if(d.ieaddimg&&proj){
    const m=(proj.mediaClips||[]).find(x=>x.id===d.ieaddimg);
    imgEdAddLayer({type:'image',name:m?.name||'Image',src:'/media/'+d.ieaddimg,x:620,y:280,w:680,h:440,radius:0,shadow:true,flipX:false});
    return;
  }
  if(d.iesetbg){
    imgEdSetBgSrc('/media/'+d.iesetbg);
    toast('Loaded image as canvas background.');
    return;
  }
  if(d.ieadd){
    const t=d.ieadd;
    if(t==='text')imgEdAddLayer({type:'text',name:'Text',text:'INSANE FPS!',font:'Impact',fontSize:128,bold:true,italic:false,fill:'#ffffff',stroke:'#000000',strokeWidth:14,shadow:true,x:460,y:120,w:1000,h:210});
    else if(t==='rect')imgEdAddLayer({type:'rect',name:'Rectangle',fill:'#141821',stroke:'#bded94',strokeWidth:6,shadow:true,x:140,y:760,w:620,h:190});
    else if(t==='roundrect')imgEdAddLayer({type:'roundrect',name:'Rounded Box',fill:'rgba(18,22,30,0.85)',stroke:'#ffffff',strokeWidth:5,radius:28,shadow:true,x:140,y:760,w:620,h:190});
    else if(t==='circle')imgEdAddLayer({type:'circle',name:'Circle',fill:'transparent',stroke:'#ff4757',strokeWidth:12,shadow:true,x:760,y:340,w:380,h:380});
    else if(t==='arrow')imgEdAddLayer({type:'arrow',name:'Arrow',fill:'#ff4757',stroke:'#ffffff',strokeWidth:6,shadow:true,x:740,y:460,w:360,h:150});
    else if(t==='badge')imgEdAddLayer({type:'badge',name:'Badge',text:'RTX 5090',font:'Segoe UI',fontSize:58,fill:'#e63946',stroke:'#ffffff',strokeWidth:5,textColor:'#ffffff',radius:24,shadow:true,x:120,y:90,w:420,h:115});
    return;
  }
  if(d.iez){
    const idx=imgEdState.layers.findIndex(l=>l.id===imgEdState.selId);
    if(idx<0)return;
    const target=d.iez==='up'?idx+1:idx-1;
    if(target<0||target>=imgEdState.layers.length)return;
    imgEdPushUndo();
    const [it]=imgEdState.layers.splice(idx,1);
    imgEdState.layers.splice(target,0,it);
    renderImageEditorProps();imgEdDraw();
    return;
  }
  if(d.iedup!==undefined){
    const l=imgEdSelected();if(!l)return;
    const copy={...l,x:l.x+36,y:l.y+36,_sized:true};
    imgEdAddLayer(copy);
    return;
  }
  if(d.iedel!==undefined){
    if(!imgEdState.selId)return;
    imgEdPushUndo();
    imgEdState.layers=imgEdState.layers.filter(l=>l.id!==imgEdState.selId);
    imgEdState.selId=null;
    renderImageEditorProps();imgEdDraw();
    return;
  }
  if(d.ieundo!==undefined){
    const prev=imgEdState.undo.pop();if(!prev)return;
    imgEdState.bgMode=prev.bgMode;imgEdState.bgSrc=prev.bgSrc;imgEdState.bgColor1=prev.bgColor1;imgEdState.bgColor2=prev.bgColor2;
    imgEdState.bgFilter=prev.bgFilter;imgEdState.layers=prev.layers;imgEdState.selId=prev.selId;
    imgEdState.bgImg=null;
    if(imgEdState.bgSrc)imgEdLoadImage(imgEdState.bgSrc,im=>{imgEdState.bgImg=im;imgEdDraw();});
    imgEdState.layers.forEach(l=>{if(l.type==='image'&&l.src)imgEdLoadImage(l.src,im=>{l._img=im;imgEdDraw();});});
    renderImageEditorProps();imgEdDraw();
    return;
  }
  if(d.ieclear!==undefined){
    if(!imgEdState.layers.length)return;
    imgEdPushUndo();
    imgEdState.layers=[];imgEdState.selId=null;
    renderImageEditorProps();imgEdDraw();
    return;
  }
  if(d.iebgreset!==undefined){
    imgEdState.bgFilter={brightness:100,contrast:100,saturate:100,blur:0,vignette:0};
    renderImageEditorProps();imgEdDraw();
    return;
  }
  if(d.ieresetaspect!==undefined){
    const l=imgEdSelected();
    if(l&&l.type==='image'&&l._img&&l._img.naturalHeight>0){
      l.h=Math.round(l.w*(l._img.naturalHeight/l._img.naturalWidth));
      imgEdDraw();
    }
    return;
  }
  if(d.iesave&&proj){
    imgEdState.saving=true;
    const name=($('#ieSaveName')?.value||imgEdState.saveName||'thumbnail').trim();
    imgEdState.saveName=name;
    const alsoBin=!!$('#ieAlsoBin')?.checked;
    imgEdState.alsoAddToBin=alsoBin;
    try{
      const dataUrl=imgEdExportDataUrl();
      const ok=await projPost('proj-save-image',{
        project:proj.id,
        name,
        dataUrl,
        target:d.iesave,
        alsoAddToBin:d.iesave==='thumbnail'?alsoBin:false,
      });
      if(ok){
        toast(d.iesave==='thumbnail'?'Exported thumbnail PNG!':'Saved PNG into Project Bin!');
      }
    }finally{
      imgEdState.saving=false;
      renderImageEditorView();
    }
    return;
  }
});

document.addEventListener('change',e=>{
  if(page!=='recordings'||recSubTab!=='image')return;
  if(e.target.id==='ieProjSel'){
    projSelectedId=e.target.value;
    imgEdState.clipId=null;
    renderImageEditorView();
    return;
  }
  if(e.target.id==='ieClipSel'){
    imgEdState.clipId=e.target.value;
    const v=$('#ieGrabVideo');
    if(v){v.src='/media/'+imgEdState.clipId;v.load();}
    return;
  }
  if(e.target.id==='ieAlsoBin'){imgEdState.alsoAddToBin=e.target.checked;return;}
  if(e.target.matches('[data-iebgmode]')){
    imgEdState.bgMode=e.target.value;
    renderImageEditorProps();imgEdDraw();
    return;
  }
  const prop=e.target.dataset?.ieprop;
  if(prop){
    const l=imgEdSelected();if(!l)return;
    if(e.target.type==='checkbox')l[prop]=e.target.checked;
    else l[prop]=e.target.value;
    imgEdDraw();
  }
});

document.addEventListener('input',e=>{
  if(page!=='recordings'||recSubTab!=='image')return;
  if(e.target.id==='ieSaveName'){imgEdState.saveName=e.target.value;return;}
  if(e.target.matches('[data-iebgcol]')){
    if(e.target.dataset.iebgcol==='1')imgEdState.bgColor1=e.target.value;
    else imgEdState.bgColor2=e.target.value;
    imgEdDraw();return;
  }
  if(e.target.matches('[data-iebgf]')){
    const k=e.target.dataset.iebgf;
    imgEdState.bgFilter[k]=parseFloat(e.target.value)||0;
    const valEl=e.target.nextElementSibling;
    if(valEl)valEl.textContent=imgEdState.bgFilter[k]+(k==='blur'?'px':'%');
    imgEdDraw();return;
  }
  const prop=e.target.dataset?.ieprop;
  if(prop){
    const l=imgEdSelected();if(!l)return;
    if(prop==='opacity'){
      const v=parseFloat(e.target.value)||100;
      l.opacity=v/100;
      const valEl=e.target.nextElementSibling;if(valEl)valEl.textContent=Math.round(v)+'%';
    }else if(prop==='rotation'){
      l.rotation=parseFloat(e.target.value)||0;
      const valEl=e.target.nextElementSibling;if(valEl)valEl.textContent=Math.round(l.rotation)+'°';
    }else if(prop==='fontSize'||prop==='strokeWidth'||prop==='radius'){
      l[prop]=parseFloat(e.target.value)||0;
      const valEl=e.target.nextElementSibling;if(valEl)valEl.textContent=Math.round(l[prop])+'px';
    }else if(e.target.type!=='checkbox'){
      l[prop]=e.target.value;
    }
    imgEdDraw();
  }
});
