"""Retained ZIP/EXE packages, file ownership, reversible installs and website discovery."""
import filecmp, hashlib, io, json, os, re, shlex, shutil, subprocess, socket, ipaddress, tempfile, time, urllib.request, urllib.parse, uuid, zipfile
MAX_ZIP=16*1024**3          # largest mod archive the hub accepts (16 GB)
MAX_UNPACKED=64*1024**3     # largest unpacked size (64 GB)
MAX_FILES=200000
from pathlib import Path
from html.parser import HTMLParser
import site_browser

SITE='https://gta6-mods.fr/en/'
SEED=[('Kerosene mod menu','kerosene/'),('VICE Menu','vice-menu/'),('Crimson Katana (Replace Weapon)','crimson-katana-weapon-mod/'),('Homestead','homestead-buy-and-customise-properties/'),('Heavy Weight','../heavy-weight/')]
SHARED_DLLS={'vicehook.dll','dinput8.dll','xinput1_4.dll','version.dll','dxgi.dll','winmm.dll','sdl3.dll','scripthookv.dll','scripthook.dll','bink2w64.dll'}
KNOWN_MODS=[
    dict(id='applemusicvi',name='Apple Music VI',stems=('applemusicvi',),files=('applemusicvi.asi','appleradio.dll'),repo='maddenaims/Apple-Music-VI',source='https://github.com/maddenaims/Apple-Music-VI'),
    dict(id='kerosene',name='Kerosene',stems=('kerosene',),files=('kerosene.asi',),repo='',source=SITE+'kerosene/'),
    dict(id='homestead',name='Homestead',stems=('homestead',),files=('homestead.dll','homestead.asi'),repo='',source=SITE+'homestead-buy-and-customise-properties/'),
    dict(id='bankheistmod',name='Bank Heist Mod',stems=('bhm-alarm-guard','bankheistmod','bank-heist-mod'),files=('bhm-alarm-guard.asi','bhm.luau'),repo='SIEMIPIER/Bank-Heist-Mod',source='https://github.com/SIEMIPIER/Bank-Heist-Mod'),
    dict(id='vicemenu',name='VICE Menu',stems=('vicemenu','vice_menu','vice-menu'),files=('vicemenu.asi','vice_menu.asi'),repo='',source=SITE+'vice-menu/'),
]
_VER_RE=re.compile(r'\bv?(\d+\.\d+(?:\.\d+)?(?:-[A-Za-z0-9.]+)?)\b')
_installer_sessions={}

# ---------------------------------------------------------------- Optional GitHub Token
_GH_TOKEN_FILE=None
_GH_TOKEN_HOSTS={'api.github.com','github.com'}

def set_github_token_file(path):
    global _GH_TOKEN_FILE
    _GH_TOKEN_FILE=Path(path) if path else None

def get_github_token():
    env=(os.environ.get('VICEHUB_GITHUB_TOKEN') or '').strip()
    if env:return env
    if _GH_TOKEN_FILE and _GH_TOKEN_FILE.is_file():
        try:
            tok=_GH_TOKEN_FILE.read_text(encoding='utf-8').strip()
            if tok:return tok
        except OSError:
            pass
    return ''

def set_github_token(token):
    tok=str(token or '').strip()
    if not tok:
        clear_github_token()
        return github_token_status()
    if len(tok)<10 or any(c.isspace() for c in tok):
        raise ValueError('Invalid GitHub token format. Paste a GitHub personal access token without spaces.')
    if not _GH_TOKEN_FILE:
        raise ValueError('Token storage path is not configured.')
    _GH_TOKEN_FILE.parent.mkdir(parents=True,exist_ok=True)
    tmp=_GH_TOKEN_FILE.with_suffix('.tmp')
    tmp.write_text(tok,encoding='utf-8')
    tmp.replace(_GH_TOKEN_FILE)
    return github_token_status()

def clear_github_token():
    if _GH_TOKEN_FILE:
        try:_GH_TOKEN_FILE.unlink(missing_ok=True)
        except OSError:pass
    return github_token_status()

def github_token_status():
    env=(os.environ.get('VICEHUB_GITHUB_TOKEN') or '').strip()
    if env:
        masked=(env[:4]+'...'+env[-4:]) if len(env)>=10 else '****'
        return dict(configured=True,masked=masked,source='env')
    if _GH_TOKEN_FILE and _GH_TOKEN_FILE.is_file():
        try:
            tok=_GH_TOKEN_FILE.read_text(encoding='utf-8').strip()
            if tok:
                masked=(tok[:4]+'...'+tok[-4:]) if len(tok)>=10 else '****'
                return dict(configured=True,masked=masked,source='saved')
        except OSError:
            pass
    return dict(configured=False,masked='',source='')

def github_auth_headers(url):
    host=(urllib.parse.urlsplit(str(url or '')).hostname or '').lower()
    tok=get_github_token()
    if tok and host in _GH_TOKEN_HOSTS:
        return {'Authorization':'Bearer '+tok,'X-GitHub-Api-Version':'2022-11-28'}
    return {}

def github_rate_limit():
    rate_url=urllib.parse.urlunparse(('https','api.github.com','/rate_limit','','',''))
    raw=fetch(rate_url,2*1024*1024)
    data=json.loads(raw.decode('utf-8',errors='replace'))
    core=(data.get('resources') or {}).get('core') or data.get('rate') or {}
    reset_ts=int(core.get('reset') or 0)
    reset_str=time.strftime('%H:%M:%S',time.localtime(reset_ts)) if reset_ts else ''
    return dict(
        limit=int(core.get('limit') or 60),
        remaining=int(core.get('remaining') or 0),
        used=int(core.get('used') or 0),
        reset=reset_ts,
        resetAt=reset_str,
        authenticated=bool(get_github_token()),
    )

# ---------------------------------------------------------------- ViceHook / VISE compatibility & Smart Dependencies
_VICEHOOK_ONLY_EXPORTS=(b'phoneappadd',b'phoneappshown',b'vicemenu',b'vicelua')
_VISE_ONLY_MARKERS=(b'vise_core.dll',b'scripthookvi')
_VISE_LUAU_MARKERS=('phone_comms','social_feed','vise_core')
_VI_RADIO_MARKERS=(b'vi_radio',b'viradio',b'viradio_register',b'vi_radio.asi',b'vi_radio.dll')
_VICEHOOK_LOADER_FILES=('vicehook.dll','vicehook.ini','vicelua.asi','viceluau.asi','vicemenu.asi','vicejs.asi','vicemodsdk.asi')
_VISE_LOADER_ROOT_FILES=('vise_core.dll','vise.ini','xinput1_4.dll','vicehook.ini')
_VISE_BUILTIN_PLUGIN_PREFIX='vise-'
_FRAMEWORK_STASH_DIRNAME='.vicehub-stash'
_RUNNER_BIN_EXES=('AmerAsli.exe','larp.exe','larp-znver5.exe','larp64.exe')
_MAX_BIN_SCAN=8*1024*1024

KNOWN_DEPENDENCIES={
    'vicehook':dict(id='vicehook',name='ViceHook',kind='framework',repo='0x000NULL/vicehook',files=('vicehook.dll',),installMode='mods',description='Core ASI & Lua/Luau script hook loader'),
    'vise':dict(id='vise',name='VISE (VI Script Extender)',kind='framework',repo='letilav0/VISE',files=('vise_core.dll','vise.ini'),installMode='root',description='VI Script Extender with built-in ViceHook bridge'),
    'viceluau':dict(id='viceluau',name='ViceLuau',kind='addon',repo='0x000NULL/vicehook',files=('viceluau.asi',),installMode='mods',description='Luau script runtime for ViceHook'),
    'vicelua':dict(id='vicelua',name='ViceLua',kind='addon',repo='0x000NULL/vicehook',files=('vicelua.asi',),installMode='mods',description='Lua 5.4 script runtime for ViceHook'),
    'vi_radio':dict(id='vi_radio',name='VI Radio (vi_radio)',kind='framework',repo='c4k3ss/GTA-VI-Spotify-Radio',files=('vi_radio.asi','viradio.asi','vi_radio.dll'),installMode='mods',description='Custom in-game radio station framework'),
}

def _find_file_ci(folder,filename):
    if not folder:return None
    d=Path(folder)
    if not d.is_dir() or d.is_symlink() or d.is_junction():return None
    direct=d/filename
    if direct.is_file() and not direct.is_symlink():return direct
    want=filename.lower()
    try:
        for item in d.iterdir():
            if item.name.lower()==want and item.is_file() and not item.is_symlink():
                return item
    except OSError:
        return None
    return None

def runner_root_dir(profile):
    exe=profile.get('exe') or ''
    return Path(exe).parent if exe else None

def runner_bin_dir(profile):
    r"""Return the folder holding the actual runner executable (e.g. LMB's bin\ or VODKA's root)."""
    root=runner_root_dir(profile)
    if not root:return None
    bin_dir=root/'bin'
    if bin_dir.is_dir() and not bin_dir.is_symlink() and not bin_dir.is_junction():
        if any(_find_file_ci(bin_dir,fn) for fn in _RUNNER_BIN_EXES):
            return bin_dir
    eng_dir=root/'engine'
    if eng_dir.is_dir() and not eng_dir.is_symlink() and not eng_dir.is_junction():
        if _find_file_ci(eng_dir,'aura.exe'):
            return eng_dir
    return root

def framework_stash_dir(profile,framework=''):
    root=runner_root_dir(profile)
    if not root:return None
    base=root/_FRAMEWORK_STASH_DIRNAME
    return (base/framework) if framework else base

def _has_stash_files(profile,framework):
    d=framework_stash_dir(profile,framework)
    if not d or not d.is_dir():return False
    try:
        return bool(_find_file_ci(d,'vise_core.dll' if framework=='vise' else 'ViceHook.dll'))
    except OSError:
        return False

# ---------------------------------------------------------------- AMER with ray tracing off
# AMER's No-RT and Legacy modes run bin\legacy\larp-legacy.exe. It reads mods from bin\mods and
# bin\legacy\mods, and loads VISE from bin\legacy, so it never sees <AMER>\mods or the VISE in bin\.
_AMER_SHARED='.vicehub-amer.json'
_AMER_VISE_FILES=('xinput1_4.dll','vise_core.dll','vise.ini','ViceHook.dll','ViceHook.ini')
_AMER_VISE_FOLDERS=('plugins','scripts','profiles','mods')

def _is_link(path):
    return path.is_symlink() or path.is_junction()

def _link_folder(source,dest):
    if os.name=='nt':
        import _winapi
        _winapi.CreateJunction(str(source),str(dest))
    else:
        os.symlink(source,dest,target_is_directory=True)

def _unlink_folder(path):
    if os.name=='nt':os.rmdir(path)  # removes a junction itself, never what it points to
    else:os.unlink(path)

def share_amer_mods(profile):
    """Make an AMER launcher's mods and trainers load with ray tracing off too.

    Only adds links and copies, lists them in .vicehub-amer.json, and only ever removes what is listed."""
    exe=Path(profile.get('exe') or '')
    if exe.name.lower()!='amerlauncher.exe':return
    root=exe.parent
    bin_dir=root/'bin'
    legacy=bin_dir/'legacy'
    if not (legacy/'larp-legacy.exe').is_file() or _is_link(bin_dir) or _is_link(legacy):return
    manifest=root/_AMER_SHARED
    try:made=json.loads(manifest.read_text(encoding='utf-8'))
    except (OSError,ValueError):made={}
    kept={}
    def key(path):return path.relative_to(root).as_posix()
    def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
    def share(source,dest):
        name=key(dest)
        if source.is_dir():
            if _is_link(dest):
                if name in made:
                    if dest.exists() and os.path.samefile(source,dest):
                        kept[name]='link'
                        return
                    _unlink_folder(dest)
                else:return  # Someone else's link.
            if not dest.exists():
                _link_folder(source,dest)
                kept[name]='link'
            elif dest.is_dir():
                for child in source.iterdir():
                    if not _is_link(child):share(child,dest/child.name)
            return
        if _is_link(dest):return
        wanted=digest(source)
        if dest.exists():
            # A file that is already there and isn't an untouched copy of ours stays.
            if not dest.is_file() or made.get(name)!=digest(dest):return
            if made[name]==wanted:
                kept[name]=wanted
                return
        shutil.copy2(source,dest)
        kept[name]=wanted
    try:
        mods=root/'mods'
        if mods.is_dir() and not _is_link(mods):share(mods,bin_dir/'mods')
        if (bin_dir/'vise_core.dll').is_file() and (bin_dir/'xinput1_4.dll').is_file():
            for file in _AMER_VISE_FILES:
                if (bin_dir/file).is_file():share(bin_dir/file,legacy/file)
            for folder in _AMER_VISE_FOLDERS:
                if (bin_dir/folder).is_dir():share(bin_dir/folder,legacy/folder)
        for name,value in made.items():
            if name in kept:continue
            path=root/safe_name(name)
            if any(_is_link(x) for x in path.parents if x!=root and x.is_relative_to(root)):continue
            if _is_link(path):
                if value=='link':_unlink_folder(path)
            elif path.is_file() and digest(path)==value:path.unlink()
    except BaseException:
        kept={**made,**kept}  # Keep track of everything so a later run can finish.
        raise
    finally:
        if kept:manifest.write_text(json.dumps(kept,indent=1),encoding='utf-8')
        else:manifest.unlink(missing_ok=True)

def detect_framework(profile):
    """Detect whether a launcher uses ViceHook, VISE, both (conflict), or neither."""
    root=runner_root_dir(profile)
    bin_dir=runner_bin_dir(profile)
    mods_dir=Path(profile['mods']) if profile.get('mods') else (root/'mods' if root else None)
    vise_dirs=[]
    for d in (bin_dir,root):
        if d and all(str(d).casefold()!=str(x).casefold() for x in vise_dirs):
            vise_dirs.append(d)
    vise_core=None
    for d in vise_dirs:
        vise_core=vise_core or _find_file_ci(d,'vise_core.dll')
    if not vise_core:
        vise_core=_find_file_ci(mods_dir,'vise_core.dll')
    has_vise=bool(vise_core)
    vh_dll=_find_file_ci(mods_dir,'ViceHook.dll')
    if not vh_dll and root and (not mods_dir or (root/'mods').resolve()!=mods_dir.resolve()):
        vh_dll=_find_file_ci(root/'mods','ViceHook.dll')
    has_vicehook=bool(vh_dll)
    has_luau=bool(_find_file_ci(mods_dir,'ViceLuau.asi'))
    has_lua=bool(_find_file_ci(mods_dir,'ViceLua.asi'))
    stashed=[fw for fw in ('vicehook','vise') if _has_stash_files(profile,fw)]
    bin_str=str(bin_dir) if bin_dir else ''
    if has_vise and has_vicehook:
        return dict(framework='conflict',label='Conflict',hasViceHook=True,hasVise=True,hasViceLuau=has_luau,hasViceLua=has_lua,conflictFile=str(vh_dll),binDir=bin_str,stashedFrameworks=stashed,detail='Both VISE and ViceHook.dll are present — remove duplicate ViceHook.dll from mods\\ to avoid startup crashes.')
    if has_vise:
        return dict(framework='vise',label='VISE',hasViceHook=False,hasVise=True,hasViceLuau=False,hasViceLua=False,conflictFile='',binDir=bin_str,stashedFrameworks=stashed,detail='VISE detected (includes built-in ViceHook compatibility bridge).')
    if has_vicehook:
        return dict(framework='vicehook',label='ViceHook',hasViceHook=True,hasVise=False,hasViceLuau=has_luau,hasViceLua=has_lua,conflictFile='',binDir=bin_str,stashedFrameworks=stashed,detail='ViceHook detected in mods\\.')
    return dict(framework='none',label='No framework',hasViceHook=False,hasVise=False,hasViceLuau=False,hasViceLua=False,conflictFile='',binDir=bin_str,stashedFrameworks=stashed,detail='Neither ViceHook nor VISE detected yet.')

def frameworks_view(h):
    return {p['id']:detect_framework(p) for p in h.state.get('profiles',[])}

def _scan_binary_markers(path):
    try:
        with Path(path).open('rb') as f:
            raw=f.read(_MAX_BIN_SCAN).lower()
    except OSError:
        return False,False,False
    is_vise=any(m in raw for m in _VISE_ONLY_MARKERS)
    is_vh_only=any(m in raw for m in _VICEHOOK_ONLY_EXPORTS)
    uses_vh=b'vicehook.dll' in raw
    return is_vise,is_vh_only,uses_vh

def classify_package(files,content_dir=None,name='',source='',kind=''):
    """Classify a mod package for ViceHook / VISE compatibility."""
    norm=[str(f).replace('\\','/').strip('/') for f in (files or []) if f]
    bases=[f.rsplit('/',1)[-1].lower() for f in norm]
    base_set=set(bases)
    name_l=(name or '').lower()
    if kind=='installer':
        return dict(compat=['any'],isLoader=False,loaderFramework='',bundlesViceHook=False,reason='Standalone EXE installer (universal)',manualOverride=False)
    # 1. Detect framework loader packages
    if 'vise_core.dll' in base_set or 'install-vise.cmd' in base_set or ('vise.ini' in base_set and 'xinput1_4.dll' in base_set):
        return dict(compat=['vise'],isLoader=True,loaderFramework='vise',bundlesViceHook=False,reason='VISE script extender loader',manualOverride=False)
    vh_companion_hits=sum(1 for b in ('vicemenu.asi','vicelua.asi','viceluau.asi','vicejs.asi','vicemodsdk.asi') if b in base_set)
    non_loader_bins=[b for b in bases if b.endswith(('.asi','.dll')) and b not in _VICEHOOK_LOADER_FILES]
    if 'vicehook.dll' in base_set and ('vicehook' in name_l or vh_companion_hits>0 or not non_loader_bins):
        return dict(compat=['vicehook'],isLoader=True,loaderFramework='vicehook',bundlesViceHook=False,reason='ViceHook mod loader',manualOverride=False)
    bundles_vh='vicehook.dll' in base_set
    vise_only=False;vh_only=False;uses_vh=False
    has_asi=any(b.endswith('.asi') for b in bases)
    has_luau=any(b.endswith(('.luau','.vmod')) for b in bases)
    has_lua=any(b.endswith('.lua') and not b.endswith('.luau') for b in bases)
    if has_lua:
        vh_only=True
    cdir=Path(content_dir) if content_dir and Path(content_dir).is_dir() else None
    if cdir:
        for rel in norm:
            low=rel.lower()
            base=low.rsplit('/',1)[-1]
            fp=cdir/rel
            if not fp.is_file():continue
            if base.endswith(('.asi','.dll')) and base not in SHARED_DLLS:
                b_vise,b_vh_only,b_uses_vh=_scan_binary_markers(fp)
                if b_vise:vise_only=True
                if b_vh_only:vh_only=True
                if b_uses_vh:uses_vh=True
            elif base.endswith('.luau'):
                try:
                    txt=fp.read_text(encoding='utf-8',errors='ignore').lower()
                    if any(tok in txt for tok in _VISE_LUAU_MARKERS):vise_only=True
                except OSError:pass
    if vise_only and not vh_only:
        compat=['vise'];reason='Requires VISE (uses VISE-specific APIs or ScriptHook-VI)'
    elif vh_only and not vise_only:
        compat=['vicehook'];reason='Requires ViceHook (Lua 5.4 script or ViceHook-specific exports)'
    elif uses_vh or has_asi or has_luau:
        compat=['vicehook','vise']
        reason='Works on ViceHook and VISE (via built-in bridge)' if has_asi else 'Luau/.vmod script compatible with VISE and ViceHook (with ViceLuau)'
    else:
        compat=['any'];reason='Universal (loose files, configs, or framework-agnostic mod)'
    if bundles_vh:
        reason+=' · Bundles ViceHook.dll (auto-skipped when protected)'
    return dict(compat=compat,isLoader=False,loaderFramework='',bundlesViceHook=bundles_vh,reason=reason,manualOverride=False)

def ensure_package_compatibility(root,data):
    if isinstance(data.get('compatibility'),dict) and data['compatibility'].get('compat'):
        return data['compatibility']
    cdir=(root/'content') if root else None
    comp=classify_package(data.get('files') or [],cdir,data.get('name',''),data.get('source',''),data.get('kind',''))
    data['compatibility']=comp
    if root and (root/'package.json').is_file():
        try:save(root,data)
        except OSError:pass
    return comp

def check_compatibility(data,profile,assumed_framework=None):
    """Evaluate whether a mod package can be installed into a launcher profile."""
    fw=detect_framework(profile)
    comp=data.get('compatibility') or classify_package(data.get('files') or [],None,data.get('name',''),data.get('source',''),data.get('kind',''))
    compat=list(comp.get('compat') or ['any'])
    is_loader=bool(comp.get('isLoader'))
    if not is_loader and has_vise_package(data.get('files')): compat=['vise']  # ViceHook has no packages.
    loader_fw=comp.get('loaderFramework') or ''
    # Legacy manifests can predate bundled-loader detection.
    bundles_vh=not is_loader and (bool(comp.get('bundlesViceHook')) or
        any(Path(f).name.lower()=='vicehook.dll' for f in data.get('files',[])))
    lf=assumed_framework if assumed_framework in ('vicehook','vise','none') else fw['framework']
    if assumed_framework in ('vicehook','vise','none'):
        fw=dict(fw,framework=lf,label={'vicehook':'ViceHook','vise':'VISE','none':'No framework'}[lf])
    if lf=='conflict':
        return dict(compatible=False,status='blocked',launcherFramework=lf,launcherLabel=fw['label'],reason=f"{profile.get('name','This launcher')} has both ViceHook and VISE installed (conflict). Fix the conflict first.",stripViceHook=False,routeMode='',requiredFramework='')
    if is_loader:
        if loader_fw=='vicehook' and lf=='vise':
            return dict(compatible=False,status='switch_required',launcherFramework=lf,launcherLabel=fw['label'],reason=f"Incompatible: this is the ViceHook loader, but {profile.get('name','this launcher')} uses VISE. Switch framework first.",stripViceHook=False,routeMode='',requiredFramework='vicehook')
        if loader_fw=='vise' and lf=='vicehook':
            return dict(compatible=False,status='switch_required',launcherFramework=lf,launcherLabel=fw['label'],reason=f"Incompatible: this is the VISE loader, but {profile.get('name','this launcher')} uses ViceHook. Switch framework first.",stripViceHook=False,routeMode='',requiredFramework='vise')
        return dict(compatible=True,status='ok',launcherFramework=lf,launcherLabel=fw['label'],reason=f"Installs {loader_fw.upper() if loader_fw=='vise' else 'ViceHook'} loader into {profile.get('name','this launcher')}.",stripViceHook=False,routeMode='',requiredFramework=loader_fw)
    if 'any' in compat:
        return dict(compatible=True,status='ok',launcherFramework=lf,launcherLabel=fw['label'],reason='Universal mod — compatible with any launcher setup.',stripViceHook=bool(bundles_vh and lf in ('vise','vicehook')),routeMode='',requiredFramework='')
    if lf=='vicehook':
        if 'vicehook' in compat:
            return dict(compatible=True,status='ok',launcherFramework=lf,launcherLabel=fw['label'],reason='Compatible with ViceHook.'+(' Bundled ViceHook.dll will be skipped to protect your existing loader.' if bundles_vh else ''),stripViceHook=bundles_vh,routeMode='',requiredFramework='')
        return dict(compatible=False,status='blocked',launcherFramework=lf,launcherLabel=fw['label'],reason=f"Incompatible: requires VISE, but {profile.get('name','this launcher')} uses ViceHook.",stripViceHook=False,routeMode='',requiredFramework='vise')
    if lf=='vise':
        if 'vise' in compat:
            return dict(compatible=True,status='ok',launcherFramework=lf,launcherLabel=fw['label'],reason='Compatible with VISE (files auto-routed to plugins\\ / scripts\\).'+(' Bundled ViceHook.dll will be skipped.' if bundles_vh else ''),stripViceHook=bundles_vh,routeMode='vise',requiredFramework='')
        return dict(compatible=False,status='blocked',launcherFramework=lf,launcherLabel=fw['label'],reason=f"Incompatible: requires ViceHook, but {profile.get('name','this launcher')} uses VISE.",stripViceHook=False,routeMode='',requiredFramework='vicehook')
    # lf == 'none' — prefer VISE as the universal default (runs both VISE and ViceHook mods via built-in bridge)
    req='vise' if 'vise' in compat else ('vicehook' if 'vicehook' in compat else '')
    req_label='VISE (supports VISE + ViceHook mods)' if ('vicehook' in compat and 'vise' in compat) else ('VISE' if req=='vise' else 'ViceHook')
    return dict(compatible=True,status='needs_framework',launcherFramework=lf,launcherLabel=fw['label'],reason=f"No mod framework detected on {profile.get('name','this launcher')} yet — install {req_label} so this mod can load.",stripViceHook=False,routeMode='',requiredFramework=req)

def detect_dependencies(files,content_dir=None,name='',source='',kind='',compat=None):
    """Detect prerequisite frameworks/addons (ViceHook, VISE, ViceLuau, ViceLua, vi_radio) required by a mod."""
    if kind=='installer':return []
    norm=[str(f).replace('\\','/').strip('/') for f in (files or []) if f]
    bases=[f.rsplit('/',1)[-1].lower() for f in norm]
    base_set=set(bases)
    name_l=(name or '').lower()
    comp=compat or classify_package(files,content_dir,name,source,kind)
    if comp.get('isLoader'):return []
    deps=[]
    c_list=list(comp.get('compat') or ['any'])
    if 'any' not in c_list:
        if 'vicehook' in c_list and 'vise' in c_list:
            deps.append('vicehook_or_vise')
        elif 'vicehook' in c_list:
            deps.append('vicehook')
        elif 'vise' in c_list:
            deps.append('vise')
    has_luau=any(b.endswith(('.luau','.vmod')) for b in bases)
    has_lua=any(b.endswith('.lua') and not b.endswith('.luau') for b in bases)
    if has_luau:deps.append('viceluau')
    if has_lua:deps.append('vicelua')
    is_viradio_pkg=bool(base_set & {'vi_radio.asi','viradio.asi','vi_radio.dll'}) or ('vi_radio' in name_l and 'apple' not in name_l)
    # Apple Music VI ships its own radio implementation and explicitly excludes standalone vi_radio.
    if 'applemusicvi.asi' in base_set and 'appleradio.dll' in base_set:
        return deps
    needs_viradio=False
    if not is_viradio_pkg:
        if any(b in ('applemusicvi.asi','appleradio.dll') for b in base_set):
            needs_viradio=True
        cdir=Path(content_dir) if content_dir and Path(content_dir).is_dir() else None
        if cdir and not needs_viradio:
            for rel in norm:
                low=rel.lower();base=low.rsplit('/',1)[-1]
                fp=cdir/rel
                if not fp.is_file():continue
                if base.endswith(('.asi','.dll')) and base not in SHARED_DLLS:
                    try:
                        with fp.open('rb') as f:raw=f.read(_MAX_BIN_SCAN).lower()
                        if any(m in raw for m in _VI_RADIO_MARKERS):
                            needs_viradio=True;break
                    except OSError:pass
                elif base.endswith(('.ini','.json','.toml')) and fp.stat().st_size<256*1024:
                    try:
                        txt=fp.read_text(encoding='utf-8',errors='ignore').lower()
                        if 'vi_radio' in txt or 'viradio' in txt:
                            needs_viradio=True;break
                    except OSError:pass
        if needs_viradio:
            deps.append('vi_radio')
    return deps

def _has_launcher_file(profile,filenames):
    exe=profile.get('exe') or ''
    root=Path(exe).parent if exe else None
    mods_dir=Path(profile['mods']) if profile.get('mods') else (root/'mods' if root else None)
    runner=runner_bin_dir(profile)
    fw=detect_framework(profile)['framework']
    search_dirs=[runner/'plugins'] if fw=='vise' and runner else [mods_dir] if fw=='vicehook' else []
    for d in search_dirs:
        for fn in filenames:
            if _find_file_ci(d,fn):return True
    return False

def provides(item, dep):
    if item.get('kind')=='installer': return False
    names={Path(f).name.lower() for f in item.get('files', [])}
    if dep in ('vise','vicehook'):
        return (item.get('compatibility') or {}).get('loaderFramework')==dep and KNOWN_DEPENDENCIES[dep]['files'][0] in names
    return bool(names.intersection(KNOWN_DEPENDENCIES[dep]['files']))

def _find_dep_in_library(h,dep_id):
    return next((item for item in listing(h) if provides(item,dep_id)),None)

from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy

_journal=ContextVar('loadout_changes',default=None)

def remember(path):
    journal=_journal.get()
    if journal is None: return
    folder, originals=journal
    path=Path(path)
    if path in originals: return
    if any(x.is_symlink() or x.is_junction() for x in (path,*path.parents)):
        raise ValueError('Linked path in loadout: '+str(path))
    saved=folder/str(len(originals))
    if path.exists(): shutil.copy2(path,saved)
    originals[path]=saved

@contextmanager
def reversible_switch(h):
    if _journal.get() is not None:
        yield
        return
    folder=Path(tempfile.mkdtemp(dir=h.DATA,prefix='switch-'))
    originals={}
    state=deepcopy(h.state)
    token=_journal.set((folder, originals))
    errors=[]
    try:
        yield
    except Exception as exc:
        h.state.clear()
        h.state.update(state)
        for path,saved in reversed(originals.items()):
            try:
                if saved.exists():
                    path.parent.mkdir(parents=True,exist_ok=True)
                    shutil.copy2(saved,path)
                else: path.unlink(missing_ok=True)
            except OSError as err: errors.append(str(err))
        if errors:
            (folder/'paths.json').write_text(json.dumps({v.name:str(k) for k,v in originals.items()}))
            raise ValueError(f'{exc}. Recovery incomplete. Copies in {folder}: {errors[0]}') from exc
        raise
    finally:
        _journal.reset(token)
        if not errors: shutil.rmtree(folder,ignore_errors=True)

def _dep_repo_url(repo):
    return urllib.parse.urlunparse(('https','github.com','/'+repo,'','','')) if repo else ''

def check_dependencies(h,data,profile):
    """Evaluate whether all detected prerequisites for a mod are installed on the target launcher."""
    fw=detect_framework(profile)
    lf=fw['framework']
    root_dir=None
    if data.get('id'):
        cand=library(h)/data['id']/'content'
        if cand.is_dir():root_dir=cand
    comp=data.get('compatibility') or classify_package(data.get('files') or [],root_dir,data.get('name',''),data.get('source',''),data.get('kind',''))
    req_keys=detect_dependencies(data.get('files') or [],root_dir,data.get('name',''),data.get('source',''),data.get('kind',''),compat=comp)
    missing=[];satisfied=[]
    def add_missing(dep_id,reason):
        spec=KNOWN_DEPENDENCIES[dep_id]
        lib=_find_dep_in_library(h,dep_id)
        repo=spec.get('repo','')
        missing.append(dict(
            id=dep_id,
            name=spec['name'],
            kind=spec['kind'],
            description=spec['description'],
            reason=reason,
            githubRepo=repo,
            url=_dep_repo_url(repo),
            libraryId=lib['id'] if lib else '',
            libraryName=lib['name'] if lib else '',
            canOneClick=bool(lib or repo),
        ))
    for key in req_keys:
        if key=='vicehook_or_vise':
            if lf in ('vicehook','vise'):
                satisfied.append(dict(id=lf,name='VISE' if lf=='vise' else 'ViceHook'))
            else:
                add_missing('vise','Recommended default — runs both VISE and ViceHook mods via built-in bridge.')
                add_missing('vicehook','Optional fallback if a specific mod needs standalone ViceHook.')
        elif key=='vicehook':
            if lf=='vicehook':satisfied.append(dict(id='vicehook',name='ViceHook'))
            elif lf=='none':add_missing('vicehook','Requires ViceHook, which is not installed on this launcher yet.')
        elif key=='vise':
            if lf=='vise':satisfied.append(dict(id='vise',name='VISE (VI Script Extender)'))
            elif lf=='none':add_missing('vise','Requires VISE, which is not installed on this launcher yet.')
        elif key=='viceluau':
            if lf=='vise' or fw.get('hasViceLuau'):
                satisfied.append(dict(id='viceluau',name='ViceLuau' if lf!='vise' else 'VISE Luau'))
            elif lf=='vicehook':
                add_missing('viceluau','This mod includes .luau/.vmod scripts, which require ViceLuau.asi on ViceHook.')
        elif key=='vicelua':
            if fw.get('hasViceLua'):
                satisfied.append(dict(id='vicelua',name='ViceLua'))
            elif lf=='vicehook':
                add_missing('vicelua','This mod includes .lua scripts, which require ViceLua.asi on ViceHook.')
        elif key=='vi_radio':
            if _has_launcher_file(profile,KNOWN_DEPENDENCIES['vi_radio']['files']):
                satisfied.append(dict(id='vi_radio',name='VI Radio (vi_radio)'))
            else:
                add_missing('vi_radio','Requires the vi_radio framework so custom radio stations can register in-game.')
    return dict(ok=len(missing)==0,launcherFramework=lf,missing=missing,satisfied=satisfied)

def validate_launcher(h,p):
    """Never move a second launcher's loader or write through stale profile paths."""
    runner=runner_bin_dir(p)
    if not runner or not runner.is_dir():
        raise ValueError('Launcher folder is missing. Edit '+p['name']+' on Home and locate the launcher.')
    mods=Path(p['mods']).resolve() if p.get('mods') else None
    for other in h.state['profiles']:
        if other['id']==p['id']: continue
        if ((other.get('exe') and runner_bin_dir(other).resolve()==runner.resolve()) or
                (mods and other.get('mods') and Path(other['mods']).resolve()==mods)):
            raise ValueError(p['name']+' shares launcher or mod files with '+other['name']+
                             '. Set separate folders on Home before changing mods.')
    roots=[Path(p['exe']).parent.resolve()]
    if mods: roots.append(mods)
    for pkg in listing(h):
        if pkg.get('kind')=='installer': continue
        for ins in pkg['installations']:
            if ins['profile']!=p['id']: continue
            for f in ins['files']:
                path=Path(f['target'])
                if not any(path.is_relative_to(base) for base in roots):
                    raise ValueError(pkg['name']+' still points to '+str(path.parent)+
                                     '. Restore the previous launcher paths before removing or moving it.')


def dependency_present(profile, key):
    info = detect_framework(profile)
    if key in ('vise','vicehook'):
        return info['framework']==key
    if key=='vicelua':
        return info['framework']=='vicehook' and info['hasViceLua']
    if key=='viceluau':
        return info['framework']=='vise' or (info['framework']=='vicehook' and info['hasViceLuau'])
    return _has_launcher_file(profile,KNOWN_DEPENDENCIES[key]['files'])


class DependencyError(ValueError):
    def __init__(self,key,reason,required_by=None):
        spec=KNOWN_DEPENDENCIES[key]
        self.detail=dict(id=key,name=spec['name'],repo=spec.get('repo',''),requiredBy=required_by or [])
        names=', '.join(x['name'] for x in self.detail['requiredBy'])
        super().__init__((names+' needs ' if names else '')+spec['name']+' ('+(spec.get('repo') or 'no source')+'): '+str(reason))


def fetch_dependency(h,key,required_by=None):
    import github_mods
    spec=KNOWN_DEPENDENCIES[key]
    try:
        if not spec.get('repo'): raise ValueError('No repository configured.')
        _,mid=github_mods.add(h,dict(url=spec['repo'],name=spec['name'],dependency=key))
        pkg=package(h,mid)[1]
        if not provides(pkg,key):
            raise ValueError('Release does not contain '+spec['files'][0]+'. Choose another release or import the ZIP.')
        return pkg
    except Exception as exc:
        raise DependencyError(key,exc,required_by) from exc


def install_dependency(h,args):
    """Resolve the requested component before changing any launcher files."""
    key=str(args.get('dep') or '').strip().lower()
    if key not in KNOWN_DEPENDENCIES:
        raise ValueError('Unknown dependency: '+key)
    pid=args.get('profile')
    p=next((x for x in h.state['profiles'] if x['id']==pid),None)
    if not p: raise ValueError('Launcher not found.')
    validate_launcher(h,p)
    spec=KNOWN_DEPENDENCIES[key]
    result=dict(ok=True,dep=key,name=spec['name'],source='active',packageId='',launcher=p['name'])
    if dependency_present(p,key): return result
    loader=key in ('vise','vicehook')
    from_stash=loader and _has_stash_files(p,key)
    if from_stash:
        result['source']='stash'
    else:
        mid=args.get('packageId')
        pkg=package(h,mid)[1] if mid else _find_dep_in_library(h,key)
        if pkg:
            result['source']='library'
        else:
            owner=package(h,args['requiredBy'])[1] if args.get('requiredBy') else None
            required=[dict(mod=owner['id'],name=owner['name'])] if owner else []
            pkg=fetch_dependency(h,key,required)
            result['source']='github'
        if not provides(pkg,key):
            raise ValueError('Selected package does not supply '+spec['name']+'. Import the correct ZIP in Mod Library.')
        result['packageId']=pkg['id']
    if hasattr(h,'save_manager') and h.save_manager.running_game().get('running'):
        raise ValueError('Close the game before installing dependencies.')
    with reversible_switch(h):
        if loader: swap_launcher_framework(h,p,key)
        if not from_stash:
            if any(i['profile']==pid for i in pkg['installations']):
                raise ValueError('This component is already tracked. Reapply its loadout to repair missing files.')
            install(h,dict(mod=pkg['id'],profile=pid,mode=spec['installMode']))
        if not dependency_present(p,key):
            raise ValueError('Could not verify '+spec['name']+'. Check the ZIP folder layout. Launcher changes reverted.')
        h.event('Enabled '+spec['name']+' on '+p['name'])
    return result


def _backup_and_remove(h,path):
    p=Path(path)
    if not p.is_file() or p.is_symlink():return False
    dest=h.DATA/'backups'/uuid.uuid4().hex/p.name
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(p,dest)
    (dest.parent/'origin.txt').write_text(str(p),encoding='utf-8')
    p.unlink()
    return True

def _move_path_safe(src,dest):
    src=Path(src);dest=Path(dest)
    if not src.exists() or src.is_symlink() or src.is_junction():return False
    if any(x.is_symlink() or x.is_junction() for x in (dest,*dest.parents,*src.parents)):raise ValueError('Linked framework path: '+str(dest))
    dest.parent.mkdir(parents=True,exist_ok=True)
    if src.is_dir():
        for child in list(src.iterdir()):
            if not _move_path_safe(child,dest/child.name):
                raise ValueError('Cannot safely move '+str(child))
        try: src.rmdir()
        except OSError: pass
        return True
    if dest.exists() and (not dest.is_file() or not filecmp.cmp(src,dest,shallow=False)):
        raise ValueError('Framework files differ. Move one copy aside first: '+str(dest))
    remember(src)
    remember(dest)
    if dest.exists(): dest.unlink()
    shutil.move(str(src),str(dest))
    return True

def stash_framework_in_launcher(profile,framework):
    r"""Move incompatible loader DLLs/files out into <launcher>\.vicehub-stash\<framework>\ so they can be swapped back later."""
    if framework not in ('vicehook','vise'):return []
    root=runner_root_dir(profile)
    bin_dir=runner_bin_dir(profile)
    mods_dir=Path(profile['mods']) if profile.get('mods') else (root/'mods' if root else None)
    stash_dir=framework_stash_dir(profile,framework)
    if not stash_dir:return []
    moved=[]
    if framework=='vicehook':
        seen_dirs=[]
        for d in (mods_dir,(root/'mods' if root else None)):
            if d and d.is_dir() and all(str(d.resolve()).casefold()!=str(x.resolve()).casefold() for x in seen_dirs):
                seen_dirs.append(d)
        for d in seen_dirs:
            for fn in _VICEHOOK_LOADER_FILES:
                fp=_find_file_ci(d,fn)
                if fp and _move_path_safe(fp,stash_dir/fp.name):
                    moved.append(fp.name)
    else:
        vise_dirs=[]
        for d in (bin_dir,root,mods_dir):
            if d and d.is_dir() and all(str(d.resolve()).casefold()!=str(x.resolve()).casefold() for x in vise_dirs):
                vise_dirs.append(d)
        for d in vise_dirs:
            has_vise_core=bool(_find_file_ci(d,'vise_core.dll') or _find_file_ci(d,'vise.ini'))
            if not has_vise_core: continue
            files=['vise_core.dll','vise.ini','ViceHook.ini']
            if _find_file_ci(d,'vise_core.dll') and d!=mods_dir:
                files.append('ViceHook.dll')
            for fn in files:
                fp=_find_file_ci(d,fn)
                if fp and _move_path_safe(fp,stash_dir/fp.name):
                    moved.append(fp.name)
            if has_vise_core:
                xin=_find_file_ci(d,'xinput1_4.dll')
                if xin and _move_path_safe(xin,stash_dir/xin.name):
                    moved.append(xin.name)
            prof_dir=d/'profiles'
            if has_vise_core and prof_dir.is_dir() and not prof_dir.is_symlink() and not prof_dir.is_junction():
                if _move_path_safe(prof_dir,stash_dir/'profiles'):
                    moved.append('profiles/')
            plug_dir=d/'plugins'
            if plug_dir.is_dir() and not plug_dir.is_symlink() and not plug_dir.is_junction():
                try:
                    for item in list(plug_dir.iterdir()):
                        low=item.name.lower()
                        if item.is_file() and low.startswith(_VISE_BUILTIN_PLUGIN_PREFIX) and low.endswith(('.asi','.ini')):
                            if _move_path_safe(item,stash_dir/'plugins'/item.name):
                                moved.append('plugins/'+item.name)
                        elif item.is_dir() and low=='locales' and has_vise_core:
                            if _move_path_safe(item,stash_dir/'plugins'/item.name):
                                moved.append('plugins/locales/')
                except OSError:
                    pass
        if mods_dir:
            vc=_find_file_ci(mods_dir,'vise_core.dll')
            if vc and _move_path_safe(vc,stash_dir/vc.name):
                moved.append('mods/'+vc.name)
    return moved

def restore_framework_from_launcher(profile,framework):
    r"""Restore previously stashed loader DLLs/files from <launcher>\.vicehub-stash\<framework>\."""
    if framework not in ('vicehook','vise'):return []
    root=runner_root_dir(profile)
    bin_dir=runner_bin_dir(profile)
    mods_dir=Path(profile['mods']) if profile.get('mods') else (root/'mods' if root else None)
    stash_dir=framework_stash_dir(profile,framework)
    if not stash_dir or not stash_dir.is_dir():return []
    target_dir=mods_dir if framework=='vicehook' else bin_dir
    if not target_dir:return []
    target_dir.mkdir(parents=True,exist_ok=True)
    restored=[]
    try:
        for item in sorted(stash_dir.rglob('*'),key=lambda x:len(x.parts)):
            if item.is_dir():continue
            rel=item.relative_to(stash_dir)
            dest=target_dir/rel
            if _move_path_safe(item,dest):
                restored.append(str(rel).replace('\\','/'))
        # Clean up empty dirs inside stash_dir
        for sub in sorted(stash_dir.rglob('*'),key=lambda x:len(x.parts),reverse=True):
            if sub.is_dir():
                try:sub.rmdir()
                except OSError:pass
        try:stash_dir.rmdir()
        except OSError:pass
    except OSError as exc:
        raise ValueError('Could not restore loader files: '+str(exc)) from exc
    return restored

def swap_launcher_framework(h,profile,target):
    """Stash incompatible loader DLLs inside the launcher and restore the target framework ('vicehook', 'vise', or 'none')."""
    target=(target or '').strip().lower()
    if target not in ('vicehook','vise','none'):raise ValueError('Choose ViceHook, VISE, or Vanilla.')
    before=detect_framework(profile)
    stashed=[]
    restored=[]
    if target=='vicehook':
        stashed.extend(stash_framework_in_launcher(profile,'vise'))
        restored.extend(restore_framework_from_launcher(profile,'vicehook'))
    elif target=='vise':
        stashed.extend(stash_framework_in_launcher(profile,'vicehook'))
        restored.extend(restore_framework_from_launcher(profile,'vise'))
    else:
        stashed.extend(stash_framework_in_launcher(profile,'vicehook'))
        stashed.extend(stash_framework_in_launcher(profile,'vise'))
    after=detect_framework(profile)
    missing_loader=bool(target in ('vicehook','vise') and after['framework']!=target)
    return dict(
        previousFramework=before['framework'],
        targetFramework=target,
        framework=after,
        stashed=stashed,
        restored=restored,
        missingLoader=missing_loader,
    )

def fix_framework_conflict(h,profile_id):
    p=next((x for x in h.state['profiles'] if x['id']==profile_id),None)
    if not p:raise ValueError('Launcher not found.')
    fw=detect_framework(p)
    if fw['framework']!='conflict' or not fw.get('conflictFile'):
        raise ValueError('No ViceHook/VISE conflict found on '+p['name']+'.')
    stashed=stash_framework_in_launcher(p,'vicehook')
    if not stashed:
        _backup_and_remove(h,fw['conflictFile'])
    h.event('Resolved ViceHook/VISE conflict in '+p['name']+' (stashed ViceHook loader DLLs inside launcher)')
    return detect_framework(p)

def switch_framework(h,profile_id,target):
    p=next((x for x in h.state['profiles'] if x['id']==profile_id),None)
    if not p:raise ValueError('Launcher not found.')
    target=(target or '').strip().lower()
    if target not in ('vicehook','vise'):raise ValueError('Choose ViceHook or VISE.')
    res=swap_launcher_framework(h,p,target)
    label='ViceHook' if target=='vicehook' else 'VISE'
    h.event(f"Switched {p['name']} framework to {label} (stashed {len(res['stashed'])}, restored {len(res['restored'])})")
    return dict(removed=res['stashed'],stashed=res['stashed'],restored=res['restored'],missingLoader=res['missingLoader'],framework=res['framework'])

def set_compatibility(h,args):
    root,data=package(h,args['mod'])
    mode=(args.get('compat') or 'auto').strip().lower()
    if mode=='auto':
        data['compatibility']=classify_package(data.get('files') or [],root/'content',data.get('name',''),data.get('source',''),data.get('kind',''))
        save(root,data)
        h.event('Reset compatibility detection for '+data['name'])
        return data['compatibility']
    mapping={'vicehook':['vicehook'],'vise':['vise'],'both':['vicehook','vise'],'any':['any']}
    if mode not in mapping:raise ValueError('Invalid compatibility setting.')
    comp=dict(ensure_package_compatibility(root,data))
    comp['compat']=mapping[mode]
    comp['manualOverride']=True
    comp['reason']='Manually set to '+({'vicehook':'ViceHook only','vise':'VISE only','both':'ViceHook + VISE','any':'Universal'}[mode])
    data['compatibility']=comp
    save(root,data)
    h.event('Updated compatibility for '+data['name']+' to '+mode)
    return comp

def identify_mod(filename='',mod_folder=None,extra_names=()):
    """Match a mod filename/stem/folder against KNOWN_MODS. Returns dict or None."""
    tokens=set()
    for raw in [filename,*(extra_names or ())]:
        if not raw:continue
        norm=str(raw).replace('\\','/').strip('/')
        base=norm.rsplit('/',1)[-1].lower()
        stem=Path(base).stem.lower()
        tokens.update({base,stem,re.sub(r'[^a-z0-9]+','',stem)})
        for part in norm.split('/'):
            pl=part.lower()
            tokens.update({pl,re.sub(r'[^a-z0-9]+','',pl)})
    if mod_folder:
        fn=Path(mod_folder).name.lower()
        tokens.update({fn,re.sub(r'[^a-z0-9]+','',fn)})
    for entry in KNOWN_MODS:
        if any(f in tokens for f in entry['files']) or any(s in tokens for s in entry['stems']):
            return dict(entry)
    return None

def identify_package(pkg):
    """Identify a retained hub package from its name and file list."""
    extras=[pkg.get('name') or ''] + list(pkg.get('files') or [])
    for ins in pkg.get('installations') or []:
        for f in ins.get('files') or []:
            extras.append(f.get('relative') or '')
    return identify_mod('',None,extras)

def _extract_version_from_text(text,prefer_heading=False):
    if not text:return ''
    lines=[ln.strip() for ln in text.splitlines()[:60] if ln.strip()]
    if prefer_heading:
        for ln in lines:
            if ln.startswith('#'):
                m=_VER_RE.search(ln)
                if m:return m.group(0)
    for ln in lines[:12]:
        m=_VER_RE.search(ln)
        if m:return m.group(0)
    return ''

def detect_local_version(mod_file=None,mod_folder=None,package_files=None,content_dir=None):
    """Best-effort local version detection from manifest/version/changelog/folder names."""
    folders=[]
    if mod_folder and Path(mod_folder).is_dir():folders.append(Path(mod_folder))
    if content_dir and Path(content_dir).is_dir():
        cdir=Path(content_dir)
        folders.append(cdir)
        for sub in ('mods',):
            if (cdir/sub).is_dir():folders.append(cdir/sub)
    for folder in folders:
        for fname,heading in (('MANIFEST.txt',False),('VERSION',False),('version.txt',False),('CHANGELOG.md',True)):
            cand=folder/fname
            if cand.is_file():
                try:
                    ver=_extract_version_from_text(cand.read_text(encoding='utf-8',errors='replace'),prefer_heading=heading)
                    if ver:return ver
                except OSError:pass
        for sub in folder.iterdir() if folder.is_dir() else []:
            if sub.is_dir():
                for fname,heading in (('MANIFEST.txt',False),('VERSION',False),('version.txt',False)):
                    cand=sub/fname
                    if cand.is_file():
                        try:
                            ver=_extract_version_from_text(cand.read_text(encoding='utf-8',errors='replace'),prefer_heading=heading)
                            if ver:return ver
                        except OSError:pass
    for rel in (package_files or []):
        top=str(rel).replace('\\','/').split('/')[0]
        m=re.search(r'[-_ ]v?(\d+\.\d+(?:\.\d+)?(?:-[A-Za-z0-9.]+)?)$',top,re.I)
        if m:return m.group(1)
    if mod_file:
        m=re.search(r'[-_ ]v?(\d+\.\d+(?:\.\d+)?(?:-[A-Za-z0-9.]+)?)$',Path(mod_file).stem,re.I)
        if m:return m.group(1)
    return ''

def library(h):
    root=h.DATA/'packages';root.mkdir(exist_ok=True);return root

def package(h,pid):
    if not re.fullmatch('[a-f0-9]{32}',pid):raise ValueError('Invalid mod ID.')
    root=library(h)/pid
    if not (root/'package.json').is_file():raise ValueError('Mod package not found.')
    return root,json.loads((root/'package.json').read_text(encoding='utf-8'))

def listing(h):
    items=[]
    for f in library(h).glob('*/package.json'):
        data=json.loads(f.read_text(encoding='utf-8'))
        ensure_package_compatibility(f.parent,data)
        items.append(data)
    return items

def _is_discoverable_mod(entry,root):
    if entry.is_symlink() or not entry.is_file():return False
    ext=entry.suffix.lower()
    if ext=='.asi':return True
    if ext=='.dll':
        if entry.name.lower() in SHARED_DLLS:return False
        folder=root/entry.stem
        return (folder.is_dir() and not folder.is_symlink()) or bool(identify_mod(entry.name))
    return False

def discovered(h):
    owned={str(Path(f['target']).resolve()).casefold() for item in listing(h) for ins in item['installations'] for f in ins['files']}
    result=[]
    for p in h.state['profiles']:
        if not p.get('mods') or not Path(p['mods']).is_dir():continue
        root=Path(p['mods'])
        candidates=sorted(list(root.glob('*.asi'))+list(root.glob('*.dll')),key=lambda x:x.name.lower())
        for mod_file in candidates:
            if not _is_discoverable_mod(mod_file,root):continue
            if str(mod_file.resolve()).casefold() in owned:continue
            folder=root/mod_file.stem
            known=identify_mod(mod_file.name,folder if folder.is_dir() else None)
            ver=detect_local_version(mod_file,folder if folder.is_dir() else None)
            result.append(dict(
                profile=p['id'],
                launcher=p['name'],
                name=known['name'] if known else mod_file.stem,
                file=mod_file.name,
                version=ver,
                repo=known['repo'] if known else '',
                source=known['source'] if known else '',
                known=bool(known),
            ))
    return result

def adopt(h,args):
    p=next(p for p in h.state['profiles'] if p['id']==args['profile'])
    name=safe_name(args['file'])
    if '/' in name or not name.lower().endswith(('.asi','.dll')):raise ValueError('Choose a discovered ASI or DLL mod.')
    root=h.directory(p['mods']);asi=root/name
    if not _is_discoverable_mod(asi,root):raise ValueError('Mod no longer exists or is a shared loader DLL.')
    owned={str(Path(f['target']).resolve()).casefold() for item in listing(h) for ins in item['installations'] for f in ins['files']}
    entries={name:asi};folder=root/asi.stem
    if folder.is_dir() and not folder.is_symlink() and not folder.is_junction():
        for rel,f in h.files(folder).items():
            if any(any(word in part.lower() for word in ['backup','.bak','updater']) for part in Path(rel).parts) or f.suffix.lower() in ['.log','.tmp']:continue
            entries[asi.stem+'/'+rel]=f
    if any(str(f.resolve()).casefold() in owned for f in entries.values()):raise ValueError('Some files already belong to a tracked mod.')
    if sum(f.stat().st_size for f in entries.values())>1024**3:raise ValueError('Mod exceeds the 1 GB package limit.')
    raw=io.BytesIO()
    with zipfile.ZipFile(raw,'w',zipfile.ZIP_DEFLATED) as z:
        for rel,f in entries.items():z.write(f,rel)
    known=identify_mod(asi.name,folder if folder.is_dir() else None)
    ver=detect_local_version(asi,folder if folder.is_dir() else None)
    source=known['source'] if known else ''
    display=(known['name'] if known else asi.stem)+' · '+p['name']
    data=import_zip(h,raw.getvalue(),display,source)
    package_root,_=package(h,data['id'])
    records=[dict(target=str(f),previous=None,relative=rel,hash=h.digest(f)) for rel,f in entries.items()]
    data['adopted']=True;data['installations']=[dict(id=uuid.uuid4().hex,profile=p['id'],launcher=p['name'],files=records)]
    if ver:data['version']=ver
    if known and known.get('repo'):data['detectedRepo']=known['repo']
    save(package_root,data);exclude_managed(h,p,records)
    h.event('Tracked existing '+(known['name'] if known else asi.stem)+(f' ({ver})' if ver else '')+' in '+p['name']+'; retained package captured')
    return data['id']

def safe_name(raw):
    name=raw.replace('\\','/')
    if name.startswith('/') or any(part in ('..','') for part in name.split('/')) or ':' in name or any(part.endswith(('.', ' ')) for part in name.split('/')):
        raise ValueError('Unsafe archive path: '+raw)
    if any(re.match(r'^(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\.|$)',part,re.I) for part in name.split('/')):raise ValueError('Reserved Windows path in ZIP.')
    return name

def safe_exe_name(filename):
    base=Path(str(filename or 'installer.exe').replace('\\','/')).name.strip()
    base=re.sub(r'[<>:"/\\|?*\x00-\x1f]','',base).strip().rstrip('. ')
    if not base:base='installer.exe'
    if not base.lower().endswith('.exe'):base+='.exe'
    return safe_name(base)

def is_pe_exe(raw):
    """True if raw (bytes or file path) begins with a Windows PE/MZ header."""
    if isinstance(raw,(bytes,bytearray)):
        return len(raw)>=64 and raw[:2]==b'MZ'
    p=Path(raw)
    if not p.is_file() or p.stat().st_size<64:return False
    with p.open('rb') as f:return f.read(2)==b'MZ'

def _sha256_of(raw):
    d=hashlib.sha256()
    if isinstance(raw,(bytes,bytearray)):
        d.update(raw);return d.hexdigest()
    with Path(raw).open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):d.update(chunk)
    return d.hexdigest()

def unpack(raw,root):
    """Check a ZIP and store it in root as archive.zip and content/. Returns its file list and size.
    raw is the ZIP's bytes or the path of a ZIP file on disk (large downloads and uploads stay on disk)."""
    size=len(raw) if isinstance(raw,(bytes,bytearray)) else Path(raw).stat().st_size
    if size>MAX_ZIP:raise ValueError('This ZIP is over the 16 GB limit.')
    with zipfile.ZipFile(io.BytesIO(raw) if isinstance(raw,(bytes,bytearray)) else raw) as z:
        entries=[i for i in z.infolist() if not i.is_dir()]
        unpacked=sum(i.file_size for i in entries)
        if not entries:raise ValueError('This ZIP is empty.')
        if len(entries)>MAX_FILES or unpacked>MAX_UNPACKED or unpacked>max(size,1)*250:raise ValueError('This ZIP unpacks to more than 64 GB or 200,000 files, or is far larger unpacked than packed.')
        names=set()
        for i in entries:
            rel=safe_name(i.filename)
            if rel.casefold() in names:raise ValueError('ZIP has duplicate Windows file paths.')
            names.add(rel.casefold())
            if (i.external_attr>>16)&0o170000==0o120000:raise ValueError('ZIP links are unsupported.')
        if isinstance(raw,(bytes,bytearray)):(root/'archive.zip').write_bytes(raw)
        else:shutil.copyfile(raw,root/'archive.zip')
        content=root/'content';content.mkdir()
        for i in entries:
            target=content/safe_name(i.filename);target.parent.mkdir(parents=True,exist_ok=True)
            with z.open(i) as src,target.open('wb') as out:shutil.copyfileobj(src,out)
        return dict(files=[safe_name(i.filename) for i in entries],bytes=unpacked)

def import_zip(h,raw,name,source=''):
    pid=uuid.uuid4().hex;root=library(h)/pid;root.mkdir()
    try:
        unpacked=unpack(raw,root)
        display=(name.strip() or 'Imported mod')[:150]
        comp=classify_package(unpacked['files'],root/'content',display,source,'zip')
        data=dict(id=pid,name=display,source=source,created=h.time.strftime('%Y-%m-%d %H:%M:%S'),**unpacked,compatibility=comp,installations=[])
        save(root,data);h.event('Added mod to hub: '+data['name']);return data
    except Exception:shutil.rmtree(root);raise

def import_exe(h,raw,name,filename='installer.exe',source=''):
    """Store a standalone Windows EXE mod installer/updater in the hub library."""
    size=len(raw) if isinstance(raw,(bytes,bytearray)) else Path(raw).stat().st_size
    if size>MAX_ZIP:raise ValueError('This installer is over the 16 GB limit.')
    if not is_pe_exe(raw):raise ValueError('This file is not a valid Windows EXE installer.')
    exe_name=safe_exe_name(filename)
    pid=uuid.uuid4().hex;root=library(h)/pid;root.mkdir()
    try:
        inst_dir=root/'installer';inst_dir.mkdir()
        dest=inst_dir/exe_name
        if isinstance(raw,(bytes,bytearray)):dest.write_bytes(raw)
        else:shutil.copyfile(raw,dest)
        display=(name.strip() or Path(exe_name).stem or 'Installer mod')[:150]
        comp=classify_package([exe_name],None,display,source,'installer')
        data=dict(id=pid,kind='installer',installer=exe_name,name=display,
                  source=source,created=h.time.strftime('%Y-%m-%d %H:%M:%S'),files=[exe_name],bytes=size,
                  sha256=_sha256_of(dest),compatibility=comp,installations=[],pendingRun=False)
        save(root,data);h.event('Added installer mod to hub: '+data['name']);return data
    except Exception:shutil.rmtree(root);raise

def import_package(h,raw,name,filename='',source=''):
    """Import either a ZIP archive or a Windows EXE installer."""
    is_zip=zipfile.is_zipfile(io.BytesIO(raw) if isinstance(raw,(bytes,bytearray)) else raw)
    if is_zip:return import_zip(h,raw,name,source)
    if is_pe_exe(raw) and (not filename or str(filename).lower().endswith('.exe')):
        return import_exe(h,raw,name,filename or (re.sub(r'[^A-Za-z0-9._-]+','_',name).strip('_') or 'installer')+'.exe',source)
    raise ValueError('Unsupported mod file. Import a ZIP archive or a Windows EXE installer.')

def save(root,data):
    remember(root/'package.json')
    temp=root/'package.json.tmp';temp.write_text(json.dumps(data,indent=2),encoding='utf-8');temp.replace(root/'package.json')

def exclude_managed(h,profile,entries):
    excluded=set(profile.get('syncExcluded',[]))
    for rec in entries:
        if profile.get('mods') and Path(rec['target']).is_relative_to(Path(profile['mods'])):
            excluded.add(Path(rec['target']).relative_to(Path(profile['mods'])).as_posix())
    profile['syncExcluded']=sorted(excluded)
    if 'conflicts' in h.state:
        h.state['conflicts']=[c for c in h.state['conflicts'] if not(c['profile']==profile['id'] and c['file'] in excluded)]

def automatic_prefix(files):
    """Recognize a bundled mods folder, a runner bin layout or one ZIP wrapper."""
    if not files: return ''
    # These keep their folders; special_routes places each file.
    if has_vise_package(files) or launcher_layout(files) is not None: return ''
    for rel in files:
        parts=rel.split('/')
        low=[x.lower() for x in parts]
        if not low[-1].endswith(('.asi','.luau','.vmod','.lua')): continue
        if len(parts)>=3 and low[-3:-1] in (['bin','plugins'],['bin','scripts']):
            return '/'.join(parts[:-2])
        if len(parts) in (2,3) and low[-2]=='mods':
            return '/'.join(parts[:-1])
    return wrapper_prefix(files)


# Read-me files and screenshots often sit beside the folder that holds the mod.
_EXTRAS=('.txt','.md','.png','.jpg','.jpeg','.gif','.webp','.url','.pdf','.html')
_CODE=('.asi','.luau','.vmod','.lua')

def wrapper_prefix(files):
    """The folder (or folders inside each other) a ZIP wraps its mod in, or '' if it has none."""
    payload=[f for f in files if '/' in f or not f.lower().endswith(_EXTRAS)]
    prefix=''
    while payload:
        rest=[f[len(prefix):] for f in payload]
        heads={f.split('/')[0] for f in rest}
        if len(heads)!=1 or any('/' not in f for f in rest): break
        head=heads.pop()
        if head.lower() in ('scripts','plugins','mods','bin'): break
        prefix+=head+'/'
    if not prefix: return ''
    inner=[f[len(prefix):].lower().split('/') for f in payload]
    top=[p[0] for p in inner if len(p)==1]
    if any(name.endswith('.asi') for name in top): return prefix[:-1]
    # A DLL mod such as homestead loads from its own folder, so that folder stays.
    if any(name.endswith('.dll') for name in top): return ''
    if any(p[-1].endswith(_CODE) and (len(p)==1 or p[0] in ('scripts','plugins')) for p in inner):
        return prefix[:-1]
    return ''


_INSTALL_SCRIPT=re.compile(r'(?:[0-9]+ ?[-_. ] ?)?install(?:er)?(?:[-_ ]?[\w()-]+)?\.(?:bat|cmd)',re.I)

def own_installer(files):
    """The install script of a mod that only works after running it, else ''.

    Copying such a mod into a launcher does nothing: it has no plugin or script for the loader to pick up.
    """
    if any(f.lower().endswith(_CODE) for f in files): return ''
    heads={f.split('/')[0] for f in files}
    cut=len(next(iter(heads)))+1 if len(heads)==1 and all('/' in f for f in files) else 0
    inner=[f[cut:] for f in files]
    # A ZIP laid out as launcher folders can simply be copied, whether or not it also ships a script.
    if any('/' in f and f.split('/')[0].lower() in ('mods','plugins','scripts') for f in inner): return ''
    found=sorted(full for full,f in zip(files,inner) if '/' not in f and _INSTALL_SCRIPT.fullmatch(f))
    return found[0] if found else ''


_UNINSTALL_SCRIPT=re.compile(r'(?:[0-9]+ ?[-_. ] ?)?uninstall(?:er)?(?:[-_ ]?[\w()-]+)?\.(?:bat|cmd)',re.I)

def own_uninstaller(files):
    """The uninstall script beside a mod's own install script, else ''."""
    installer=own_installer(files)
    if not installer: return ''
    folder=installer.rpartition('/')[0]
    found=sorted(f for f in files if f.rpartition('/')[0]==folder and _UNINSTALL_SCRIPT.fullmatch(f.rpartition('/')[2]))
    return found[0] if found else ''


OWN_INSTALLER_MESSAGE=(' has its own installer, so copying its files into a launcher does nothing. '
                       'Open My mods and press Run its installer.')

def installer_folder(h,pid):
    return h.DATA/'mod-installers'/package(h,pid)[0].name


def _installer_copy(h,pid):
    """The folder a mod's installer runs in, filled from the library the first time only.

    These installers keep their undo backup beside themselves, so this copy is never overwritten
    and stays when the mod is removed from the library.
    """
    keep=installer_folder(h,pid)
    if keep.is_symlink() or keep.is_junction(): raise ValueError('Linked installer folders are unsupported.')
    if not keep.is_dir():
        keep.parent.mkdir(parents=True,exist_ok=True)
        temp=keep.with_name(keep.name+'.partial')  # a half-made copy never counts as the real one
        shutil.rmtree(temp,ignore_errors=True)
        shutil.copytree(package(h,pid)[0]/'content',temp)
        temp.rename(keep)
    return keep


def run_own_installer(h,pid,uninstall=False):
    """Open a mod's own install or uninstall script in its own window, from a lasting copy of the mod."""
    root,data=package(h,pid)
    script=(own_uninstaller if uninstall else own_installer)(data.get('files') or [])
    if not script: raise ValueError(data['name']+' has no '+('uninstaller' if uninstall else 'installer')+' of its own.')
    path=_installer_copy(h,pid)/safe_name(script)
    # cmd.exe reads these characters as commands, so a name using them is never passed to it.
    if not re.fullmatch(r'[\w .()\[\]-]+',path.name) or not path.is_file() or path.is_symlink():
        raise ValueError('This script can’t be started here. Open the mod’s folder and run it yourself.')
    if os.name!='nt': raise ValueError('Mod installers only run on Windows.')
    subprocess.Popen(['cmd.exe','/d','/c','.\\'+path.name],cwd=str(path.parent),
                     creationflags=subprocess.CREATE_NEW_CONSOLE)
    if not uninstall:
        data['installerRan']=True;save(root,data)  # deleting the mod then warns about undoing it first
    h.event('Started the '+('uninstaller' if uninstall else 'installer')+' for '+data['name'])
    return data['name']


def has_vise_package(files):
    return any(str(f).replace('\\','/').rsplit('/',1)[-1].lower()=='vise.mod.json' for f in files or [])


def vise_packages(files,content=None):
    """{folder in the ZIP, ending in '/' or '': package id} for VISE one-folder packages."""
    found={}
    for rel in files:
        folder,_,name=rel.rpartition('/')
        if name.lower()!='vise.mod.json': continue
        ident=''
        try: ident=str(json.loads((Path(content)/rel).read_text(encoding='utf-8-sig'))['id'])
        except (OSError,TypeError,ValueError,KeyError): pass
        ident=ident or folder.rsplit('/',1)[-1]
        if not re.fullmatch(r'[\w-][\w.-]*',ident):
            raise ValueError('This VISE mod has no usable name in its vise.mod.json.')
        found[folder+'/' if folder else '']=ident
    return found


def launcher_layout(files):
    """The wrapper ('' or 'folder/') of a ZIP made to be copied over the launcher folder, else None.

    It has both runner files under bin/ and files the launcher loads itself under mods/.
    """
    for rel in files:
        parts=rel.split('/');low=[x.lower() for x in parts]
        if not low[-1].endswith(_CODE): continue
        for i in range(len(parts)-2):
            if low[i]!='bin' or low[i+1] not in ('plugins','scripts'): continue
            wrapper=''.join(x+'/' for x in parts[:i])
            if any(f.startswith(wrapper) and f[len(wrapper):].lower().startswith('mods/')
                   and f.lower().endswith(_CODE+('.dll',)) for f in files):
                return wrapper
    return None


def special_routes(files,content,launcher_root,launcher_bin,mods_dir):
    """Places for ZIPs whose folders matter, on a VISE launcher.

    Returns {file: (base folder, path below it, label, allowed root) or a reason to skip it}.
    Files that are not listed follow the normal rules.
    """
    routes={}
    packages=vise_packages(files,content)
    if packages:
        for rel in files:
            folder=next((f for f in sorted(packages,key=len,reverse=True) if rel.startswith(f)),None)
            if folder is not None:
                routes[rel]=(launcher_bin/'packages'/packages[folder],rel[len(folder):],'packages',launcher_bin)
            elif rel.lower().endswith(_EXTRAS):
                routes[rel]='Documentation kept in library'
        return routes
    wrapper=launcher_layout(files)
    if wrapper is None: return routes
    in_bin=launcher_bin!=launcher_root
    for rel in files:
        if not rel.startswith(wrapper): continue
        inner=rel[len(wrapper):];top,_,rest=inner.partition('/');top=top.lower()
        if not rest: routes[rel]='Documentation kept in library'
        elif top=='mods': routes[rel]=(mods_dir,rest,'mods',mods_dir)
        elif top=='bin' and (in_bin or (rest.split('/')[0].lower() in ('plugins','scripts') and not any(
                f.lower().startswith((wrapper+rest.split('/')[0]+'/').lower()) for f in files))):
            sub=rest.split('/')[0].lower()
            routes[rel]=(launcher_bin,rest,sub if sub in ('plugins','scripts') else 'root',launcher_bin)
        elif top in ('plugins','scripts') and not in_bin:
            routes[rel]=(launcher_bin,inner,top,launcher_bin)
        else: routes[rel]='Made for a different launcher'
    return routes


def package_document(path):
    return '/' not in path and Path(path).stem.casefold() in {
        'readme','license','licence','changelog','credits','install','notice'
    } and Path(path).suffix.lower() in ('','.md','.txt','.html')


def vise_plugin_path(low, parts, asi_stems):
    # AppleMusicVI resolves phone assets relative to its ASI even under VISE.
    return (low.endswith('.asi') or (len(parts)>1 and parts[0] in asi_stems)
            or (len(parts)==1 and Path(low).stem in asi_stems and Path(low).suffix in ('.ini','.toml','.cfg','.json'))
            or (parts[0]=='plugins' and len(parts)>1)
            or ('applemusicvi' in asi_stems and low.startswith('scripts/spotify_phone/')))

def plan_with_compat(h,pid,profile,mode='mods',prefix='',files=None,replacing=None,allow_overrides=False,assumed_framework=None):
    """Plan installation with ViceHook/VISE compatibility checks, bundled ViceHook.dll stripping, and VISE routing."""
    root,data=package(h,pid)
    if data.get('kind')=='installer':raise ValueError('This mod is an EXE installer. Use Run installer instead.')
    comp=ensure_package_compatibility(root,data)
    p=next(p for p in h.state['profiles'] if p['id']==profile)
    if mode not in ('mods','root'):raise ValueError('Choose a destination.')
    compat_info=check_compatibility(data,p,assumed_framework)
    if not compat_info['compatible']:
        raise ValueError(compat_info['reason'])
    launcher_root=h.directory(str(Path(p['exe']).parent)) if p.get('exe') else None
    bin_path=runner_bin_dir(p)
    launcher_bin=h.directory(str(bin_path)) if bin_path else launcher_root
    is_vise_loader=bool(comp.get('isLoader') and comp.get('loaderFramework')=='vise')
    if is_vise_loader: mode='root'
    target=h.directory(p['mods']) if mode=='mods' else (launcher_bin if is_vise_loader else launcher_root)
    if target is None:raise ValueError('Choose a destination.')
    prefix=prefix.replace('\\','/').strip('/')
    if prefix:safe_name(prefix)
    raw_files=list(data['files'] if files is None else files)
    # Strip a single top-level wrapper folder (e.g. VISE-Runner-Bundle-0.9.7-windows-x64/) for VISE bundles
    if is_vise_loader and not prefix:
        for rel in raw_files:
            parts=rel.split('/')
            if len(parts)>1 and parts[-1].lower() in ('vise_core.dll','vise.ini','install-vise.cmd'):
                cand='/'.join(parts[:-1])
                if all(r.startswith(cand+'/') for r in raw_files):
                    prefix=cand
                    break
    if not prefix and comp.get('loaderFramework')=='vicehook':
        for rel in raw_files:
            if Path(rel).name.lower()=='vicehook.dll' and '/' in rel:
                wrapper=rel.rsplit('/',1)[0]
                if wrapper.lower()=='bin' or all(r.startswith(wrapper+'/') for r in raw_files): prefix=wrapper
                break
    if not prefix and mode=='mods' and not comp.get('isLoader'):
        prefix=automatic_prefix(raw_files)
    # Pre-scan mapped paths so VISE companion folders next to .asi plugins route together
    vise_route=bool(mode=='mods' and compat_info.get('routeMode')=='vise' and launcher_bin)
    routes=special_routes(raw_files,root/'content',launcher_root,launcher_bin,target) \
        if vise_route and not prefix and not comp.get('isLoader') else {}
    mapped_pairs=[]
    skipped=[]
    for rel in raw_files:
        if isinstance(routes.get(rel),str):
            skipped.append(dict(source=rel,relative=rel,reason=routes[rel]))
            continue
        if prefix and not rel.startswith(prefix+'/'):continue
        mapped=rel[len(prefix)+1:] if prefix else rel
        base=mapped.rsplit('/',1)[-1].lower()
        if compat_info.get('stripViceHook') and base=='vicehook.dll':
            skipped.append(dict(source=rel,relative=mapped,reason='Bundled ViceHook.dll skipped to protect launcher framework'))
            continue
        mapped_pairs.append((rel,mapped))
    if mode=='mods' and not comp.get('isLoader') and any(
            mapped.lower().endswith(('.asi','.dll','.lua','.luau','.vmod')) for _,mapped in mapped_pairs):
        # Generic top-level documentation belongs to the stored ZIP, never to a shared mod path.
        skipped.extend(dict(source=rel,relative=mapped,reason='Documentation kept in library')
                       for rel,mapped in mapped_pairs if rel not in routes and package_document(mapped))
        mapped_pairs=[(rel,mapped) for rel,mapped in mapped_pairs if rel in routes or not package_document(mapped)]
    asi_stems={Path(m.rsplit('/',1)[-1]).stem.lower() for _,m in mapped_pairs if m.lower().endswith('.asi')}
    result=[];seen=set()
    owned={}
    for item in listing(h):
        for ins in item['installations']:
            if ins['id']==replacing:continue
            for f in ins['files']:
                if f.get('overriddenBy'):continue
                owned[str(Path(f['target']).resolve()).casefold()]=dict(mod=item['id'],name=item['name'],profile=ins['profile'])
    for rel,mapped in mapped_pairs:
        dest_base=target;dest_rel=mapped;routed='mods' if mode=='mods' else 'root';allowed_root=None
        if rel in routes:
            dest_base,dest_rel,routed,allowed_root=routes[rel]
        elif vise_route:
            low=mapped.lower();parts=low.split('/')
            if vise_plugin_path(low,parts,asi_stems):
                dest_base=launcher_bin/'plugins';routed='plugins'
                if parts[0]=='plugins' and len(parts)>1:dest_rel='/'.join(mapped.split('/')[1:])
            elif low.endswith(('.luau','.vmod')):
                dest_base=launcher_bin/'scripts';routed='scripts'
                if parts[0]=='scripts' and len(parts)>1:dest_rel='/'.join(mapped.split('/')[1:])
            elif parts[0]=='scripts' and len(parts)>1:
                dest_base=launcher_bin/'scripts';dest_rel='/'.join(mapped.split('/')[1:]);routed='scripts'
        path=dest_base/dest_rel
        resolved=path.resolve()
        allowed_root=allowed_root or (launcher_bin if routed in ('plugins','scripts') else target)
        if not resolved.is_relative_to(allowed_root) or any(x.is_symlink() or x.is_junction() for x in [path,*path.parents]):raise ValueError('Linked destination paths are unsupported.')
        key=str(resolved).casefold()
        if key in seen:raise ValueError('Duplicate destination path.')
        seen.add(key)
        conflict_owner=owned.get(key)
        if conflict_owner and conflict_owner['profile']!=profile:raise ValueError('Another launcher owns '+mapped+'. Choose separate launcher and mods folders.')
        if conflict_owner and not allow_overrides:
            raise ValueError('Another hub-managed mod already owns '+mapped+'. Remove it first or allow file overrides.')
        if path.exists() and not path.is_file():raise ValueError('A directory occupies '+mapped)
        # Block replacing the launcher's executable or the hub itself.
        if resolved==Path(p['exe']).resolve() or resolved.is_relative_to(h.HOME):raise ValueError('A package cannot replace a launcher or hub file.')
        entry=dict(source=rel,target=str(path),exists=path.exists(),relative=mapped,routed=routed)
        if conflict_owner:entry['conflictOwner']=conflict_owner
        result.append(entry)
    if not result:raise ValueError('No files match this ZIP subfolder.' if not skipped else 'Only bundled ViceHook.dll was in this package and it was skipped to protect the launcher.')
    return root,data,p,result,compat_info,skipped

def plan(h,pid,profile,mode='mods',prefix='',files=None,replacing=None,allow_overrides=False):
    """files and replacing are for updates: the new version's file list and the installation it takes over."""
    if files is None and replacing is None:
        data=package(h,pid)[1]
        if data.get('kind')!='installer' and own_installer(data.get('files') or []):
            raise ValueError(data['name']+OWN_INSTALLER_MESSAGE)
    root,data,p,result,_,_=plan_with_compat(h,pid,profile,mode,prefix,files,replacing,allow_overrides=allow_overrides)
    return root,data,p,result

def install(h,args):
    allow_ov=bool(args.get('allowOverrides'))
    root,data,p,entries=plan(h,args['mod'],args['profile'],args.get('mode','mods'),args.get('prefix',''),allow_overrides=allow_ov)
    if any(i['profile']==p['id'] for i in data['installations']):raise ValueError('Already installed here. Remove it before reinstalling.')
    iid=uuid.uuid4().hex;recovery=root/'recovery'/iid;recovery.mkdir(parents=True)
    done=[]
    overridden_keys=set()
    try:
        for i,e in enumerate(entries):
            dest=Path(e['target']);old=recovery/str(i)
            if dest.exists():shutil.copy2(dest,old)
            record=dict(target=str(dest),previous=str(old) if old.exists() else None,relative=e['relative'])
            if e.get('conflictOwner'):
                record['previousOwner']=e['conflictOwner']['mod']
                overridden_keys.add(str(dest.resolve()).casefold())
            remember(dest)
            done.append(record)
            h.backup_copy(root/'content'/e['source'],dest)
            record['hash']=h.digest(dest)
        data['installations'].append(dict(id=iid,profile=p['id'],launcher=p['name'],files=done,mode=args.get('mode','mods'),prefix=args.get('prefix','').replace('\\','/').strip('/')))
        save(root,data)
        if overridden_keys:
            for item in listing(h):
                if item['id']==data['id']:continue
                changed=False
                for ins in item['installations']:
                    if ins['profile']!=p['id']:continue
                    for rec in ins['files']:
                        if not rec.get('overriddenBy') and str(Path(rec['target']).resolve()).casefold() in overridden_keys:
                            rec['overriddenBy']=data['id'];changed=True
                if changed:
                    oroot,_=package(h,item['id']);save(oroot,item)
        h.event('Installed '+data['name']+' into '+p['name'])
        exclude_managed(h,p,done)
    except Exception:
        for rec in reversed(done):
            dest=Path(rec['target'])
            if rec['previous']:h.backup_copy(Path(rec['previous']),dest)
            else:dest.unlink(missing_ok=True)
        raise

def _unlink_override(h,profile,mid,record):
    """Splice out an inactive file without resurrecting it when the owner is removed."""
    path=Path(record['target'])
    owner_id=record['overriddenBy']
    owner_root,owner=package(h,owner_id)
    top=next((f for ins in owner['installations'] if ins['profile']==profile
              for f in ins['files'] if Path(f['target'])==path),None)
    if top is None: raise ValueError('Missing owner for '+str(path))
    previous=top.get('previous')
    # Older records may have had their winner manually reassigned.
    linked=top.get('previousOwner')==mid or (not top.get('previousOwner') and previous
            and Path(previous).is_file() and h.digest(Path(previous))==record.get('hash'))
    if linked:
        prior=record.get('previous')
        if prior:
            dest=owner_root/'recovery'/uuid.uuid4().hex/'previous'
            dest.parent.mkdir(parents=True)
            shutil.copy2(prior,dest)
            prior=str(dest)
        top.update(previous=prior,previousOwner=record.get('previousOwner'))
        save(owner_root,owner)
    for item in listing(h):
        changed=False
        for ins in item['installations']:
            if ins['profile']!=profile: continue
            for f in ins['files']:
                if f.get('overriddenBy')==mid and Path(f['target'])==path:
                    f['overriddenBy']=owner_id
                    changed=True
        if changed: save(library(h)/item['id'],item)


def _prune_package_folders(path):
    """Delete the folders a removed VISE package file leaves empty, up to packages/."""
    if not any(p.name.lower()=='packages' and p.parent.name.lower()=='bin' for p in path.parents): return
    for folder in path.parents:
        if folder.name.lower()=='packages': return
        try: folder.rmdir()
        except OSError: return


def remove(h,args):
    root,data=package(h,args['mod'])
    ins=next((i for i in data['installations'] if i['profile']==args['profile']),None)
    if not ins:raise ValueError('Not installed in this launcher.')
    if data.get('kind')=='installer' and args.get('untrackOnly'):
        data['installations'].remove(ins);save(root,data)
        h.event('Stopped tracking '+data['name']+' in '+ins['launcher']+'; files left untouched')
        return
    for rec in ins['files']:
        if rec.get('overriddenBy'):continue
        path=Path(rec['target'])
        if any(x.is_symlink() or x.is_junction() for x in [path,*path.parents]):raise ValueError('Destination became a link. Removal stopped.')
        if path.exists() and h.digest(path)!=rec['hash']:raise ValueError('Local edits found in '+rec['relative']+'. Back up or move that file before removing this mod.')
    restored_keys=set()
    with reversible_switch(h):
        for i,rec in enumerate(ins['files']):
            if rec.get('overriddenBy'):
                _unlink_override(h,args['profile'],data['id'],rec)
                continue
            path=Path(rec['target'])
            remember(path)
            if data.get('kind')=='installer' and path.is_file():
                recovery=root/'removal-recovery'/ins['id']/str(i)
                recovery.parent.mkdir(parents=True,exist_ok=True)
                shutil.copy2(path,recovery)
            if rec['previous']:h.backup_copy(Path(rec['previous']),path)
            else:
                path.unlink(missing_ok=True)
                _prune_package_folders(path)
            restored_keys.add(str(path.resolve()).casefold())
        data['installations'].remove(ins);save(root,data)
        # Release any overridden records in other mods that pointed to this removed mod
        if restored_keys:
            for item in listing(h):
                if item['id']==data['id']:continue
                changed=False
                for oins in item['installations']:
                    if oins['profile']!=args['profile']:continue
                    for orec in oins['files']:
                        if orec.get('overriddenBy')==data['id'] and str(Path(orec['target']).resolve()).casefold() in restored_keys:
                            orec.pop('overriddenBy',None)
                            op=Path(orec['target'])
                            if op.is_file():orec['hash']=h.digest(op)
                            changed=True
                if changed:
                    oroot,_=package(h,item['id']);save(oroot,item)
        # Suppress shared files removed in this setup so sync cannot reinstall them.
        profile=next((p for p in h.state['profiles'] if p['id']==args['profile']),None)
        if profile:exclude_managed(h,profile,ins['files'])
        h.event('Removed '+data['name']+' from '+ins['launcher']+'; hub copy retained')

def _snapshot_mods(h,mods_dir):
    snap={}
    for rel,path in h.files(mods_dir).items():
        if path.suffix.lower() in ('.log','.tmp'):continue
        try:
            st=path.stat()
            snap[rel]=dict(size=st.st_size,mtime=st.st_mtime_ns,hash=h.digest(path))
        except OSError:continue
    return snap

def _session_view(s):
    proc=s.get('proc')
    if proc is not None and s['running']:
        code=proc.poll()
        if code is not None:
            s['running']=False;s['exitCode']=code
    return {k:s[k] for k in ('id','mod','modName','profile','launcher','modsDir','started','running','exitCode','pid')}

def installer_status(h=None):
    return [_session_view(s) for s in _installer_sessions.values()]

def run_installer(h,args):
    """Launch a retained EXE installer, optionally snapshotting a launcher's mods folder for diff tracking."""
    root,data=package(h,args['mod'])
    if data.get('kind')!='installer':raise ValueError('This mod is not an EXE installer.')
    exe_name=safe_exe_name(data.get('installer') or (data.get('files') or ['installer.exe'])[0])
    exe_path=(root/'installer'/exe_name).resolve()
    if not exe_path.is_file() or not exe_path.is_relative_to((root/'installer').resolve()):
        raise ValueError('Installer executable is missing from the hub.')
    pid_profile=(args.get('profile') or '').strip()
    profile=None;mods_dir=None;before=None
    if pid_profile:
        profile=next((p for p in h.state['profiles'] if p['id']==pid_profile),None)
        if not profile:raise ValueError('Launcher not found.')
        if profile.get('mods'):
            mods_dir=h.directory(profile['mods'],create=True)
            before=_snapshot_mods(h,mods_dir)
    cmd=[str(exe_path)]
    raw_args=str(args.get('args') or '').strip()
    if raw_args:
        launcher_dir=str(Path(profile['exe']).parent) if profile and profile.get('exe') else ''
        expanded=raw_args.replace('{mods}',str(mods_dir or '')).replace('{launcher}',launcher_dir)
        cmd.extend(a[1:-1] if len(a)>=2 and a[0]==a[-1] and a[0] in ('"',"'") else a for a in shlex.split(expanded,posix=False))
    proc=subprocess.Popen(cmd,cwd=str(exe_path.parent))
    data['pendingRun']=False;save(root,data)
    sid=uuid.uuid4().hex
    session=dict(id=sid,mod=data['id'],modName=data['name'],profile=profile['id'] if profile else '',
                 launcher=profile['name'] if profile else '',modsDir=str(mods_dir) if mods_dir else '',
                 started=time.time(),before=before,proc=proc,pid=proc.pid,running=True,exitCode=None)
    _installer_sessions[sid]=session
    h.event('Launched installer '+data['name']+(' for '+profile['name'] if profile else ''))
    return _session_view(session)

def finish_installer(h,args):
    """Diff the target launcher's mods folder after an EXE installer run and update tracked files."""
    sid=args.get('session') or ''
    session=_installer_sessions.pop(sid,None)
    if not session:raise ValueError('Installer tracking session not found.')
    if args.get('discard') or not session.get('profile') or not session.get('modsDir'):
        return dict(discarded=True,added=0,modified=0,removed=0,total=0,launcher=session.get('launcher',''))
    root,data=package(h,session['mod'])
    profile=next((p for p in h.state['profiles'] if p['id']==session['profile']),None)
    if not profile:raise ValueError('Launcher no longer exists.')
    mods_dir=h.directory(session['modsDir'])
    before=session.get('before') or {}
    after=_snapshot_mods(h,mods_dir)
    added=[rel for rel in after if rel not in before]
    modified=[rel for rel in after if rel in before and after[rel]['hash']!=before[rel]['hash']]
    removed=[rel for rel in before if rel not in after]
    ins=next((i for i in data['installations'] if i['profile']==profile['id']),None)
    tracked={r['relative']:r for r in ins['files']} if ins else {}
    for rel in list(tracked):
        if rel in removed or rel not in after:tracked.pop(rel,None)
    for rel in [*added,*modified]:
        tracked[rel]=dict(target=str(mods_dir/rel),previous=None,relative=rel,hash=after[rel]['hash'])
    records=sorted(tracked.values(),key=lambda r:r['relative'].lower())
    if records:
        stamp=h.time.strftime('%Y-%m-%d %H:%M:%S')
        if ins:
            ins.update(launcher=profile['name'],files=records,managedBy='installer',updated=stamp)
        else:
            data['installations'].append(dict(id=uuid.uuid4().hex,profile=profile['id'],launcher=profile['name'],files=records,mode='mods',prefix='',managedBy='installer',updated=stamp))
        exclude_managed(h,profile,records)
    elif ins:
        data['installations'].remove(ins)
    data['pendingRun']=False;save(root,data)
    summary=f'+{len(added)} added, {len(modified)} updated, {len(removed)} removed'
    h.event('Scanned '+data['name']+' in '+profile['name']+' ('+summary+')')
    return dict(discarded=False,added=len(added),modified=len(modified),removed=len(removed),total=len(records),launcher=profile['name'])

def delete(h,pid):
    root,data=package(h,pid)
    if data['installations']:raise ValueError('Remove this mod from its launchers before deleting the hub copy.')
    if root.parent.resolve()!=library(h).resolve():raise ValueError('Invalid package location.')
    shutil.rmtree(root);h.event('Deleted hub mod: '+data['name'])

class Links(HTMLParser):
    def __init__(self):super().__init__();self.links=[];self.current=None
    def handle_starttag(self,tag,attrs):
        if tag=='a':self.current=[dict(attrs).get('href',''),'']
    def handle_data(self,data):
        if self.current:self.current[1]+=data
    def handle_endtag(self,tag):
        if tag=='a' and self.current:self.links.append(self.current);self.current=None

def url_ok(url):
    parsed=urllib.parse.urlsplit(url);host=(parsed.hostname or '').lower()
    allowed=['gta6-mods.fr','github.com','api.github.com','objects.githubusercontent.com','release-assets.githubusercontent.com','codeload.github.com','git.gtahub.st','gtahub.st','lucia.st']
    if parsed.scheme!='https' or host not in allowed or parsed.username or parsed.password or parsed.port not in (None,443):
        detail=f"{parsed.scheme or 'unknown'}://{host or 'unknown'}"+(f":{parsed.port}" if parsed.port else '')
        raise ValueError(f'Download host unsupported ({detail}). Open the source page and import its ZIP instead.')
    for info in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM):
        if not ipaddress.ip_address(info[4][0]).is_global:raise ValueError('Local network addresses are blocked.')

class Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        url_ok(newurl)
        new_req=super().redirect_request(req,fp,code,msg,headers,newurl)
        if new_req is not None:
            host=(urllib.parse.urlsplit(newurl).hostname or '').lower()
            if host not in _GH_TOKEN_HOSTS:
                for k in list(new_req.headers.keys()):
                    if k.lower()=='authorization':del new_req.headers[k]
                for k in list(new_req.unredirected_hdrs.keys()):
                    if k.lower()=='authorization':del new_req.unredirected_hdrs[k]
        return new_req

def fetch(url,limit=3*1024*1024,data=None):
    url_ok(url)
    op=urllib.request.build_opener(Redirects())
    hdrs={'User-Agent':'Vicehub/2.4 (local mod library)'}
    hdrs.update(github_auth_headers(url))
    with op.open(urllib.request.Request(url,data=data,headers=hdrs),timeout=20) as r:
        raw=r.read(limit+1)
        if len(raw)>limit:raise ValueError('Download exceeds size limit.')
        return raw

def take_site_zip(data,stage,folder):
    if not isinstance(stage,str) or not re.fullmatch('[0-9a-f]{32}',stage):
        raise ValueError('Invalid download identifier.')
    root=data/'staging'/('site-'+stage)
    archive=root/'package.zip'
    if root.resolve()!=root.absolute() or archive.is_symlink():
        raise ValueError('Invalid staging location.')
    try:
        if archive.stat().st_size>MAX_ZIP or not zipfile.is_zipfile(archive):
            raise ValueError('The site did not return a supported ZIP.')
        dest=folder/(uuid.uuid4().hex+'.download.partial')
        archive.rename(dest)
        return dest
    finally:
        archive.unlink(missing_ok=True)
        try:root.rmdir()
        except OSError:pass

def site_download(url,folder,limit):
    """Let GTA6-Mods prepare its download in an isolated WebView2 session."""
    helper=Path(__file__).resolve().with_name('SiteDownload.exe')
    if not helper.is_file():
        raise ValueError('Rebuild ViceHub Desktop to enable GTA6-Mods downloads.')
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        stage=Path(tmp).resolve()
        result=subprocess.run([str(helper),url,str(stage),str(limit)])
        if result.returncode:
            raise ValueError({1:'Download cancelled.',2:'GTA6-Mods did not start the download in time.',
                3:'Unsupported download host or size.',4:'Download interrupted.',5:'WebView2 could not start.'
                }.get(result.returncode,'GTA6-Mods download failed.'))
        archive=stage/'package.zip'
        if archive.stat().st_size>limit or not zipfile.is_zipfile(archive):
            raise ValueError('GTA6-Mods did not return a supported ZIP archive.')
        dest=stage.parent/(uuid.uuid4().hex+'.download.partial')
        archive.rename(dest)
        return dest

def download(url,folder,limit=MAX_ZIP,zip_only=True,allow_exe=False):
    """Stream a download to a temporary file in folder. Caller deletes it."""
    url_ok(url)
    parts=urllib.parse.urlsplit(url)
    if parts.hostname=='gta6-mods.fr' and re.search(r'/(?:telechargement|download)/[0-9]+/?$',parts.path):
        return site_download(url,folder,limit)
    op=urllib.request.build_opener(Redirects())
    fd,name=tempfile.mkstemp(suffix='.download.partial',dir=folder);path=Path(name)
    hdrs={'User-Agent':'Vicehub/2.4 (local mod library)'}
    hdrs.update(github_auth_headers(url))
    try:
        with os.fdopen(fd,'wb') as out,op.open(urllib.request.Request(url,headers=hdrs),timeout=60) as r:
            total=int(r.headers.get('Content-Length') or 0)
            if total>limit:raise ValueError('This download is over the 16 GB limit.')
            done=0
            for chunk in iter(lambda:r.read(1024*1024),b''):
                done+=len(chunk)
                if done>limit:raise ValueError('This download is over the 16 GB limit.')
                out.write(chunk)
        if zip_only and not zipfile.is_zipfile(path) and not (allow_exe and is_pe_exe(path)):
            raise ValueError('The download is not a ZIP or EXE file. Open the mod page in your browser, download it there, then use Import ZIP / EXE (7z/RAR files need extracting and re-zipping first).')
        return path
    except Exception:
        path.unlink(missing_ok=True);raise

def browse(query='',url=''):
    error='';items=[]
    try:
        target=url or (SITE+'?s='+urllib.parse.quote(query) if query else SITE+'mods/')
        return site_browser.load_page(fetch,target,'catalogue')
    except Exception as e:error='Live website unavailable: '+str(e)+'. Showing saved source links.'
    if not items:items=[dict(name=n,url=urllib.parse.urljoin(SITE,path)) for n,path in SEED if not query or query.lower() in n.lower()]
    return dict(items=items[:80],message=error,categories=[],pages=[],url=url or SITE+'mods/')

def mod_detail(url):return site_browser.load_page(fetch,url,'detail')

_comments={}
def comments(url,force=False):
    """A mod page's comments. The site loads them on demand (admin-ajax gta6_df_render), so read the
    comments tab's fragment ids from the page, ask for that fragment, and parse the comment cards."""
    url=site_browser.site_url(url);old=_comments.get(url)
    if old and not force and time.time()-old[0]<180:return old[1]
    T=site_browser.Tree;first=site_browser.first;text=site_browser.text
    page=T(fetch(url).decode('utf-8-sig',errors='replace')).root
    panel=first(page,lambda n:n.attrs.get('role')=='tabpanel' and n.attrs.get('data-gta6-document') and 'comment' in (n.attrs.get('aria-labelledby','')+n.attrs.get('data-gta6-click','')).lower().replace('commentaires','comments'))
    count=first(page,lambda n:n.attrs.get('data-gta6-stat')=='comments')
    total=int(re.sub(r'\D','',count.attrs.get('data-gta6-raw-value') or text(count)) or 0) if count else None
    if not panel:return dict(comments=[],total=total,message='This mod page has no comments section.')
    form=urllib.parse.urlencode(dict(action='gta6_df_render',document_id=panel.attrs['data-gta6-document'],element_id=panel.attrs.get('data-gta6-element') or panel.attrs.get('data-id',''),
                                     context_id=panel.attrs.get('data-gta6-context','0'),context_url=url)).encode()
    reply=json.loads(fetch('https://gta6-mods.fr/wp-admin/admin-ajax.php',4*1024*1024,form).decode('utf-8',errors='replace'))
    if not reply.get('success') or not (reply.get('data') or {}).get('html'):raise ValueError('The website did not return its comments.')
    out=[]
    for item in T(reply['data']['html']).root.nodes():
        if not item.has('mod-comment-item'):continue
        author=first(item,lambda n:n.has('mod-comment-author'));link=first(author,lambda n:n.tag=='a') if author else None
        when=first(item,lambda n:n.tag=='time');likes=first(item,lambda n:n.has('jet-engine-data-post-count'))
        avatar=first(item,lambda n:n.tag=='img');stars=first(item,lambda n:n.has('e-rating-wrapper'));body=[];reply_to=''
        for w in item.nodes():
            if not w.has('elementor-widget-jet-listing-dynamic-field') or w.has('mod-comment-id') or w.has('mod-comment-user-id'):continue
            t=text(first(w,lambda n:n.has('jet-listing-dynamic-field__content')))
            if not t:continue
            if t.startswith('Reply to @'):reply_to=t[len('Reply to @'):]
            else:body.append(t)
        if not body:continue
        out.append(dict(author=text(author),profile=site_browser.https(link.attrs.get('href','')) if link else '',avatar=site_browser.image(avatar),
                        date=when.attrs.get('datetime','') if when else '',ago=text(when),text='\n\n'.join(body),replyTo=reply_to,likes=text(likes) or '0',rating=stars.attrs.get('content','') if stars else ''))
    data=dict(comments=out,total=total if total is not None else len(out),message='')
    _comments[url]=(time.time(),data);return data

def downloads(url):
    if urllib.parse.urlsplit(url).hostname!='gta6-mods.fr':raise ValueError('Choose a GTA6-Mods source page.')
    parser=Links();parser.feed(fetch(url).decode('utf-8',errors='replace'))
    found=[]
    for href,title in parser.links:
        link=urllib.parse.urljoin(url,href)
        if '.zip' in link.lower() or '/download' in link.lower():found.append(dict(url=link,name=' '.join(title.split()) or link.split('/')[-1]))
    return dict(downloads=found[:30])

def action(h,name,args):
    if name in ('mod-switch-framework','mod-fix-conflict','mod-remove'):
        if hasattr(h,'save_manager') and h.save_manager.running_game().get('running'):
            raise ValueError('Close the game before changing mods.')
        p=next((x for x in h.state['profiles'] if x['id']==args.get('profile')),None)
        if not p: raise ValueError('Launcher not found.')
        if not args.get('untrackOnly'): validate_launcher(h,p)
        with reversible_switch(h):
            if name=='mod-remove': return remove(h,args)
            if name=='mod-fix-conflict': return fix_framework_conflict(h,args['profile'])
            return switch_framework(h,args['profile'],args['target'])
    if name=='mod-adopt':adopt(h,args)
    elif name=='mod-install':
        import mod_profiles
        mod_profiles.install_single(h,args)
    elif name=='mod-delete':delete(h,args['mod'])
    elif name=='mod-set-compat':set_compatibility(h,args)
    elif name=='mod-download':
        url=args['url'];path=download(url,library(h),allow_exe=True)
        try:import_package(h,path,args.get('name','Downloaded mod'),Path(urllib.parse.urlsplit(url).path).name,args.get('source',url))
        finally:path.unlink(missing_ok=True)
    elif name=='mod-share-folder':
        out,names=share_folder(h);pick=names.get(args.get('mod') or '')
        if pick:subprocess.Popen(['explorer','/select,',str(out/pick)])
        else:os.startfile(str(out))
    else:raise ValueError('Unknown mod action.')

def _package_share_source(h,m):
    root=library(h)/m['id']
    if m.get('kind')=='installer':
        exe=root/'installer'/safe_exe_name(m.get('installer') or (m.get('files') or ['installer.exe'])[0])
        return (exe,'.exe') if exe.is_file() else (None,'')
    arc=root/'archive.zip'
    return (arc,'.zip') if arc.is_file() else (None,'')

def share_folder(h):
    """Vicehub\\Mods to share: every retained mod ZIP/EXE under its mod name, ready to send.
    Files are hard links to the hub's own copies (no extra disk space); only files the hub made are ever removed."""
    out=h.DATA.parent/'Mods to share';out.mkdir(exist_ok=True)
    manifest=out/'.vicehub-share.json'
    try:made=json.loads(manifest.read_text(encoding='utf-8'))
    except (OSError,ValueError):made={}
    taken={p.name.lower() for p in out.iterdir() if p.name not in made}
    wanted={};sources={}
    for m in sorted(listing(h),key=lambda m:m.get('created','')):
        src,ext=_package_share_source(h,m)
        if not src:continue
        base=re.sub(r'[<>:"/\\|?*\x00-\x1f]','',m['name']).strip().rstrip('. ')[:100] or 'Mod'
        name,n=base+ext,2
        while name.lower() in taken:name,n=f'{base} ({n}){ext}',n+1
        taken.add(name.lower());wanted[name]=m['id'];sources[name]=src
    bench={}
    for p in getattr(h,'state',{}).get('profiles',[]):
        files=sorted(Path(p['mods']).glob('Kerosene/benchmark_*.ini')) if p.get('mods') else []
        if not files:continue
        base='Kerosene benchmark presets - '+(re.sub(r'[<>:"/\\|?*\x00-\x1f]','',p['name']).strip().rstrip('. ')[:80] or 'launcher')
        name,n=base+'.zip',2
        while name.lower() in taken:name,n=f'{base} ({n}).zip',n+1
        taken.add(name.lower());wanted[name]='bench:'+p['id'];bench[name]=files
    for name,pid in made.items():
        if wanted.get(name)!=pid:
            try:(out/name).unlink(missing_ok=True)
            except OSError:pass
    for name,files in bench.items():
        temp=out/(name+'.partial')
        with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as z:
            for f in files:z.write(f,'mods/Kerosene/'+f.name)
        temp.replace(out/name)
    for name,pid in wanted.items():
        if name in bench:continue
        src,dest=sources[name],out/name
        if made.get(name)==pid and dest.is_file() and (dest.stat().st_size,int(dest.stat().st_mtime))==(src.stat().st_size,int(src.stat().st_mtime)):continue
        dest.unlink(missing_ok=True)
        try:os.link(src,dest)
        except OSError:shutil.copy2(src,dest)
    # Windows denies opening an existing hidden file in write mode.
    # Replace it atomically so an interrupted write also preserves the old index.
    pending=out/f'.vicehub-{uuid.uuid4().hex}.tmp'
    try:
        with pending.open('x',encoding='utf-8') as tmp:
            json.dump(wanted,tmp,indent=1)
        pending.replace(manifest)
    finally:
        pending.unlink(missing_ok=True)
    if os.name=='nt':
        try:import ctypes;ctypes.windll.kernel32.SetFileAttributesW(str(manifest),2)
        except Exception:pass
    return out,{pid:name for name,pid in wanted.items()}
