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
        items.append(dict(name=title,url=href,image=image(first(node,lambda n:n.tag=='img')),version=text(first(node,lambda n:n.has('mod-version'))),author=text(author),stats=stats))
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
        if 'gta6_external_download=' in href or re.search(r'\.zip(?:[?#]|$)',href,re.I) or '/download/' in href or '/telechargement/' in href:
            links.append(dict(name=label or 'Download',url=href,external='gta6_external_download=' in href,page='/telechargement/' in href or '/download/' in href));seen.add(href)
    author=first(root,lambda n:n.tag=='a' and '/en/profile/' in n.attrs.get('href','') and n.text())
    date=first(root,lambda n:n.tag=='time' and n.attrs.get('datetime'))
    stats={n.attrs['data-gta6-stat']:n.text() for n in nodes if n.attrs.get('data-gta6-stat') and n.text()}
    return dict(name=title,url=url,author=text(author),published=date.attrs.get('datetime','') if date else '',images=images[:24],tabs=tabs,downloads=links,stats=stats)

CACHE=Path(__file__).resolve().parent/'data/site-cache'
def cached_key(url):
    import hashlib
    return CACHE/(hashlib.sha256(url.encode()).hexdigest()+'.json')
def remember(url,data):
    CACHE.mkdir(parents=True,exist_ok=True);cached_key(url).write_text(json.dumps(dict(saved=time.time(),data=data)),encoding='utf-8')
def load_page(fetch,url,kind,force=False):
    url=site_url(url);file=cached_key(url)
    old=json.loads(file.read_text(encoding='utf-8')) if file.exists() else None
    if old and not force and time.time()-old['saved']<300:return old['data']
    try:
        raw=fetch(url).decode('utf-8-sig',errors='replace');data=(catalogue if kind=='catalogue' else detail)(raw,url)
        if kind=='catalogue' and not data['items']:raise ValueError('The site returned no mod cards.')
        if kind=='detail' and not data['tabs']:raise ValueError('The site returned no mod details.')
        remember(url,data);return data
    except Exception as e:
        if old:return dict(old['data'],message='Showing saved page; live refresh failed: '+str(e))
        raise
