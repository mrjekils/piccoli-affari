"""Lettori generici: negozi Shopify e pagine con elenco prodotti in JSON-LD (schema.org ItemList).
Per aggiungere un negozio basta una riga in SHOPS. Si tengono solo articoli scontati e disponibili."""
import concurrent.futures, hashlib, html, json, re

# channel: 'online' = vende solo su Internet; 'fisico' = catena con negozi.
SHOPS = [
 {'name': 'Nanan', 'type': 'shopify', 'base': 'https://www.nanan.it', 'channel': 'online', 'fallback': 'Abbigliamento',
  'collections': ['all'], 'group': 'Infanzia', 'note': 'Negozio online di abbigliamento e accessori per neonati.'},
 {'name': 'Amica Farmacia', 'type': 'shopify', 'base': 'https://www.amicafarmacia.com', 'channel': 'online', 'fallback': 'Pannolini e igiene',
  'collection_prefix': 'articoli-per-l-infanzia', 'group': 'Solo online', 'note': 'Farmacia online, reparto infanzia.'},
 {'name': 'Babylandia', 'type': 'shopify', 'base': 'https://babylandia.shop', 'channel': 'online', 'fallback': 'Passeggini e viaggio',
  'collections': ['all'], 'group': 'Infanzia', 'note': 'Negozio online di prima infanzia.'},
 {'name': 'Trudi', 'type': 'woo', 'base': 'https://www.trudi.com', 'channel': 'online', 'fallback': 'Giochi', 'group': 'Infanzia',
  'note': 'Negozio ufficiale online di peluche e giochi Trudi.'},
 {'name': 'Mister Toys', 'type': 'prestashop', 'channel': 'online', 'fallback': 'Giochi', 'group': 'Giocattoli',
  'note': 'Negozio online di giocattoli.', 'item': 'js-product-miniature', 'pages': ['https://www.mistertoysmegastore.com/offerte'] + [f'https://www.mistertoysmegastore.com/offerte?page={i}' for i in range(2, 9)]},
 {'name': 'Infanzia Store', 'type': 'prestashop', 'channel': 'online', 'fallback': 'Passeggini e viaggio', 'group': 'Infanzia',
  'note': 'Negozio online di prima infanzia.', 'item': 'class="product-container"',
  'pages': ['https://www.infanziastore.it/riduzione-prezzi'] + [f'https://www.infanziastore.it/riduzione-prezzi?p={i}' for i in range(2, 6)]},
 {'name': 'Baby Shop Italia', 'type': 'prestashop', 'channel': 'online', 'fallback': 'Passeggini e viaggio', 'group': 'Infanzia',
  'note': 'Negozio online di prima infanzia.', 'item': 'js-product-miniature',
  'pages': [f'https://babyshopitalia.it/{c}{q}' for c in ['saldi', 'promo', 'offerte-fine-serie-prima-infanzia'] for q in ['', '?page=2', '?page=3']]},
 {'name': 'La Culla', 'type': 'html', 'channel': 'online', 'fallback': 'Passeggini e viaggio', 'group': 'Infanzia',
  'note': 'Negozio di prima infanzia con vendita online.', 'link': r'https://www\.laculla\.com/[^"]+/\d+-[^"/]+/',
  'pages': ['https://www.laculla.com/promozioni/']},
 {'name': 'La Chiocciola Baby', 'type': 'html', 'channel': 'online', 'fallback': 'Passeggini e viaggio', 'group': 'Infanzia',
  'note': 'Negozio di prima infanzia con vendita online.', 'link': r'(?:https://www\.lachiocciolababy\.it)?/it_it/[^"]+\.html',
  'pages': ['https://www.lachiocciolababy.it/it_it/promozioni/', 'https://www.lachiocciolababy.it/it_it/promozioni/?p=2']},
]

def _f(v):
 try: return float(str(v).replace(',', '.'))
 except (TypeError, ValueError): return None

def collect_generic(get, classify, now):
 results, states, errors = [], {}, []

 def row(shop, name, price, old, url, image, category=None):
  if not price or price <= 0 or not old or old <= price * 1.005: return None
  name = html.unescape(re.sub(r'\s+', ' ', str(name))).strip()
  online = shop['channel'] == 'online'
  return dict(id=re.sub(r'[^a-z0-9]', '', shop['name'].lower()) + '-' + hashlib.sha256(url.encode()).hexdigest()[:14],
   name=name, category=classify({'title': name}, category or shop['fallback']), price=round(price, 2), oldPrice=round(old, 2),
   store=shop['name'], channel=shop['channel'], address='Solo online' if online else 'Filiale da selezionare', image=image or '',
   sourceUrl=url, sourceType=('Negozio online' if online else 'Catalogo ufficiale') + ' · offerta',
   priceScope='Prezzo online · spedizione esclusa' if online else 'Prezzo online · confermare in negozio',
   territory='Italia · consegna a domicilio' if online else 'Italia · punti vendita da verificare',
   startsAt=None, endsAt=None, checkedAt=now, age='', offer=True, demo=False, icon='◉', tint='#eaf3fd',
   conditions='Prezzo letto sul sito ufficiale.' + (' Spese di spedizione escluse.' if online else ' Disponibilità in negozio da verificare.'))

 def shopify(shop):
  base = shop['base']; handles = list(shop.get('collections', []))
  if shop.get('collection_prefix'):
   cols = json.loads(get(base + '/collections.json?limit=250')).get('collections', [])
   handles += [c['handle'] for c in cols if c['handle'].startswith(shop['collection_prefix'])]
  out = {}
  for h in handles:
   for page in range(1, 9):
    data = json.loads(get(f'{base}/collections/{h}/products.json?limit=250&page={page}')).get('products', [])
    for p in data:
     vs = [v for v in p.get('variants', []) if v.get('available')]
     if not vs: continue
     v = min(vs, key=lambda v: float(v['price']))
     img = (v.get('featured_image') or (p.get('images') or [{}])[0] or {}).get('src', '')
     r = row(shop, p['title'], _f(v['price']), _f(v.get('compare_at_price')), f"{base}/products/{p['handle']}", img)
     if r: out[r['id']] = r
    if len(data) < 250: break
  return list(out.values())

 def jsonld(shop):
  out = {}
  def page(url):
   raw = get(url); found = []
   for block in re.findall(r'<script[^>]*>\s*(\{.*?\})\s*</script>', raw, re.S):
    if '"Product"' not in block: continue
    try: data = json.loads(block)
    except ValueError: continue
    def walk(x):
     if isinstance(x, dict):
      if x.get('@type') == 'Product': found.append(x)
      else:
       for v in x.values(): walk(v)
     elif isinstance(x, list):
      for v in x: walk(v)
    walk(data)
   rows = []
   for p in found:
    o = p.get('offers') or {}; o = o[0] if isinstance(o, list) else o
    if 'InStock' not in str(o.get('availability', 'InStock')): continue
    spec = o.get('priceSpecification') or []; spec = spec if isinstance(spec, list) else [spec]
    old = next((_f(s.get('price')) for s in spec if 'Strikethrough' in str(s.get('priceType')) or 'ListPrice' in str(s.get('priceType'))), None)
    img = p.get('image', ''); img = img[0] if isinstance(img, list) else img
    img = img.get('url', '') if isinstance(img, dict) else img
    url = p.get('url') or o.get('url')
    if url:
     r = row(shop, p.get('name', ''), _f(o.get('price')), old, url, img)
     if r: rows.append(r)
   return rows
  with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
   for rows in pool.map(lambda u: _safe(shop, page, u), shop['pages']):
    for r in rows: out[r['id']] = r
  return list(out.values())

 def _safe(shop, fn, x):
  try: return fn(x)
  except Exception as e:
   errors.append(f"{shop['name']}: {str(e)[:150]}"); return []

 EUR = r'(?:€\s*)?(\d{1,4}(?:\.\d{3})*,\d{2})\s*(?:€|&euro;|EUR)?'
 OLDS = [re.compile(x + r'(?:\s*<[^>]+>)*\s*' + EUR, re.I) for x in [r'<del\b[^>]*>', r'<s\b[^>]*>',
   r'class="[^"]*\b(?:old-price|price-old|old|strike|strikethrough|crossed|line-through|barrato|compare)\b[^"]*"[^>]*>', r'prima:?\s*']]
 def num(x): return float(x.replace('.', '').replace(',', '.'))

 def htmlcards(shop):
  base = re.match(r'https?://[^/]+', shop['pages'][0])[0]
  def page(u):
   raw = get(u); rows = []
   anchors = list(re.finditer(r'<a\s[^>]*href="(' + shop['link'] + r')"[^>]*>(.*?)</a>', raw, re.S | re.I))
   for k, m in enumerate(anchors):
    url = html.unescape(m[1]); url = url if url.startswith('http') else base + url
    tag = m[0][:m[0].find('>') + 1]; t = re.search(r'title="([^"]+)"', tag)
    name = html.unescape(t[1] if t else re.sub('<[^>]+>', '', m[2])).strip()
    if len(name) < 6: continue
    end = anchors[k + 1].start() if k + 1 < len(anchors) else m.end() + 2500
    chunk = raw[m.end():min(end, m.end() + 2500)]
    old = next((o for o in (r.search(chunk) for r in OLDS) if o), None)
    if not old: continue
    o = num(old[1])
    cur = [p for p in (num(x) for x in re.findall(EUR, re.sub(r'<del.*?</del>|<s>.*?</s>', '', chunk, flags=re.S))) if 0 < p < o]
    if not cur: continue
    imgs = re.findall(r'<img[^>]+(?:data-src|src)="(https?://[^"]+)"', raw[max(0, m.start() - 3000):m.start()])
    r = row(shop, name, min(cur), o, url, imgs[-1] if imgs else '')
    if r: rows.append(r)
   return rows
  out = {}
  for rows in map(lambda u: _safe(shop, page, u), shop['pages']):
   for r in rows: out[r['id']] = r
  return list(out.values())

 # WooCommerce: elenco pubblico dei prodotti in offerta (Store API)
 def woo(shop):
  out = {}
  for page in range(1, 11):
   data = json.loads(get(f"{shop['base']}/wp-json/wc/store/v1/products?on_sale=true&per_page=100&page={page}"))
   for p in data:
    pr = p.get('prices') or {}; d = 10 ** int(pr.get('currency_minor_unit', 2))
    if not p.get('is_in_stock', True): continue
    img = ((p.get('images') or [{}])[0] or {}).get('src', '')
    r = row(shop, p.get('name', ''), _f(pr.get('price')) and _f(pr.get('price')) / d, _f(pr.get('regular_price')) and _f(pr.get('regular_price')) / d, p.get('permalink', ''), img)
    if r: out[r['id']] = r
   if len(data) < 100: break
  return list(out.values())

 # PrestaShop: schede prodotto con prezzo pieno ("regular-price"/"old-price") e prezzo scontato
 PRICE = re.compile(r'class="([^"]*price[^"]*)"[^>]*>\s*(?:<[^>]+>\s*)*(?:€\s*)?(\d{1,4}(?:\.\d{3})*,\d{2})', re.I)
 OLDP = re.compile(r'class="[^"]*(?:regular-price|old-price)[^"]*"[^>]*>\s*(?:€\s*)?(\d{1,4}(?:\.\d{3})*,\d{2})', re.I)
 def prestashop(shop):
  def page(u):
   raw = get(u); rows = []
   if raw.lstrip().startswith('{'):  # alcuni PrestaShop rispondono in JSON se la richiesta accetta JSON
    data = json.loads(raw); raw = data.get('rendered_products') or data.get('rendered_products_top', '') or ''
   parts = raw.split(shop['item'])[1:]
   for chunk in parts:
    chunk = chunk[:15000]
    a = re.search(r'<a\s[^>]*href="(https?://[^"#]+)[^"]*"[^>]*title="([^"]{6,})"', chunk) or re.search(r'<a\s[^>]*href="(https?://[^"#]+)[^"]*"[^>]*>\s*([^<]{6,})</a>', chunk)
    if not a: continue
    o = OLDP.search(chunk); old = num(o[1]) if o else None; cur = None
    if old:
     cur = next((num(v) for cls, v in PRICE.findall(chunk) if not re.search(r'regular|old|discount|percent|reduction|unit', cls) and num(v) < old), None)
    img = re.search(r'<img[^>]+(?:data-src|src)="(https?://[^"]+)"', chunk)
    if old and cur:
     r = row(shop, html.unescape(a[2]).strip(), cur, old, html.unescape(a[1]), img[1] if img else '')
     if r: rows.append(r)
   return rows
  out = {}
  for rows in map(lambda u: _safe(shop, page, u), shop['pages']):
   for r in rows: out[r['id']] = r
  return list(out.values())

 readers = {'shopify': shopify, 'jsonld': jsonld, 'html': htmlcards, 'woo': woo, 'prestashop': prestashop}
 def run(shop):
  try:
   rows = readers[shop['type']](shop)
   states[shop['name']] = {'extraction': 'catalogo_ufficiale_online', 'accessible': True, 'offersCount': len(rows)}
   print(shop['name'], len(rows), 'articoli', flush=True)
   return rows
  except Exception as e:
   errors.append(shop['name'] + ': ' + str(e)[:150]); print(shop['name'], 'non leggibile', e, flush=True); return []
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
  for rows in pool.map(run, SHOPS): results.extend(rows)
 return results, states, errors

def source_entries():
 return [{'name': s['name'], 'url': s.get('base') or s['pages'][0], 'group': s['group'], 'note': s['note'],
          'aliases': [], 'channel': s['channel']} for s in SHOPS]
