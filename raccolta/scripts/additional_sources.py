"""Readers for public official product listings; no account or store prices inferred."""
import concurrent.futures, json, re, html, hashlib, datetime, threading
from zoneinfo import ZoneInfo

def clean(s):return html.unescape(html.unescape(str(s)))
def scripts(raw,typ):
 return re.findall(r'<script[^>]*type=["\']'+re.escape(typ)+r'["\'][^>]*>(.*?)</script>',raw,re.S)
def json_products(raw):
 out=[]
 def walk(x):
  if isinstance(x,dict):
   if x.get('@type')=='Product':out.append(x)
   else:
    for v in x.values():walk(v)
  elif isinstance(x,list):
   for v in x:walk(v)
 for block in scripts(raw,'application/ld+json'):
  try:walk(json.loads(block))
  except ValueError:pass
 return out

def collect(get,classify,now,only=None):
 from http_client import explain
 results=[];states={};errors=[];reader_context=threading.local()
 def row(store,name,price,url,image='',old=None,category='Giochi',end=None,start=None,physical=False,offer=False,conditions=''):
  price=float(price)
  if price<=0:return None
  return dict(id=store.lower().replace(' ','-')+'-'+hashlib.sha256(url.encode()).hexdigest()[:14],name=clean(name),category=classify({'title':clean(name)},category),price=price,oldPrice=max(price,float(old or price)),store=store,address='Filiale da selezionare',image=image,sourceUrl=url,sourceType='Catalogo ufficiale · '+('offerta' if offer or old and float(old)>price else 'prezzo di catalogo'),priceScope='Prezzo in punto vendita · zona della fonte' if physical else 'Prezzo online · confermare in negozio',territory='Italia · filiale e disponibilità da verificare',startsAt=start,endsAt=end,checkedAt=now,age='',offer=bool(offer or old and float(old)>price),demo=False,conditions=conditions or 'Prezzo del sito ufficiale. Disponibilità, misure e prezzo in filiale da verificare.')
 def parallel(fn,items):
  chain=getattr(reader_context,"name","Fonte")
  with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
   jobs={pool.submit(fn,x):x for x in items}
   for job in concurrent.futures.as_completed(jobs):
    try:
     v=job.result()
     if v:yield v
    except Exception as e:errors.append(chain+': '+explain(e))
 def tigota():
  base='https://www.tigota.it/cura-persona/bimbi/pannolini';raw=get(base)
  urls=list(dict.fromkeys([base]+['https://www.tigota.it'+x for x in re.findall(r'href=["\'](/cura-persona/bimbi/[^"\'?#]+)',raw)]))[:12]
  def page(url):
   text=raw if url==base else get(url)
   match=re.search(r'<script[^>]*id="__NEXT_DATA__"[^>]*>(.*?)</script>',text,re.S)
   if not match:return []
   data=json.loads(match[1])['props']['pageProps'].get('products',{});out=[]
   for p in data.get('items',[]):
    if p.get('stock_status')!='IN_STOCK':continue
    prices=p['price_range']['minimum_price'];r=row('Tigotà',p['name'],prices['final_price']['value'],'https://www.tigota.it/p/'+p['url_key'],p.get('small_image',{}).get('url',''),prices['regular_price']['value'],'Pannolini e igiene')
    if r:out.append(r)
   return out
  return [p for rows in parallel(page,urls) for p in rows]
 def nuxt(raw):
  m=re.search(r'<script[^>]*id="__NUXT_DATA__"[^>]*>(.*?)</script>',raw,re.S)
  if not m:
   out=[]
   for block in re.findall(r'data-grid-data="([^"]+)"',raw):
    try:out.append(json.loads(html.unescape(block)))
    except ValueError:pass
   return out
  a=json.loads(m[1]);cache={}
  def dec(i):
   if not isinstance(i,int) or i<0:return None
   if i in cache:return cache[i]
   v=a[i]
   if isinstance(v,dict):
    cache[i]={};cache[i].update({k:dec(x) for k,x in v.items()});return cache[i]
   if isinstance(v,list):
    if v and isinstance(v[0],str):return dec(v[1]) if v[0] in ['Reactive','ShallowReactive','Ref','ShallowRef'] else None
    cache[i]=[];cache[i].extend(dec(x) for x in v);return cache[i]
   return v
  return [dec(v['gridBoxData']) for v in a if isinstance(v,dict) and 'gridBoxData' in v]
 def lidl():
  out=[];failures=[]
  for url in ['https://www.lidl.it/c/bambini-e-giocattoli/s10068225']:
   try:page=get(url)
   except Exception as e:failures.append(e);continue
   for p in nuxt(page):
    if not p:continue
    name=p.get('fullTitle') or p.get('title','')
    if not re.search(r'lupilu|bambin|neonat|body|pigiama|joggers|jeggins|leggings|bambola|boxer|felpa|maglia termica|costume.*halloween',name,re.I):continue
    regions=p.get('regionsPrices') or {};region=next(iter(regions.values()),{})
    price=region.get('currentPrice') or {};card=False
    if not price and region.get('currentLidlPlusPrice'):
     price=region['currentLidlPlusPrice'].get('price',{});card=True
    if not isinstance(price,dict) or not price.get('price'):continue
    def date(v):return datetime.datetime.fromisoformat(v.replace('Z','+00:00')).astimezone(ZoneInfo('Europe/Rome')).date().isoformat() if v else None
    r=row('Lidl',name,price['price'],'https://www.lidl.it'+p['canonicalPath'],p.get('image') if isinstance(p.get('image'),str) else '',price.get('oldPrice') or (price.get('discount') or {}).get('deletedPrice'),('Giochi' if re.search(r'bambola|gioco|puzzle',name,re.I) else 'Cameretta' if re.search(r'plaid|cuscino',name,re.I) else 'Abbigliamento'),date(price.get('endDate')),date(price.get('startDate')),physical=True,offer=True,conditions='Prezzo della zona mostrata dal sito ufficiale, non confermato nella filiale scelta. Verifica il volantino della tua filiale.'+(' Richiede Lidl Plus.' if card else ''))
    if r:out.append(r)
  if failures and not out:raise failures[0]
  return out
 def prenatal():
  base='https://www.prenatal.com/categoria-prodotto/igiene/pannolini/'
  raw=get(base)
  urls=list(dict.fromkeys(re.findall(r'https://www\.prenatal\.com/prodotto/[^"\'<>\s]+',raw)))[:70]
  def product(url):
   rawp=get(html.unescape(url));ps=json_products(rawp)
   if not ps:return None
   p=ps[0];o=p.get('offers',{});o=o[0] if isinstance(o,list) else o
   if not o.get('price') or 'OutOfStock' in o.get('availability',''):return None
   old=next((x.get('price') for x in o.get('priceSpecification',[]) if 'ListPrice' in x.get('priceType','')),None)
   image=p.get('image','');image=image[0] if isinstance(image,list) else image
   return row('Prénatal',p['name'],o['price'],url,image,old,'Pannolini e igiene',o.get('priceValidUntil'))
  return list(parallel(product,urls))
 def blukids():
  base='https://www.blukids.com/it/it/bk/c/0-12-mesi/neonato/';raw=get(base)
  urls=list(dict.fromkeys(re.findall(r'(?:https://www\.blukids\.com)?(/it/it/p/[a-zA-Z0-9%-]+-\d+\.html)',raw)))[:65]
  def product(path):
   url='https://www.blukids.com'+path;rawp=get(url);ps=json_products(rawp)
   if not ps:return None
   p=ps[0];o=p.get('offers',{});o=o[0] if isinstance(o,list) else o
   if not o.get('price') or 'OutOfStock' in o.get('availability',''):return None
   old=re.search(r'<del[^>]*content="([\d.]+)"',rawp)
   image=p.get('image','');image=image[0] if isinstance(image,list) else image
   return row('Blukids',p['name'],o['price'],url,image,old[1] if old else None,'Abbigliamento')
  return list(parallel(product,urls))
 def toys():
  raw=get('https://www.toyscenter.it/categoria-prodotto/offerte/');out=[]
  for m in re.finditer(r'<span[^>]*class=["\'][^"\']*gtm4wp_productdata[^>]*>',raw):
   attrs=dict(re.findall(r'data-gtm4wp_product_(\w+)=["\'](.*?)["\']',m[0],re.S))
   if not attrs.get('price') or not attrs.get('url') or attrs.get('stocklevel')=='0':continue
   # Card image belongs to the preceding product container, before this tracking span.
   previous=raw[m.end():];previous=previous[:previous.find('x-data="ProductCard') if 'x-data="ProductCard' in previous else 20000]
   images=re.findall(r'<img[^>]*src=["\']([^"\']+)',previous)
   r=row('Toys Center',attrs['name'],attrs['price'],clean(attrs['url']),clean(images[0]) if images else '',category='Giochi',offer=True)
   if r:
    before=raw[max(0,m.start()-6000):m.start()]
    card=re.findall(r'x-data="ProductCard\(\s*(\{.*?\}),\s*null\s*\)"',before,re.S)
    if card:
     try:
      c=json.loads(html.unescape(card[-1]));old=c.get('previous_price','').split(' ')[0].replace(',','.')
      if old:r['oldPrice']=max(r['price'],float(old))
     except (ValueError,TypeError):pass
    out.append(r)
  return out
 def carrefour():
  raw=get('https://www.carrefour.it/spesa-online/prodotti-prima-infanzia/')
  urls=[]
  for block in scripts(raw,'application/ld+json'):
   try:
    d=json.loads(block)
    if d.get('@type')=='ItemList':urls.extend(x['url'] for x in d.get('itemListElement',[]) if x.get('url','').startswith('https://www.carrefour.it/p/'))
   except ValueError:pass
  def product(url):
   ps=json_products(get(url))
   if not ps:return None
   p=ps[0];o=p.get('offers',{})
   if not o.get('price') or 'OutOfStock' in o.get('availability',''):return None
   image=p.get('image','');image=image[0] if isinstance(image,list) else image
   return row('Carrefour',p['name'],o['price'],url,image,category='Alimentari',conditions='Prezzo pubblicato sul catalogo online nazionale. Selezionando CAP e servizio il prezzo o la disponibilità possono cambiare; non confermato nel negozio scelto.')
  return list(parallel(product,list(dict.fromkeys(urls))[:50]))
 def bimbostore():
  base='https://www.bimbostore.com/volantino-bimbostore-online/';raw=get(base);out=[]
  if 'id="content"' not in raw:raise ValueError('Catalogo non riconosciuto')
  raw=raw[raw.index('id="content"'):]
  for m in re.finditer(r'x-data="ProductCard\(',raw):
   # Published component JSON; do not evaluate page scripts.
   try:c,_=json.JSONDecoder().raw_decode(html.unescape(raw[m.end():]))
   except ValueError:continue
   if not c.get('available_online') or not c.get('is_purchasable'):continue
   tracking=c.get('additional_html','');attrs=dict(re.findall(r'data-gtm4wp_product_(\w+)="(.*?)"',tracking,re.S))
   if not attrs.get('price') or not attrs.get('url'):continue
   name=attrs.get('name','');cattext=attrs.get('cat','').lower();fallback='Pannolini e igiene'
   for key,category in [('abbigliamento','Abbigliamento'),('calzature','Abbigliamento'),('babyfood','Alimentari'),('cameretta','Cameretta'),('passeggini','Passeggini e viaggio'),('viaggio','Passeggini e viaggio'),('pappa','Pappa e accessori'),('giochi','Giochi'),('mamma','Mamma')]:
    if key in cattext:fallback=category;break
   old=c.get('previous_price','');old=re.search(r'(\d[\d.,]*)',old)
   old=float(old[1].replace('.','').replace(',','.')) if old else None
   image=(c.get('images') or [{}])[0]
   image=image.get('src','') if isinstance(image,dict) else ''
   r=row('Bimbostore',name,attrs['price'],clean(attrs['url']),image,old,fallback,conditions='Prezzo e disponibilità letti sul catalogo online ufficiale. Date della promozione e applicazione nel negozio vicino da confermare. Eventuali vantaggi Fidelity esclusi dal prezzo indicato.')
   if r:r['flyerUrl']=base;out.append(r)
  return out
 def caddys():
  base='https://www.caddys.it/infanzia.html';raw=get(base);out=[]
  chunks=re.split(r'data-tracking-product-tile="',raw)[1:]
  for card in chunks:
   encoded=card.split('"',1)[0]
   try:p=json.loads(html.unescape(encoded))[0]
   except (ValueError,IndexError):continue
   if p.get('item_category')!='Infanzia':continue
   if 'add-to-cart' not in card or re.search(r'class="[^"]*add-to-cart[^>]*disabled',card):continue
   link=re.search(r'<a href="(/[^"<>]+/\d+\.html)"',card)
   image=re.search(r'<img[^>]*src="([^"<>]+)"',card,re.S)
   if not link or not p.get('price'):continue
   # Keep a discount only when the card exposes an explicit former price.
   old=re.search(r'class="[^"<>]*strike-through[^"<>]*".{0,600}?content="([\d.]+)"',card,re.S)
   r=row('Caddy’s',p['item_name'],p['price'],'https://www.caddys.it'+link[1],clean(image[1]) if image else '',old[1] if old else None,'Pannolini e igiene')
   if r:r['flyerUrl']='https://www.caddys.it/volantini.html';out.append(r)
  return out
 def maurys():
  base='https://maurysonline.it/prima-infanzia-1145';out=[]
  for page in range(1,6):
   raw=get(base+('?pagenumber='+str(page) if page>1 else ''))
   for card in re.split(r'<div class=["\']?product-item["\']?\s+data-productid=',raw)[1:]:
    title=re.search(r'<h2 class=["\']?product-title["\']?>(.*?)</h2>',card,re.S)
    if not title:continue
    link=re.search(r'href=(?:"([^"<>]+)"|([^ >]+))',title[1])
    price=re.search(r'class="price actual-price(?:-red)?"[^>]*>(.*?)</span>',card,re.S)
    if not link or not price or 'product-box-add-to-cart-button' not in card:continue
    name=clean(re.sub('<[^>]+>','',title[1])).strip()
    if re.search(r'incontinenza|adult[oi]',name,re.I):continue
    def number(v):
     m=re.search(r'(\d[\d.,]*)',clean(re.sub('<[^>]+>','',v)));return float(m[1].replace('.','').replace(',','.')) if m else None
    amount=number(price[1]);old=re.search(r'class="price old-price"[^>]*>(.*?)</span>',card,re.S)
    img=re.search(r'<img[^>]*src=(?:"([^"<>]+)"|([^ >]+))',card)
    path=link[1] or link[2];image=(img[1] or img[2]) if img else ''
    if amount:
     r=row('Maury’s',name,amount,'https://maurysonline.it'+path if path.startswith('/') else path,image,number(old[1]) if old else None,'Pannolini e igiene')
     if r:r['flyerUrl']='https://www.maurys.it/volantino.html';out.append(r)
   if not re.search(r'pagenumber='+str(page+1)+r'\b',raw):break
  return out
 def risparmio():
  base='https://shop.risparmiocasa.com/prodotti/cura-persona-e-bambino/prima-infanzia';out=[]
  for page in range(1,4):
   raw=get(base+('?p='+str(page) if page>1 else ''))
   for card in re.findall(r'<li class="item product product-item"[^>]*>(.*?)</li>',raw,re.S):
    title=re.search(r'class="product-item-link"[^>]*href="([^"<>]+)"[^>]*>(.*?)</a>',card,re.S)
    if not title:continue
    name=clean(re.sub('<[^>]+>','',title[2])).strip()
    if not re.search(r'baby|bambin|neonat|pannolin|pampers|huggies|chicco|ciucci|biberon|omogeneizz',name,re.I) or re.search(r'adult[oi]|incontinenza',name,re.I):continue
    if 'tocart-form' not in card:continue
    price=re.search(r'data-price-amount="([\d.]+)"[^>]*data-price-type="finalPrice"',card)
    old=re.search(r'data-price-amount="([\d.]+)"[^>]*data-price-type="oldPrice"',card)
    img=re.search(r'(?:data-src|src)="(https://[^"<>]+)"',card)
    if price:
     r=row('Risparmio Casa',name,round(float(price[1]),2),clean(title[1]),clean(img[1]) if img else '',float(old[1]) if old else None,'Pannolini e igiene')
     if r:r['flyerUrl']='https://shop.risparmiocasa.com/offerte';out.append(r)
   if '?p='+str(page+1) not in raw:break
  return out
 def acqua():
  raw=get('https://www.acquaesapone.it/punti-vendita/')
  links=re.findall(r'href=["\'](https://www\.acquaesapone\.it/promozioni/volantino[^"\']+)',raw)
  states['Acqua & Sapone']={'note':'Volantini ufficiali per regione e negozio. Scegli la tua filiale sul sito ufficiale; articoli dei PDF non ancora estratti automaticamente.','flyerUrl':'https://www.acquaesapone.it/punti-vendita/','extraction':'volantino_da_verificare'}
  return []
 readers=[('Carrefour',carrefour),('Tigotà',tigota),('Lidl',lidl),('Prénatal',prenatal),('Blukids',blukids),('Toys Center',toys),('Maury’s',maurys),('Risparmio Casa',risparmio),('Acqua & Sapone',acqua),('Bimbostore',bimbostore),('Caddy’s',caddys)]
 def run_reader(name,fn):
  reader_context.name=name
  return fn()
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
  jobs={pool.submit(run_reader,name,fn):name for name,fn in readers if not only or name in only}
  for job in concurrent.futures.as_completed(jobs):
   name=jobs[job]
   try:
    rows=list({p['id']:p for p in job.result()}.values());results.extend(rows);states[name]={**states.get(name,{}),'extraction':'offerte_ufficiali' if name=='Lidl' else states.get(name,{}).get('extraction','catalogo_ufficiale_online'),'accessible':True,'offersCount':len(rows)};print(name,len(rows),'articoli',flush=True)
   except Exception as e:errors.append(name+': '+explain(e));print(name,'non leggibile',explain(e),flush=True)
 return results,states,errors
