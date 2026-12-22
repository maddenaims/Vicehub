"""Read the site's actual catalogue cards and mod-page tabs, without executing remote code."""
import html, json, re, time
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

BASE='https://gta6-mods.fr/en/'
VOID={'area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'}

class Node:
    def __init__(self,tag='',attrs=None):self.tag=tag;self.attrs=dict(attrs or []);self.children=[]
    def nodes(self):
        yield self
        for c in self.children:
            if isinstance(c,Node):yield from c.nodes()
    def has(self,name):return name in self.attrs.get('class','').split()
    def text(self):return ' '.join(' '.join(c.text() if isinstance(c,Node) else c for c in self.children).split())

class Tree(HTMLParser):
    def __init__(self,raw):super().__init__(convert_charrefs=True);self.root=Node();self.stack=[self.root];self.feed(raw)
    def handle_starttag(self,tag,attrs):
        n=Node(tag,attrs);self.stack[-1].children.append(n)
        if tag not in VOID:self.stack.append(n)
    def handle_startendtag(self,tag,attrs):self.handle_starttag(tag,attrs);self.handle_endtag(tag)
    def handle_endtag(self,tag):
        for i in range(len(self.stack)-1,0,-1):
            if self.stack[i].tag==tag:self.stack=self.stack[:i];break
    def handle_data(self,data):self.stack[-1].children.append(data)

def first(root,predicate):return next((n for n in root.nodes() if predicate(n)),None)
def text(node):return node.text() if node else ''
def https(raw,base=BASE):
    url=urljoin(base,raw.strip().strip('"'))
    return url if urlsplit(url).scheme=='https' else ''
def site_url(raw):
    url=https(raw)
    if urlsplit(url).hostname!='gta6-mods.fr':raise ValueError('Choose a page on gta6-mods.fr.')
    return url
def image(n):
    if not n:return ''
    return https(n.attrs.get('data-src') or n.attrs.get('data-lazy-src') or n.attrs.get('src',''))

def detect_frameworks(raw_text):
    """Detect whether text mentions requiring ViceHook and/or VISE."""
    s = re.sub(r'<[^>]+>', ' ', str(raw_text or ''))
    found = []
    if re.search(r'\bvice[\s_-]*hook\b', s, re.I):
        found.append('vicehook')
    if re.search(r'\bVISE\b', s) or re.search(r'\bvise\s+(?:loader|framework|mod|script|sdk|plugin)\b', s, re.I):
        found.append('vise')
    return found

def catalogue(raw,url=BASE+'mods/'):
    root=Tree(raw).root;items=[];seen=set()
    for node in root.nodes():
        if not node.has('jet-listing-grid__item'):continue
        heading=first(node,lambda n:n.has('mod-title')) or first(node,lambda n:n.tag=='h3')
        title=text(heading);link=first(node,lambda n:n.tag=='a' and '/en/' in n.attrs.get('href','') and '/profile/' not in n.attrs.get('href',''))
        if not title or not link:continue
        href=https(link.attrs['href'],url)
        if not href or href in seen:continue
        seen.add(href)
        author=first(node,lambda n:n.tag=='a' and '/profile/' in n.attrs.get('href',''))
        stats={n.attrs['data-gta6-stat']:n.text() for n in node.nodes() if n.attrs.get('data-gta6-stat')}
        fws=detect_frameworks(title+' '+node.text())
        items.append(dict(name=title,url=href,image=image(first(node,lambda n:n.tag=='img')),version=text(first(node,lambda n:n.has('mod-version'))),author=text(author),stats=stats,frameworks=fws))
    categories=[];pages=[];seen=set()
    for n in root.nodes():
        if n.tag!='a' or not n.attrs.get('href'):continue
        href=https(n.attrs['href'],url);label=n.text()
        if not href or href in seen:continue
        path=urlsplit(href).path
        if '/en/categories/' in path and label:
            categories.append(dict(name=label,url=href));seen.add(href)
        if '/pagenum/' in path and label:pages.append(dict(name=label,url=href));seen.add(href)
    return dict(items=items,categories=categories,pages=pages,url=url,message='')

ALLOWED={'p','div','span','strong','b','em','i','u','ul','ol','li','h2','h3','h4','h5','br','hr','pre','code','blockquote','a','table','thead','tbody','tr','th','td'}
DROP={'script','style','iframe','svg','button','form','input','textarea','select','noscript'}
def clean(node,base):
    if isinstance(node,str):return html.escape(node)
    if node.tag in DROP:return ''
    inner=''.join(clean(c,base) for c in node.children)
    if node.tag not in ALLOWED:return inner
    attrs=''
    if node.tag=='a':
        url=https(node.attrs.get('href',''),base)
        if not url:return inner
        attrs=' href="'+html.escape(url,quote=True)+'" target="_blank" rel="noopener noreferrer"'
    return '<'+node.tag+attrs+'>'+inner+('' if node.tag in VOID else '</'+node.tag+'>')

GH_HOST='github.com'
GH_ORIGIN='https://'+GH_HOST+'/'
GH_URL_RE=re.compile(r'https?://(?:www\.)?(?:github\.com|(?:git\.)?gtahub\.st)/([A-Za-z0-9][A-Za-z0-9-]{0,38})/([A-Za-z0-9._-]{1,100})((?:/[^\s<>"\'\)\]]*)?)',re.I)
GH_SKIP_OWNERS={'topics','orgs','sponsors','features','marketplace','explore','settings','about','pricing','security','login','join','search','issues','pulls','notifications','new','apps','collections','events','enterprise','team','customer-stories','readme'}
GH_DEP_REPOS={'vicehook','vise'}

def _norm(s):return re.sub(r'[^a-z0-9]+','',str(s or '').lower())
def _words(s):return {w for w in re.findall(r'[a-z0-9]+',str(s or '').lower()) if len(w)>=3}

def github_links(tabs,title='',author='',downloads=None):
    """Extract and rank GitHub repository links mentioned in mod tabs/downloads."""
    found={}
    def add_match(match,owner,repo,tail,tab_name):
        if owner.lower() in GH_SKIP_OWNERS:return
        repo=repo.rstrip('.,;:!?')
        if repo.lower().endswith('.git'):repo=repo[:-4]
        if not repo or repo in ('.','..'):return
        tail=(tail or '').rstrip('.,;:!?')
        origin=GH_ORIGIN if urlsplit(match.group()).hostname in ('github.com','www.github.com') else 'https://git.gtahub.st/'
        key=origin+(owner+'/'+repo).lower()
        canonical=owner+'/'+repo
        full=origin+canonical+tail
        rec=found.get(key)
        if not rec:
            rec=dict(repo=canonical,url=origin+canonical,link=full,mentions=0,in_desc=False,in_inst=False,has_release=False)
            found[key]=rec
        rec['mentions']+=1
        tlow=(tab_name or '').lower()
        if 'description' in tlow:rec['in_desc']=True
        if 'installation' in tlow:rec['in_inst']=True
        if '/releases' in tail.lower():
            rec['has_release']=True
            if '/releases/download/' in tail.lower() or '/releases/tag/' in tail.lower() or '/releases' not in rec['link'].lower():
                rec['link']=full
    for tab in (tabs or []):
        raw_html=tab.get('html') or ''
        tname=tab.get('name') or ''
        for m in GH_URL_RE.finditer(raw_html):
            add_match(m,m.group(1),m.group(2),m.group(3),tname)
    for dl in (downloads or []):
        for m in GH_URL_RE.finditer(dl.get('url') or ''):
            add_match(m,m.group(1),m.group(2),m.group(3),'download')
    title_norm=_norm(title);author_norm=_norm(author);title_words=_words(title)
    scored=[]
    for rec in found.values():
        owner,repo=rec['repo'].split('/',1)
        rn=_norm(repo);on=_norm(owner);rw=_words(repo)
        score=min(rec['mentions'],4)*5
        if rec['in_desc']:score+=20
        elif rec['in_inst']:score+=10
        if rec['has_release']:score+=15
        if rn and title_norm and (rn in title_norm or title_norm in rn):score+=50
        elif len(rw & title_words)>=2:score+=40
        elif len(rw & title_words)==1 and any(len(w)>=5 for w in (rw & title_words)):score+=25
        if on and author_norm and (on in author_norm or author_norm in on):score+=30
        if rn in GH_DEP_REPOS and not title_norm.startswith(rn):score-=40
        scored.append((score,rec))
    scored.sort(key=lambda x:x[0],reverse=True)
    return [dict(repo=r['repo'],url=r['url'],link=r['link']) for _,r in scored]

def detail(raw,url):
    root=Tree(raw).root;nodes=list(root.nodes());head=first(root,lambda n:n.tag=='h1')
    title=text(head) or text(first(root,lambda n:n.tag=='title')).replace(' - GTA 6 Mods','')
    tabs=[]
    for panel in nodes:
        if panel.attrs.get('role')!='tabpanel':continue
        labelnode=first(root,lambda n:n.attrs.get('id')==panel.attrs.get('aria-labelledby'))
        label=text(labelnode) or 'Details'
        if not any(word in label.lower() for word in ['description','installation','changelog']):continue
        content=first(panel,lambda n:n.attrs.get('data-cdt-field') in ['description','installation']) or panel
        markup=clean(content,url)
        available=bool(content.text().strip())
        tabs.append(dict(name=label,html=markup if available else '',available=available))
    images=[];gallery=first(root,lambda n:n.has('mods-media-gallery'))
    if gallery:
        for n in gallery.nodes():
            src=image(n) if n.tag=='img' else ''
            if src and src not in images:images.append(src)
    og=first(root,lambda n:n.tag=='meta' and n.attrs.get('property')=='og:image')
    if og and https(og.attrs.get('content','')) not in images:images.insert(0,https(og.attrs.get('content','')))
    links=[];seen=set()
    for n in nodes:
        if n.tag!='a':continue
        href=https(n.attrs.get('href',''),url)
        if not href or href in seen:continue
        label=n.text()
        if 'gta6_external_download=' in href or re.search(r'\.(?:zip|exe)(?:[?#]|$)',href,re.I) or '/download/' in href or '/telechargement/' in href:
            links.append(dict(name=label or 'Download',url=href,external='gta6_external_download=' in href,page='/telechargement/' in href or '/download/' in href,exe=bool(re.search(r'\.exe(?:[?#]|$)',href,re.I))));seen.add(href)
    author=first(root,lambda n:n.tag=='a' and '/en/profile/' in n.attrs.get('href','') and n.text())
    date=first(root,lambda n:n.tag=='time' and n.attrs.get('datetime'))
    version=text(first(root,lambda n:n.has('mod-version')))
    stats={n.attrs['data-gta6-stat']:n.text() for n in nodes if n.attrs.get('data-gta6-stat') and n.text()}
    author_text=text(author)
    gh=github_links(tabs,title=title,author=author_text,downloads=links)
    fws=detect_frameworks(title+' '+' '.join((t.get('name','')+' '+t.get('html','')) for t in tabs))
    return dict(name=title,url=url,author=author_text,published=date.attrs.get('datetime','') if date else '',version=version,images=images[:24],tabs=tabs,downloads=links,stats=stats,github=gh,frameworks=fws)

CACHE=Path(__file__).resolve().parent/'data/site-cache'
def cached_key(url):
    import hashlib
    return CACHE/(hashlib.sha256(url.encode()).hexdigest()+'.json')
def remember(url,data):
    CACHE.mkdir(parents=True,exist_ok=True);cached_key(url).write_text(json.dumps(dict(saved=time.time(),data=data)),encoding='utf-8')
def _ensure_detail_fields(data):
    links=github_links(data.get('tabs',[]),data.get('name',''),data.get('author',''),data.get('downloads',[]))
    data=dict(data,github=links or data.get('github',[]))
    if 'version' not in data:
        data=dict(data,version='')
    if 'frameworks' not in data:
        fws=detect_frameworks((data.get('name','')+' '+' '.join((t.get('name','')+' '+t.get('html','')) for t in (data.get('tabs') or []))))
        data=dict(data,frameworks=fws)
    return data
def load_page(fetch,url,kind,force=False):
    url=site_url(url);file=cached_key(url)
    old=json.loads(file.read_text(encoding='utf-8')) if file.exists() else None
    if old and not force and time.time()-old['saved']<300:
        return _ensure_detail_fields(old['data']) if kind=='detail' else old['data']
    try:
        raw=fetch(url).decode('utf-8-sig',errors='replace');data=(catalogue if kind=='catalogue' else detail)(raw,url)
        if kind=='catalogue' and not data['items']:raise ValueError('The site returned no mod cards.')
        if kind=='detail' and not data['tabs']:raise ValueError('The site returned no mod details.')
        remember(url,data);return data
    except Exception as e:
        if old:
            cached=_ensure_detail_fields(old['data']) if kind=='detail' else old['data']
            return dict(cached,message='Showing saved page; live refresh failed: '+str(e))
        raise
