"""Lettori dei negozi SOLO ONLINE (senza punti vendita). Solo articoli scontati e disponibili."""
import concurrent.futures, hashlib, html, json, re

ONLINE_SOURCES = [
 {'name': 'Farmaè', 'url': 'https://www.farmae.it/collections/infanzia-bambino', 'group': 'Solo online',
  'note': 'Farmacia online. Prezzi del sito, spedizione a parte.', 'aliases': ['Farmae'], 'channel': 'online'},
 {'name': '1000Farmacie', 'url': 'https://www.1000farmacie.it/mamme-bambini.htm', 'group': 'Solo online',
  'note': 'Parafarmacia online. Prezzi del sito, spedizione a parte.', 'aliases': ['1000 Farmacie'], 'channel': 'online'},
 {'name': 'Farmacia Igea', 'url': 'https://farmaciaigea.com/mamma-e-bimbi', 'group': 'Solo online',
  'note': 'Farmacia online. Prezzi del sito, spedizione a parte.', 'aliases': [], 'channel': 'online'},
]

def _num(v):
 m = re.search(r'(\d[\d.]*,\d+|\d+(?:\.\d+)?)', html.unescape(str(v or '')))
 if not m: return None
 s = m[1]
 return float(s.replace('.', '').replace(',', '.')) if ',' in s else float(s)

def collect_online(get, classify, now):
 results, states, errors = [], {}, []

 def row(store, name, price, old, url, image, fallback):
  if not price or price <= 0 or not old or old <= price: return None
  name = html.unescape(re.sub(r'\s+', ' ', name)).strip()
  return dict(id=re.sub(r'[^a-z0-9]', '', store.lower()) + '-' + hashlib.sha256(url.encode()).hexdigest()[:14],
   name=name, category=classify({'title': name}, fallback), price=round(price, 2), oldPrice=round(old, 2), store=store,
   channel='online', address='Solo online', image=image, sourceUrl=url, sourceType='Negozio online · offerta',
   priceScope='Prezzo online · spedizione esclusa', territory='Italia · consegna a domicilio', startsAt=None, endsAt=None,
   checkedAt=now, age='', offer=True, demo=False, icon='◉', tint='#eaf3fd',
   conditions='Prezzo letto sul sito. Le spese di spedizione e la soglia per la spedizione gratuita sono escluse.')

 def farmae():
  cols = [('infanzia-igiene-bambino', 'Pannolini e igiene'), ('infanzia-alimenti', 'Alimentari'), ('infanzia-a-tavola', 'Pappa e accessori'),
          ('infanzia-allattamento', 'Mamma'), ('infanzia-mamma', 'Mamma'), ('infanzia-giochi-per-bambini', 'Giochi'),
          ('infanzia-relax-e-nanna', 'Cameretta'), ('infanzia-bambino', 'Pannolini e igiene')]
  out = []
  for handle, fallback in cols:
   for page in range(1, 5):
    data = json.loads(get(f'https://www.farmae.it/collections/{handle}/products.json?limit=250&page={page}')).get('products', [])
    for p in data:
     vs = [v for v in p.get('variants', []) if v.get('available')]
     if not vs: continue
     v = min(vs, key=lambda v: float(v['price']))
     img = (v.get('featured_image') or (p.get('images') or [{}])[0] or {}).get('src', '')
     r = row('Farmaè', p['title'], float(v['price']), float(v.get('compare_at_price') or 0),
             'https://www.farmae.it/products/' + p['handle'], img, fallback)
     if r: out.append(r)
    if len(data) < 250: break
  return out

 def millefarmacie():
  cats = [('pannolini-per-bambini', 'Pannolini e igiene'), ('igiene-e-benessere-dei-bambini', 'Pannolini e igiene'),
          ('alimenti-per-bambini-e-neonati', 'Alimentari'), ('accessori-per-bambini', 'Pappa e accessori'),
          ('prodotti-per-la-mamma', 'Mamma'), ('abbigliamento-per-bambini', 'Abbigliamento')]
  urls = [(f'https://www.1000farmacie.it/{c}.htm' + (f'?page={p}' if p > 1 else ''), f) for c, f in cats for p in range(1, 4)]
  def page(item):
   url, fallback = item; raw = get(url); out = []
   for card in re.split(r'<article data-controller="product-card--product-card-component"', raw)[1:]:
    link = re.search(r'<a title="([^"]+)"[^>]*href="(/[^"#]+)', card)
    name = re.search(r'font-semibold line-clamp-3[^>]*>(.*?)</div>', card, re.S)
    now_p = re.search(r'<span>€</span>\s*<span>\s*([\d.,]+)\s*</span>', card)
    old_p = re.search(r'class="line-through">\s*€\s*([\d.,]+)', card)
    img = re.search(r'\ssrc="(https://[^"]+)"', card)
    if not (link and now_p and old_p) or 'non disponibile' in card.lower(): continue
    r = row('1000Farmacie', html.unescape(name[1] if name else link[1]), _num(now_p[1]), _num(old_p[1]),
            'https://www.1000farmacie.it' + link[2], html.unescape(img[1]) if img else '', fallback)
    if r: out.append(r)
   return out
  out = []
  with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
   for rows in pool.map(lambda x: _safe(page, x), urls): out.extend(rows)
  return out

 def igea():
  base = 'https://farmaciaigea.com/mamma-e-bimbi/'
  cats = [('per-il-tuo-bambino/cambio-del-pannolino', 'Pannolini e igiene'), ('per-il-tuo-bambino/igiene-e-cura-del-bambino', 'Pannolini e igiene'),
          ('alimenti-per-neonati-e-bambini', 'Alimentari'), ('per-il-tuo-bambino/biberon-e-ricambi-per-biberon', 'Pappa e accessori'),
          ('per-il-tuo-bambino/tutto-per-la-pappa-del-bambino', 'Pappa e accessori'), ('per-il-tuo-bambino/succhietti-e-portasucchietti', 'Pappa e accessori'),
          ('per-il-tuo-bambino/sterilizzatori-e-scaldabiberon', 'Pappa e accessori'), ('per-il-tuo-bambino/marsupi-passeggini-ed-accessori', 'Passeggini e viaggio'),
          ('per-il-tuo-bambino/bimbi-a-nanna', 'Cameretta'), ('per-il-tuo-bambino/radioline-e-videomonitor', 'Sicurezza e salute'),
          ('per-te-mamma/allattamento-al-seno', 'Mamma'), ('giochi-per-bambini', 'Giochi')]
  urls = [(base + c + (f'?page={p}' if p > 1 else ''), f) for c, f in cats for p in range(1, 3)]
  def page(item):
   url, fallback = item; raw = get(url); out = []
   for card in re.split(r'<div class="product-card', raw)[1:]:
    link = re.search(r'<h4><a href="([^"]+)"[^>]*title="([^"]+)"', card)
    now_p = re.search(r'class="price-new">([^<]+)<', card)
    old_p = re.search(r'class="price-old">([^<]+)<', card)
    img = re.search(r'<img[^>]*\ssrc="(https://[^"]+)"', card) or re.search(r'srcset="(https://\S+)', card)
    if not (link and now_p and old_p): continue
    r = row('Farmacia Igea', link[2], _num(now_p[1]), _num(old_p[1]), html.unescape(link[1]), html.unescape(img[1]) if img else '', fallback)
    if r: out.append(r)
   return out
  out = []
  with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
   for rows in pool.map(lambda x: _safe(page, x), urls): out.extend(rows)
  return out

 def _safe(fn, x):
  try: return fn(x)
  except Exception as e:
   errors.append(f'{x[0]}: {e}'[:200]); return []

 readers = [('Farmaè', farmae), ('1000Farmacie', millefarmacie), ('Farmacia Igea', igea)]
 for name, fn in readers:
  try:
   rows = list({p['id']: p for p in fn()}.values())
   results.extend(rows)
   states[name] = {'extraction': 'catalogo_ufficiale_online', 'accessible': True, 'offersCount': len(rows)}
   print(name, len(rows), 'articoli', flush=True)
  except Exception as e:
   errors.append(name + ': ' + str(e)[:200]); print(name, 'non leggibile', e, flush=True)
 return results, states, errors
