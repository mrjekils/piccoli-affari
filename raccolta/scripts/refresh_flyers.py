"""Refresh extra flyer sources, keeping provenance and store coverage explicit."""
import ast,json,re,html,datetime,urllib.request,hashlib
from pathlib import Path
from additional_sources import collect
ROOT=Path(__file__).resolve().parents[1]
now=datetime.datetime.now(datetime.timezone.utc).isoformat()
from http_client import get, explain
from flyer_validity import validity
ns={'re':re}
node=next(x for x in ast.parse((ROOT/'scripts/update_catalog.py').read_text()).body if isinstance(x,ast.FunctionDef) and x.name=='classify')
exec(compile(ast.Module(body=[node],type_ignores=[]),'classify','exec'),ns)
d=json.loads((ROOT/'dist/catalog.json').read_text());states={};errors=[]
provider='https://www.prezzinvista.it/volantino-eurospin-da-sfogliare/'
try:
 raw=get(provider);parts=[]
 for m in re.finditer(r'self\.__next_f\.push\((\[.*?\])\)</script>',raw,re.S):
  try:
   c=json.loads(m[1])
   if len(c)>1 and isinstance(c[1],str):parts.append(c[1])
  except ValueError:pass
 joined=''.join(parts);block=None
 for m in re.finditer(r'\{"',joined):
  try:
   x,_=json.JSONDecoder().raw_decode(joined[m.start():])
   if isinstance(x,dict) and x.get('catena')=='eurospin' and isinstance(x.get('offerte'),list):block=x;break
  except ValueError:pass
 if not block:raise ValueError('No flyer data')
 start,end=validity(raw)
 rows=[]
 for x in block['offerte']:
  name=x['nome']
  if not re.search(r'baby|bluey|bambin|neonat|omogeneizz|pastina|giocattol|pannolin',name,re.I):continue
  if re.search(r'asciugatutto|adulto',name,re.I):continue
  fallback='Alimentari'
  if re.search(r'puzzle|peluche|pallina',name,re.I):fallback='Giochi'
  if re.search(r'cuscino|plaid|letto|copripiumino',name,re.I):fallback='Cameretta'
  if re.search(r'telo|poncho',name,re.I):fallback='Abbigliamento'
  source=provider+'#p'+str(x['pagina'])+'-'+str(x['posto'])
  old=x.get('prezzoPrecedente');old=old if isinstance(old,(int,float)) else x['prezzo']
  condition=x.get('condizioni');condition=condition if condition and condition!='$undefined' else ''
  rows.append(dict(id='eurospin-flyer-'+hashlib.sha256(source.encode()).hexdigest()[:14],name=name,category=ns['classify']({'title':name},fallback),price=x['prezzo'],oldPrice=old,store='Eurospin',address='Filiale da verificare',image='',sourceUrl=source,flyerUrl=block['fonte'],sourceType='Volantino · lettura di Prezzi in Vista',priceScope='Prezzo riportato da fonte esterna · confermare in negozio',territory='Edizione del volantino indicata dalla fonte · validità locale da verificare',startsAt=start,endsAt=end,checkedAt=now,age=x.get('formato') if x.get('formato')!='$undefined' else '',offer=True,demo=False,conditions='Articolo letto da Prezzi in Vista, non estratto direttamente da Eurospin. Verifica prezzo e formato sul volantino ufficiale, pagina '+str(x['pagina'])+'. Non confermato nella filiale scelta. '+condition))
 d['products']=[p for p in d['products'] if not p['id'].startswith('eurospin-flyer-')]+rows
 states['Eurospin']={'extraction':'volantino_fonte_esterna','accessible':True,'emptyConfirmed':not rows,'startsAt':start,'endsAt':end,'note':('Nessuna offerta specifica per l’infanzia rilevata nel volantino letto. ' if not rows else '')+'Articoli letti da Prezzi in Vista; prezzi e filiale da confermare sul volantino ufficiale.','providerUrl':provider}
 print('Eurospin:',len(rows),'articoli da fonte esterna',flush=True)
except Exception as e:errors.append('Eurospin: '+explain(e))
try:
 directoryUrl='https://www.nonnaisa.com/'
 get(directoryUrl)
 src=next((x for x in d['sources'] if x['name']=='Nonna Isa'),None)
 if not src:
  src=dict(name='Nonna Isa',group='Supermercati',categories=['Alimentari','Pannolini e igiene','Giochi','Abbigliamento'],offersCount=0);d['sources'].append(src)
 for key in ['pdfUrl','storeAddress','startsAt','endsAt','reviewedPages']:
  src.pop(key,None)
 src.update(url=directoryUrl,checkedAt=now,accessible=True,flyerUrl=directoryUrl,extraction='da_verificare',note='Seleziona il tuo punto vendita sul sito ufficiale per consultare il volantino. Articoli dei PDF non ancora verificati.')
 print('Nonna Isa: scelta della filiale sul sito ufficiale',flush=True)
except Exception as e:errors.append('Nonna Isa: '+str(e))
d['coverageNote']='Articoli da '+str(len({p['store'] for p in d['products']}))+' catene. Eurospin: fonte esterna Prezzi in Vista. Maury’s e Risparmio Casa: prezzi ufficiali online. Acqua & Sapone e Nonna Isa: volantini consultabili, PDF da verificare. Copertura parziale; prezzi locali e disponibilità da confermare.'
d['errors']=list(dict.fromkeys(d.get('errors',[])+errors))
for src in d['sources']:
 if src['name'] in states:src.update(states[src['name']]);src['checkedAt']=now
for src in d['sources']:
 src['offersCount']=sum(p['store']==src['name'] for p in d['products'])
 if src['offersCount']:src['categories']=sorted({p['category'] for p in d['products'] if p['store']==src['name']})
d['updatedAt']=now
(ROOT/'dist/catalog.json').write_text(json.dumps(d,ensure_ascii=False))
