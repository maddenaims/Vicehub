"""Retained ZIP/EXE packages, file ownership, reversible installs and website discovery."""
import hashlib, io, json, os, re, shlex, shutil, subprocess, socket, ipaddress, tempfile, time, urllib.request, urllib.parse, uuid, zipfile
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
    return [json.loads(f.read_text(encoding='utf-8')) for f in library(h).glob('*/package.json')]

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
        data=dict(id=pid,name=(name.strip() or 'Imported mod')[:150],source=source,created=h.time.strftime('%Y-%m-%d %H:%M:%S'),**unpack(raw,root),installations=[])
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
        data=dict(id=pid,kind='installer',installer=exe_name,name=(name.strip() or Path(exe_name).stem or 'Installer mod')[:150],
                  source=source,created=h.time.strftime('%Y-%m-%d %H:%M:%S'),files=[exe_name],bytes=size,
                  sha256=_sha256_of(dest),installations=[],pendingRun=False)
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
    temp=root/'package.json.tmp';temp.write_text(json.dumps(data,indent=2),encoding='utf-8');temp.replace(root/'package.json')

def exclude_managed(h,profile,entries):
    excluded=set(profile.get('syncExcluded',[]))
    for rec in entries:
        if profile.get('mods') and Path(rec['target']).is_relative_to(Path(profile['mods'])):
            excluded.add(Path(rec['target']).relative_to(Path(profile['mods'])).as_posix())
    profile['syncExcluded']=sorted(excluded)
    if 'conflicts' in h.state:
        h.state['conflicts']=[c for c in h.state['conflicts'] if not(c['profile']==profile['id'] and c['file'] in excluded)]

def plan(h,pid,profile,mode='mods',prefix='',files=None,replacing=None):
    """files and replacing are for updates: the new version's file list and the installation it takes over."""
    root,data=package(h,pid)
    if data.get('kind')=='installer':raise ValueError('This mod is an EXE installer. Use Run installer instead.')
    p=next(p for p in h.state['profiles'] if p['id']==profile)
    if mode not in ('mods','root'):raise ValueError('Choose a destination.')
    target=h.directory(p['mods']) if mode=='mods' else h.directory(str(Path(p['exe']).parent))
    prefix=prefix.replace('\\','/').strip('/')
    if prefix:safe_name(prefix)
    result=[];seen=set()
    owned={str(Path(f['target']).resolve()).casefold() for item in listing(h) for ins in item['installations'] if ins['id']!=replacing for f in ins['files']}
    for rel in data['files'] if files is None else files:
        if prefix and not rel.startswith(prefix+'/'):continue
        mapped=rel[len(prefix)+1:] if prefix else rel
        path=target/mapped
        resolved=path.resolve()
        if not resolved.is_relative_to(target) or any(x.is_symlink() or x.is_junction() for x in [path,*path.parents]):raise ValueError('Linked destination paths are unsupported.')
        key=str(resolved).casefold()
        if key in seen:raise ValueError('Duplicate destination path.')
        seen.add(key)
        if key in owned:raise ValueError('Another hub-managed mod already owns '+mapped+'. Remove it first.')
        if path.exists() and not path.is_file():raise ValueError('A directory occupies '+mapped)
        # Block replacing the launcher's executable or the hub itself.
        if resolved==Path(p['exe']).resolve() or resolved.is_relative_to(h.HOME):raise ValueError('A package cannot replace a launcher or hub file.')
        result.append(dict(source=rel,target=str(path),exists=path.exists(),relative=mapped))
    if not result:raise ValueError('No files match this ZIP subfolder.')
    return root,data,p,result

def install(h,args):
    root,data,p,entries=plan(h,args['mod'],args['profile'],args.get('mode','mods'),args.get('prefix',''))
    if any(i['profile']==p['id'] for i in data['installations']):raise ValueError('Already installed here. Remove it before reinstalling.')
    iid=uuid.uuid4().hex;recovery=root/'recovery'/iid;recovery.mkdir(parents=True)
    done=[]
    try:
        for i,e in enumerate(entries):
            dest=Path(e['target']);old=recovery/str(i)
            if dest.exists():shutil.copy2(dest,old)
            record=dict(target=str(dest),previous=str(old) if old.exists() else None,relative=e['relative'])
            done.append(record)
            h.backup_copy(root/'content'/e['source'],dest)
            record['hash']=h.digest(dest)
        data['installations'].append(dict(id=iid,profile=p['id'],launcher=p['name'],files=done,mode=args.get('mode','mods'),prefix=args.get('prefix','').replace('\\','/').strip('/')))
        save(root,data);h.event('Installed '+data['name']+' into '+p['name'])
        exclude_managed(h,p,done)
    except Exception:
        for rec in reversed(done):
            dest=Path(rec['target'])
            if rec['previous']:h.backup_copy(Path(rec['previous']),dest)
            else:dest.unlink(missing_ok=True)
        raise

def remove(h,args):
    root,data=package(h,args['mod'])
    ins=next((i for i in data['installations'] if i['profile']==args['profile']),None)
    if not ins:raise ValueError('Not installed in this launcher.')
    if data.get('kind')=='installer' and args.get('untrackOnly'):
        data['installations'].remove(ins);save(root,data)
        h.event('Stopped tracking '+data['name']+' in '+ins['launcher']+'; files left untouched')
        return
    for rec in ins['files']:
        path=Path(rec['target'])
        if any(x.is_symlink() or x.is_junction() for x in [path,*path.parents]):raise ValueError('Destination became a link. Removal stopped.')
        if path.exists() and h.digest(path)!=rec['hash']:raise ValueError('Local edits found in '+rec['relative']+'. Back up or move that file before removing this mod.')
    completed=[]
    rollback=root/'removal-recovery'/uuid.uuid4().hex;rollback.mkdir(parents=True)
    try:
        for i,rec in enumerate(ins['files']):
            path=Path(rec['target']);current=rollback/str(i)
            if path.exists():shutil.copy2(path,current)
            completed.append((path,current))
            if rec['previous']:h.backup_copy(Path(rec['previous']),path)
            else:path.unlink(missing_ok=True)
        data['installations'].remove(ins);save(root,data)
        # Suppress shared files removed in this setup so sync cannot reinstall them.
        profile=next((p for p in h.state['profiles'] if p['id']==args['profile']),None)
        if profile:exclude_managed(h,profile,ins['files'])
        h.event('Removed '+data['name']+' from '+ins['launcher']+'; hub copy retained')
    except Exception:
        for path,old in reversed(completed):
            if old.exists():h.backup_copy(old,path)
            else:path.unlink(missing_ok=True)
        raise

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
    parsed=urllib.parse.urlsplit(url);host=parsed.hostname or ''
    allowed=['gta6-mods.fr','github.com','api.github.com','objects.githubusercontent.com','release-assets.githubusercontent.com','codeload.github.com']
    if parsed.scheme!='https' or host not in allowed or parsed.username or parsed.password or parsed.port not in (None,443):raise ValueError('Download host unsupported. Open the source page and import its ZIP instead.')
    for info in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM):
        if not ipaddress.ip_address(info[4][0]).is_global:raise ValueError('Local network addresses are blocked.')

class Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        url_ok(newurl);return super().redirect_request(req,fp,code,msg,headers,newurl)

def fetch(url,limit=3*1024*1024,data=None):
    url_ok(url)
    op=urllib.request.build_opener(Redirects())
    with op.open(urllib.request.Request(url,data=data,headers={'User-Agent':'Vicehub/2.0 (local mod library)'}),timeout=20) as r:
        raw=r.read(limit+1)
        if len(raw)>limit:raise ValueError('Download exceeds size limit.')
        return raw

def download(url,folder,limit=MAX_ZIP,zip_only=True,allow_exe=False):
    """Stream a download to a temporary file in folder (no size held in memory). Caller deletes it."""
    url_ok(url)
    op=urllib.request.build_opener(Redirects())
    fd,name=tempfile.mkstemp(suffix='.download.partial',dir=folder);path=Path(name)
    try:
        with os.fdopen(fd,'wb') as out,op.open(urllib.request.Request(url,headers={'User-Agent':'Vicehub/2.0 (local mod library)'}),timeout=60) as r:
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
    if name=='mod-adopt':adopt(h,args)
    elif name=='mod-install':install(h,args)
    elif name=='mod-remove':remove(h,args)
    elif name=='mod-delete':delete(h,args['mod'])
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
