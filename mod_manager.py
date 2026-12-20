"""Retained ZIP packages, file ownership, reversible installs and website discovery."""
import io, json, os, re, shutil, subprocess, socket, ipaddress, tempfile, time, urllib.request, urllib.parse, uuid, zipfile
MAX_ZIP=16*1024**3          # largest mod archive the hub accepts (16 GB)
MAX_UNPACKED=64*1024**3     # largest unpacked size (64 GB)
MAX_FILES=200000
from pathlib import Path
from html.parser import HTMLParser
import site_browser

SITE='https://gta6-mods.fr/en/'
SEED=[('Kerosene mod menu','kerosene/'),('VICE Menu','vice-menu/'),('Crimson Katana (Replace Weapon)','crimson-katana-weapon-mod/'),('Homestead','homestead-buy-and-customise-properties/'),('Heavy Weight','../heavy-weight/')]

def library(h):
    root=h.DATA/'packages';root.mkdir(exist_ok=True);return root

def package(h,pid):
    if not re.fullmatch('[a-f0-9]{32}',pid):raise ValueError('Invalid mod ID.')
    root=library(h)/pid
    if not (root/'package.json').is_file():raise ValueError('Mod package not found.')
    return root,json.loads((root/'package.json').read_text(encoding='utf-8'))

def listing(h):
    return [json.loads(f.read_text(encoding='utf-8')) for f in library(h).glob('*/package.json')]

def discovered(h):
    owned={str(Path(f['target']).resolve()).casefold() for item in listing(h) for ins in item['installations'] for f in ins['files']}
    result=[]
    for p in h.state['profiles']:
        if not p.get('mods') or not Path(p['mods']).is_dir():continue
        root=Path(p['mods'])
        for asi in root.glob('*.asi'):
            if asi.is_symlink() or str(asi.resolve()).casefold() in owned:continue
            result.append(dict(profile=p['id'],launcher=p['name'],name=asi.stem,file=asi.name))
    return result

def adopt(h,args):
    p=next(p for p in h.state['profiles'] if p['id']==args['profile'])
    name=safe_name(args['file'])
    if '/' in name or not name.lower().endswith('.asi'):raise ValueError('Choose a discovered ASI mod.')
    root=h.directory(p['mods']);asi=root/name
    if not asi.is_file() or asi.is_symlink():raise ValueError('Mod no longer exists.')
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
    source=SITE+'kerosene/' if asi.stem.lower()=='kerosene' else ''
    data=import_zip(h,raw.getvalue(),asi.stem+' · '+p['name'],source)
    package_root,_=package(h,data['id'])
    records=[dict(target=str(f),previous=None,relative=rel,hash=h.digest(f)) for rel,f in entries.items()]
    data['adopted']=True;data['installations']=[dict(id=uuid.uuid4().hex,profile=p['id'],launcher=p['name'],files=records)]
    save(package_root,data);exclude_managed(h,p,records)
    h.event('Tracked existing '+asi.stem+' in '+p['name']+'; retained package captured')

def safe_name(raw):
    name=raw.replace('\\','/')
    if name.startswith('/') or any(part in ('..','') for part in name.split('/')) or ':' in name or any(part.endswith(('.', ' ')) for part in name.split('/')):
        raise ValueError('Unsafe archive path: '+raw)
    if any(re.match(r'^(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\.|$)',part,re.I) for part in name.split('/')):raise ValueError('Reserved Windows path in ZIP.')
    return name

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

def save(root,data):
    temp=root/'package.json.tmp';temp.write_text(json.dumps(data,indent=2),encoding='utf-8');temp.replace(root/'package.json')

def exclude_managed(h,profile,entries):
    excluded=set(profile.get('syncExcluded',[]))
    for rec in entries:
        if profile.get('mods') and Path(rec['target']).is_relative_to(Path(profile['mods'])):
            excluded.add(Path(rec['target']).relative_to(Path(profile['mods'])).as_posix())
    profile['syncExcluded']=sorted(excluded)
    h.state['conflicts']=[c for c in h.state['conflicts'] if not(c['profile']==profile['id'] and c['file'] in excluded)]

def plan(h,pid,profile,mode='mods',prefix='',files=None,replacing=None):
    """files and replacing are for updates: the new version's file list and the installation it takes over."""
    root,data=package(h,pid)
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
        profile=next(p for p in h.state['profiles'] if p['id']==args['profile'])
        exclude_managed(h,profile,ins['files'])
        h.event('Removed '+data['name']+' from '+ins['launcher']+'; hub copy retained')
    except Exception:
        for path,old in reversed(completed):
            if old.exists():h.backup_copy(old,path)
            else:path.unlink(missing_ok=True)
        raise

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

def download(url,folder,limit=MAX_ZIP,zip_only=True):
    """Stream a download to a temporary file in folder (no size held in memory). Caller deletes it."""
    url_ok(url)
    op=urllib.request.build_opener(Redirects())
    fd,name=tempfile.mkstemp(suffix='.zip.partial',dir=folder);path=Path(name)
    try:
        with os.fdopen(fd,'wb') as out,op.open(urllib.request.Request(url,headers={'User-Agent':'Vicehub/2.0 (local mod library)'}),timeout=60) as r:
            total=int(r.headers.get('Content-Length') or 0)
            if total>limit:raise ValueError('This download is over the 16 GB limit.')
            done=0
            for chunk in iter(lambda:r.read(1024*1024),b''):
                done+=len(chunk)
                if done>limit:raise ValueError('This download is over the 16 GB limit.')
                out.write(chunk)
        if zip_only and not zipfile.is_zipfile(path):raise ValueError('The download is not a ZIP file. Open the mod page in your browser, download it there, then use Import ZIP (7z/RAR files need extracting and re-zipping first).')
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
        url=args['url'];path=download(url,library(h))
        try:import_zip(h,path,args.get('name','Downloaded mod'),args.get('source',url))
        finally:path.unlink(missing_ok=True)
    elif name=='mod-share-folder':
        out,names=share_folder(h);pick=names.get(args.get('mod') or '')
        if pick:subprocess.Popen(['explorer','/select,',str(out/pick)])
        else:os.startfile(str(out))
    else:raise ValueError('Unknown mod action.')

def share_folder(h):
    """Vicehub\\Mods to share: every retained mod ZIP under its mod name, ready to send.
    Files are hard links to the hub's own copies (no extra disk space); only files the hub made are ever removed."""
    out=h.DATA.parent/'Mods to share';out.mkdir(exist_ok=True)
    manifest=out/'.vicehub-share.json'
    try:made=json.loads(manifest.read_text(encoding='utf-8'))
    except (OSError,ValueError):made={}
    taken={p.name.lower() for p in out.iterdir() if p.name not in made}
    wanted={}
    for m in sorted(listing(h),key=lambda m:m.get('created','')):
        if not (library(h)/m['id']/'archive.zip').is_file():continue
        base=re.sub(r'[<>:"/\\|?*\x00-\x1f]','',m['name']).strip().rstrip('. ')[:100] or 'Mod'
        name,n=base+'.zip',2
        while name.lower() in taken:name,n=f'{base} ({n}).zip',n+1
        taken.add(name.lower());wanted[name]=m['id']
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
        src,dest=library(h)/pid/'archive.zip',out/name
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
