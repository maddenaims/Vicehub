"""File-backed settings and versioned, multi-launcher presets."""
import json, re, uuid, tomllib, configparser, io
import difflib
from pathlib import Path
from xml.etree import ElementTree

def catalog(h):
    result=[]
    for p in h.state['profiles']:
        for raw in p.get('settingsFiles',[]):
            f=Path(raw)
            if not f.is_file(): continue
            result.append(dict(id=h.hashlib.sha256(str(f).lower().encode()).hexdigest()[:24], profile=p['id'], launcher=p['name'], name=f.name, path=str(f), format=f.suffix.lower()[1:]))
    return result

def selected(h, fid):
    item=next((i for i in catalog(h) if i['id']==fid),None)
    if not item: raise ValueError('Settings file is no longer available.')
    return item,Path(item['path'])

def validate(path, text):
    if len(text.encode('utf-8'))>2*1024*1024: raise ValueError('Settings file is too large.')
    if path.suffix=='.json': json.loads(text)
    elif path.suffix=='.toml': tomllib.loads(text)
    elif path.suffix=='.xml': ElementTree.fromstring(text)
    elif path.suffix=='.ini':
        parser=configparser.ConfigParser(interpolation=None,strict=False,allow_no_value=True)
        parser.read_string('[__hub__]\n'+text)

def write(h, path, text):
    scratch=h.DATA/'staging'/('settings-'+uuid.uuid4().hex)
    scratch.parent.mkdir(exist_ok=True)
    # Preserve the original BOM and newline convention.
    raw=path.read_bytes(); newline='\r\n' if b'\r\n' in raw else '\n'
    text=text.replace('\r\n','\n').replace('\r','\n').replace('\n',newline)
    scratch.write_bytes((b'\xef\xbb\xbf' if raw.startswith(b'\xef\xbb\xbf') else b'')+text.encode('utf-8'))
    try: h.backup_copy(scratch,path)
    finally: scratch.unlink(missing_ok=True)

def read(h, fid):
    item,path=selected(h,fid)
    return dict(**item,content=path.read_text(encoding='utf-8-sig'),revision=h.digest(path))

def presets(h):
    folder=h.DATA/'presets'
    return [dict(id=p.stem,**{k:v for k,v in json.loads(p.read_text(encoding='utf-8')).items() if k!='files'}) for p in folder.glob('*.json')] if folder.exists() else []

def capture(h, name, profile=''):
    name=name.strip()
    if not name: raise ValueError('Give the preset a name.')
    entries=[]
    for item in catalog(h):
        if profile and item['profile']!=profile:continue
        f=Path(item['path'])
        entries.append(dict(file=item['id'],path=str(f),content=f.read_text(encoding='utf-8-sig')))
    if not entries: raise ValueError('No settings files are available for this selection.')
    folder=h.DATA/'presets';folder.mkdir(exist_ok=True)
    pid=uuid.uuid4().hex
    (folder/(pid+'.json')).write_text(json.dumps(dict(name=name,profile=profile,created=h.time.strftime('%Y-%m-%d %H:%M:%S'),count=len(entries),files=entries),indent=2),encoding='utf-8')
    return pid

def apply(h,pid):
    if not re.fullmatch('[a-f0-9]{32}',pid):raise ValueError('Invalid preset.')
    preset=json.loads((h.DATA/'presets'/(pid+'.json')).read_text(encoding='utf-8'))
    pending=[]
    for entry in preset['files']:
        _,path=selected(h,entry['file'])
        if str(path)!=entry['path']:raise ValueError('A settings location changed. Capture a new preset.')
        validate(path,entry['content']);pending.append((path,entry['content'],path.read_text(encoding='utf-8-sig')))
    # Snapshot before applying, and roll back completed writes on failure.
    capture(h,'Before preset · '+preset['name'],preset['profile'])
    done=[]
    try:
        for path,text,old in pending:
            write(h,path,text);done.append((path,old))
    except Exception:
        for path,old in reversed(done):write(h,path,old)
        raise
    h.event('Applied settings preset: '+preset['name'])

def preview(h,pid):
    if not re.fullmatch('[a-f0-9]{32}',pid):raise ValueError('Invalid preset.')
    preset=json.loads((h.DATA/'presets'/(pid+'.json')).read_text(encoding='utf-8'))
    files=[]
    for entry in preset['files']:
        item,path=selected(h,entry['file']);current=path.read_text(encoding='utf-8-sig')
        changed=current!=entry['content']
        files.append(dict(name=item['name'],launcher=item['launcher'],changed=changed,diff=''.join(difflib.unified_diff(current.splitlines(True),entry['content'].splitlines(True),fromfile='Current',tofile='Preset'))[:40000] if changed else ''))
    return dict(id=pid,name=preset['name'],files=files,changed=sum(f['changed'] for f in files))

def action(h,name,args):
    if name=='settings-save':
        _,path=selected(h,args['file'])
        if h.digest(path)!=args['revision']:raise ValueError('This file changed in another launcher. Reload it before saving.')
        validate(path,args['content']);write(h,path,args['content']);h.event('Updated settings: '+str(path))
    elif name=='preset-save':
        capture(h,args['name'],args.get('profile',''));h.event('Captured settings preset: '+args['name'])
    elif name=='preset-apply': apply(h,args['preset'])
    elif name in ('preset-delete','preset-rename'):
        pid=args['preset']
        if not re.fullmatch('[a-f0-9]{32}',pid):raise ValueError('Invalid preset.')
        path=h.DATA/'presets'/(pid+'.json')
        if name=='preset-delete':path.unlink()
        else:
            data=json.loads(path.read_text(encoding='utf-8'));data['name']=args['name'].strip()
            if not data['name']:raise ValueError('Give the preset a name.')
            path.write_text(json.dumps(data,indent=2),encoding='utf-8')
    else: raise ValueError('Unknown settings action.')
