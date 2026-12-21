/* FasterMP (SixM) section for Vicehub: Server Browser, Direct Boot, Character Notes, Launcher Manager & MP Settings */
(function(){
  const css = `
    .fmp-bar{display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:space-between;padding:14px 18px;border:1px solid var(--line);border-radius:12px;background:var(--panel);margin-bottom:18px}
    .fmp-stats-line{display:flex;flex-wrap:wrap;gap:14px;align-items:center;font-size:13px;color:var(--muted)}
    .fmp-stats-line strong{color:var(--text);font-size:15px}
    .fmp-dot{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--accent);margin-right:6px;box-shadow:0 0 8px var(--accent)}
    .fmp-boot-controls{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
    .fmp-boot-controls select{width:auto;min-width:155px;padding:8px 10px;font-size:13px}
    .fmp-subnav{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:20px;border-bottom:1px solid var(--line);padding-bottom:12px}
    .fmp-subnav button{padding:9px 15px;font-size:13px;background:transparent;border:1px solid transparent;color:var(--muted)}
    .fmp-subnav button.active{background:#293326;color:var(--accent);border-color:rgba(189,237,148,.35)}
    .fmp-pill{display:inline-block;padding:2px 8px;border-radius:999px;font-size:11px;background:#252c34;color:var(--muted);margin-left:6px;border:1px solid var(--line)}
    .fmp-pill.ok{background:#22311f;color:var(--accent);border-color:#44613b}
    .fmp-pill.warn{background:#3a2d18;color:#ffd073;border-color:#705524}
    .fmp-pill.err{background:#3a1d24;color:#ff8a99;border-color:#70303c}
    .fmp-toolbar{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-bottom:16px}
    .fmp-toolbar input[type=search]{flex:1;min-width:220px;padding:10px 12px}
    .fmp-toolbar select{width:auto;padding:10px 12px}
    .fmp-filters{display:flex;gap:6px;flex-wrap:wrap}
    .fmp-filters button{padding:8px 12px;font-size:12px}
    .fmp-filters button.active{background:#293326;color:var(--accent);border-color:rgba(189,237,148,.45)}
    .fmp-srv-list{display:grid;grid-template-columns:repeat(auto-fill,minmax(360px,1fr));gap:14px}
    .fmp-srv{border:1px solid var(--line);border-radius:13px;background:var(--panel);padding:16px 18px;display:flex;flex-direction:column;gap:10px}
    .fmp-srv-head{display:flex;gap:12px;align-items:flex-start}
    .fmp-icon{width:44px;height:44px;border-radius:10px;background:linear-gradient(135deg,#2a3936,#1d242d);border:1px solid var(--line);display:flex;align-items:center;justify-content:center;font-weight:800;font-size:15px;color:var(--accent);flex-shrink:0;overflow:hidden}
    .fmp-icon img{width:100%;height:100%;object-fit:cover;display:block}
    .fmp-srv-title{flex:1;min-width:0}
    .fmp-srv-title h3{margin:0 0 4px;font-size:15px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    .fmp-srv-meta{display:flex;flex-wrap:wrap;gap:8px;align-items:center;font-size:12px;color:var(--muted)}
    .fmp-star{padding:6px 10px;font-size:15px;line-height:1;background:transparent;border:1px solid var(--line)}
    .fmp-star.on{color:#ffd55a;border-color:#6b5822;background:#2c2614}
    .fmp-desc{font-size:13px;color:var(--muted);line-height:1.5;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;min-height:38px}
    .fmp-tags{display:flex;flex-wrap:wrap;gap:5px}
    .fmp-tag{font-size:11px;padding:3px 8px;border-radius:6px;background:#171c22;border:1px solid var(--line);color:var(--muted)}
    .fmp-popbar{height:4px;border-radius:99px;background:#12171d;overflow:hidden}
    .fmp-popbar>i{display:block;height:100%;background:var(--accent);border-radius:99px}
    .fmp-srv-foot{display:flex;gap:8px;align-items:center;margin-top:auto;padding-top:4px}
    .fmp-srv-foot .primary{flex:1}
    .fmp-notes-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(350px,1fr));gap:14px}
    .fmp-note{border:1px solid var(--line);border-radius:13px;background:var(--panel);padding:18px;display:flex;flex-direction:column;gap:10px}
    .fmp-note.pinned{border-color:rgba(189,237,148,.48)}
    .fmp-facts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;background:#13181e;border:1px solid var(--line);border-radius:9px;padding:10px 12px;font-size:12px}
    .fmp-facts div span{display:block;color:var(--muted);font-size:10px;text-transform:uppercase;letter-spacing:.8px;margin-bottom:2px}
    .fmp-facts div strong{font-weight:600;color:var(--text);word-break:break-word}
    .fmp-note-body{font-size:13px;color:var(--muted);line-height:1.55;white-space:pre-wrap;max-height:110px;overflow:hidden}
    .fmp-settings-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:12px;margin:16px 0}
    .fmp-toggle{display:flex;align-items:flex-start;gap:10px;padding:12px 14px;border:1px solid var(--line);border-radius:10px;background:var(--panel);cursor:pointer}
    .fmp-toggle input{margin-top:3px;flex-shrink:0}
    .fmp-toggle strong{display:block;font-size:13px;margin-bottom:2px;color:var(--text)}
    .fmp-toggle span{display:block;font-size:12px;color:var(--muted);line-height:1.4}
    .fmp-log{background:#0e1217;border:1px solid var(--line);border-radius:10px;padding:12px 14px;font:12px Consolas,monospace;color:#c3d0d4;white-space:pre-wrap;max-height:260px;overflow:auto;margin-top:10px}
    .fmp-form-grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}
    .fmp-form-grid .full{grid-column:1 / -1}
    .fmp-form-grid label{margin:8px 0 4px}
    .fmp-textarea{width:100%;min-height:140px;background:#11161b;color:var(--text);border:1px solid var(--line);border-radius:7px;padding:11px;font:inherit;resize:vertical}
    .fmp-roster{display:flex;flex-wrap:wrap;gap:6px;max-height:150px;overflow:auto;padding:10px;background:#12171d;border:1px solid var(--line);border-radius:9px}
    .fmp-roster span{font-size:12px;padding:3px 8px;border-radius:6px;background:#1e252e;color:var(--text)}
    #content.fmp-locked{pointer-events:none;user-select:none;filter:blur(4px);opacity:.45;transition:filter .2s ease,opacity .2s ease}
    .fmp-gate-head{display:flex;align-items:center;gap:12px;margin-bottom:10px}
    .fmp-gate-badge{width:42px;height:42px;border-radius:11px;display:flex;align-items:center;justify-content:center;font-size:20px;background:rgba(189,237,148,.12);border:1px solid rgba(189,237,148,.32);color:var(--accent);flex-shrink:0}
    .fmp-gate-box{background:#13181e;border:1px solid var(--line);border-radius:10px;padding:12px 14px;margin:12px 0;font-size:13px}
    .fmp-gate-box strong{color:var(--text)}
    .fmp-gate-prog{margin:16px 0 8px}
    .fmp-gate-prog-row{display:flex;justify-content:space-between;align-items:baseline;gap:10px;margin-bottom:8px;font-size:13px}
    .fmp-gate-prog-row strong{color:var(--text);font-weight:600}
    .fmp-gate-pct{font-variant-numeric:tabular-nums;color:var(--accent);font-weight:700;font-size:14px}
    .fmp-progress-track{position:relative;height:12px;border-radius:999px;background:#10151b;border:1px solid var(--line);overflow:hidden}
    .fmp-progress-fill{height:100%;width:0%;border-radius:999px;background:linear-gradient(90deg,#8fd96c,var(--accent));transition:width .24s ease;position:relative;overflow:hidden}
    .fmp-progress-fill.running::after{content:'';position:absolute;inset:0;background:linear-gradient(90deg,transparent,rgba(255,255,255,.32),transparent);transform:translateX(-100%);animation:fmpShimmer 1.3s infinite}
    @keyframes fmpShimmer{to{transform:translateX(100%)}}
    .fmp-gate-err{background:#32171e;border:1px solid #753040;color:#ffb4be;border-radius:10px;padding:11px 14px;margin:12px 0;font-size:13px;line-height:1.45}
    @media(max-width:650px){.fmp-srv-list,.fmp-notes-grid,.fmp-form-grid{grid-template-columns:1fr}}
  `;
  const st = document.createElement('style');
  st.textContent = css;
  document.head.appendChild(st);

  // Inject modals once
  const modalsHtml = `
    <dialog id="fmpInstallGateModal" style="width:520px">
      <div id="fmpInstallGateBody"></div>
    </dialog>
    <dialog id="fmpServerModal" style="width:660px">
      <div id="fmpServerModalBody"></div>
    </dialog>
    <dialog id="fmpDirectModal" style="width:540px">
      <form id="fmpDirectForm">
        <h2>Direct connect &amp; boot</h2>
        <p>Enter a server address (<code>host:port</code>) or FasterMP invite code (<code>sixm-xxxx-xxxx-xxxx</code>). Adding a 64-character certificate fingerprint arms instant auto-join on boot.</p>
        <label>Server address or invite code</label>
        <input name="join" required placeholder="play.example.com:30120 or sixm-abcd-efgh-ijkl">
        <label>Server name (optional, for history)</label>
        <input name="name" placeholder="My RP Server">
        <label>Certificate fingerprint (optional · 64 hex characters)</label>
        <input name="fingerprint" placeholder="Leave blank if joining by invite code or IP only">
        <label>Start mode</label>
        <select name="mode">
          <option value="free">Free Roam</option>
          <option value="story">Story</option>
          <option value="any">Server Default</option>
        </select>
        <div class="actions">
          <button type="button" onclick="document.getElementById('fmpDirectModal').close()">Cancel</button>
          <button class="primary">Boot &amp; Join ↗</button>
        </div>
      </form>
    </dialog>
    <dialog id="fmpNoteModal" style="width:680px">
      <form id="fmpNoteForm">
        <h2 id="fmpNoteModalTitle">New character / RP note</h2>
        <input type="hidden" name="id">
        <input type="hidden" name="serverKey">
        <input type="hidden" name="serverJoin">
        <input type="hidden" name="serverFingerprint">
        <div class="fmp-form-grid">
          <div>
            <label>Character or note name</label>
            <input name="name" required placeholder="e.g. Marco Vance">
          </div>
          <div>
            <label>Role / Faction / Job</label>
            <input name="role" placeholder="e.g. LSPD Detective, Mechanic">
          </div>
          <div>
            <label>Pick a server (links boot button)</label>
            <select id="fmpNoteServerPick"></select>
          </div>
          <div>
            <label>Server name (custom or linked)</label>
            <input name="serverName" placeholder="e.g. KiwiRP 24/7">
          </div>
          <div>
            <label>Alias / Callsign</label>
            <input name="alias" placeholder="e.g. Unit 24 / 'Viper'">
          </div>
          <div>
            <label>Phone number</label>
            <input name="phone" placeholder="e.g. 555-0194">
          </div>
          <div>
            <label>Vehicles / Plates</label>
            <input name="vehicles" placeholder="e.g. Black Banshee (VICE88)">
          </div>
          <div>
            <label>Home / Hideout</label>
            <input name="location" placeholder="e.g. Ocean Beach Apt #4B">
          </div>
          <div>
            <label>Cash / Bank / Assets</label>
            <input name="money" placeholder="e.g. $45,000 bank, garage">
          </div>
          <div>
            <label>Tags (comma-separated)</label>
            <input name="tags" placeholder="serious-rp, cop, main">
          </div>
          <div class="full">
            <label>Backstory, contacts, debts &amp; session notes</label>
            <textarea class="fmp-textarea" name="body" placeholder="Write character facts, allies/enemies, RP storylines, server rules, or keybinds..."></textarea>
          </div>
          <div class="full">
            <label class="check"><input type="checkbox" name="pinned"> Pin this character note to the top</label>
          </div>
        </div>
        <div class="actions">
          <button type="button" onclick="document.getElementById('fmpNoteModal').close()">Cancel</button>
          <button class="primary">Save note</button>
        </div>
      </form>
    </dialog>
  `;
  const wrap = document.createElement('div');
  wrap.innerHTML = modalsHtml;
  document.body.appendChild(wrap);

  const gateModal = $('#fmpInstallGateModal');
  if(gateModal){
    gateModal.addEventListener('cancel', e => {
      // Block Escape so users cannot bypass the install gate or interrupt an active install
      e.preventDefault();
    });
  }

  const fmp = {
    subtab: 'servers',
    filter: 'all',
    search: '',
    sort: 'players',
    noteSearch: '',
    noteServerFilter: '',
    loading: false,
    serversData: null,
    overview: null,
    booting: false,
    installingId: '',
    prevPage: 'launchers',
    wasOnFasterMP: false,
    gate: {
      state: 'idle', // 'idle' | 'prompt' | 'installing' | 'done' | 'error'
      percent: 0,
      stage: '',
      detail: '',
      error: '',
      targetChoice: '',
      jobId: '',
      pollTimer: null,
    },
  };

  function hasFasterMPInstalled(){
    return (fmp.overview?.profiles || []).some(p => p.installed === 'yes');
  }

  function isLmbProfile(p){
    if(!p) return false;
    const hay = `${p.name || ''} ${p.exe || ''} ${p.mods || ''}`.toLowerCase();
    return hay.includes('larpmorebetter') || hay.includes('larp-launcher') || /\blmb\b/.test(hay);
  }

  function configurableProfiles(){
    return (fmp.overview?.profiles || []).filter(p => Boolean(p.mods || p.exe));
  }

  function syncFasterMPLock(locked){
    const root = $('#content');
    if(!root) return;
    root.classList.toggle('fmp-locked', Boolean(locked) && page === 'fastermp');
  }

  function clearGatePoll(){
    if(fmp.gate.pollTimer){
      clearTimeout(fmp.gate.pollTimer);
      fmp.gate.pollTimer = null;
    }
  }

  function renderInstallGate(){
    const body = $('#fmpInstallGateBody');
    if(!body) return;
    const g = fmp.gate;
    const profiles = fmp.overview?.profiles || [];
    const usable = configurableProfiles();
    const rel = fmp.overview?.release || {};
    const partial = profiles.find(p => p.installed === 'missing_client' || p.installed === 'missing_host');

    if(g.state === 'installing' || g.state === 'done'){
      const pct = Math.max(0, Math.min(100, Math.round(g.percent || 0)));
      const done = g.state === 'done';
      body.innerHTML = `
        <div class="fmp-gate-head">
          <div class="fmp-gate-badge">${done ? '✓' : '↓'}</div>
          <div>
            <h2 style="margin:0 0 2px">${done ? 'FasterMP installed' : 'Installing FasterMP…'}</h2>
            <div class="small">${done ? 'Unlocking FasterMP tab now…' : 'Setting up folders, dependencies, and the FasterMP mod…'}</div>
          </div>
        </div>
        <div class="fmp-gate-prog">
          <div class="fmp-gate-prog-row">
            <strong>${esc(g.stage || 'Installing FasterMP…')}</strong>
            <span class="fmp-gate-pct">${pct}%</span>
          </div>
          <div class="fmp-progress-track">
            <div class="fmp-progress-fill ${done ? '' : 'running'}" style="width:${pct}%"></div>
          </div>
          ${g.detail ? `<div class="small" style="margin-top:8px">${esc(g.detail)}</div>` : ''}
        </div>
      `;
      return;
    }

    if(g.state === 'error'){
      body.innerHTML = `
        <div class="fmp-gate-head">
          <div class="fmp-gate-badge" style="color:#ff8a99;border-color:#70303c;background:#3a1d24">!</div>
          <div>
            <h2 style="margin:0 0 2px">Couldn’t install FasterMP</h2>
            <div class="small">FasterMP must be installed before using the FasterMP tab.</div>
          </div>
        </div>
        <div class="fmp-gate-err">${esc(g.error || 'Installation failed.')}</div>
        <div class="actions">
          <button type="button" id="fmpGateCancel">Go back</button>
          <button type="button" id="fmpGateGoLaunchers">Open Settings</button>
          <button type="button" class="primary" id="fmpGateRetry">Try again</button>
        </div>
      `;
      return;
    }

    if(!usable.length){
      body.innerHTML = `
        <div class="fmp-gate-head">
          <div class="fmp-gate-badge">◎</div>
          <div>
            <h2 style="margin:0 0 2px">FasterMP mod required</h2>
            <div class="small">No launcher is configured in Vicehub yet.</div>
          </div>
        </div>
        <p style="margin:10px 0 0;color:var(--muted);line-height:1.5">
          Vicehub can automatically search this PC for your GTA launcher, create its <code>mods</code> folder if needed, install any missing dependencies, and install FasterMP for you.
        </p>
        <div class="actions">
          <button type="button" id="fmpGateCancel">No, go back</button>
          <button type="button" id="fmpGateGoLaunchers">Add manually</button>
          <button type="button" class="primary" id="fmpGateAutoDetect">Auto-detect &amp; install</button>
        </div>
      `;
      return;
    }

    const activeId = (typeof window.getActiveProfile === 'function' ? window.getActiveProfile()?.id : '') || '';
    if(!g.targetChoice || (g.targetChoice !== '__all__' && !usable.some(p => p.id === g.targetChoice))){
      const pref = fmp.overview?.prefs?.profileId || '';
      g.targetChoice = (activeId && usable.some(p => p.id === activeId))
        ? activeId
        : ((pref && usable.some(p => p.id === pref)) ? pref : usable[0].id);
    }

    const relSummary = rel.tag
      ? `${rel.tag}${rel.modAsset?.size ? ' · ' + (rel.modAsset.size / 1024 / 1024).toFixed(1) + ' MB' : ''}`
      : 'Latest GitHub release';

    const targetHtml = usable.length === 1
      ? `<div class="fmp-gate-box">
           <div><strong>Launcher:</strong> ${esc(usable[0].name)}${usable[0].id === activeId ? ' <span class="small">(Active)</span>' : ''}</div>
           <div class="small" style="margin-top:4px">Mods folder: ${usable[0].mods ? esc(usable[0].mods) : 'Will be created automatically'}</div>
           <div class="small" style="margin-top:4px">Release: ${esc(relSummary)}</div>
         </div>`
      : `<div class="fmp-gate-box">
           <label style="margin:0 0 6px;display:block">Install FasterMP into</label>
           <select id="fmpGateProfile" style="width:100%">
             ${usable.map(p => `<option value="${esc(p.id)}" ${g.targetChoice===p.id?'selected':''}>${esc(p.name)}${p.id===activeId?' (Active)':''} — ${esc(p.mods || 'auto-create mods folder')}</option>`).join('')}
             <option value="__all__" ${g.targetChoice==='__all__'?'selected':''}>All launchers (${usable.length})</option>
           </select>
           <div class="small" style="margin-top:8px">Release: ${esc(relSummary)}</div>
         </div>`;

    const runningWarn = fmp.overview?.running
      ? `<div class="fmp-gate-err" style="background:#322615;border-color:#705524;color:#ffe0a3"><strong>${esc(fmp.overview.running)} is currently running.</strong> Close the game first so FasterMP can install cleanly.</div>`
      : '';

    body.innerHTML = `
      <div class="fmp-gate-head">
        <div class="fmp-gate-badge">◎</div>
        <div>
          <h2 style="margin:0 0 2px">FasterMP mod required</h2>
          <div class="small">${partial ? esc(partial.statusLabel) + ' — incomplete FasterMP install detected.' : 'FasterMP isn’t installed in your launcher yet.'}</div>
        </div>
      </div>
      <p style="margin:10px 0 4px;color:var(--muted);line-height:1.5">
        You need the FasterMP mod (<code>sixm.dll</code> and <code>sixm_host.dll</code>) installed before using the FasterMP tab. Vicehub can automatically create any missing mods/data folders, install required dependencies, and install FasterMP for you now.
      </p>
      <div class="fmp-gate-err" style="background:#322615;border-color:#705524;color:#ffe0a3"><strong>Compatibility Notice:</strong> SixM / FasterMP currently does not work with LarpMoreBetter (LMB) on the latest update. Please use <strong>VODKA</strong> instead for multiplayer.</div>
      ${runningWarn}
      ${targetHtml}
      <div class="actions">
        <button type="button" id="fmpGateCancel">No, go back</button>
        <button type="button" class="primary" id="fmpGateInstallYes">Yes, install automatically</button>
      </div>
    `;
  }

  function openInstallGate(){
    if(page !== 'fastermp') return;
    syncFasterMPLock(true);
    if(fmp.gate.state === 'idle' || fmp.gate.state === 'done'){
      fmp.gate.state = 'prompt';
      fmp.gate.targetChoice = '';
      fmp.gate.error = '';
      fmp.gate.percent = 0;
      fmp.gate.stage = '';
      fmp.gate.detail = '';
    }
    renderInstallGate();
    const dlg = $('#fmpInstallGateModal');
    if(dlg && !dlg.open) dlg.showModal();
  }

  function closeInstallGate(goBack=false){
    clearGatePoll();
    fmp.gate.state = 'idle';
    fmp.gate.jobId = '';
    const dlg = $('#fmpInstallGateModal');
    if(dlg && dlg.open) dlg.close();
    syncFasterMPLock(false);
    if(goBack){
      fmp.wasOnFasterMP = false;
      page = fmp.prevPage && fmp.prevPage !== 'fastermp' ? fmp.prevPage : 'launchers';
      render();
    }
  }

  async function pollInstallJob(jobId){
    clearGatePoll();
    try{
      const st = await fmpGet('/api/fmp-install-status?job=' + encodeURIComponent(jobId));
      if(fmp.gate.jobId !== jobId) return;
      fmp.gate.percent = st.percent ?? fmp.gate.percent;
      fmp.gate.stage = st.stage || fmp.gate.stage;
      fmp.gate.detail = st.detail || '';

      if(st.status === 'done'){
        fmp.gate.state = 'done';
        fmp.gate.percent = 100;
        if(st.overview) fmp.overview = st.overview;
        renderInstallGate();
        setTimeout(() => {
          if(fmp.gate.jobId !== jobId) return;
          closeInstallGate(false);
          if(page === 'fastermp') drawFasterMP();
          const tag = st.result?.tag ? ' ' + st.result.tag : '';
          toast(`FasterMP${tag} installed and ready!`);
        }, 650);
        return;
      }

      if(st.status === 'error'){
        fmp.gate.state = 'error';
        fmp.gate.error = st.error || 'Installation failed.';
        renderInstallGate();
        return;
      }

      renderInstallGate();
      fmp.gate.pollTimer = setTimeout(() => pollInstallJob(jobId), 200);
    }catch(err){
      fmp.gate.state = 'error';
      fmp.gate.error = err.message || 'Lost connection while installing FasterMP.';
      renderInstallGate();
    }
  }

  async function startAutomaticInstall(autoDetect=false){
    const usable = configurableProfiles();
    let payload;
    if(autoDetect || !usable.length){
      payload = {autoDetect: true};
    }else{
      const sel = $('#fmpGateProfile');
      if(sel) fmp.gate.targetChoice = sel.value;
      const activeId = (typeof window.getActiveProfile === 'function' ? window.getActiveProfile()?.id : '') || '';
      const fallbackId = (activeId && usable.some(p => p.id === activeId)) ? activeId : usable[0].id;
      const choice = fmp.gate.targetChoice || fallbackId;
      payload = choice === '__all__'
        ? {profileIds: usable.map(p => p.id)}
        : {profileId: choice};
    }

    fmp.gate.state = 'installing';
    fmp.gate.percent = 3;
    fmp.gate.stage = payload.autoDetect ? 'Searching for installed launchers…' : 'Starting FasterMP installation…';
    fmp.gate.detail = '';
    fmp.gate.error = '';
    renderInstallGate();

    try{
      const started = await fmpPost('fmp-install-start', payload);
      fmp.gate.jobId = started.jobId;
      fmp.gate.percent = started.percent ?? 3;
      fmp.gate.stage = started.stage || fmp.gate.stage;
      renderInstallGate();
      pollInstallJob(started.jobId);
    }catch(err){
      fmp.gate.state = 'error';
      fmp.gate.error = err.message || 'Could not start FasterMP installation.';
      renderInstallGate();
    }
  }

  async function fmpGet(path){
    const r = await fetch(path);
    const d = await r.json();
    if(!r.ok) throw Error(d.error || 'Request failed');
    return d;
  }

  async function fmpPost(action, body={}){
    const r = await fetch('/api/' + action, {
      method: 'POST',
      headers: {'Content-Type':'application/json', 'X-Hub-Token': state.token},
      body: JSON.stringify(body),
    });
    const d = await r.json();
    if(!r.ok) throw Error(d.error || 'Action failed');
    return d;
  }

  function initials(name){
    const words = String(name || '?').replace(/[^a-zA-Z0-9\s]/g,' ').trim().split(/\s+/).filter(Boolean);
    if(!words.length) return 'FM';
    if(words.length === 1) return words[0].slice(0,2).toUpperCase();
    return (words[0][0] + words[1][0]).toUpperCase();
  }

  function relTime(ts){
    if(!ts) return '';
    const diff = Math.max(0, Math.floor(Date.now()/1000) - ts);
    if(diff < 60) return 'just now';
    if(diff < 3600) return Math.floor(diff/60) + 'm ago';
    if(diff < 86400) return Math.floor(diff/3600) + 'h ago';
    return Math.floor(diff/86400) + 'd ago';
  }

  function selectedProfileId(){
    const profiles = fmp.overview?.profiles || [];
    const pref = fmp.overview?.prefs?.profileId || '';
    if(pref && profiles.some(p => p.id === pref)) return pref;
    const ready = profiles.find(p => p.installed === 'yes');
    return ready ? ready.id : (profiles[0]?.id || '');
  }

  function selectedMode(){
    return fmp.overview?.prefs?.mode || 'free';
  }

  async function loadFasterMP(forceRefresh=false, checkGate=false){
    fmp.loading = true;
    if(checkGate && !hasFasterMPInstalled()) syncFasterMPLock(true);
    drawFasterMP();
    try{
      const q = forceRefresh ? '?refresh=1' : '';
      const [ov, srv] = await Promise.all([
        fmpGet('/api/fmp-overview' + q),
        fmpGet('/api/fmp-servers' + q),
      ]);
      fmp.overview = ov;
      fmp.serversData = srv;
    }catch(e){
      toast(e.message);
    }finally{
      fmp.loading = false;
      if(page === 'fastermp'){
        drawFasterMP();
        if(checkGate && fmp.overview){
          if(!hasFasterMPInstalled()){
            openInstallGate();
          }else{
            syncFasterMPLock(false);
          }
        }
      }
    }
  }

  window.renderFasterMP = function(){
    const entering = !fmp.wasOnFasterMP;
    fmp.wasOnFasterMP = true;
    if(entering){
      if(!hasFasterMPInstalled()) syncFasterMPLock(true);
      if(!fmp.loading){
        loadFasterMP(false, true);
      }
    }else if(!fmp.overview && !fmp.loading){
      loadFasterMP(false, true);
    }
    drawFasterMP();
  };

  function filteredServers(){
    const list = fmp.serversData?.servers || [];
    const q = fmp.search.trim().toLowerCase();
    let out = list.filter(s => {
      if(fmp.filter === 'favorites' && !s.isFavorite) return false;
      if(fmp.filter === 'recent' && !s.lastVisited) return false;
      if(fmp.filter === 'populated' && !(s.playerCount > 0)) return false;
      if(!q) return true;
      const hay = [
        s.name,
        s.description,
        s.join,
        ...(s.tags || []),
        ...(s.players || []),
      ].join(' ').toLowerCase();
      return hay.includes(q);
    });
    if(fmp.sort === 'name'){
      out.sort((a,b) => a.name.localeCompare(b.name));
    }else if(fmp.sort === 'slots'){
      out.sort((a,b) => (b.maxPlayers - a.maxPlayers) || (b.playerCount - a.playerCount));
    }else if(fmp.filter === 'recent'){
      out.sort((a,b) => (b.lastVisited - a.lastVisited));
    }else{
      out.sort((a,b) => (b.playerCount - a.playerCount) || a.name.localeCompare(b.name));
    }
    return out;
  }

  function renderHeaderBar(){
    const stats = fmp.serversData?.stats || {};
    const now = stats.now || {};
    const srvCount = now.servers ?? (fmp.serversData?.servers?.length ?? '—');
    const plyCount = now.players ?? '—';
    const peak24 = stats.day?.peak ?? stats.week?.peak ?? null;
    const profiles = fmp.overview?.profiles || [];
    const curProf = selectedProfileId();
    const curMode = selectedMode();

    const profOpts = profiles.length
      ? profiles.map(p => `<option value="${esc(p.id)}" ${p.id===curProf?'selected':''}>${esc(p.name)} (${p.installed==='yes'?'Ready':p.statusLabel})</option>`).join('')
      : '<option value="">No launchers configured</option>';

    return `
      <div class="fmp-bar">
        <div class="fmp-stats-line">
          <span><i class="fmp-dot"></i><strong>${esc(srvCount)}</strong> servers online</span>
          <span><strong>${esc(plyCount)}</strong> players right now</span>
          ${peak24 !== null ? `<span><strong>${esc(peak24)}</strong> 24h peak</span>` : ''}
          ${fmp.overview?.running ? `<span class="fmp-pill warn">Running: ${esc(fmp.overview.running)}</span>` : ''}
        </div>
        <div class="fmp-boot-controls">
          <select id="fmpBootProfile" title="Launcher to boot into FasterMP">${profOpts}</select>
          <select id="fmpBootMode" title="Start mode when booting into a server">
            <option value="free" ${curMode==='free'?'selected':''}>Mode: Free Roam</option>
            <option value="story" ${curMode==='story'?'selected':''}>Mode: Story</option>
            <option value="any" ${curMode==='any'?'selected':''}>Mode: Server Default</option>
          </select>
        </div>
      </div>
    `;
  }

  function renderSubnav(){
    const srvCount = fmp.serversData?.servers?.length ?? 0;
    const noteCount = fmp.overview?.notes?.length ?? 0;
    const hasAlert = Boolean(
      fmp.overview?.diagnostics?.problem ||
      (fmp.overview?.profiles || []).some(p => (p.strays && p.strays.length) || p.installed !== 'yes')
    );
    return `
      <div class="fmp-subnav">
        <button data-fmp-tab="servers" class="${fmp.subtab==='servers'?'active':''}">Servers <span class="fmp-pill">${srvCount}</span></button>
        <button data-fmp-tab="notes" class="${fmp.subtab==='notes'?'active':''}">Characters &amp; Notes <span class="fmp-pill">${noteCount}</span></button>
        <button data-fmp-tab="launcher" class="${fmp.subtab==='launcher'?'active':''}">Launcher &amp; Install ${hasAlert?'<span class="fmp-pill warn">!</span>':''}</button>
        <button data-fmp-tab="settings" class="${fmp.subtab==='settings'?'active':''}">MP Settings</button>
      </div>
    `;
  }

  function renderServersTab(){
    const err = fmp.serversData?.error;
    const list = filteredServers();
    const hist = fmp.serversData?.history || [];
    const toolbar = `
      <div class="fmp-toolbar">
        <input type="search" id="fmpSearch" value="${esc(fmp.search)}" placeholder="Search servers, tags, descriptions, or online players…">
        <div class="fmp-filters">
          <button data-fmp-filter="all" class="${fmp.filter==='all'?'active':''}">All</button>
          <button data-fmp-filter="populated" class="${fmp.filter==='populated'?'active':''}">Populated</button>
          <button data-fmp-filter="favorites" class="${fmp.filter==='favorites'?'active':''}">★ Favorites</button>
          <button data-fmp-filter="recent" class="${fmp.filter==='recent'?'active':''}">◷ Recent</button>
        </div>
        <select id="fmpSort">
          <option value="players" ${fmp.sort==='players'?'selected':''}>Most players</option>
          <option value="name" ${fmp.sort==='name'?'selected':''}>Name (A–Z)</option>
          <option value="slots" ${fmp.sort==='slots'?'selected':''}>Max slots</option>
        </select>
        <button id="fmpOpenDirect">Direct Connect</button>
        <button id="fmpRefresh" ${fmp.loading?'disabled':''}>↻ Refresh</button>
      </div>
    `;

    let body = '';
    if(err){
      body += `<div class="notice">${esc(err)}</div>`;
    }

    if(fmp.filter === 'recent'){
      if(!hist.length){
        body += '<div class="empty">No recent servers yet.<br>Boot into a server from Vicehub or in-game F8 and it will show up here.</div>';
      }else{
        body += `<div class="sectionhead" style="margin-top:8px"><h2>Recently visited <span class="small">/ ${hist.length} servers</span></h2><button id="fmpClearHistory">Clear history</button></div>`;
        body += hist.map(h => `
          <div class="row">
            <div>
              <strong>${esc(h.name)}</strong>
              <span class="small">${esc(h.join)} · ${h.at ? 'Last joined ' + relTime(h.at) : 'Saved'} ${h.fingerprint ? '· Verified pin' : ''}</span>
            </div>
            <div class="actions">
              <button data-fmp-note-for-join="${esc(h.join)}" data-fmp-note-for-name="${esc(h.name)}" data-fmp-note-for-key="${esc(h.key)}" data-fmp-note-for-fp="${esc(h.fingerprint)}">+ Note</button>
              <button class="primary" data-fmp-boot-join="${esc(h.join)}" data-fmp-boot-name="${esc(h.name)}" data-fmp-boot-fp="${esc(h.fingerprint)}" data-fmp-boot-key="${esc(h.key)}" ${fmp.booting?'disabled':''}>Boot &amp; Join ↗</button>
            </div>
          </div>
        `).join('');
      }
      return toolbar + body;
    }

    if(fmp.loading && !fmp.serversData){
      return toolbar + '<div class="empty">Loading live FasterMP servers…</div>';
    }
    if(!list.length){
      return toolbar + `<div class="empty">${fmp.search || fmp.filter!=='all' ? 'No servers match your current filter.' : 'No public servers returned right now.'}</div>`;
    }

    body += '<div class="fmp-srv-list">' + list.map(s => {
      const pct = s.maxPlayers > 0 ? Math.min(100, Math.round((s.playerCount / s.maxPlayers) * 100)) : 0;
      const iconHtml = s.iconUrl
        ? `<img src="${esc(s.iconUrl)}" alt="" onerror="this.remove()">`
        : esc(initials(s.name));
      return `
        <article class="fmp-srv">
          <div class="fmp-srv-head">
            <div class="fmp-icon">${iconHtml}</div>
            <div class="fmp-srv-title">
              <h3 title="${esc(s.name)}">${esc(s.name)}</h3>
              <div class="fmp-srv-meta">
                <span class="fmp-pill ${s.playerCount>0?'ok':''}" style="margin:0">${s.playerCount} / ${s.maxPlayers || '?'} players</span>
                ${s.version ? `<span>p${esc(s.version)}</span>` : ''}
                ${s.noteCount ? `<span class="fmp-pill" style="margin:0;cursor:pointer" data-fmp-jump-notes="${esc(s.name)}">${s.noteCount} note${s.noteCount===1?'':'s'}</span>` : ''}
              </div>
            </div>
            <button class="fmp-star ${s.isFavorite?'on':''}" data-fmp-fav="${esc(s.key)}" title="${s.isFavorite?'Remove favorite':'Add to favorites (syncs with in-game F8)'}">${s.isFavorite?'★':'☆'}</button>
          </div>
          <div class="fmp-popbar"><i style="width:${pct}%"></i></div>
          <div class="fmp-desc" title="${esc(s.description)}">${esc(s.description || 'No description provided.')}</div>
          ${s.tags && s.tags.length ? `<div class="fmp-tags">${s.tags.slice(0,5).map(t => `<span class="fmp-tag">${esc(t)}</span>`).join('')}</div>` : ''}
          <div class="fmp-srv-foot">
            <button class="primary" data-fmp-boot-join="${esc(s.join)}" data-fmp-boot-name="${esc(s.name)}" data-fmp-boot-fp="${esc(s.fingerprint)}" data-fmp-boot-key="${esc(s.key)}" ${fmp.booting?'disabled':''}>Boot &amp; Join ↗</button>
            <button data-fmp-detail="${esc(s.key)}">Details</button>
          </div>
        </article>
      `;
    }).join('') + '</div>';

    return toolbar + body;
  }

  function renderNotesTab(){
    const notes = fmp.overview?.notes || [];
    const q = fmp.noteSearch.trim().toLowerCase();
    const serverNames = Array.from(new Set(notes.map(n => n.serverName).filter(Boolean))).sort();
    const filtered = notes.filter(n => {
      if(fmp.noteServerFilter && n.serverName !== fmp.noteServerFilter) return false;
      if(!q) return true;
      const hay = [n.name, n.serverName, n.role, n.alias, n.phone, n.vehicles, n.location, n.money, ...(n.tags||[]), n.body].join(' ').toLowerCase();
      return hay.includes(q);
    });

    const toolbar = `
      <div class="fmp-toolbar">
        <input type="search" id="fmpNoteSearch" value="${esc(fmp.noteSearch)}" placeholder="Search characters, factions, plates, phone numbers, or RP notes…">
        <select id="fmpNoteServerFilter">
          <option value="">All servers</option>
          ${serverNames.map(sn => `<option value="${esc(sn)}" ${fmp.noteServerFilter===sn?'selected':''}>${esc(sn)}</option>`).join('')}
        </select>
        <button class="primary" id="fmpNewNote">+ New Character / Note</button>
      </div>
    `;

    if(!filtered.length){
      return toolbar + `<div class="empty">${notes.length ? 'No character notes match your search.' : 'No character notes yet.<br>Create cards for your RP characters, phone numbers, vehicles, hideouts, factions, and server lore.'}</div>`;
    }

    const cards = filtered.map(n => {
      const facts = [
        ['Alias', n.alias],
        ['Phone', n.phone],
        ['Vehicles', n.vehicles],
        ['Home / Hideout', n.location],
        ['Cash / Bank', n.money],
      ].filter(([,v]) => v);
      return `
        <article class="fmp-note ${n.pinned?'pinned':''}">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px">
            <div style="min-width:0">
              <h3 style="margin:0 0 4px;font-size:17px">${n.pinned?'📌 ':''}${esc(n.name)}</h3>
              <div class="fmp-srv-meta">
                ${n.role ? `<span class="fmp-pill ok" style="margin:0">${esc(n.role)}</span>` : ''}
                ${n.serverName ? `<span class="fmp-pill" style="margin:0">${esc(n.serverName)}</span>` : ''}
              </div>
            </div>
            <button data-fmp-note-pin="${esc(n.id)}" title="${n.pinned?'Unpin':'Pin to top'}" style="padding:6px 10px">${n.pinned?'Unpin':'Pin'}</button>
          </div>
          ${facts.length ? `<div class="fmp-facts">${facts.map(([k,v]) => `<div><span>${esc(k)}</span><strong>${esc(v)}</strong></div>`).join('')}</div>` : ''}
          ${n.body ? `<div class="fmp-note-body">${esc(n.body)}</div>` : ''}
          ${n.tags && n.tags.length ? `<div class="fmp-tags">${n.tags.map(t => `<span class="fmp-tag">#${esc(t)}</span>`).join('')}</div>` : ''}
          <div class="small">Updated ${esc(n.updated || n.created || '')}</div>
          <div class="actions" style="margin-top:auto">
            ${n.serverJoin ? `<button class="primary" data-fmp-boot-join="${esc(n.serverJoin)}" data-fmp-boot-name="${esc(n.serverName || n.name)}" data-fmp-boot-fp="${esc(n.serverFingerprint || '')}" data-fmp-boot-key="${esc(n.serverKey || '')}" ${fmp.booting?'disabled':''}>Boot Server ↗</button>` : ''}
            <button data-fmp-note-edit="${esc(n.id)}">Edit</button>
            <button data-fmp-note-copy="${esc(n.id)}">Copy</button>
            <button data-fmp-note-del="${esc(n.id)}">Delete</button>
          </div>
        </article>
      `;
    }).join('');

    return toolbar + '<div class="fmp-notes-grid">' + cards + '</div>';
  }

  function renderLauncherTab(){
    const ov = fmp.overview || {};
    const rel = ov.release || {};
    const profiles = ov.profiles || [];
    const diag = ov.diagnostics || {};
    const relLabel = rel.tag ? `${rel.tag}${rel.build ? ' (build ' + rel.build + ')' : ''}` : 'Release info unavailable';

    let html = `
      <div class="row">
        <div>
          <strong>Latest FasterMP release · ${esc(relLabel)}</strong>
          <span class="small">${rel.publishedAt ? 'Published ' + esc(rel.publishedAt.slice(0,10)) : ''}${rel.modAsset ? ' · ' + esc(rel.modAsset.name) + ' (' + (rel.modAsset.size/1024/1024).toFixed(1) + ' MB)' : ''}${rel.error ? ' · ' + esc(rel.error) : ''}</span>
        </div>
        <div class="actions">
          <button id="fmpCheckRelease" ${fmp.loading?'disabled':''}>Check updates ↻</button>
          <button data-fmp-open="data">Data folder ↗</button>
          <button data-fmp-open="logs">Logs folder ↗</button>
        </div>
      </div>
    `;

    if(ov.running){
      html += `<div class="notice"><strong>${esc(ov.running)} is currently running.</strong> Close the game before installing, updating, or removing FasterMP DLLs.</div>`;
    }

    if(diag.problem){
      html += `<div class="notice" style="border-color:#705524;background:#322615;color:#ffe0a3"><strong>Last start diagnostic:</strong> ${esc(diag.problem)}</div>`;
    }

    html += `<div class="sectionhead"><h2>Install &amp; manage per launcher</h2><span class="small">Replaces SixM-Windows-Launcher · installs sixm.dll + sixm_host.dll directly</span></div>`;

    if(!profiles.length){
      html += '<div class="empty">No launchers configured in Vicehub yet.<br>Add or auto-detect your runner in Settings → Launchers first.</div>';
    }else{
      html += profiles.map(p => {
        const badgeCls = p.installed === 'yes' ? 'ok' : (p.installed === 'no' ? '' : 'warn');
        const busyThis = fmp.installingId === p.id;
        const verText = p.tag ? ` · ${p.tag}` : (p.build ? ` · build ${p.build}` : '');
        const straysHtml = p.strays && p.strays.length
          ? `<div class="notice" style="margin:10px 0 0;padding:10px 14px;border-color:#705524;background:#2b2213;color:#ffd88a">
               Stray FasterMP file(s) found outside your active mods folder: <code>${esc(p.strays.join(', '))}</code>
               <button data-fmp-strays="${esc(p.id)}" style="margin-left:10px;padding:5px 10px;font-size:12px">Move to mods folder</button>
             </div>`
          : '';
        return `
          <div class="row" style="flex-direction:column;align-items:stretch">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap">
              <div>
                <strong>${esc(p.name)} <span class="fmp-pill ${badgeCls}">${esc(p.statusLabel)}${esc(verText)}</span></strong>
                <span class="small">${esc(p.mods || (p.exe ? 'Mods folder will be created automatically on install' : 'No launcher path configured'))}</span>
                ${p.pinnedBuild ? `<div class="small" style="color:#ffd073;margin-top:3px">Server-pinned build: ${esc(p.pinnedBuild)} (re-installing puts the latest release back in)</div>` : ''}
              </div>
              <div class="actions">
                <button class="primary" data-fmp-install="${esc(p.id)}" ${busyThis || (!p.mods && !p.exe) ? 'disabled' : ''}>${busyThis ? 'Installing…' : (p.installed === 'yes' ? 'Update / Reinstall' : 'Install FasterMP')}</button>
                ${p.mods ? `<button data-fmp-open="mods" data-fmp-pid="${esc(p.id)}">Mods folder ↗</button>` : ''}
                ${p.installed !== 'no' ? `<button data-fmp-uninstall="${esc(p.id)}" ${busyThis?'disabled':''}>Remove</button>` : ''}
              </div>
            </div>
            ${straysHtml}
          </div>
        `;
      }).join('');
    }

    if(diag.tail){
      html += `
        <div class="sectionhead"><h2>Host startup log</h2><span class="small">${esc(diag.path)}</span></div>
        <div class="fmp-log">${esc(diag.tail)}</div>
      `;
    }
    return html;
  }

  function renderSettingsTab(){
    const s = fmp.overview?.settings || {};
    const toggles = [
      ['autoJoin', 'Auto-join last server', 'Reconnect to your last played server when starting the game (no-autojoin.txt).'],
      ['voiceEnabled', 'Proximity voice chat', 'Enable in-game push-to-talk proximity voice (voice-off.txt).'],
      ['autoUpdate', 'Auto-update client DLL', 'Allow FasterMP to self-update when joining newer servers (no-update.txt).'],
      ['discordPresence', 'Discord Rich Presence', 'Show FasterMP activity on your Discord profile (discord.txt).'],
      ['discordShowServer', 'Show server name on Discord', 'Display which server you are playing on in Discord (discord-servers.txt).'],
      ['serverPings', 'Show server pings', 'Measure round-trip latency in the server browser (server-pings.txt).'],
      ['nameplates', 'Player nameplates', 'Display player names above heads in-world (no-nameplates.txt).'],
      ['chatFilter', 'Text chat swear filter', 'Star out profanity in text chat (chat-filter.txt).'],
      ['chatIds', 'Show player IDs in chat', 'Show numeric player IDs beside names in chat (chat-ids.txt).'],
      ['serverRadio', 'Server custom radio', 'Allow servers to stream custom radio stations (server-radio-off.txt).'],
      ['serverSounds', 'Server custom sounds', 'Allow servers to play custom audio effects (server-sounds-off.txt).'],
      ['killcam', 'Killcam', 'Show killer camera on death (no-killcam.txt).'],
      ['skycam', 'Skycam transitions', 'Use aerial sky camera transitions (no-skycam.txt).'],
      ['gestureAsks', 'Gesture prompts', 'Allow other players to send duo gesture requests (gesture-asks-off.txt).'],
      ['weatherGuard', 'Weather guard', 'Prevent mismatched weather desyncs (weather-guard-off.txt).'],
      ['hideNudity', 'Hide nudity', 'Filter explicit models/textures when supported (hide-nudity.txt).'],
      ['classicBrowser', 'Classic F8 browser', 'Use the classic lightweight F8 server browser instead of NUI (classic-browser.txt).'],
    ];
    const scales = [75, 90, 100, 110, 125, 150, 175, 200];

    return `
      <form id="fmpSettingsForm">
        <div class="notice">These settings read and write directly to FasterMP’s live data folder (<code>${esc(s.dataDir || '%LOCALAPPDATA%\\larp\\mods-data\\sixm')}</code>). Changes take effect on your next launch.</div>
        <div class="fmp-form-grid" style="background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:18px;margin-bottom:16px">
          <div>
            <label>In-game player display name (name.txt)</label>
            <input name="playerName" maxlength="32" value="${esc(s.playerName || '')}" placeholder="Your multiplayer name">
          </div>
          <div>
            <label>In-game UI scale (ui-scale.txt)</label>
            <select name="uiScale">
              ${scales.map(v => `<option value="${v}" ${Number(s.uiScale||100)===v?'selected':''}>${v}%</option>`).join('')}
            </select>
          </div>
          <div>
            <label>Free Roam save behavior (free-roam-next.txt)</label>
            <select name="freeRoamSave">
              <option value="builtin" ${s.freeRoamSave!=='own'?'selected':''}>Built-in free roam save (default)</option>
              <option value="own" ${s.freeRoamSave==='own'?'selected':''}>Use my own story save</option>
            </select>
          </div>
          <div>
            <label>Server list API URL (site.txt)</label>
            <input name="siteUrl" value="${esc(s.siteUrl || 'https://fastermp.app')}" placeholder="https://fastermp.app">
          </div>
        </div>
        <div class="fmp-settings-grid">
          ${toggles.map(([k, label, desc]) => `
            <label class="fmp-toggle">
              <input type="checkbox" name="${k}" ${s[k] ? 'checked' : ''}>
              <div><strong>${esc(label)}</strong><span>${esc(desc)}</span></div>
            </label>
          `).join('')}
        </div>
        <div class="actions" style="justify-content:flex-end">
          <button type="button" data-fmp-open="data">Open FasterMP data folder ↗</button>
          <button class="primary">Save MP Settings</button>
        </div>
      </form>
    `;
  }

  function drawFasterMP(){
    if(page !== 'fastermp') return;
    const root = $('#content');
    if(!root) return;
    let tabBody = '';
    if(fmp.subtab === 'servers') tabBody = renderServersTab();
    else if(fmp.subtab === 'notes') tabBody = renderNotesTab();
    else if(fmp.subtab === 'launcher') tabBody = renderLauncherTab();
    else tabBody = renderSettingsTab();
    root.innerHTML = renderHeaderBar() + renderSubnav() + tabBody;
  }

  function openServerDetail(key){
    const srv = (fmp.serversData?.servers || []).find(s => s.key === key);
    if(!srv) return;
    const linkedNotes = (fmp.overview?.notes || []).filter(n =>
      (n.serverKey && n.serverKey === srv.key) ||
      (n.serverJoin && n.serverJoin.toLowerCase() === srv.join.toLowerCase())
    );
    const body = $('#fmpServerModalBody');
    body.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:14px">
        <div style="display:flex;gap:12px;align-items:center;min-width:0">
          <div class="fmp-icon">${srv.iconUrl ? `<img src="${esc(srv.iconUrl)}" alt="" onerror="this.remove()">` : esc(initials(srv.name))}</div>
          <div style="min-width:0">
            <h2 style="margin:0 0 4px">${esc(srv.name)}</h2>
            <div class="fmp-srv-meta">
              <span class="fmp-pill ok" style="margin:0">${srv.playerCount} / ${srv.maxPlayers || '?'} online</span>
              ${srv.version ? `<span>Protocol p${esc(srv.version)}</span>` : ''}
            </div>
          </div>
        </div>
        <button class="fmp-star ${srv.isFavorite?'on':''}" data-fmp-fav="${esc(srv.key)}">${srv.isFavorite?'★ Starred':'☆ Star'}</button>
      </div>
      <p style="margin:14px 0;white-space:pre-wrap">${esc(srv.description || 'No description provided.')}</p>
      ${srv.tags && srv.tags.length ? `<div class="fmp-tags" style="margin-bottom:14px">${srv.tags.map(t => `<span class="fmp-tag">${esc(t)}</span>`).join('')}</div>` : ''}
      <div class="fmp-facts" style="margin-bottom:14px">
        <div><span>Direct address</span><strong>${esc(srv.join)}</strong></div>
        <div><span>Certificate pin</span><strong>${srv.fingerprint ? esc(srv.fingerprint.slice(0,16) + '…') : 'None'}</strong></div>
      </div>
      <div style="margin-bottom:14px">
        <div class="small" style="margin-bottom:6px">Online players (${srv.players.length}${srv.playerCount > srv.players.length ? ' shown of ' + srv.playerCount : ''})</div>
        <div class="fmp-roster">${srv.players.length ? srv.players.map(pl => `<span>${esc(pl)}</span>`).join('') : '<span style="color:var(--muted)">No players listed</span>'}</div>
      </div>
      <div style="margin-bottom:14px">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
          <span class="small">Your character notes for this server (${linkedNotes.length})</span>
          <button type="button" style="padding:5px 10px;font-size:12px" data-fmp-note-for-join="${esc(srv.join)}" data-fmp-note-for-name="${esc(srv.name)}" data-fmp-note-for-key="${esc(srv.key)}" data-fmp-note-for-fp="${esc(srv.fingerprint)}">+ Add Character Note</button>
        </div>
        ${linkedNotes.length ? linkedNotes.map(n => `<div class="row" style="padding:10px 12px;margin:6px 0"><div><strong>${esc(n.name)}</strong><span class="small">${esc(n.role || 'Character note')}${n.phone ? ' · ' + esc(n.phone) : ''}</span></div><button type="button" data-fmp-note-edit="${esc(n.id)}" style="padding:6px 10px;font-size:12px">Open</button></div>`).join('') : '<div class="small">No character notes linked to this server yet.</div>'}
      </div>
      <div class="actions">
        <button type="button" data-fmp-copy="${esc(srv.join)}">Copy address</button>
        <button type="button" onclick="document.getElementById('fmpServerModal').close()">Close</button>
        <button type="button" class="primary" data-fmp-boot-join="${esc(srv.join)}" data-fmp-boot-name="${esc(srv.name)}" data-fmp-boot-fp="${esc(srv.fingerprint)}" data-fmp-boot-key="${esc(srv.key)}">Boot &amp; Join ↗</button>
      </div>
    `;
    $('#fmpServerModal').showModal();
  }

  function populateNoteServerDropdown(currentKey, currentJoin){
    const sel = $('#fmpNoteServerPick');
    const seen = new Set();
    const opts = ['<option value="">— Custom / unlinked —</option>'];
    const all = [...(fmp.serversData?.servers || []), ...(fmp.serversData?.history || [])];
    for(const s of all){
      const id = s.join || s.key;
      if(!id || seen.has(id.toLowerCase())) continue;
      seen.add(id.toLowerCase());
      const val = JSON.stringify({name: s.name || s.join, key: s.key || '', join: s.join || '', fp: s.fingerprint || ''});
      const match = (currentJoin && s.join && s.join.toLowerCase() === currentJoin.toLowerCase()) || (currentKey && s.key && s.key === currentKey);
      opts.push(`<option value="${esc(val)}" ${match?'selected':''}>${esc(s.name || s.join)}</option>`);
    }
    sel.innerHTML = opts.join('');
  }

  function openNoteModal(note=null, prefillServer=null){
    const f = $('#fmpNoteForm');
    f.reset();
    $('#fmpNoteModalTitle').textContent = note ? 'Edit character / RP note' : 'New character / RP note';
    const data = note || {
      id:'', name:'', role:'', alias:'', phone:'', vehicles:'', location:'', money:'', tags:[], body:'', pinned:false,
      serverName: prefillServer?.name || '',
      serverKey: prefillServer?.key || '',
      serverJoin: prefillServer?.join || '',
      serverFingerprint: prefillServer?.fingerprint || '',
    };
    for(const k of ['id','name','role','alias','phone','vehicles','location','money','body','serverName','serverKey','serverJoin','serverFingerprint']){
      if(f.elements[k]) f.elements[k].value = data[k] || '';
    }
    f.elements.tags.value = Array.isArray(data.tags) ? data.tags.join(', ') : (data.tags || '');
    f.elements.pinned.checked = Boolean(data.pinned);
    populateNoteServerDropdown(data.serverKey, data.serverJoin);
    $('#fmpNoteModal').showModal();
  }

  async function doBoot(payload){
    if(fmp.booting) return;
    const pid = selectedProfileId();
    const prof = (fmp.overview?.profiles || []).find(p => p.id === pid);
    if(isLmbProfile(prof)){
      if(!confirm(`SixM / FasterMP currently does not work with LarpMoreBetter (LMB) on the latest update. Please use VODKA instead.\n\nTry launching with ${prof.name} anyway?`)){
        return;
      }
    }
    fmp.booting = true;
    drawFasterMP();
    if(typeof window.showLaunchSplash === 'function'){
      await window.showLaunchSplash(pid);
    }
    try{
      const res = await fmpPost('fmp-boot', {
        profileId: pid,
        mode: payload.mode || selectedMode(),
        join: payload.join,
        fingerprint: payload.fingerprint || '',
        name: payload.name || payload.join,
        key: payload.key || '',
      });
      toast(res.note || 'Launched into FasterMP!');
      $('#fmpServerModal')?.open && $('#fmpServerModal').close();
      $('#fmpDirectModal')?.open && $('#fmpDirectModal').close();
      if(typeof window.pollGameStatus === 'function'){
        setTimeout(window.pollGameStatus, 1500);
        setTimeout(window.pollGameStatus, 4000);
      }
      loadFasterMP(false);
    }catch(e){
      if(typeof window.hideLaunchSplash === 'function') window.hideLaunchSplash();
      toast(e.message);
    }finally{
      fmp.booting = false;
      drawFasterMP();
    }
  }

  // Event delegation
  document.addEventListener('click', async e => {
    const b = e.target.closest('button, [data-fmp-jump-notes]');
    if(!b) return;

    if(b.dataset.page && b.dataset.page !== 'fastermp'){
      fmp.prevPage = b.dataset.page;
      fmp.wasOnFasterMP = false;
      syncFasterMPLock(false);
      if($('#fmpInstallGateModal')?.open && fmp.gate.state !== 'installing'){
        closeInstallGate(false);
      }
      return;
    }
    if(b.id === 'fmpGateInstallYes' || b.id === 'fmpGateRetry'){
      await startAutomaticInstall(false);
      return;
    }
    if(b.id === 'fmpGateAutoDetect'){
      await startAutomaticInstall(true);
      return;
    }
    if(b.id === 'fmpGateCancel'){
      closeInstallGate(true);
      return;
    }
    if(b.id === 'fmpGateGoLaunchers'){
      closeInstallGate(false);
      if(typeof window.openSettingsLaunchers === 'function') window.openSettingsLaunchers();
      else { page = 'settings'; render(); }
      return;
    }
    if(b.dataset.fmpTab){
      fmp.subtab = b.dataset.fmpTab;
      drawFasterMP();
      return;
    }
    if(b.dataset.fmpFilter){
      fmp.filter = b.dataset.fmpFilter;
      drawFasterMP();
      return;
    }
    if(b.dataset.fmpJumpNotes){
      fmp.subtab = 'notes';
      fmp.noteServerFilter = b.dataset.fmpJumpNotes;
      drawFasterMP();
      return;
    }
    if(b.id === 'fmpRefresh' || b.id === 'fmpCheckRelease'){
      await loadFasterMP(true);
      toast('FasterMP refreshed');
      return;
    }
    if(b.id === 'fmpOpenDirect'){
      const f = $('#fmpDirectForm');
      f.reset();
      f.elements.mode.value = selectedMode();
      $('#fmpDirectModal').showModal();
      return;
    }
    if(b.id === 'fmpClearHistory'){
      if(!confirm('Clear your FasterMP server history?')) return;
      try{
        await fmpPost('fmp-clear-history', {});
        toast('History cleared');
        await loadFasterMP(false);
      }catch(err){ toast(err.message); }
      return;
    }
    if(b.dataset.fmpFav){
      try{
        const res = await fmpPost('fmp-favorite', {key: b.dataset.fmpFav});
        toast(res.starred ? 'Added to favorites (synced with in-game F8)' : 'Removed from favorites');
        if(fmp.serversData?.servers){
          const srv = fmp.serversData.servers.find(s => s.key === b.dataset.fmpFav);
          if(srv) srv.isFavorite = res.starred;
        }
        drawFasterMP();
        if($('#fmpServerModal').open) openServerDetail(b.dataset.fmpFav);
      }catch(err){ toast(err.message); }
      return;
    }
    if(b.dataset.fmpDetail){
      openServerDetail(b.dataset.fmpDetail);
      return;
    }
    if(b.dataset.fmpCopy){
      try{
        await navigator.clipboard.writeText(b.dataset.fmpCopy);
        toast('Copied ' + b.dataset.fmpCopy);
      }catch{ toast(b.dataset.fmpCopy); }
      return;
    }
    if(b.dataset.fmpBootJoin){
      await doBoot({
        join: b.dataset.fmpBootJoin,
        name: b.dataset.fmpBootName || b.dataset.fmpBootJoin,
        fingerprint: b.dataset.fmpBootFp || '',
        key: b.dataset.fmpBootKey || '',
      });
      return;
    }
    if(b.id === 'fmpNewNote'){
      openNoteModal(null, null);
      return;
    }
    if(b.dataset.fmpNoteForJoin){
      $('#fmpServerModal')?.open && $('#fmpServerModal').close();
      openNoteModal(null, {
        name: b.dataset.fmpNoteForName || '',
        join: b.dataset.fmpNoteForJoin || '',
        key: b.dataset.fmpNoteForKey || '',
        fingerprint: b.dataset.fmpNoteForFp || '',
      });
      return;
    }
    if(b.dataset.fmpNoteEdit){
      $('#fmpServerModal')?.open && $('#fmpServerModal').close();
      const note = (fmp.overview?.notes || []).find(n => n.id === b.dataset.fmpNoteEdit);
      if(note) openNoteModal(note);
      return;
    }
    if(b.dataset.fmpNotePin){
      try{
        const res = await fmpPost('fmp-note-pin', {id: b.dataset.fmpNotePin});
        if(fmp.overview) fmp.overview.notes = res.notes;
        drawFasterMP();
      }catch(err){ toast(err.message); }
      return;
    }
    if(b.dataset.fmpNoteCopy){
      const n = (fmp.overview?.notes || []).find(x => x.id === b.dataset.fmpNoteCopy);
      if(!n) return;
      const lines = [
        `${n.name}${n.role ? ' — ' + n.role : ''}`,
        n.serverName ? `Server: ${n.serverName}${n.serverJoin ? ' (' + n.serverJoin + ')' : ''}` : '',
        n.alias ? `Alias: ${n.alias}` : '',
        n.phone ? `Phone: ${n.phone}` : '',
        n.vehicles ? `Vehicles: ${n.vehicles}` : '',
        n.location ? `Home: ${n.location}` : '',
        n.money ? `Assets: ${n.money}` : '',
        n.body ? `\n${n.body}` : '',
      ].filter(Boolean).join('\n');
      try{ await navigator.clipboard.writeText(lines); toast('Character sheet copied'); }
      catch{ toast('Could not access clipboard'); }
      return;
    }
    if(b.dataset.fmpNoteDel){
      if(!confirm('Delete this character note?')) return;
      try{
        const res = await fmpPost('fmp-note-delete', {id: b.dataset.fmpNoteDel});
        if(fmp.overview) fmp.overview.notes = res.notes;
        toast('Note deleted');
        drawFasterMP();
      }catch(err){ toast(err.message); }
      return;
    }
    if(b.dataset.fmpInstall){
      const pid = b.dataset.fmpInstall;
      const prof = (fmp.overview?.profiles || []).find(p => p.id === pid);
      if(isLmbProfile(prof)){
        if(!confirm(`SixM / FasterMP currently does not work with LarpMoreBetter (LMB) on the latest update. Please use VODKA instead.\n\nInstall into ${prof.name} anyway?`)){
          return;
        }
      }
      fmp.installingId = pid;
      drawFasterMP();
      try{
        const res = await fmpPost('fmp-install', {profileId: pid});
        if(res.overview) fmp.overview = res.overview;
        toast(`Installed FasterMP ${res.tag || ''} into ${res.profile}!`);
      }catch(err){ toast(err.message); }
      finally{
        fmp.installingId = '';
        drawFasterMP();
      }
      return;
    }
    if(b.dataset.fmpUninstall){
      if(!confirm('Remove sixm.dll and sixm_host.dll from this launcher? Backups are kept in Vicehub.')) return;
      try{
        const res = await fmpPost('fmp-uninstall', {profileId: b.dataset.fmpUninstall});
        if(res.overview) fmp.overview = res.overview;
        toast('FasterMP removed from launcher');
        drawFasterMP();
      }catch(err){ toast(err.message); }
      return;
    }
    if(b.dataset.fmpStrays){
      try{
        const res = await fmpPost('fmp-move-strays', {profileId: b.dataset.fmpStrays});
        if(res.overview) fmp.overview = res.overview;
        toast(res.message || 'Moved stray files');
        drawFasterMP();
      }catch(err){ toast(err.message); }
      return;
    }
    if(b.dataset.fmpOpen){
      try{
        await fmpPost('fmp-open-folder', {kind: b.dataset.fmpOpen, profileId: b.dataset.fmpPid || ''});
      }catch(err){ toast(err.message); }
      return;
    }
  });

  document.addEventListener('input', e => {
    if(e.target.id === 'fmpSearch'){
      fmp.search = e.target.value;
      const pos = e.target.selectionStart;
      drawFasterMP();
      const inp = $('#fmpSearch');
      if(inp){ inp.focus(); inp.setSelectionRange(pos, pos); }
    }else if(e.target.id === 'fmpNoteSearch'){
      fmp.noteSearch = e.target.value;
      const pos = e.target.selectionStart;
      drawFasterMP();
      const inp = $('#fmpNoteSearch');
      if(inp){ inp.focus(); inp.setSelectionRange(pos, pos); }
    }
  });

  document.addEventListener('change', async e => {
    if(e.target.id === 'fmpGateProfile'){
      fmp.gate.targetChoice = e.target.value;
    }else if(e.target.id === 'fmpSort'){
      fmp.sort = e.target.value;
      drawFasterMP();
    }else if(e.target.id === 'fmpNoteServerFilter'){
      fmp.noteServerFilter = e.target.value;
      drawFasterMP();
    }else if(e.target.id === 'fmpBootProfile'){
      try{
        const res = await fmpPost('fmp-prefs', {profileId: e.target.value});
        if(fmp.overview) fmp.overview.prefs = res.prefs;
      }catch(err){ toast(err.message); }
    }else if(e.target.id === 'fmpBootMode'){
      try{
        const res = await fmpPost('fmp-prefs', {mode: e.target.value});
        if(fmp.overview) fmp.overview.prefs = res.prefs;
      }catch(err){ toast(err.message); }
    }else if(e.target.id === 'fmpNoteServerPick'){
      const f = $('#fmpNoteForm');
      if(!e.target.value){
        f.elements.serverKey.value = '';
        f.elements.serverJoin.value = '';
        f.elements.serverFingerprint.value = '';
        return;
      }
      try{
        const s = JSON.parse(e.target.value);
        f.elements.serverName.value = s.name || '';
        f.elements.serverKey.value = s.key || '';
        f.elements.serverJoin.value = s.join || '';
        f.elements.serverFingerprint.value = s.fp || '';
      }catch{}
    }
  });

  document.addEventListener('submit', async e => {
    if(e.target.id === 'fmpDirectForm'){
      e.preventDefault();
      const fd = Object.fromEntries(new FormData(e.target));
      await doBoot({
        join: fd.join,
        name: fd.name || fd.join,
        fingerprint: fd.fingerprint || '',
        mode: fd.mode,
      });
    }else if(e.target.id === 'fmpNoteForm'){
      e.preventDefault();
      const f = e.target;
      const payload = Object.fromEntries(new FormData(f));
      payload.pinned = f.elements.pinned.checked;
      try{
        const res = await fmpPost('fmp-note-save', payload);
        if(fmp.overview) fmp.overview.notes = res.notes;
        $('#fmpNoteModal').close();
        toast('Character note saved');
        drawFasterMP();
      }catch(err){ toast(err.message); }
    }else if(e.target.id === 'fmpSettingsForm'){
      e.preventDefault();
      const f = e.target;
      const payload = {
        playerName: f.elements.playerName.value,
        uiScale: Number(f.elements.uiScale.value),
        freeRoamSave: f.elements.freeRoamSave.value,
        siteUrl: f.elements.siteUrl.value,
      };
      for(const cb of f.querySelectorAll('input[type=checkbox]')){
        payload[cb.name] = cb.checked;
      }
      try{
        const res = await fmpPost('fmp-settings-save', payload);
        if(fmp.overview) fmp.overview.settings = res.settings;
        toast('FasterMP settings saved');
        drawFasterMP();
      }catch(err){ toast(err.message); }
    }
  });
})();
