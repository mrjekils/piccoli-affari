"""Refresh a catalog using the current public readers, retaining unrefreshed data honestly.
Run in a kit directory containing scripts/ and dist/catalog.json from the hosted reader.
The cloud task uploads the result through /api/catalog; no republish is necessary.
"""
import json,subprocess,sys,datetime,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
path=ROOT/'dist/catalog.json'
previous=json.loads(path.read_text())
try:
 for script in ['update_catalog.py','refresh_flyers.py']:
  subprocess.run([sys.executable,str(ROOT/'scripts'/script)],check=True,timeout=1200)
 current=json.loads(path.read_text())
 fresh={p['store'] for p in current['products']}
 empty={s['name'] for s in current['sources'] if s.get('emptyConfirmed')}
 failed={e.split(':',1)[0] for e in current.get('errors',[])}
 fresh_ids={p['id'] for p in current['products']}
 retained=[p for p in previous['products'] if p['store'] not in empty and (p['store'] not in fresh or p['store'] in failed and p['id'] not in fresh_ids)]
 current['products']+=retained
 oldsources={s['name']:s for s in previous['sources']}
 names={s['name'] for s in current['sources']}
 current['sources'] += [s for n,s in oldsources.items() if n not in names]
 for s in current['sources']:
  if s['name'] not in fresh and s['name'] in {p['store'] for p in retained}:
   old=oldsources.get(s['name'],{})
   s['checkedAt']=old.get('checkedAt')
   s['note']='Aggiornamento articoli non riuscito o nessun articolo estratto: conservati gli ultimi dati, con la data originale. '+old.get('note','')
  s['offersCount']=sum(p['store']==s['name'] for p in current['products'])
 current['retainedChains']=sorted({p['store'] for p in retained})
 current['automation']={'cadence':os.environ.get('PICCOLI_UPDATE_CADENCE',"All'apertura e ogni 24 ore mentre il programma è avviato"),'lastAttemptAt':datetime.datetime.now(datetime.timezone.utc).isoformat()}
 current['coverageNote']=str(len(current['sources']))+' fonti censite. Articoli estratti da '+str(len({p['store'] for p in current['products']}))+' catene. Le altre fonti sono consultabili e controllate, ma non hanno ancora un lettore di articoli. Eurospin: Prezzi in Vista. Prezzi online e locali distinti; copertura parziale.'
 if not current['products']:raise ValueError('Nessun articolo: aggiornamento annullato')
 path.write_text(json.dumps(current,ensure_ascii=False),encoding='utf-8')
 print('Catalogo pronto:',len(current['products']),'articoli; fonti conservate:',current['retainedChains'])
except BaseException:
 path.write_text(json.dumps(previous,ensure_ascii=False),encoding='utf-8')
 raise
