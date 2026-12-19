import urllib.request,json,re,html,concurrent.futures,datetime,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];now=datetime.datetime.now(datetime.timezone.utc).isoformat();categories=['Abbigliamento','Alimentari','Pannolini e igiene','Passeggini e viaggio','Giochi','Cameretta','Pappa e accessori','Sicurezza e salute','Mamma']
from http_client import get, explain
previous=json.loads((ROOT/"dist/catalog.json").read_text())
previous_sources={x["name"]:x for x in previous.get("sources",[])}
specs=[
('Lidl','https://www.lidl.it/c/volantino-lidl/s10018048','Supermercati','Scegli la filiale; prezzi e promozioni possono essere locali.'),
('Eurospin','https://www.eurospin.it/volantino-eurospin/','Supermercati','Scegli un punto vendita per il volantino applicabile.'),
('Conad','https://www.conad.it/app-internal/home_leaflets','Supermercati','Volantini per negozio e insegna.'),
('MD','https://www.mdspa.it/volantino/','Supermercati','Seleziona il punto vendita e il volantino di zona.'),
('Carrefour','https://www.carrefour.it/volantino','Supermercati','Inserisci CAP e scegli il punto vendita.'),
('Esselunga','https://www.esselunga.it/it-it/promozioni/volantini.html','Supermercati','Promozioni specifiche del negozio.'),
('Coop','https://www.coop.it/spesa-e-servizi','Supermercati','Volantini delle cooperative e dei singoli punti vendita.'),
('ALDI','https://www.aldi.it/volantino-online','Supermercati','Offerte ufficiali leggibili; verifica i negozi esclusi e le scorte.'),
('PENNY','https://www.penny.it/offerte','Supermercati','Verifica date e condizioni PENNYCard.'),
("iN’s Mercato",'https://www.insmercato.it/volantino/','Supermercati','Controlla il volantino del punto vendita.'),
('Pam Panorama','https://www.pampanorama.it/punti-vendita?brandId=local','Supermercati','Seleziona insegna e punto vendita.'),
('Bennet','https://www.bennet.com/flyer','Supermercati','Seleziona il punto vendita.'),
('Iper La grande i','https://www.iper.it/punti-vendita/','Supermercati','Scegli il negozio per consultarne i volantini.'),
('Despar / Eurospar / Interspar','https://www.desparitalia.it/negozi-e-volantini/','Supermercati','Promozioni per regione e negozio.'),
('Famila','https://www.famila.it/','Supermercati','Scegli l’area geografica e il punto vendita.'),
('CRAI','https://crai.it/negozi-e-volantini','Supermercati','Volantini dei singoli negozi.'),
('Maury’s','https://www.maurys.it/volantino.html','Igiene e cura','Volantini ufficiali e prezzi online, distinti nelle schede.'),
('Risparmio Casa','https://shop.risparmiocasa.com/offerte','Igiene e cura','Catalogo e offerte online; verifica il volantino della filiale.'),
('Tigotà','https://www.tigota.it/volantino-negozi-tigota','Igiene e cura','Controlla volantino, formato e condizioni FideliTì.'),
('Acqua & Sapone','https://www.acquaesapone.it/punti-vendita/','Igiene e cura','Volantini diversi per area e gestore.'),
('PiùMe / IperSoap','https://www.ipersoap.com/volantino-ipersoap/','Igiene e cura','Verifica i territori e i punti vendita aderenti.'),
('Prénatal','https://www.prenatal.com/volantino/','Infanzia','Seleziona il negozio e verifica le condizioni delle promozioni.'),
('Iperbimbo','https://www.iperbimbo.it/pages/volantino-online','Infanzia','Prodotti del catalogo volantino; i prezzi letti sono online. Conferma in negozio.'),
('Blukids','https://www.blukids.com/it/it/bk/c/0-12-mesi/neonato/','Infanzia','Prezzi del catalogo online; verifica la disponibilità in filiale.'),
('Toys Center','https://www.toyscenter.it/promotions/','Giochi','Controlla le date; alcune promozioni pubblicate possono essere scadute.')]

registry_path=ROOT/'scripts/source_registry.json'
registry=json.loads(registry_path.read_text()) if registry_path.exists() else []
registryByName={x['name']:x for x in registry}
if registry:specs=[(x['name'],x['url'],x['group'],x['note']) for x in registry]

def check(spec):
 name,url,group,note=spec
 cs=categories if group=='Infanzia' else ['Giochi'] if group=='Giochi' else ['Pannolini e igiene','Sicurezza e salute'] if group=='Igiene e cura' else ['Alimentari','Pannolini e igiene','Abbigliamento','Giochi','Cameretta']
 meta=registryByName.get(name,{})
 d={'name':name,'url':url,'group':group,'note':note,'categories':meta.get('categories',cs),'aliases':meta.get('aliases',[]),'checkedAt':now,'offersCount':0,'extraction':'non_disponibile'}
 for field in ['flyerUrl','storeUrl']:
  if meta.get(field):d[field]=meta[field]
 old=previous_sources.get(name,{})
 try:
  age=(datetime.datetime.now(datetime.timezone.utc)-datetime.datetime.fromisoformat(old.get('checkedAt',''))).total_seconds()
  if age<7*86400 and old.get('accessible') and not __import__('os').environ.get('PICCOLI_VERIFY_ALL'):
   for field in ['checkedAt','accessible','pageTitle']: 
    if field in old:d[field]=old[field]
   return d
 except (ValueError,TypeError):pass
 try:
  s=get(url)
  d['accessible']=True;d['pageTitle']=html.unescape(re.sub('<[^>]+>','',re.search(r'<title[^>]*>(.*?)</title>',s,re.S|re.I)[1])).strip() if re.search(r'<title[^>]*>(.*?)</title>',s,re.S|re.I) else name
  if re.search(r'access denied|just a moment|attention required|robot check|captcha|service unavailable',d['pageTitle'],re.I):raise ValueError('Pagina di blocco')
  if name=='Iperbimbo':d['extraction']='catalogo_volantino_online'
  if name=='ALDI':d['extraction']='offerte_ufficiali'
 except Exception as e:d['accessible']=False;d['error']='Pagina non leggibile automaticamente; apri la fonte ufficiale.'
 return d

def classify(p,fallback):
 text=(p['title']+' '+p.get('product_type','')).lower()
 if re.search(r'detergent|shampoo|bagnoschiuma|latte corpo|crema corpo|olio.*massagg',text):return 'Pannolini e igiene'
 if re.search(r'bambola|puzzle|giocattol',text):return 'Giochi'
 rules=[('Alimentari',r'\blatte\b|omogeneizz|pastina|biscott|merenda|semolino|liofilizz|crema.*cereal|alimenti|sughetto'),('Pannolini e igiene',r'pannolin|salviett|mustela|bagnetto|bagnoschiuma|shampoo|pasta.*cambio|cosmesi|vaschetta|vasino'),('Passeggini e viaggio',r'passeggin|trio |duo |seggiolin.*auto|marsupio|navicell|base.*auto'),('Pappa e accessori',r'biberon|seggiolon|tettarell|succhiett|succhiott|ciuccio|scaldabiberon|sterilizz|piatt|posat|tazza|bavett|bavaglin|alzasedia|tripp trapp'),('Cameretta',r'lettino|culla|materass|lenzuol|copert|sacco nanna|fasciatoio|sdraiett'),('Sicurezza e salute',r'termometr|aerosol|baby monitor|barriera|cancelletto|aspirator|paraspigol'),('Mamma',r'tiralatte|allattamento|gravidanza|post.part|coppett'),('Abbigliamento',r'\btuta\b|tutin|body|vestagl|pigiama|calzin|abbigliamento|felpa|maglia|scarpe|joggers|jeggins|leggings|boxer|costume|pantalon|berrett|giubbott|cardigan')]
 for cat,pattern in rules:
  if re.search(pattern,text):return cat
 return fallback
collections=[('offerte-alimento-1','Alimentari'),('cosmesi-pappa-sicurezza-mamma','Pannolini e igiene'),('volantino-gioco','Giochi'),('offerte-passeggio-seggioloni-viaggio','Passeggini e viaggio')]
def collection(spec):
 handle,fallback=spec;result=[];page=1
 while page<=10:
  data=json.loads(get('https://www.iperbimbo.it/collections/'+handle+'/products.json?limit=250&page='+str(page))).get('products',[])
  for p in data:
   tags=[t.lower() for t in p.get('tags',[])];month=datetime.datetime.now().month;monthname=['gennaio','febbraio','marzo','aprile','maggio','giugno','luglio','agosto','settembre','ottobre','novembre','dicembre'][month-1]
   if not any('volantino '+monthname in t for t in tags):continue
   variants=[v for v in p.get('variants',[]) if v.get('available')]
   if not variants:continue
   v=min(variants,key=lambda v:float(v['price']));price=float(v['price']);old=float(v.get('compare_at_price') or price)
   if price<=0:continue
   image=(v.get('featured_image') or (p.get('images') or [{}])[0]).get('src','')
   result.append({'id':'iperbimbo-'+str(p['id']),'name':p['title'],'category':classify(p,fallback),'price':price,'oldPrice':old,'store':'Iperbimbo','address':'Filiale da selezionare','image':image,'sourceUrl':'https://www.iperbimbo.it/products/'+p['handle'],'flyerUrl':'https://www.iperbimbo.it/pages/volantino-online','sourceType':'Catalogo ufficiale · prodotti del volantino','priceScope':'Prezzo online · confermare in negozio','territory':'Italia · punti vendita aderenti da verificare','startsAt':None,'endsAt':None,'checkedAt':now,'age':v['title'] if v['title']!='Default Title' else '','variantPrices':len({v['price'] for v in variants})>1,'icon':'◉','tint':'#eef3ed','offer':True,'demo':False,'conditions':'Disponibilità letta online. Non garantisce la disponibilità in filiale. Validità del volantino da confermare con il negozio.'})
  if len(data)<250:break
  page+=1
 return result
# Read ALDI official product pages linked from current weekly offers.
def read_aldi():
 rows=[];issues=[]
 try:
  page=get('https://www.aldi.it/speciali-della-settimana')
  weekly=list(dict.fromkeys(re.findall(r'href=["\']([^"\']*/speciali-della-settimana/\d{4}-\d{2}-\d{2})',page)))[:4]
  def weekly_page(path):
   try:return get(path if path.startswith('https://') else 'https://www.aldi.it'+path)
   except Exception as e:issues.append('ALDI: '+explain(e));return ''
  with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
   for extra in pool.map(weekly_page,weekly):page+=' '+extra
  paths=list(dict.fromkeys(re.findall(r'href=["\']([^"\']*/prodotto/[^"\']+)["\']',page)))
  paths=[x for x in paths if re.search(r'bambin|neonat|sacco-nanna|giocattol|toylino',x,re.I)][:50]
  def aldi_product(path):
   url=path if path.startswith('https://') else 'https://www.aldi.it'+path
   raw=get(url);blocks=re.findall(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',raw,re.S)
   data=next((json.loads(x) for x in blocks if '"@type":"Product"' in x or '"@type": "Product"' in x),None)
   if not data:return None
   text=html.unescape(re.sub('<[^>]+>',' ',raw));date=re.search(r'Disponibile dal(?: giorno)?\s+(\d{2})\.(\d{2})\.(\d{4})',text)
   if not date:return None
   day,month,year=date.groups();start=year+'-'+month+'-'+day
   # Avoid carrying stale weekly offers into a current catalogue.
   if (datetime.date.today()-datetime.date.fromisoformat(start)).days>14:return None
   name=data['name'];price=float(data['offers']['price']);cat=classify({'title':name},'Giochi')
   exclusions=re.search(r'Disponibile in tutti i negozi ALDI ad eccezione di:(.{0,600}?)Offerte valide',text,re.S)
   conditions='Fino a esaurimento scorte. Misure e disponibilità da verificare.'
   if exclusions:conditions+=' Negozi esclusi: '+re.sub(r'\s+',' ',exclusions[1]).strip()
   return {'id':'aldi-'+url.rsplit('-',1)[-1],'name':name,'category':cat,'price':price,'oldPrice':price,'store':'ALDI','address':'Filiale da selezionare','image':(data.get('image') or [''])[0],'sourceUrl':url,'flyerUrl':'https://www.aldi.it/volantino-online','sourceType':'Offerta ufficiale collegata al volantino','priceScope':'Prezzo in punto vendita','territory':'Italia · negozi ALDI aderenti','startsAt':start,'endsAt':None,'checkedAt':now,'age':'','offer':True,'demo':False,'icon':'◉','tint':'#eef3ed','conditions':conditions}
  with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
   jobs=[pool.submit(aldi_product,path) for path in paths]
   for job in concurrent.futures.as_completed(jobs):
    try:
     p=job.result()
     if p:rows.append(p)
    except Exception as e:issues.append('ALDI: '+explain(e))
  print('ALDI',len(rows),'articoli',flush=True)
 except Exception as e:issues.append('ALDI: '+explain(e))
 return rows,issues
from additional_sources import collect
from online_sources import collect_online, ONLINE_SOURCES
from generic_sources import collect_generic, source_entries
from flyer_offers import collect_flyers
def read_sources():
 with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:return list(pool.map(check,specs))
print('Raccolta parallela delle offerte...',flush=True)
offers=[];errors=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
 source_job=pool.submit(read_sources)
 aldi_job=pool.submit(read_aldi)
 extra_job=pool.submit(collect,get,classify,now)
 online_job=pool.submit(collect_online,get,classify,now)
 generic_job=pool.submit(collect_generic,get,classify,now)
 flyer_job=pool.submit(collect_flyers,get,classify,now)
 jobs={pool.submit(collection,x):x for x in collections}
 for job in concurrent.futures.as_completed(jobs):
  try:
   rows=job.result();offers.extend(rows);print(jobs[job][0],len(rows),'articoli',flush=True)
  except Exception as e:errors.append(str(jobs[job])+': '+explain(e))
 rows,issues=aldi_job.result();offers.extend(rows);errors.extend(list(dict.fromkeys(issues)))
 extra,states,extra_errors=extra_job.result();offers.extend(extra);errors.extend(extra_errors)
 online,online_states,online_errors=online_job.result();offers.extend(online);errors.extend(online_errors);states.update(online_states)
 g_rows,g_states,g_errors=generic_job.result();offers.extend(g_rows);errors.extend(g_errors);states.update(g_states)
 f_rows,f_states,f_errors=flyer_job.result();offers.extend(f_rows);errors.extend(f_errors)
 sources=source_job.result()+[{**x,'checkedAt':now,'categories':[]} for x in ONLINE_SOURCES+source_entries()]
for source in sources:
 if source['name'] in states:source.update(states[source['name']]);source['checkedAt']=now
offers=list({p['id']:p for p in offers}.values())
for p in offers:p.setdefault('channel','fisico')
for source in sources:
 source['offersCount']=sum(p['store']==source['name'] for p in offers)
 if source['offersCount']:source['categories']=sorted({p['category'] for p in offers if p['store']==source['name']})
data={'updatedAt':now,'coverageNote':'Negozi fisici e negozi online (Farmaè, 1000Farmacie, Farmacia Igea, Amica Farmacia, Nanan, Babylandia, La Culla, La Chiocciola Baby). Fonti ufficiali censite: non è un censimento completo di tutte le catene e filiali italiane. Articoli estratti da ALDI, Lidl, Carrefour, Iperbimbo, Tigotà, Prénatal, Blukids e Toys Center. Sono inclusi prezzi di catalogo online e offerte dei negozi fisici, distinti nelle schede. Le altre fonti restano consultabili senza articoli estratti. Prezzi e disponibilità nelle singole filiali da confermare.','sources':sources,'products':offers,'errors':errors}
(ROOT/'dist/catalog.json').write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
print('Salvati',len(offers),'articoli e',len(sources),'fonti',flush=True)
