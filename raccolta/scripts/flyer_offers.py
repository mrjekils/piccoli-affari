"""Offerte dai VOLANTINI dei negozi (anche quelli pubblicati solo in PDF), lette da PromoQui,
che trascrive i prodotti dei volantini con prezzo e date. Solo prodotti per neonati e bambini.
NOTA: PromoQui blocca i server di GitHub, quindi nelle app la stessa lettura la fa www/flyers.js.
Questo script resta utile per provarla dal computer."""
import concurrent.futures, hashlib, html, json, re

KEYWORDS = ['pannolini', 'pannolini-mutandina', 'salviette-umidificate', 'omogeneizzati', 'latte-in-polvere', 'latte-crescita',
            'pastina', 'biscotti-per-bambini', 'merende-per-bambini', 'liofilizzati', 'biberon', 'ciucci', 'passeggini',
            'seggiolini-auto', 'seggiolone', 'culle', 'lettini', 'giochi', 'giocattoli', 'lego', 'peluche', 'bambole',
            'puzzle', 'costruzioni', 'abbigliamento-bambino', 'pigiami-bambino', 'scarpe-bambino', 'plasmon', 'mellin',
            'pampers', 'huggies', 'chicco', 'mustela', 'fissan', 'bagnoschiuma-bambini', 'shampoo-bambini']
CITIES = ['', 'roma', 'milano', 'napoli', 'torino', 'palermo', 'bari', 'firenze', 'bologna', 'cagliari', 'sassari', 'catania', 'verona', 'genova']
EXCLUDE = re.compile(r'adult|incontinen|tena\b|lines\b|assorbenti|cane|gatto|pet\b|vino|birra|caff[eè]', re.I)
KIDS = re.compile(r'bimb|bamb|baby|neonat|infanzia|pannolin|omogeneizz|latte.*(crescita|polvere|1|2|3)|pastin|biberon|ciucc|passeggin|'
                  r'seggiol|culla|lettin|gioc|lego|peluche|bambol|puzzle|costruzion|plasmon|mellin|pampers|huggies|chicco|mustela|'
                  r'fissan|nidina|humana|aptamil|mellin|hipp|kids|junior|girl|boy|bimba|playmobil|barbie|hot wheels|paw patrol|'
                  r'peppa|bluey|disney|frozen|spiderman|salviett|giocattol|pupazz|trucc.*bimb', re.I)

def collect_flyers(get, classify, now):
 results, errors = {}, []

 def price(v):
  d = (v or {}).get('digits') or ''
  try: return float(d.replace('.', '').replace(',', '.')) if ',' in d else float(d)
  except ValueError: return None

 def page(item):
  city, kw = item
  url = f"https://www.promoqui.it/{city + '/' if city else ''}offerte/{kw}"
  try: raw = get(url)
  except Exception as e:
   errors.append(f'Volantini ({url}): {str(e)[:80]}'); return []
  m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', raw, re.S)
  if not m:
   errors.append(f'Volantini ({url}): pagina senza dati ({len(raw)} caratteri)'); return []
  try: res = json.loads(m[1])['props']['pageProps']['apiResources']
  except (ValueError, KeyError): return []
  gibs = ((res.get('flyerGibsData') or {}).get('flyerGibs') or []) + ((res.get('offersTable') or {}).get('flyerGibs') or [])
  rows = []
  for g in gibs:
   s = g.get('settings') or {}
   name = html.unescape(re.sub(r'\s+', ' ', (g.get('title') or '') + ' ' + (g.get('description') or ''))).strip()
   title = html.unescape((g.get('title') or '').strip())
   if not title or EXCLUDE.search(name) or not KIDS.search(name + ' ' + kw): continue
   p = price(s.get('price_extended')); old = price(s.get('starting_price'))
   if not p or p <= 0: continue
   fl = g.get('flyer') or {}
   store = (g.get('retailerName') or '').strip()
   if not store: continue
   short = (g.get('description') or '').strip()
   full = title if not short or len(title) > 40 else f'{title} – {short}'
   rows.append(dict(
    id='volantino-' + hashlib.sha256((g.get('id') or full + store).encode()).hexdigest()[:16],
    name=html.unescape(full)[:140], category=classify({'title': name}, 'Pannolini e igiene'),
    price=round(p, 2), oldPrice=round(old if old and old > p else p, 2), store=store, channel='fisico',
    address='Punti vendita aderenti' + (f' · zona {city.capitalize()}' if city else ''),
    image=g.get('image') or s.get('image_url') or '',
    sourceUrl=f"https://next.promoqui.it/{g.get('retailerId')}/{g.get('flyer_id')}?productId={g.get('id')}",
    flyerUrl=f"https://next.promoqui.it/{g.get('retailerId')}/{g.get('flyer_id')}",
    sourceType='Volantino del negozio · trascritto da PromoQui',
    priceScope='Prezzo del volantino · verificare la zona e il punto vendita',
    territory=(city.capitalize() + ' e dintorni') if city else 'Italia · punti vendita aderenti',
    startsAt=fl.get('start_date'), endsAt=fl.get('end_date'), checkedAt=now, age='', offer=True, demo=False,
    icon='◉', tint='#fff1c9', conditions='Offerta del volantino: validità, zone e disponibilità da verificare nel punto vendita.'))
  return rows

 items = [(c, k) for k in KEYWORDS for c in CITIES]
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
  for rows in pool.map(page, items):
   for r in rows: results.setdefault(r['id'], r)
 rows = list(results.values())
 states = {}
 for r in rows:
  states.setdefault(r['store'], {'extraction': 'volantino_trascritto', 'accessible': True, 'offersCount': 0})
  states[r['store']]['offersCount'] += 1
 print('Volantini:', len(rows), 'articoli da', len(states), 'catene', flush=True)
 errors[:] = list(dict.fromkeys(errors))[:5]
 if not rows: errors.append('Volantini: nessuna offerta letta da PromoQui')
 return rows, states, errors
