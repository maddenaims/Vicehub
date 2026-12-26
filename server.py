"""Local GTA launcher, save vault, and cross-launcher session manager."""
import hashlib, io, json, os, secrets, shutil, subprocess, threading, time, uuid, webbrowser, zipfile
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import sys
import settings_manager
import mod_manager
import mod_profiles
import mod_switches
import repair
import github_mods
import app_update
import save_manager
import share
import recordings
import projects
import customize
import discovery
import fastermp
import launcher_updates
import launcher_installer
import session_sync
import diagnostics
import guard
import playtime
import backup_manager
import image_inpaint
import re
import tempfile
from urllib.parse import urlsplit, parse_qs

HOME = Path(__file__).resolve().parent
ROOT = HOME.parent
DATA = HOME / 'data'
LOCK = threading.RLock()
TOKEN = secrets.token_urlsafe(32)
CONFIG = DATA / 'workspace-v2.json'

def ensure_hub_folders():
    """Create the hub's own data, mods, saves, packages, backups, presets and staging folders."""
    DATA.mkdir(parents=True, exist_ok=True)
    for sub in ('mods', 'saves', 'packages', 'backups', 'presets', 'staging'):
        (DATA / sub).mkdir(parents=True, exist_ok=True)

ensure_hub_folders()
mod_manager.set_github_token_file(DATA / 'github-token.txt')
if not CONFIG.exists() and (DATA/'state.json').exists():
    shutil.copy2(DATA/'state.json',CONFIG)

def persist():
    temp = CONFIG.with_suffix('.tmp')
    temp.write_text(json.dumps(state, indent=2), encoding='utf-8')
    temp.replace(CONFIG)

def initial(): return {'profiles': [], 'events': [], 'lastLaunchedId': '', 'lastLaunchedAt': ''}

state = json.loads(CONFIG.read_text(encoding='utf-8')) if CONFIG.exists() else initial()

def event(message):
    state['events'].insert(0, {'time': time.strftime('%Y-%m-%d %H:%M:%S'), 'message': message})
    state['events'] = state['events'][:100]

def new_profile(**values):
    return dict(dict(id=uuid.uuid4().hex, name='', exe='', saves='', mods='', lastLaunch=None), **values)

def add_found(paths):
    """Add launchers found on this PC, skipping those already in the hub. Returns how many were added."""
    known={os.path.normcase(str(Path(p['exe']).resolve())) for p in state['profiles'] if p.get('exe')}
    added_profiles=[]
    for exe in paths:
        if os.path.normcase(str(Path(exe).resolve())) in known: continue
        p=new_profile(name=discovery.display_name(exe,{p['name'] for p in state['profiles']}),exe=str(exe))
        discovery.complete(p, create_missing=True)
        if not p.get('releaseUrl'):
            p['needsReleasePrompt']=True
        state['profiles'].append(p); added_profiles.append(p)
        event('Added '+p['name'])
    if added_profiles:
        try: save_manager.auto_grab(sys.modules[__name__], profiles=added_profiles)
        except Exception: pass
    return len(added_profiles)

def auto_discover():
    """Auto-detect launchers once on a fresh install (when no launchers are configured yet)."""
    with LOCK:
        if state['profiles'] or state.get('autoDiscovered'):
            return 0
        state['autoDiscovered'] = True
        persist()
    paths = discovery.discover(HOME)
    with LOCK:
        added = add_found(paths)
        if added:
            event(f'Auto-detected {added} launcher' + ('' if added == 1 else 's'))
        persist()
        return added

def remove_profile(p):
    """Forget a launcher. Its own files, saves and mods stay where they are."""
    if not p: raise ValueError('Launcher not found.')
    if any(i['profile']==p['id'] for m in mod_manager.listing(sys.modules[__name__]) for i in m['installations']):
        raise ValueError('Remove the mods this hub installed in '+p['name']+' first (Mod library).')
    state['profiles'].remove(p)
    if state.get('lastLaunchedId') == p['id']:
        state['lastLaunchedId'] = ''
        state['lastLaunchedAt'] = ''
    event('Removed '+p['name']+' from the hub; its files were not changed')

def directory(value, create=False):
    if not value or not Path(value).is_absolute():
        raise ValueError('Enter an absolute folder path first.')
    raw = Path(value)
    if any(a.exists() and (a.is_symlink() or a.is_junction()) for a in [raw, *raw.parents]):
        raise ValueError('Linked folder paths are not supported.')
    p = raw.resolve()
    if p == p.parent or p == ROOT or p == HOME or p.is_relative_to(DATA) or DATA.is_relative_to(p):
        raise ValueError('Choose a dedicated saves or mods folder, not the drive or hub folder.')
    if create and not p.exists():
        p.mkdir(parents=True, exist_ok=True)
    if not p.is_dir():
        raise ValueError('Folder does not exist: ' + str(p))
    return p

def pick_path(kind='folder', title='', initial='', file_filter=''):
    """Open a native Windows folder or file picker dialog (browser fallback)."""
    if os.name != 'nt':
        raise ValueError('Native file picker is only supported on Windows.')
    kind = 'file' if kind == 'file' else 'folder'
    env = dict(os.environ, VH_PICK_KIND=kind, VH_PICK_TITLE=str(title or ''), VH_PICK_INIT=str(initial or ''), VH_PICK_FILTER=str(file_filter or ''))
    script = (
        "Add-Type -AssemblyName System.Windows.Forms; "
        "$owner = New-Object System.Windows.Forms.Form; $owner.TopMost = $true; $owner.StartPosition = 'CenterScreen'; "
        "if ($env:VH_PICK_KIND -eq 'file') { "
        "$d = New-Object System.Windows.Forms.OpenFileDialog; "
        "if ($env:VH_PICK_TITLE) { $d.Title = $env:VH_PICK_TITLE }; "
        "if ($env:VH_PICK_FILTER) { $d.Filter = $env:VH_PICK_FILTER }; "
        "if ($env:VH_PICK_INIT) { if (Test-Path $env:VH_PICK_INIT -PathType Leaf) { $d.InitialDirectory = Split-Path $env:VH_PICK_INIT; $d.FileName = Split-Path $env:VH_PICK_INIT -Leaf } elseif (Test-Path $env:VH_PICK_INIT -PathType Container) { $d.InitialDirectory = $env:VH_PICK_INIT } }; "
        "if ($d.ShowDialog($owner) -eq [System.Windows.Forms.DialogResult]::OK) { [Console]::Out.Write($d.FileName) } "
        "} else { "
        "$d = New-Object System.Windows.Forms.FolderBrowserDialog; "
        "$d.ShowNewFolderButton = $true; "
        "if ($env:VH_PICK_TITLE) { $d.Description = $env:VH_PICK_TITLE }; "
        "if ($env:VH_PICK_INIT -and (Test-Path $env:VH_PICK_INIT -PathType Container)) { $d.SelectedPath = $env:VH_PICK_INIT }; "
        "if ($d.ShowDialog($owner) -eq [System.Windows.Forms.DialogResult]::OK) { [Console]::Out.Write($d.SelectedPath) } "
        "}; $owner.Dispose()"
    )
    shell = str(Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32/WindowsPowerShell/v1.0/powershell.exe')
    res = subprocess.run([shell, '-NoProfile', '-STA', '-Command', script], capture_output=True, text=True, encoding='utf-8', errors='replace', env=env, creationflags=0x08000000)
    return (res.stdout or '').strip()

def files(folder):
    if not folder.exists(): return {}
    result = {}
    for base, dirs, names in os.walk(folder, followlinks=False):
        dirs[:] = [d for d in dirs if not (Path(base)/d).is_symlink() and not (Path(base)/d).is_junction()]
        for name in names:
            p = Path(base)/name
            if p.is_symlink(): continue
            result[p.relative_to(folder).as_posix()] = p
    return result

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024*1024), b''): h.update(chunk)
    return h.hexdigest()

def backup_copy(source, target):
    if target.exists():
        dest = DATA/'backups'/uuid.uuid4().hex/target.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(target, dest)
        (dest.parent/'origin.txt').write_text(str(target), encoding='utf-8')
    target.parent.mkdir(parents=True, exist_ok=True)
    # Refuse junction/symlink targets, including parent directories.
    if any(p.is_symlink() or p.is_junction() for p in [target, *target.parents]):
        raise ValueError('Linked destination paths are not supported.')
    temp = target.with_name(target.name + '.vicehub-' + uuid.uuid4().hex)
    try:
        shutil.copy2(source, temp)
        temp.replace(target)
    finally:
        temp.unlink(missing_ok=True)

def snapshot(p, label=''):
    root = directory(p['saves'])
    entries = files(root)
    if not entries: raise ValueError('The saves folder is empty.')
    sid = time.strftime('%Y%m%d-%H%M%S') + '-' + uuid.uuid4().hex[:8]
    vault = DATA/'saves'; vault.mkdir(exist_ok=True)
    with zipfile.ZipFile(vault/(sid+'.zip'), 'w', zipfile.ZIP_DEFLATED) as z:
        for rel, path in entries.items(): z.write(path, rel)
    (vault/(sid+'.json')).write_text(json.dumps({'id':sid,'name':label or p['name']+' save', 'profile':p['name'], 'created':time.strftime('%Y-%m-%d %H:%M:%S'), 'files':len(entries)}), encoding='utf-8')
    event('Saved snapshot: ' + (label or p['name']))
    persist()

def archive(sid):
    if not sid or any(c not in '0123456789-abcdef' for c in sid): raise ValueError('Invalid snapshot.')
    p = DATA/'saves'/(sid+'.zip')
    if not p.is_file(): raise ValueError('Snapshot not found.')
    return p

def import_zip(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos = z.infolist()
        if not infos or len(infos)>20000 or sum(i.file_size for i in infos)>1024**3:
            raise ValueError('Archive is empty or exceeds the 1 GB / 20,000 file limit.')
        for i in infos:
            name = i.filename.replace('\\','/')
            if name.startswith('/') or ':' in name or '..' in name.split('/') or (i.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError('Archive contains an unsafe path or link.')
        if z.testzip(): raise ValueError('Archive is damaged.')
        # External launcher exports commonly wrap the live save tree in saves/.
        actual=[i for i in infos if not i.is_dir()]
        if actual and all(i.filename.replace('\\','/').startswith('saves/') for i in actual):
            normalized=io.BytesIO()
            with zipfile.ZipFile(normalized,'w',zipfile.ZIP_DEFLATED) as out:
                for i in actual:out.writestr(i.filename.replace('\\','/')[6:],z.read(i))
            raw=normalized.getvalue()
    sid=time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:8]
    vault=DATA/'saves'; vault.mkdir(exist_ok=True)
    (vault/(sid+'.zip')).write_bytes(raw)
    (vault/(sid+'.json')).write_text(json.dumps(dict(id=sid,name='Imported ZIP · '+time.strftime('%H:%M'),profile='External backup',created=time.strftime('%Y-%m-%d %H:%M:%S'),files=sum(not i.is_dir() for i in infos))),encoding='utf-8')
    event('Imported ZIP into save vault'); persist()

def restore(p, sid):
    root = directory(p['saves'])
    zpath = archive(sid)
    with zipfile.ZipFile(zpath) as z:
        for info in z.infolist():
            target = (root/info.filename).resolve()
            if not target.is_relative_to(root): raise ValueError('Invalid archive path.')
        if files(root): snapshot(p, 'Before restore · ' + p['name'])
        scratch = DATA/'staging'/uuid.uuid4().hex
        scratch.mkdir(parents=True)
        try:
            z.extractall(scratch)
            save_manager.clear_containers(root, scratch)
            for rel, src in files(scratch).items(): backup_copy(src, root/rel)
        finally: shutil.rmtree(scratch)
    event('Restored save to ' + p['name']); persist()

def _desktop_prefs():
    p = DATA / 'desktop-prefs.json'
    default = {'minimizeToTrayOnLaunch': False, 'restoreOnExit': True, 'gamepadEnabled': True}
    if not p.is_file(): return default
    try:
        d = json.loads(p.read_text(encoding='utf-8'))
        return {**default, **(d if isinstance(d, dict) else {})}
    except (OSError, ValueError): return default

def _save_desktop_prefs(args):
    cur = _desktop_prefs()
    for k in ('minimizeToTrayOnLaunch', 'restoreOnExit', 'gamepadEnabled'):
        if k in args: cur[k] = bool(args[k])
    p = DATA / 'desktop-prefs.json'
    tmp = p.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(cur, indent=2), encoding='utf-8')
    tmp.replace(p)
    return cur

def _on_game_exit(hub):
    with LOCK:
        rec = playtime.end_session(hub)
        diagnostics.restore_safe_mode(hub)
        if rec and rec.get('durationSec', 999) < 25:
            diagnostics.inspect_crash(hub, rec['profile'], duration_sec=rec['durationSec'], quick_exit=True, save_report=True)
        persist()

def share_amer():
    for p in state['profiles']:
        try: mod_manager.share_amer_mods(p)
        except (OSError,ValueError) as exc: event(p['name']+': could not set up mods for ray tracing off ('+str(exc)+')')

def view():
    saves = [json.loads(p.read_text(encoding='utf-8')) for p in (DATA/'saves').glob('*.json')] if (DATA/'saves').exists() else []
    last = session_sync.last_launcher(sys.modules[__name__])
    hub = sys.modules[__name__]
    return dict(profiles=state['profiles'], events=state['events'], lastLaunchedId=(last['id'] if last else ''), runningGame=save_manager.running_game(), saves=sorted(saves,key=lambda s:(1 if s.get('pinned') else 0, s['id']),reverse=True), savesVault=str(DATA/'saves'), packagesDir=str(DATA/'packages'), token=TOKEN,settings=settings_manager.catalog(hub),presets=settings_manager.presets(hub),packages=mod_manager.listing(hub),frameworks=mod_manager.frameworks_view(hub),loadoutIntroPending=not (DATA/'loadout-intro-seen').exists(),modLoadouts=mod_profiles.loadouts_listing(hub),masterModList=mod_profiles.master_list_view(hub),modConflicts=mod_profiles.scan_conflicts(hub),modSwitches=mod_switches.view(hub),modRepair=repair.summary(hub),safeMode=diagnostics.safe_mode_status(hub),lastCrash=diagnostics.last_crash_summary(hub),playtime=playtime.summary(hub),desktopPrefs=_desktop_prefs(),githubToken=mod_manager.github_token_status(),launcherRollbacks=launcher_updates.list_rollbacks(hub),installerSessions=mod_manager.installer_status(hub),gameSaves=save_manager.listing(hub),launcherCatalog=launcher_installer.catalog_view(hub),gameDir=launcher_installer.get_game_dir(hub))

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def respond(self, value, status=200, mime='application/json'):
        data = json.dumps(value).encode() if mime=='application/json' else value
        self.send_response(status); self.send_header('Content-Type',mime); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.end_headers(); self.wfile.write(data)
    def stream(self, path):
        size=path.stat().st_size; start,end,status=0,size-1,200
        m=re.match(r'bytes=(\d*)-(\d*)$',self.headers.get('Range','').strip())
        if m and (m.group(1) or m.group(2)):
            if m.group(1): start=int(m.group(1)); end=min(int(m.group(2)),size-1) if m.group(2) else size-1
            else: start=max(0,size-int(m.group(2)))
            if start>end or start>=size:
                self.send_response(416); self.send_header('Content-Range',f'bytes */{size}'); self.send_header('Content-Length','0'); self.end_headers(); return
            status=206
        self.send_response(status); self.send_header('Content-Type',recordings.MIME.get(path.suffix.lower(),'application/octet-stream'))
        self.send_header('Accept-Ranges','bytes'); self.send_header('Content-Length',str(end-start+1)); self.send_header('Cache-Control','no-store')
        if status==206: self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
        self.end_headers()
        try:
            with path.open('rb') as f:
                f.seek(start); remaining=end-start+1
                while remaining>0:
                    chunk=f.read(min(1024*1024,remaining))
                    if not chunk: break
                    self.wfile.write(chunk); remaining-=len(chunk)
        except (ConnectionError, OSError): pass
    def do_GET(self):
        if self.headers.get('Host') != f'127.0.0.1:{self.server.server_port}': return self.respond({'error':'Invalid host'},403)
        try:
            if self.path=='/': return self.respond((HOME/'index.html').read_bytes(),mime='text/html; charset=utf-8')
            if self.path=='/settings.js': return self.respond((HOME/'settings.js').read_bytes(),mime='text/javascript; charset=utf-8')
            if self.path=='/saves.js': return self.respond((HOME/'saves.js').read_bytes(),mime='text/javascript; charset=utf-8')
            if self.path=='/switches.js': return self.respond((HOME/'switches.js').read_bytes(),mime='text/javascript; charset=utf-8')
            if self.path=='/browse.js': return self.respond((HOME/'browse.js').read_bytes(),mime='text/javascript; charset=utf-8')
            if self.path=='/update.js': return self.respond((HOME/'update.js').read_bytes(),mime='text/javascript; charset=utf-8')
            if self.path=='/github.js': return self.respond((HOME/'github.js').read_bytes(),mime='text/javascript; charset=utf-8')
            if self.path=='/share.js': return self.respond((HOME/'share.js').read_bytes(),mime='text/javascript; charset=utf-8')
            if self.path=='/api/share-status': return self.respond(share.status(sys.modules[__name__]))
            if self.path=='/recordings.js': return self.respond((HOME/'recordings.js').read_bytes(),mime='text/javascript; charset=utf-8')
            if self.path=='/timeline.js': return self.respond((HOME/'timeline.js').read_bytes(),mime='text/javascript; charset=utf-8')
            if self.path=='/image_editor.js': return self.respond((HOME/'image_editor.js').read_bytes(),mime='text/javascript; charset=utf-8')
            if self.path=='/customize.js': return self.respond((HOME/'customize.js').read_bytes(),mime='text/javascript; charset=utf-8')
            if self.path=='/fastermp.js': return self.respond((HOME/'fastermp.js').read_bytes(),mime='text/javascript; charset=utf-8')
            if self.path=='/launcher_updates.js': return self.respond((HOME/'launcher_updates.js').read_bytes(),mime='text/javascript; charset=utf-8')
            if self.path=='/diagnostics.js': return self.respond((HOME/'diagnostics.js').read_bytes(),mime='text/javascript; charset=utf-8')
            if self.path=='/guard.js': return self.respond((HOME/'guard.js').read_bytes(),mime='text/javascript; charset=utf-8')
            if self.path=='/command_palette.js': return self.respond((HOME/'command_palette.js').read_bytes(),mime='text/javascript; charset=utf-8')
            if self.path=='/api/hub-custom': return self.respond(customize.view(sys.modules[__name__]))
            if self.path.startswith('/hub-art/'): return customize.serve_art(self,sys.modules[__name__])
            if self.path=='/api/capture-status': return self.respond(recordings.live_status(sys.modules[__name__]) or {})
            if self.path=='/api/recorder-levels':
                import recorder
                return self.respond(recorder.levels())
            if self.path=='/api/recordings': return self.respond(recordings.listing(sys.modules[__name__],recordings.live_status(sys.modules[__name__])))
            if self.path=='/api/projects': return self.respond(projects.listing(sys.modules[__name__]))
            if self.path=='/api/image-inpaint-status': return self.respond(image_inpaint.status())
            if self.path.startswith('/media/'): return self.stream(recordings.path_for(sys.modules[__name__],urlsplit(self.path).path.split('/')[-1]))
            if self.path.startswith('/thumb/'):
                tp = recordings.thumbnail_for(sys.modules[__name__], urlsplit(self.path).path.split('/')[-1])
                return self.respond(tp.read_bytes(), mime='image/jpeg')
            if self.path.startswith('/strip/'):
                sp = recordings.filmstrip_for(sys.modules[__name__], urlsplit(self.path).path.split('/')[-1])
                return self.respond(sp.read_bytes(), mime='image/jpeg')
            route=urlsplit(self.path);query=parse_qs(route.query)
            if route.path=='/api/fmp-servers': return self.respond(fastermp.fetch_servers(sys.modules[__name__],query.get('refresh',[''])[0]=='1'))
            if route.path=='/api/fmp-overview': return self.respond(fastermp.overview(sys.modules[__name__],query.get('refresh',[''])[0]=='1'))
            if route.path=='/api/fmp-install-status': return self.respond(fastermp.install_job_status(sys.modules[__name__],query.get('job',[''])[0]))
            if route.path=='/api/launcher-install-status': return self.respond(launcher_installer.install_job_status(sys.modules[__name__],query.get('job',[''])[0]))
            if route.path=='/api/launch-check':
                with LOCK: return self.respond(session_sync.check(sys.modules[__name__],query.get('id',[''])[0]))
            if route.path=='/api/browse': return self.respond(mod_manager.browse(query.get('q',[''])[0],query.get('url',[''])[0]))
            if route.path=='/api/mod-detail': return self.respond(mod_manager.mod_detail(query['url'][0]))
            if route.path=='/api/app-update': return self.respond(app_update.view(sys.modules[__name__],query.get('refresh',[''])[0]=='1'))
            if route.path=='/api/mod-github': return self.respond(github_mods.info(query.get('url',[''])[0]))
            if route.path=='/api/mod-comments': return self.respond(mod_manager.comments(query['url'][0],query.get('refresh',[''])[0]=='1'))
            if route.path=='/api/mod-discover':
                with LOCK:return self.respond({'mods':mod_manager.discovered(sys.modules[__name__])})
            if route.path=='/api/mod-installer-status':
                with LOCK:return self.respond({'sessions':mod_manager.installer_status(sys.modules[__name__])})
            if route.path=='/api/preset-preview':
                with LOCK:return self.respond(settings_manager.preview(sys.modules[__name__],query['id'][0]))
            if route.path=='/api/mod-downloads': return self.respond(mod_manager.downloads(query['url'][0]))
            if route.path=='/api/mod-deps':
                with LOCK:
                    hub=sys.modules[__name__]
                    _,data=mod_manager.package(hub,query['mod'][0])
                    p=next((x for x in state['profiles'] if x['id']==query['profile'][0]),None)
                    if not p: raise ValueError('Launcher not found.')
                    return self.respond(mod_manager.check_dependencies(hub,data,p))
            if route.path=='/api/mod-plan':
                with LOCK:
                    hub=sys.modules[__name__]
                    p=next((x for x in state['profiles'] if x['id']==query['profile'][0]),None)
                    if not p: raise ValueError('Launcher not found.')
                    _,pkg=mod_manager.package(hub,query['mod'][0])
                    chk=mod_manager.check_compatibility(pkg,p)
                    if not chk['compatible']: raise ValueError(chk['reason'])
                    target,fixes=mod_profiles.single_plan(hub,p,pkg)
                    _,data,p,entries,compat_info,skipped=mod_manager.plan_with_compat(hub,query['mod'][0],query['profile'][0],query.get('mode',['mods'])[0],query.get('prefix',[''])[0],allow_overrides=(query.get('allowOverrides',[''])[0]=='1'),assumed_framework=target)
                    deps=mod_manager.check_dependencies(hub,data,p)
                    return self.respond({'files':entries,'compatibility':compat_info,'skipped':skipped,'dependencies':deps,'fixes':fixes})
            if route.path=='/api/launcher-update-preview':
                return self.respond(launcher_updates.preview_update(sys.modules[__name__],query['id'][0],query.get('asset',[''])[0]))
            if route.path=='/api/launcher-rollbacks':
                with LOCK: return self.respond({'rollbacks':launcher_updates.list_rollbacks(sys.modules[__name__],query.get('id',[''])[0])})
            if route.path=='/api/mod-health':
                with LOCK: return self.respond(mod_profiles.health(sys.modules[__name__],query['profile'][0],quick=query.get('quick')==['1']))
            if route.path=='/api/mod-loadout-preview':
                with LOCK: return self.respond(mod_profiles.preview_loadout(sys.modules[__name__],query['id'][0],query.get('profile',[''])[0]))
            if route.path=='/api/mod-patchnotes':
                return self.respond(github_mods.get_patch_notes(sys.modules[__name__],query['mod'][0]))
            if route.path=='/api/mod-conflicts':
                with LOCK: return self.respond({'conflicts':mod_profiles.scan_conflicts(sys.modules[__name__],query.get('profile',[''])[0])})
            if route.path=='/api/mod-configs':
                with LOCK: return self.respond({'configs':mod_profiles.list_mod_configs(sys.modules[__name__],query['mod'][0],query.get('profile',[''])[0])})
            if route.path=='/api/mod-config-read':
                with LOCK: return self.respond(mod_profiles.read_mod_config(sys.modules[__name__],query['mod'][0],query['profile'][0],query['relative'][0]))
            if route.path=='/api/doctor':
                with LOCK: return self.respond(diagnostics.run_doctor(sys.modules[__name__]))
            if route.path=='/api/storage-overview':
                with LOCK: return self.respond(diagnostics.storage_overview(sys.modules[__name__]))
            if route.path=='/api/github-token':
                return self.respond(mod_manager.github_token_status())
            if route.path=='/api/github-rate-limit':
                return self.respond(mod_manager.github_rate_limit())
            if route.path=='/api/crash-inspect':
                with LOCK: return self.respond(diagnostics.inspect_crash(sys.modules[__name__],query.get('profile',[''])[0]))
            if route.path=='/api/benchmarks':
                return self.respond({'runs':playtime.benchmarks_listing(sys.modules[__name__])})
            if route.path=='/api/benchmarks-compare':
                ids=[x for x in query.get('ids',[''])[0].split(',') if x]
                return self.respond(playtime.compare_benchmarks(sys.modules[__name__],ids))
            if route.path=='/api/backups':
                with LOCK: return self.respond(backup_manager.summary(sys.modules[__name__]))
            if route.path=='/api/desktop-prefs':
                return self.respond(_desktop_prefs())
            if self.path.startswith('/api/backup-download/'):
                fname=Path(self.path.split('/')[-1]).name
                zp=(DATA/'hub-backups'/fname).resolve()
                if not zp.is_file() or not zp.is_relative_to((DATA/'hub-backups').resolve()): return self.respond({'error':'Backup not found'},404)
                return self.respond(zp.read_bytes(),mime='application/zip')
            if self.path=='/api/game-status':
                return self.respond(save_manager.running_game())
            if self.path=='/api/state':
                with LOCK: return self.respond(view())
            if self.path.startswith('/api/settings/'):
                with LOCK: return self.respond(settings_manager.read(sys.modules[__name__],self.path.split('/')[-1]))
            if self.path.startswith('/export/'):
                return self.respond(archive(self.path.split('/')[-1]).read_bytes(),mime='application/zip')
            self.respond({'error':'Not found'},404)
        except Exception as e: self.respond({'error':str(e)},400)
    def do_POST(self):
        if self.headers.get('X-Hub-Token') != TOKEN: return self.respond({'error':'Reload the dashboard.'},403)
        try:
            length=int(self.headers.get('Content-Length',0))
            if self.path.startswith('/api/hub-'): return customize.handle_post(self,sys.modules[__name__],length)
            if self.path.startswith('/api/mod-upload?'):
                ticket=guard.acquire('mod-upload',{'path':self.path,'length':length})
                try: return self._mod_upload(length)
                finally: guard.release(ticket,True)
            if self.path=='/api/import-zip':
                if length<=0 or length>64*1024*1024: raise ValueError('Choose a ZIP smaller than 64 MB.')
                ticket=guard.acquire('import-zip',{'length':length})
                try:
                    with LOCK:
                        import_zip(self.rfile.read(length)); return self.respond(view())
                finally: guard.release(ticket,True)
            max_json=24*1024*1024 if self.path in ('/api/proj-timeline-save','/api/proj-save-image','/api/image-inpaint','/api/image-gen-inpaint') else 1024*1024
            if length>max_json: raise ValueError('Request too large.')
            args=json.loads(self.rfile.read(length)); action=self.path.removeprefix('/api/')
            ticket=guard.acquire(action,args); ok=False
            try:
                self._dispatch(action,args); ok=True
            finally: guard.release(ticket,ok)
        except guard.Busy as e: self.respond({'error':str(e),'busy':True},409)
        except mod_manager.DependencyError as e:
            self.respond(dict(error=str(e),dependency=e.detail),400)
        except Exception as e: self.respond({'error':str(e)},400)

    def _mod_upload(self,length):
        """Stream an uploaded mod ZIP or EXE to disk and import it."""
        if length<=0 or length>mod_manager.MAX_ZIP:raise ValueError('Choose a mod ZIP or EXE smaller than 16 GB.')
        query=parse_qs(urlsplit(self.path).query)
        fd,tmp=tempfile.mkstemp(suffix='.upload.partial',dir=mod_manager.library(sys.modules[__name__]));tmp=Path(tmp)
        try:
            with os.fdopen(fd,'wb') as out:  # stream to disk so large mods never sit in memory
                left=length
                while left>0:
                    chunk=self.rfile.read(min(1024*1024,left))
                    if not chunk:raise ValueError('The upload stopped early. Try again.')
                    out.write(chunk);left-=len(chunk)
            with LOCK:
                pkg=mod_manager.import_package(sys.modules[__name__],tmp,query.get('name',['Imported mod'])[0],query.get('filename',[''])[0],query.get('source',[''])[0]);persist();return self.respond(dict(view(),added=pkg['id']))
        finally:tmp.unlink(missing_ok=True)

    def _dispatch(self,action,args):
        """Run one parsed POST action. Errors propagate to do_POST, which turns them into JSON replies."""
        if action=='proj-caption':
            return self.respond(projects.caption_clip(sys.modules[__name__],args))
        if action=='image-inpaint':
            return self.respond(image_inpaint.inpaint(args.get('image',''),args.get('mask',''),args.get('mode','auto'),args.get('radius',5)))
        if action=='image-gen-inpaint':
            return self.respond(image_inpaint.gen_inpaint(args.get('image',''),args.get('mask',''),args.get('prompt',''),args.get('negativePrompt',''),args.get('strength',0.88),args.get('steps',22),args.get('guidance',7.5),args.get('seed',-1)))
        if action=='image-inpaint-install':
            return self.respond(image_inpaint.start_install(args.get('engine','')))
        if action=='shutdown':
            self.respond({'ok':True});threading.Thread(target=self.server.shutdown,daemon=True).start();return
        if action=='pick-path':
            return self.respond({'path':pick_path(args.get('kind','folder'),args.get('title',''),args.get('initial',''),args.get('filter',''))})
        if action=='mod-repair-seen':
            with LOCK: repair.dismiss(sys.modules[__name__])
            return self.respond({'ok':True})
        if action=='loadout-intro-seen':
            (DATA/'loadout-intro-seen').touch()
            return self.respond({'ok':True})
        if action=='app-update-dismiss': app_update.dismiss(sys.modules[__name__]); return self.respond({'ok':True})
        if action=='app-update-install': return self.respond({'version':app_update.install(sys.modules[__name__],args.get('version'))})
        if action=='stop-game':
            res=save_manager.stop_game(sys.modules[__name__])
            with LOCK: return self.respond(dict(view(),stopped=res['stopped']))
        if action.startswith('share-'):
            share.action(sys.modules[__name__],action,args)
            return self.respond(share.status(sys.modules[__name__]))
        if action.startswith('rec-'):
            # Outside LOCK: recording actions take the index lock first, then LOCK.
            hub=sys.modules[__name__]
            recordings.action(hub,action,args)
            return self.respond(recordings.listing(hub,recordings.live_status(hub)))
        if action.startswith('proj-'):
            hub=sys.modules[__name__]
            created_id=projects.action(hub,action,args)
            if action=='proj-save-editor': return self.respond({'ok':True})
            res=projects.listing(hub)
            if created_id: res['createdId']=created_id
            return self.respond(res)
        if action.startswith('fmp-'):
            hub=sys.modules[__name__]
            if action in ('fmp-install','fmp-install-start'):
                return self.respond(fastermp.action(hub,action,args))
            with LOCK:
                return self.respond(fastermp.action(hub,action,args))
        if action=='launcher-setup-updates':
            hub=sys.modules[__name__]
            configured=launcher_updates.setup_updates(hub,args.get('items',[]))
            with LOCK: return self.respond(dict(view(),configuredIds=configured))
        if action=='launcher-toggle-prerelease':
            hub=sys.modules[__name__]
            launcher_updates.toggle_prerelease(hub,args.get('id',''),bool(args.get('includePrerelease',False)))
            with LOCK: return self.respond(view())
        if action=='launcher-check-updates':
            hub=sys.modules[__name__]
            launcher_updates.check_all(hub,args.get('id',''))
            with LOCK: return self.respond(view())
        if action=='launcher-update':
            hub=sys.modules[__name__]
            res=launcher_updates.apply_update(hub,args['id'],args.get('asset',''))
            with LOCK: return self.respond(dict(view(),launcherUpdate=res))
        if action=='launcher-rollback':
            hub=sys.modules[__name__]
            res=launcher_updates.rollback_update(hub,args['id'],args.get('snapshot',''))
            with LOCK: return self.respond(dict(view(),launcherRollback=res))
        if action=='mod-install-dep':
            hub=sys.modules[__name__]
            with LOCK: res=mod_manager.install_dependency(hub,args)
            with LOCK: persist(); return self.respond(dict(view(),depInstall=res))
        if action=='github-token-save':
            st=mod_manager.set_github_token(args.get('token',''))
            rl=None
            if args.get('test'):
                try: rl=mod_manager.github_rate_limit()
                except Exception as ex: rl={'error':str(ex)}
            with LOCK: event('Saved GitHub API token'); persist(); return self.respond(dict(view(),githubToken=st,rateLimit=rl))
        if action=='github-token-clear':
            st=mod_manager.clear_github_token()
            with LOCK: event('Removed GitHub API token'); persist(); return self.respond(dict(view(),githubToken=st))
        if action=='launcher-mark-current':
            hub=sys.modules[__name__]
            launcher_updates.mark_current(hub,args['id'],args.get('tag',''))
            with LOCK: return self.respond(view())
        if action=='launcher-clear-cache':
            hub=sys.modules[__name__]
            res=launcher_updates.clear_shader_cache(hub,args['id'])
            with LOCK: return self.respond(dict(view(),launcherOption=res))
        if action=='launcher-clear-logs':
            hub=sys.modules[__name__]
            res=launcher_updates.clear_logs(hub,args['id'])
            with LOCK: return self.respond(dict(view(),launcherOption=res))
        if action=='launcher-open-folder':
            hub=sys.modules[__name__]
            res=launcher_updates.open_launcher_folder(hub,args['id'],args.get('kind','root'))
            return self.respond(res)
        if action=='launcher-install-start':
            hub=sys.modules[__name__]
            job=launcher_installer.start_install_job(hub,args.get('id',''),args.get('installDir',''),args.get('gameDir',''))
            return self.respond({'job':job})
        if action=='set-game-dir':
            hub=sys.modules[__name__]
            with LOCK:
                launcher_installer.set_game_dir(hub,args.get('gameDir',''))
                return self.respond(view())
        if action in ('mod-github-add','mod-github-check','mod-github-update','mod-check','mod-update'):
            # These take the lock themselves, only while changing files.
            hub=sys.modules[__name__];report=[];added=''
            if action=='mod-github-check': github_mods.check(hub)
            elif action=='mod-github-add': report,added=github_mods.add(hub,args)
            elif action=='mod-github-update': report=github_mods.update(hub,args)
            elif action=='mod-check': github_mods.check_all(hub,args.get('mod'))
            else: report=github_mods.update_all(hub,args)
            with LOCK: return self.respond(dict(view(),report=report,added=added))
        if action=='mod-download':
            # Download outside LOCK so the rest of the hub keeps working during a big download.
            hub=sys.modules[__name__]
            if args.get('stage'):
                tmp=mod_manager.take_site_zip(DATA,args['stage'],mod_manager.library(hub))
            else:
                tmp=mod_manager.download(args['url'],mod_manager.library(hub),allow_exe=not args.get('browseZip'))
            try:
                fname=Path(urlsplit(args['url']).path).name
                with LOCK:
                    pkg=mod_manager.import_package(hub,tmp,args.get('name','Downloaded mod'),fname,args.get('source',args['url']));persist()
                    if pkg and pkg.get('kind')!='installer':
                        try: mod_profiles.master_list_add(hub,dict(mod=pkg['id'],name=pkg['name']))
                        except Exception: pass
                    return self.respond(dict(view(),added=(pkg or {}).get('id','')))
            finally:tmp.unlink(missing_ok=True)
        if action=='mod-run-installer':
            with LOCK:
                session=mod_manager.run_installer(sys.modules[__name__],args);persist()
                return self.respond(dict(view(),session=session))
        if action=='mod-finish-installer':
            with LOCK:
                res=mod_manager.finish_installer(sys.modules[__name__],args);persist()
                return self.respond(dict(view(),installerResult=res))
        if action=='find-launchers':
            # Search outside LOCK: walking folders can take a while.
            raw=str(args.get('folder','')).strip().strip('"')
            if raw and (not Path(raw).is_absolute() or not Path(raw).is_dir()): raise ValueError('That folder does not exist. Enter a full folder path.')
            paths=discovery.discover(HOME, folder=raw or None)
            with LOCK:
                added=add_found(paths); persist(); return self.respond(dict(view(),found=len(paths),added=added))
        with LOCK:
            p=next((p for p in state['profiles'] if p['id']==args.get('id')),None)
            if action=='save-launch':
                save_manager.prepare_launch(sys.modules[__name__],p,args); action='launch'
            if action in ('mod-repair-files','mod-loadout-save','mod-loadout-member','mod-loadout-rename','mod-loadout-delete','mod-loadout-apply','mod-master-add','mod-master-remove','mod-conflict-resolve','mod-config-save','mod-config-reset'):
                res=mod_profiles.action(sys.modules[__name__],action,args)
                if action=='mod-loadout-apply': mod_switches.enforce(sys.modules[__name__],res['profile'])
                share_amer()
                persist()
                extra={}
                if action=='mod-loadout-save': extra['savedLoadoutId']=res['id']
                elif action=='mod-loadout-apply': extra['loadoutResult']=res
                elif action in ('mod-config-save','mod-config-reset'): extra['configResult']=res
                elif action=='mod-conflict-resolve': extra['conflictResult']=res
                self.respond(dict(view(), **extra)); return
            if action in ('mod-toggle','mod-trainer','mod-own-installer'):
                res=mod_switches.action(sys.modules[__name__],action,args)
                if not res.get('choice'): mod_switches.enforce(sys.modules[__name__],args.get('profile'))
                share_amer()
                persist(); self.respond(dict(view(), switchResult=res)); return
            if action.startswith('diag-'):
                res=diagnostics.action(sys.modules[__name__],action,args)
                persist(); self.respond(dict(view(), diagResult=res)); return
            if action.startswith('playtime-'):
                res=playtime.action(sys.modules[__name__],action,args)
                persist(); self.respond(dict(view(), playtimeResult=res)); return
            if action.startswith('backup-'):
                res=backup_manager.action(sys.modules[__name__],action,args)
                persist(); self.respond(dict(view(), backupResult=res, backups=backup_manager.summary(sys.modules[__name__]))); return
            if action=='desktop-prefs':
                prefs=_save_desktop_prefs(args)
                self.respond(dict(view(), desktopPrefs=prefs)); return
            if action.startswith('mod-'):
                mod_manager.action(sys.modules[__name__],action,args)
                share_amer()
            elif action.startswith('save-'):
                res=save_manager.action(sys.modules[__name__],action,args)
                if isinstance(res, dict):
                    persist(); self.respond(dict(view(), autoGrabResult=res)); return
            elif action in ('settings-save','preset-save','preset-apply','preset-delete','preset-rename'):
                settings_manager.action(sys.modules[__name__],action,args)
            elif action=='profile':
                if not p:
                    p=new_profile(); state['profiles'].append(p)
                for key in ('saves','mods'):
                    val=str(args.get(key,'')).strip()
                    if val:
                        args[key]=str(directory(val, create=True))
                if p['exe'] != args['exe']: p['settingsFiles']=[]
                rel_url=str(args.get('releaseUrl','') or '').strip()
                if rel_url: launcher_updates.parse_release_url(rel_url)
                if p.get('releaseUrl','') != rel_url or bool(p.get('includePrerelease',False)) != bool(args.get('includePrerelease',False)): p.pop('releaseStatus',None)
                p['releaseUrl']=rel_url
                if rel_url: p.pop('releaseUrlCleared',None)
                elif args.get('id'): p['releaseUrlCleared']=True
                p['installedVersion']=str(args.get('installedVersion','') or '').strip()
                p['includePrerelease']=bool(args.get('includePrerelease',False))
                p.pop('needsReleasePrompt',None)
                p.update({k:args[k] for k in ['name','exe','saves','mods']})
                discovery.complete(p, create_missing=True)
                event('Configured '+p['name'])
                try: save_manager.auto_grab(sys.modules[__name__], profiles=[p])
                except Exception: pass
            elif action=='profile-remove': remove_profile(p)
            elif action=='profile-reorder':
                session_sync.reorder_profiles(sys.modules[__name__], args.get('order', []))
            elif action=='profile-delete':
                if not p: raise ValueError('Launcher not found.')
                hub=sys.modules[__name__]
                if args.get('importTo'):
                    session_sync.import_session(
                        hub,
                        p['id'],
                        args['importTo'],
                        import_saves=bool(args.get('importSaves')),
                        import_settings=bool(args.get('importSettings')),
                        import_mods=bool(args.get('importMods')),
                    )
                recovery_paths=[]
                delete_files=bool(args.get('deleteFiles'))
                if delete_files:
                    session_sync.delete_launcher_files(hub, p, recovery_paths=recovery_paths)
                session_sync.detach_mod_installations(hub, p['id'])
                state['profiles'].remove(p)
                if state.get('lastLaunchedId') == p['id']:
                    state['lastLaunchedId'] = ''
                    state['lastLaunchedAt'] = ''
                if recovery_paths:
                    persist()
                    self.respond(dict(view(),recoveryPaths=recovery_paths))
                    return
                event(('Deleted ' + p['name'] + ' and moved its files to Recycle Bin') if delete_files else ('Removed ' + p['name'] + ' from the hub; its files were not changed'))
            elif action=='launch':
                if not p: raise ValueError('Launcher not found.')
                exe=Path(p['exe'])
                if not exe.is_file() or exe.suffix.lower() not in ('.exe','.cmd','.bat'): raise ValueError('Choose an existing launcher EXE, CMD or BAT.')
                if args.get('importFrom'):
                    session_sync.import_session(
                        sys.modules[__name__],
                        args['importFrom'],
                        p['id'],
                        import_saves=bool(args.get('importSaves')),
                        import_settings=bool(args.get('importSettings')),
                        import_mods=bool(args.get('importMods')),
                        remove_extra_mods=bool(args.get('removeExtraMods')),
                    )
                safe_mode=bool(args.get('safeMode'))
                if safe_mode: diagnostics.enter_safe_mode(sys.modules[__name__],p['id'])
                if recordings.settings(sys.modules[__name__]).get('autoStart'): recordings.ensure_apps_async(sys.modules[__name__])
                share_amer()
                if args.get('direct') and save_manager.direct_play(sys.modules[__name__],p): pass
                elif exe.suffix.lower()=='.exe': subprocess.Popen([str(exe)],cwd=exe.parent)
                else: os.startfile(str(exe),cwd=str(exe.parent))
                playtime.start_session(sys.modules[__name__],p,safe_mode=safe_mode)
                session_sync.record_launch(sys.modules[__name__],p); event(('Opened '+p['name']+' in Safe Mode (No Mods)') if safe_mode else ('Opened '+p['name']))
            elif action=='snapshot': snapshot(p,args.get('label',''))
            elif action=='restore': restore(p,args['snapshot'])
            elif action=='open-data': os.startfile(str(DATA))
            else: raise ValueError('Unknown action.')
            persist(); self.respond(view())

if __name__=='__main__':
    server_lock=None
    if os.name=='nt':
        import msvcrt
        server_lock=(DATA/'server.lock').open('a+b')
        server_lock.seek(0);server_lock.write(b'1');server_lock.flush();server_lock.seek(0)
        try:msvcrt.locking(server_lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:
            info=json.loads((DATA/'desktop-server.json').read_text(encoding='utf-8'))
            print('Vicehub is running at '+info['url'],flush=True)
            if '--no-browser' not in sys.argv:webbrowser.open(info['url'])
            sys.exit(0)
    ensure_hub_folders()
    for p in state['profiles']: discovery.complete(p, create_missing=True)  # pick up settings files and ensure folders
    try: repair.run(sys.modules[__name__])
    except Exception as exc: event('Could not check older mod installs ('+str(exc)+')')
    share_amer()
    persist()
    if not state['profiles'] and not state.get('autoDiscovered'):
        threading.Thread(target=auto_discover, daemon=True).start()
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    recordings.start_monitor(sys.modules[__name__])
    save_manager.register_exit_hook(_on_game_exit)
    save_manager.start_auto_grab_monitor(sys.modules[__name__])
    app_update.clean_up(sys.modules[__name__])
    url=f'http://127.0.0.1:{server.server_port}'
    (DATA/'desktop-server.json').write_text(json.dumps({'url':url,'pid':os.getpid()}),encoding='utf-8')
    (DATA/'server.pid').write_text(str(os.getpid()),encoding='utf-8')
    print('Vicehub is running at '+url+' — close this window to stop.',flush=True)
    if '--no-browser' not in sys.argv:threading.Thread(target=webbrowser.open,args=(url,),daemon=True).start()
    server.serve_forever()
