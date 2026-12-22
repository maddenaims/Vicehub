/* Launcher release checker, patch notes viewer, ZIP-over-folder updater, and Options menu for Vicehub */
(function(){
  const css = `
    .launcher-grid .card{overflow:visible!important}
    .launcher-grid .card.lu-menu-open{z-index:30}
    .lu-bar{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-top:8px;padding:9px 12px;border-radius:9px;border:1px solid rgba(189,237,148,.38);background:#202b1e;font-size:12px}
    .lu-bar.ok{border-color:var(--line);background:#151a20;color:var(--muted)}
    .lu-bar.err{border-color:#6d3a3a;background:#291a1c;color:#f2a6a6}
    .lu-bar strong{color:var(--accent);font-weight:650}
    .lu-bar.ok strong{color:var(--text)}
    .lu-bar .lu-spacer{flex:1}
    .lu-btn{padding:5px 10px;font-size:12px;border-radius:7px}
    .lu-upd-wrap{display:inline-flex;align-items:center;gap:6px}
    .lu-info{position:relative;display:inline-flex;align-items:center;justify-content:center;width:20px;height:20px;border-radius:50%;border:1px solid var(--muted);color:var(--muted);font:600 12px/1 'Segoe UI',sans-serif;cursor:help;user-select:none;flex-shrink:0;transition:border-color .15s ease,color .15s ease,background-color .15s ease}
    .lu-info:hover,.lu-info:focus{border-color:var(--accent);color:var(--accent);background:rgba(189,237,148,.1);outline:none}
    .lu-tip{position:absolute;bottom:calc(100% + 9px);right:-8px;width:275px;padding:10px 12px;border-radius:9px;background:#10141a;border:1px solid rgba(189,237,148,.42);color:var(--text);font:400 12px/1.45 'Segoe UI',sans-serif;box-shadow:0 12px 28px rgba(0,0,0,.55);opacity:0;visibility:hidden;transform:translateY(4px);transition:opacity .16s ease,transform .16s ease,visibility .16s ease;pointer-events:none;z-index:50;text-align:left}
    .lu-tip::after{content:'';position:absolute;top:100%;right:13px;border:6px solid transparent;border-top-color:rgba(189,237,148,.42)}
    .lu-info:hover .lu-tip,.lu-info:focus .lu-tip{opacity:1;visibility:visible;transform:none}
    .lu-notes-box{background:#10141a;border:1px solid var(--line);border-radius:10px;padding:16px 20px;max-height:420px;overflow:auto;font-size:13.5px;line-height:1.6;color:var(--text);margin:12px 0;word-break:break-word}
    .lu-notes-box > :first-child{margin-top:0}
    .lu-notes-box > :last-child{margin-bottom:0}
    .lu-notes-box h1,.lu-notes-box h2,.lu-notes-box h3,.lu-notes-box h4{margin:16px 0 8px;color:#fff;font-weight:650;line-height:1.3}
    .lu-notes-box h1{font-size:17px;padding-bottom:6px;border-bottom:1px solid var(--line)}
    .lu-notes-box h2{font-size:15.5px;padding-bottom:4px;border-bottom:1px solid rgba(255,255,255,.08);color:var(--accent)}
    .lu-notes-box h3{font-size:14px;color:var(--accent)}
    .lu-notes-box h4{font-size:13px;color:var(--muted);text-transform:uppercase;letter-spacing:.03em}
    .lu-notes-box p{margin:8px 0}
    .lu-notes-box ul,.lu-notes-box ol{margin:8px 0;padding-left:22px}
    .lu-notes-box li{margin:4px 0}
    .lu-notes-box li > ul,.lu-notes-box li > ol{margin:4px 0}
    .lu-notes-box code{background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.09);padding:1px 5px;border-radius:5px;font-family:Consolas,'Cascadia Code',monospace;font-size:12px;color:#d9f7be}
    .lu-notes-box pre{background:#0b0e13;border:1px solid var(--line);border-radius:8px;padding:10px 12px;overflow-x:auto;margin:10px 0}
    .lu-notes-box pre code{background:none;border:0;padding:0;color:var(--text);font-size:12px;line-height:1.5}
    .lu-notes-box blockquote{margin:10px 0;padding:6px 12px;border-left:3px solid var(--accent);background:rgba(189,237,148,.06);border-radius:0 6px 6px 0;color:var(--muted)}
    .lu-notes-box hr{border:0;border-top:1px solid var(--line);margin:14px 0}
    .lu-notes-box a{color:var(--accent);text-decoration:underline;text-underline-offset:2px}
    .lu-notes-box a:hover{opacity:.85}
    .lu-notes-box strong{color:#fff;font-weight:650}
    .lu-notes-box del{color:var(--muted)}
    .lu-chk{display:inline-block;margin-right:6px;font-weight:700;color:var(--accent)}
    .lu-chk.off{color:var(--muted)}
    .lu-meta{display:flex;flex-wrap:wrap;gap:10px;align-items:center;font-size:12px;color:var(--muted);margin-bottom:10px}
    .lu-pill{display:inline-block;padding:2px 8px;border-radius:999px;font-size:11px;background:#22311f;color:var(--accent);border:1px solid #44613b}
    .lu-pill.pre{background:#3a2d18;color:#ffd073;border-color:#705524}
    .launcher-grid .body .lu-bar{grid-column:1}
    .lu-menu-wrap{position:relative;display:inline-flex}
    .lu-menu{position:absolute;top:calc(100% + 6px);right:0;min-width:228px;padding:6px;border-radius:10px;background:#13171e;border:1px solid var(--line);box-shadow:0 14px 34px rgba(0,0,0,.62);display:none;flex-direction:column;gap:2px;z-index:60}
    .lu-menu.open{display:flex}
    .lu-menu button{width:100%;text-align:left;background:transparent;border:0;border-radius:7px;padding:8px 10px;font-size:12.5px;color:var(--text);display:flex;align-items:center;justify-content:space-between;gap:10px;cursor:pointer;font-weight:500}
    .lu-menu button:hover:not(:disabled){background:rgba(189,237,148,.12);color:var(--accent)}
    .lu-menu button.warn:hover:not(:disabled){background:rgba(255,208,115,.12);color:#ffd073}
    .lu-menu .lu-sep{height:1px;background:var(--line);margin:4px 6px}
    .lu-menu .lu-k{color:var(--muted);font-size:11px}
    .lu-pre-toggle{display:inline-flex;align-items:center;gap:5px;margin:0;padding:3px 7px;border-radius:6px;border:1px solid rgba(255,255,255,.12);background:rgba(255,255,255,.04);color:var(--muted);font-size:11.5px;font-weight:500;cursor:pointer;user-select:none;white-space:nowrap}
    .lu-pre-toggle:hover{border-color:rgba(189,237,148,.45);color:var(--text)}
    .lu-pre-toggle input{width:auto;margin:0;accent-color:var(--accent);cursor:pointer}
    .lu-setup-card{background:#10141a;border:1px solid var(--line);border-radius:10px;padding:12px 14px;margin:10px 0}
    .lu-setup-head{display:flex;align-items:baseline;justify-content:space-between;gap:10px;margin-bottom:6px}
    .lu-setup-head strong{font-size:14px;color:var(--text)}
    .lu-setup-path{font-size:11.5px;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:300px}
    .lu-setup-check{display:flex;align-items:center;gap:8px;margin-top:8px;font-size:12.5px;color:var(--text);cursor:pointer;user-select:none}
    .lu-setup-check input{width:auto;margin:0;accent-color:var(--accent);cursor:pointer}
    .lu-setup-err{margin-top:8px;padding:8px 10px;border-radius:8px;border:1px solid #6d3a3a;background:#291a1c;color:#f2a6a6;font-size:12.5px;display:none}
    .lu-setup-err.show{display:block}
  `;
  const st = document.createElement('style');
  st.textContent = css;
  document.head.appendChild(st);

  const INFO_TEXT = 'Clicking Update will simply extract the updated ZIP over the current launcher folder. Some updates may need to be updated by other means, so check patch notes.';

  const modalWrap = document.createElement('div');
  modalWrap.innerHTML = `<dialog id="luPatchModal" style="width:min(720px,92vw)"><div id="luPatchModalBody"></div></dialog><dialog id="luPlayUpdateModal" style="width:min(620px,92vw)"><div id="luPlayUpdateBody"></div></dialog><dialog id="luSetupModal" style="width:min(580px,92vw)"><form id="luSetupForm"><div id="luSetupBody"></div></form></dialog>`;
  document.body.appendChild(modalWrap);
  $('#luSetupModal')?.addEventListener('close', () => { lu.promptingSetup = false; });

  const lu = {
    checking: false,
    updatingId: '',
    autoCheckedIds: new Set(),
    promptingSetup: false,
    togglingPreId: '',
    busyOpt: '',
  };

  function infoCircleHtml(){
    return `<span class="lu-info" tabindex="0" aria-label="${esc(INFO_TEXT)}">i<span class="lu-tip">${esc(INFO_TEXT)}</span></span>`;
  }

  function closeMenus(){
    document.querySelectorAll('.lu-menu.open').forEach(m => m.classList.remove('open'));
    document.querySelectorAll('.launcher-grid .card.lu-menu-open').forEach(c => c.classList.remove('lu-menu-open'));
  }

  async function luPost(action, body={}){
    const r = await fetch('/api/' + action, {
      method: 'POST',
      headers: {'Content-Type':'application/json', 'X-Hub-Token': state.token},
      body: JSON.stringify(body),
    });
    const d = await r.json();
    if(!r.ok) throw Error(d.error || 'Request failed');
    return d;
  }

  async function checkUpdates(profileId='', opts={}){
    if(lu.checking) return;
    const silent = Boolean(opts.silent);
    lu.checking = true;
    render();
    try{
      const data = await luPost('launcher-check-updates', profileId ? {id: profileId} : {});
      state = data;
      render();
      if(!silent){
        const count = (state.profiles || []).filter(p => p.releaseStatus && p.releaseStatus.hasUpdate).length;
        if(profileId){
          const p = (state.profiles || []).find(x => x.id === profileId);
          const st = p?.releaseStatus;
          if(st?.error) toast(st.error);
          else if(st?.hasUpdate) toast(`New release available for ${p.name}: ${st.latestTag}`);
          else toast(`${p?.name || 'Launcher'} is up to date.`);
        }else{
          toast(count ? `${count} launcher update${count===1?'':'s'} available.` : 'All tracked launchers are up to date.');
        }
      }
    }catch(e){
      if(!silent) toast(e.message);
    }finally{
      lu.checking = false;
      render();
    }
  }

  async function runUpdate(profileId, assetName=''){
    if(lu.updatingId) return false;
    lu.updatingId = profileId;
    render();
    const dlg = $('#luPatchModal');
    if(dlg?.open) dlg.close();
    try{
      const data = await luPost('launcher-update', {id: profileId, asset: assetName});
      const res = data.launcherUpdate || {};
      state = data;
      render();
      const modeTag = res.updateMode === 'dropin' ? ' · drop-in' : (res.updateMode === 'full_split' ? ' · full split archive' : '');
      toast(`Updated ${res.profile || 'launcher'} to ${res.tag || 'latest'}${modeTag} (${res.extracted || 0} files extracted).`);
      return true;
    }catch(e){
      toast(e.message);
      return false;
    }finally{
      lu.updatingId = '';
      render();
    }
  }

  window.checkUpdateBeforePlay = async function(profileId){
    let p = (state?.profiles || []).find(x => x.id === profileId);
    if(!p || !p.releaseUrl) return 'proceed';
    if(!p.releaseStatus){
      try{ await checkUpdates(profileId, {silent: true}); }catch(_){}
      p = (state?.profiles || []).find(x => x.id === profileId);
    }
    const rs = p?.releaseStatus;
    if(!rs || !rs.hasUpdate) return 'proceed';
    return await new Promise(resolve => {
      const dlg = $('#luPlayUpdateModal');
      const body = $('#luPlayUpdateBody');
      const verStr = rs.installedVersion ? `${esc(rs.installedVersion)} → ${esc(rs.latestTag)}` : esc(rs.latestTag || 'New version');
      const hasZip = Boolean(rs.defaultZip && rs.defaultZip.url);
      const notesHtml = rs.body ? `<div class="lu-notes-box" style="max-height:220px">${renderMarkdown(rs.body)}</div>` : '';
      body.innerHTML = `
        <h2 style="margin:0 0 6px">Update available for ${esc(p.name)}</h2>
        <div class="lu-meta">
          <span class="lu-pill${rs.prerelease ? ' pre' : ''}">${verStr}${rs.prerelease ? ' · pre-release' : ''}</span>
          ${rs.publishedAt ? `<span>Released ${esc(rs.publishedAt.slice(0, 10))}</span>` : ''}
          ${rs.releaseUrl ? `<a href="${esc(rs.releaseUrl)}" target="_blank" rel="noopener" style="color:var(--accent)">View release ↗</a>` : ''}
        </div>
        <p style="margin:6px 0 10px">A new update is available. Would you like to install it before playing?</p>
        ${notesHtml}
        <div class="actions" style="align-items:center">
          <button type="button" id="luPuCancel">Cancel</button>
          <button type="button" id="luPuSkip">Play anyway</button>
          ${hasZip ? `<span class="lu-upd-wrap"><button type="button" class="primary" id="luPuUpdate">Update &amp; Play ▶</button>${infoCircleHtml()}</span>` : ''}
        </div>
      `;
      let done = false;
      const finish = val => {
        if(done) return;
        done = true;
        if(dlg.open) dlg.close();
        resolve(val);
      };
      dlg.oncancel = e => { e.preventDefault(); finish('cancel'); };
      $('#luPuCancel').onclick = () => finish('cancel');
      $('#luPuSkip').onclick = () => finish('proceed');
      const updBtn = $('#luPuUpdate');
      if(updBtn){
        updBtn.onclick = async () => {
          updBtn.disabled = true;
          $('#luPuSkip').disabled = true;
          $('#luPuCancel').disabled = true;
          updBtn.textContent = 'Updating…';
          const ok = await runUpdate(p.id, '');
          if(ok){
            finish('proceed');
          }else{
            updBtn.disabled = false;
            $('#luPuSkip').disabled = false;
            $('#luPuCancel').disabled = false;
            updBtn.textContent = 'Update & Play ▶';
          }
        };
      }
      dlg.showModal();
    });
  };

  async function runOption(profileId, opt){
    closeMenus();
    if(lu.busyOpt) return;
    if(opt === 'check-update'){
      await checkUpdates(profileId);
      return;
    }
    if(opt === 'rollback'){
      await runRollback(profileId);
      return;
    }
    if(opt === 'launch-ui'){
      try{
        if(typeof window.launchWithCheck === 'function'){
          await window.launchWithCheck(profileId, {direct: false});
        }else{
          await api('launch', {id: profileId});
        }
      }catch(e){ toast(e.message); }
      return;
    }
    if(opt === 'clear-cache' || opt === 'clear-logs'){
      lu.busyOpt = opt + ':' + profileId;
      try{
        const endpoint = opt === 'clear-cache' ? 'launcher-clear-cache' : 'launcher-clear-logs';
        const data = await luPost(endpoint, {id: profileId});
        const info = data.launcherOption || {};
        state = data;
        render();
        toast(info.message || 'Done.');
      }catch(e){
        toast(e.message);
      }finally{
        lu.busyOpt = '';
      }
      return;
    }
    if(opt.startsWith('open-')){
      const kind = opt.slice(5);
      try{
        await luPost('launcher-open-folder', {id: profileId, kind});
      }catch(e){
        toast(e.message);
      }
    }
  }

  function safeLink(url){
    const u = String(url || '').trim();
    return /^https?:\/\//i.test(u) ? u : '';
  }

  function renderInlineMd(raw){
    const codeSlots = [];
    let s = esc(raw).replace(/`([^`]+)`/g, (_, code) => {
      const idx = codeSlots.length;
      codeSlots.push('<code>' + code + '</code>');
      return '\x00C' + idx + '\x00';
    });
    const linkSlots = [];
    s = s.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_, label, url) => {
      const href = safeLink(url);
      if(!href) return label;
      const idx = linkSlots.length;
      linkSlots.push(`<a href="${href}" target="_blank" rel="noopener">${label}</a>`);
      return '\x00L' + idx + '\x00';
    });
    s = s.replace(/(^|[\s(])(https?:\/\/[^\s<)]+)/g, (_, pre, url) => {
      const clean = url.replace(/[.,;:!?]+$/, '');
      const trail = url.slice(clean.length);
      const idx = linkSlots.length;
      linkSlots.push(`<a href="${clean}" target="_blank" rel="noopener">${clean}</a>`);
      return pre + '\x00L' + idx + '\x00' + trail;
    });
    s = s.replace(/\*\*\*([^*]+)\*\*\*/g, '<strong><em>$1</em></strong>');
    s = s.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
    s = s.replace(/__([^_]+)__/g, '<strong>$1</strong>');
    s = s.replace(/~~([^~]+)~~/g, '<del>$1</del>');
    s = s.replace(/(^|[^*])\*([^\s*][^*]*?[^\s*]|[^\s*])\*(?!\*)/g, '$1<em>$2</em>');
    s = s.replace(/\x00L(\d+)\x00/g, (_, i) => linkSlots[Number(i)]);
    s = s.replace(/\x00C(\d+)\x00/g, (_, i) => codeSlots[Number(i)]);
    return s;
  }

  function renderMarkdown(md){
    const src = String(md || '').replace(/\r\n?/g, '\n').trim();
    if(!src) return '<p>No patch notes were included with this release.</p>';
    const lines = src.split('\n');
    const out = [];
    let i = 0;
    while(i < lines.length){
      const line = lines[i];
      const trimmed = line.trim();
      if(!trimmed){ i++; continue; }
      if(/^```/.test(trimmed)){
        i++;
        const code = [];
        while(i < lines.length && !/^```/.test(lines[i].trim())){
          code.push(lines[i]);
          i++;
        }
        if(i < lines.length) i++;
        out.push('<pre><code>' + esc(code.join('\n')) + '</code></pre>');
        continue;
      }
      if(/^(-{3,}|\*{3,}|_{3,})$/.test(trimmed)){
        out.push('<hr>');
        i++;
        continue;
      }
      const hMatch = trimmed.match(/^(#{1,4})\s+(.+)$/);
      if(hMatch){
        const lvl = hMatch[1].length;
        out.push(`<h${lvl}>${renderInlineMd(hMatch[2].replace(/\s+#+$/, ''))}</h${lvl}>`);
        i++;
        continue;
      }
      if(/^>\s?/.test(trimmed)){
        const q = [];
        while(i < lines.length && /^>\s?/.test(lines[i].trim())){
          q.push(lines[i].trim().replace(/^>\s?/, ''));
          i++;
        }
        out.push('<blockquote>' + q.map(renderInlineMd).join('<br>') + '</blockquote>');
        continue;
      }
      if(/^\s*[-*+]\s+/.test(line)){
        const items = [];
        while(i < lines.length && /^\s*[-*+]\s+/.test(lines[i])){
          let txt = lines[i].replace(/^\s*[-*+]\s+/, '');
          const chk = txt.match(/^\[([ xX])\]\s+(.*)$/);
          if(chk){
            const done = chk[1].toLowerCase() === 'x';
            txt = `<span class="lu-chk ${done?'':'off'}">${done?'☑':'☐'}</span>` + renderInlineMd(chk[2]);
          }else{
            txt = renderInlineMd(txt);
          }
          items.push('<li>' + txt + '</li>');
          i++;
        }
        out.push('<ul>' + items.join('') + '</ul>');
        continue;
      }
      if(/^\s*\d+\.\s+/.test(line)){
        const items = [];
        while(i < lines.length && /^\s*\d+\.\s+/.test(lines[i])){
          items.push('<li>' + renderInlineMd(lines[i].replace(/^\s*\d+\.\s+/, '')) + '</li>');
          i++;
        }
        out.push('<ol>' + items.join('') + '</ol>');
        continue;
      }
      const para = [];
      while(i < lines.length){
        const t = lines[i].trim();
        if(!t || /^```/.test(t) || /^(#{1,4})\s+/.test(t) || /^(-{3,}|\*{3,}|_{3,})$/.test(t) || /^>\s?/.test(t) || /^\s*[-*+]\s+/.test(lines[i]) || /^\s*\d+\.\s+/.test(lines[i])) break;
        para.push(renderInlineMd(lines[i]));
        i++;
      }
      out.push('<p>' + para.join('<br>') + '</p>');
    }
    return out.join('');
  }

  function renderUpdateDiffHtml(d){
    const sum = d.summary || {};
    const files = d.files || {};
    const ov = files.overwrite || [], add = files.add || [], pres = files.preserve || [];
    return `
      <div style="margin:10px 0;padding:12px 14px;border-radius:10px;border:1px solid var(--line);background:#10141a">
        <div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:8px">
          <strong>File-Diff Preview (${esc(d.asset || '')})</strong>
          <span class="lu-pill" style="background:#3a2d18;color:#ffd073;border-color:#705524">${sum.overwrite || 0} overwrite</span>
          <span class="lu-pill">${sum.add || 0} new</span>
          ${sum.preserve ? `<span class="lu-pill" style="background:#1c2b3a;color:#8cc8ff;border-color:#35567a">${sum.preserve} protected</span>` : ''}
          ${sum.configsTouched ? `<span class="lu-pill" style="background:#3d1f24;color:#ff9e9e;border-color:#7d3a44">⚠ ${sum.configsTouched} config(s) overwritten</span>` : ''}
        </div>
        <p class="small" style="margin:0 0 8px">Vicehub automatically saves a rollback snapshot of every overwritten file before applying the update.</p>
        ${ov.length ? `<details open style="margin:6px 0"><summary class="small" style="cursor:pointer;color:#ffd073"><strong>Will overwrite (${sum.overwrite})</strong></summary><div style="max-height:140px;overflow:auto;margin-top:4px;font:12px/1.5 Consolas,monospace">${ov.map(f => `<div>${f.isConfig ? '<span style="color:#ff9e9e">[CFG]</span> ' : ''}${esc(f.rel)} <span class="small">(${(f.size/1024).toFixed(1)} KB)</span></div>`).join('')}</div></details>` : ''}
        ${add.length ? `<details style="margin:6px 0"><summary class="small" style="cursor:pointer;color:var(--accent)"><strong>New files (${sum.add})</strong></summary><div style="max-height:140px;overflow:auto;margin-top:4px;font:12px/1.5 Consolas,monospace">${add.map(f => `<div>+ ${esc(f.rel)}</div>`).join('')}</div></details>` : ''}
        ${pres.length ? `<details style="margin:6px 0"><summary class="small" style="cursor:pointer;color:#8cc8ff"><strong>Protected &amp; preserved (${sum.preserve})</strong></summary><div style="max-height:110px;overflow:auto;margin-top:4px;font:12px/1.5 Consolas,monospace">${pres.map(f => `<div>🛡 ${esc(f.rel)}</div>`).join('')}</div></details>` : ''}
      </div>
    `;
  }

  async function runRollback(profileId, snapId=''){
    const snaps = (state?.launcherRollbacks || {})[profileId] || [];
    const snap = snaps.find(s => s.id === snapId) || snaps[0];
    const ver = snap?.fromVersion || 'previous version';
    if(!confirm(`Roll back this launcher to ${ver}? Close the game/launcher first. All overwritten files from that snapshot will be restored.`)) return;
    try{
      const data = await luPost('launcher-rollback', {id: profileId, snapshot: snapId || snap?.id || ''});
      const res = data.launcherRollback || {};
      state = data;
      const dlg = $('#luPatchModal'); if(dlg?.open) dlg.close();
      render();
      toast(`Rolled back ${res.profile || 'launcher'} to ${res.fromVersion || 'previous'} (${res.restored || 0} restored, ${res.removed || 0} removed).`);
    }catch(err){ toast(err.message); }
  }

  function openPatchNotes(profileId){
    const p = (state.profiles || []).find(x => x.id === profileId);
    if(!p || !p.releaseStatus) return;
    const rs = p.releaseStatus;
    const zips = rs.zipAssets || [];
    const defName = rs.defaultZip?.name || (zips[0]?.name || '');
    const modeLabel = rs.updateMode === 'dropin' ? 'In-place drop-in update (keeps config, saves, mods & DLLs)' : (rs.updateMode === 'full_split' ? 'Full archive upgrade (joins split parts; preserves lmb.toml, saves & mods)' : '');
    const modeNote = modeLabel ? `<div class="small" style="margin:0 0 8px;color:var(--accent)">${esc(modeLabel)}</div>` : '';
    const assetPicker = modeNote + (zips.length > 1
      ? `<label style="margin:10px 0 5px">Release ZIP to extract</label><select id="luModalAsset">${zips.map(z => `<option value="${esc(z.name)}" ${z.name===defName?'selected':''}>${esc(z.name)}${z.isSplit ? ' [split archive]' : ''} (${(z.size/1024/1024).toFixed(1)} MB)</option>`).join('')}</select>`
      : (defName ? `<div class="small" style="margin-bottom:8px">ZIP asset: <code>${esc(defName)}</code>${rs.defaultZip?.isSplit ? ' [split archive]' : ''}${rs.defaultZip?.size ? ' (' + (rs.defaultZip.size/1024/1024).toFixed(1) + ' MB)' : ''}</div>` : '<div class="notice" style="margin:8px 0">This release has no .zip asset. Follow the patch notes or open the release page to update manually.</div>'));
    const snaps = (state.launcherRollbacks || {})[p.id] || [];
    const rbHtml = snaps.length ? `<div style="margin:10px 0;padding:10px 12px;border-radius:8px;border:1px solid var(--line);background:#12171e"><div class="small" style="margin-bottom:6px"><strong>Rollback Snapshots (${snaps.length})</strong></div>${snaps.map(s => `<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:4px 0"><span class="small"><strong>${esc(s.fromVersion)}</strong> (before ${esc(s.toVersion)}) · ${esc(s.createdAt)} · ${s.fileCount} files</span><button type="button" class="lu-btn" data-lu-rollback="${esc(p.id)}" data-lu-snap="${esc(s.id)}">Rollback ↩</button></div>`).join('')}</div>` : '';

    const body = $('#luPatchModalBody');
    body.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px">
        <div>
          <h2 style="margin:0 0 6px">${esc(p.name)} · ${esc(rs.latestName || rs.latestTag || 'Release')}</h2>
          <div class="lu-meta">
            <span class="lu-pill ${rs.prerelease?'pre':''}">${esc(rs.latestTag || '')}${rs.prerelease?' (pre-release)':''}</span>
            ${rs.installedVersion ? `<span>Installed: ${esc(rs.installedVersion)}</span>` : '<span>Installed version not set</span>'}
            ${rs.publishedAt ? `<span>Published ${esc(rs.publishedAt.slice(0,10))}</span>` : ''}
          </div>
        </div>
        ${rs.htmlUrl ? `<a href="${esc(rs.htmlUrl)}" target="_blank" rel="noopener"><button type="button" class="lu-btn">Open release ↗</button></a>` : ''}
      </div>
      <div class="lu-notes-box">${renderMarkdown(rs.body)}</div>
      ${assetPicker}
      <div id="luDiffBox"></div>
      ${rbHtml}
      <div class="actions" style="align-items:center">
        ${rs.hasUpdate ? `<button type="button" data-lu-mark="${esc(p.id)}">Mark as current</button>` : ''}
        ${defName ? `<button type="button" data-lu-preview="${esc(p.id)}">Preview file changes</button>` : ''}
        <button type="button" onclick="document.getElementById('luPatchModal').close()">Close</button>
        ${defName ? `<span class="lu-upd-wrap"><button type="button" class="primary" data-lu-modal-update="${esc(p.id)}" ${lu.updatingId===p.id?'disabled':''}>${lu.updatingId===p.id?'Updating…':'Update'}</button>${infoCircleHtml()}</span>` : ''}
      </div>
    `;
    $('#luPatchModal').showModal();
  }

  function buildOptionsMenu(p){
    const snaps = (state?.launcherRollbacks || {})[p.id] || [];
    const latestSnap = snaps[0];
    const wrap = document.createElement('span');
    wrap.className = 'lu-menu-wrap';
    wrap.innerHTML = `
      <button type="button" data-lu-menu-toggle="${esc(p.id)}" aria-haspopup="menu" aria-expanded="false">Options ▾</button>
      <div class="lu-menu" role="menu" data-lu-menu="${esc(p.id)}">
        <button type="button" role="menuitem" class="warn" data-lu-opt="clear-cache" data-id="${esc(p.id)}"><span>Clear shader cache</span><span class="lu-k">🧹</span></button>
        <button type="button" role="menuitem" class="warn" data-lu-opt="clear-logs" data-id="${esc(p.id)}"><span>Clear runner logs</span><span class="lu-k">🧹</span></button>
        <div class="lu-sep"></div>
        <button type="button" role="menuitem" data-lu-opt="open-root" data-id="${esc(p.id)}"><span>Open launcher folder</span><span class="lu-k">↗</span></button>
        <button type="button" role="menuitem" data-lu-opt="open-cache" data-id="${esc(p.id)}"><span>Open shader cache folder</span><span class="lu-k">↗</span></button>
        ${p.mods ? `<button type="button" role="menuitem" data-lu-opt="open-mods" data-id="${esc(p.id)}"><span>Open mods folder</span><span class="lu-k">↗</span></button>` : ''}
        ${p.saves ? `<button type="button" role="menuitem" data-lu-opt="open-saves" data-id="${esc(p.id)}"><span>Open saves folder</span><span class="lu-k">↗</span></button>` : ''}
        ${p.releaseUrl ? `<div class="lu-sep"></div><button type="button" role="menuitem" data-lu-opt="check-update" data-id="${esc(p.id)}"><span>Check for updates</span><span class="lu-k">↻</span></button>` : ''}
        ${latestSnap ? `<button type="button" role="menuitem" class="warn" data-lu-opt="rollback" data-id="${esc(p.id)}"><span>Rollback to ${esc(latestSnap.fromVersion)}</span><span class="lu-k">↩</span></button>` : ''}
      </div>
    `;
    return wrap;
  }

  window.renderLauncherUpdates = function(){
    if((page !== 'launchers' && page !== 'settings') || !state) return;
    const profiles = state.profiles || [];
    const tracked = profiles.filter(p => p.releaseUrl);

    // Add "Check for updates" button next to Find launchers
    const findBtn = $('#findLaunchers');
    if(findBtn && tracked.length && !$('#luCheckAll')){
      const wrap = document.createElement('div');
      wrap.style.cssText = 'display:flex;gap:8px;align-items:center';
      findBtn.parentNode.insertBefore(wrap, findBtn);
      const chk = document.createElement('button');
      chk.id = 'luCheckAll';
      chk.textContent = lu.checking ? 'Checking updates…' : 'Check for updates ↻';
      chk.disabled = lu.checking;
      wrap.appendChild(chk);
      wrap.appendChild(findBtn);
    }

    // Enhance every rendered launcher card with Options menu + optional release update bar
    const cards = document.querySelectorAll('.launcher-grid .card[data-profile-id]');
    cards.forEach(card => {
      const p = profiles.find(x => x.id === card.dataset.profileId);
      if(!p) return;

      // Inject Options ▾ menu right after Play ▶
      const actions = card.querySelector('.actions');
      if(actions && !actions.querySelector('.lu-menu-wrap')){
        const playBtn = actions.querySelector('[data-action="launch"][data-direct]') || actions.querySelector('[data-action="launch"]');
        const menuWrap = buildOptionsMenu(p);
        if(playBtn && playBtn.nextSibling){
          actions.insertBefore(menuWrap, playBtn.nextSibling);
        }else{
          actions.appendChild(menuWrap);
        }
      }

      if(!p.releaseUrl) return;
      const body = card.querySelector('.body');
      if(!body || body.querySelector('.lu-bar')) return;
      const rs = p.releaseStatus;
      const bar = document.createElement('div');
      const isUpdating = lu.updatingId === p.id;
      const isPreBusy = lu.togglingPreId === p.id;
      const preToggle = `<label class="lu-pre-toggle" title="Include prerelease / beta updates when checking"><input type="checkbox" data-lu-pre-toggle="${esc(p.id)}" ${p.includePrerelease?'checked':''} ${(lu.checking||isPreBusy)?'disabled':''}><span>Prereleases</span></label>`;

      if(!rs){
        bar.className = 'lu-bar ok';
        bar.innerHTML = `<span>${lu.checking?'Checking for updates…':'Auto-checking updates'}</span><span class="lu-spacer"></span>${preToggle}<button type="button" class="lu-btn" data-lu-check="${esc(p.id)}" ${lu.checking?'disabled':''}>Check now</button>`;
      }else if(rs.error){
        bar.className = 'lu-bar err';
        bar.innerHTML = `<span>Update check failed: ${esc(rs.error)}</span><span class="lu-spacer"></span>${preToggle}<button type="button" class="lu-btn" data-lu-check="${esc(p.id)}" ${lu.checking?'disabled':''}>Retry</button>`;
      }else if(rs.hasUpdate){
        bar.className = 'lu-bar';
        const verStr = rs.installedVersion ? `${esc(rs.installedVersion)} → ${esc(rs.latestTag)}` : esc(rs.latestTag);
        const hasZip = Boolean(rs.defaultZip && rs.defaultZip.url);
        bar.innerHTML = `
          <strong>✦ New release: ${verStr}</strong>
          <span class="lu-spacer"></span>
          ${preToggle}
          <button type="button" class="lu-btn" data-lu-notes="${esc(p.id)}">Patch notes</button>
          ${hasZip ? `<span class="lu-upd-wrap"><button type="button" class="primary lu-btn" data-lu-update="${esc(p.id)}" ${isUpdating?'disabled':''}>${isUpdating?'Updating…':'Update'}</button>${infoCircleHtml()}</span>` : ''}
        `;
      }else{
        bar.className = 'lu-bar ok';
        bar.innerHTML = `
          <span>✓ Up to date · <strong>${esc(rs.latestTag || rs.installedVersion || '')}</strong></span>
          <span class="lu-spacer"></span>
          ${preToggle}
          <button type="button" class="lu-btn" data-lu-notes="${esc(p.id)}">Patch notes</button>
          <button type="button" class="lu-btn" data-lu-check="${esc(p.id)}" ${lu.checking?'disabled':''}>↻</button>
        `;
      }
      body.appendChild(bar);
    });

    // Automatically poll updates for any newly detected or unchecked tracked launcher
    const unchecked = tracked.filter(p => !p.releaseStatus && !lu.autoCheckedIds.has(p.id));
    if(unchecked.length && !lu.checking){
      unchecked.forEach(p => lu.autoCheckedIds.add(p.id));
      checkUpdates('', {silent: true});
    }

    // Prompt for a GitHub or GTAHub link only if an autodetected launcher was not recognized
    maybePromptUnrecognizedLaunchers();
  };

  function maybePromptUnrecognizedLaunchers(){
    if(lu.promptingSetup || !state || !Array.isArray(state.profiles)) return;
    const pending = state.profiles.filter(p => p.needsReleasePrompt && !p.releaseUrl);
    if(!pending.length) return;
    const dlg = $('#luSetupModal');
    if(!dlg || dlg.open) return;
    // Wait if another modal (e.g., welcome theme picker or find dialog) is currently open
    if(document.querySelector('dialog[open]')) return;

    lu.promptingSetup = true;
    const title = pending.length === 1
      ? `Set up updates for ${pending[0].name}`
      : `Set up updates for ${pending.length} detected launchers`;
    const cards = pending.map(p => `
      <div class="lu-setup-card" data-lu-setup-id="${esc(p.id)}">
        <div class="lu-setup-head">
          <strong>${esc(p.name)}</strong>
          <span class="lu-setup-path" title="${esc(p.exe)}">${esc(p.exe)}</span>
        </div>
        <label style="margin-top:4px">GitHub or GTAHub page URL (main repo or /releases)</label>
        <input type="text" data-lu-setup-url placeholder="https://github.com/owner/repo or https://github.com/owner/repo/releases" autocomplete="off">
        <label class="lu-setup-check">
          <input type="checkbox" data-lu-setup-pre>
          <span>Include prerelease updates</span>
        </label>
      </div>
    `).join('');
    $('#luSetupBody').innerHTML = `
      <h2>${esc(title)}</h2>
      <p>ViceHub didn't recognize ${pending.length === 1 ? 'this launcher' : 'these launchers'} automatically. Paste the GitHub page (main page or Releases page) or GTAHub page to check for updates automatically.</p>
      ${cards}
      <div id="luSetupErr" class="lu-setup-err"></div>
      <div class="actions" style="margin-top:14px">
        <button type="button" id="luSetupSkip">Skip for now</button>
        <button type="submit" class="primary" id="luSetupSave">Save &amp; check for updates</button>
      </div>
    `;
    dlg.showModal();
  }
  window.promptAutodetectedLaunchers = maybePromptUnrecognizedLaunchers;

  async function submitSetupModal(skipAll){
    const dlg = $('#luSetupModal');
    const errEl = $('#luSetupErr');
    const saveBtn = $('#luSetupSave');
    const skipBtn = $('#luSetupSkip');
    if(errEl){ errEl.textContent = ''; errEl.classList.remove('show'); }
    const rows = Array.from(document.querySelectorAll('#luSetupBody .lu-setup-card'));
    const items = rows.map(row => ({
      id: row.dataset.luSetupId,
      releaseUrl: skipAll ? '' : (row.querySelector('[data-lu-setup-url]')?.value || '').trim(),
      includePrerelease: skipAll ? false : Boolean(row.querySelector('[data-lu-setup-pre]')?.checked),
      skip: Boolean(skipAll),
    }));
    if(saveBtn) saveBtn.disabled = true;
    if(skipBtn) skipBtn.disabled = true;
    try{
      const data = await luPost('launcher-setup-updates', {items});
      const configured = data.configuredIds || [];
      state = data;
      if(dlg?.open) dlg.close();
      lu.promptingSetup = false;
      render();
      if(configured.length){
        toast(`Update link saved for ${configured.length} launcher${configured.length===1?'':'s'}. Checking for updates…`);
        checkUpdates('', {silent: false});
      }
    }catch(err){
      if(errEl){ errEl.textContent = err.message || 'Invalid URL.'; errEl.classList.add('show'); }
      else toast(err.message);
    }finally{
      if(saveBtn) saveBtn.disabled = false;
      if(skipBtn) skipBtn.disabled = false;
    }
  }

  document.addEventListener('submit', async e => {
    if(e.target && e.target.id === 'luSetupForm'){
      e.preventDefault();
      await submitSetupModal(false);
    }
  });

  document.addEventListener('change', async e => {
    const chk = e.target.closest('[data-lu-pre-toggle]');
    if(!chk) return;
    const id = chk.dataset.luPreToggle;
    const enabled = Boolean(chk.checked);
    lu.togglingPreId = id;
    chk.disabled = true;
    try{
      const data = await luPost('launcher-toggle-prerelease', {id, includePrerelease: enabled});
      state = data;
      render();
      toast(enabled ? 'Prerelease updates enabled.' : 'Prerelease updates disabled.');
    }catch(err){
      chk.checked = !enabled;
      toast(err.message);
    }finally{
      lu.togglingPreId = '';
      render();
    }
  });

  // Background auto-poll every 15 minutes while ViceHub is open
  setInterval(() => {
    if(document.hidden || lu.checking || !state) return;
    const tracked = (state.profiles || []).filter(p => p.releaseUrl);
    if(tracked.length) checkUpdates('', {silent: true});
  }, 15 * 60 * 1000);

  document.addEventListener('keydown', e => {
    if(e.key === 'Escape') closeMenus();
  });

  document.addEventListener('click', async e => {
    const toggle = e.target.closest('[data-lu-menu-toggle]');
    if(toggle){
      e.stopPropagation();
      const id = toggle.dataset.luMenuToggle;
      const wrap = toggle.closest('.lu-menu-wrap');
      const menu = wrap?.querySelector('.lu-menu');
      const card = toggle.closest('.card');
      const wasOpen = menu?.classList.contains('open');
      closeMenus();
      if(!wasOpen && menu){
        menu.classList.add('open');
        toggle.setAttribute('aria-expanded', 'true');
        if(card) card.classList.add('lu-menu-open');
      }
      return;
    }

    const optBtn = e.target.closest('[data-lu-opt]');
    if(optBtn){
      e.stopPropagation();
      await runOption(optBtn.dataset.id, optBtn.dataset.luOpt);
      return;
    }

    if(!e.target.closest('.lu-menu-wrap')){
      closeMenus();
    }

    const b = e.target.closest('button');
    if(!b) return;
    if(b.id === 'luSetupSkip'){
      await submitSetupModal(true);
      return;
    }
    if(b.id === 'luCheckAll'){
      await checkUpdates('');
      return;
    }
    if(b.dataset.luCheck){
      await checkUpdates(b.dataset.luCheck);
      return;
    }
    if(b.dataset.luPreview){
      const pid = b.dataset.luPreview;
      const asset = $('#luModalAsset')?.value || '';
      const box = $('#luDiffBox');
      b.disabled = true; b.textContent = 'Downloading & diffing…';
      if(box) box.innerHTML = '<div class="small" style="margin:8px 0">Downloading release archive to inspect file changes (cached for one-click Update)…</div>';
      try{
        const r = await fetch('/api/launcher-update-preview?' + new URLSearchParams({id: pid, asset}));
        const d = await r.json();
        if(!r.ok) throw Error(d.error || 'Preview failed');
        if(box) box.innerHTML = renderUpdateDiffHtml(d);
      }catch(err){
        if(box) box.innerHTML = `<div class="notice" style="margin:8px 0">${esc(err.message)}</div>`;
      }finally{
        b.disabled = false; b.textContent = 'Preview file changes';
      }
      return;
    }
    if(b.dataset.luRollback){
      await runRollback(b.dataset.luRollback, b.dataset.luSnap || '');
      return;
    }
    if(b.dataset.luNotes){
      openPatchNotes(b.dataset.luNotes);
      return;
    }
    if(b.dataset.luUpdate){
      await runUpdate(b.dataset.luUpdate, '');
      return;
    }
    if(b.dataset.luModalUpdate){
      const assetSel = $('#luModalAsset');
      await runUpdate(b.dataset.luModalUpdate, assetSel ? assetSel.value : '');
      return;
    }
    if(b.dataset.luMark){
      try{
        const data = await luPost('launcher-mark-current', {id: b.dataset.luMark});
        state = data;
        $('#luPatchModal')?.close();
        render();
        toast('Marked as current version.');
      }catch(err){ toast(err.message); }
      return;
    }
  });
})();
