"""Prepara i dati offline dell'app: negozi per zona e comuni per la ricerca.

Uso: python3 -I build_data.py <cartella dist del vecchio programma> <cartella www>
Crea www/stores/<lat>_<lon>.json (celle da 1 grado) e www/places.json.
"""
import json, os, re, sys, unicodedata, collections

src, www = sys.argv[1], sys.argv[2]
CELL = 1.0


def fix(s):
    if not isinstance(s, str):
        return s
    for _ in range(2):
        try:
            t = s.encode("cp1252").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            try:
                t = s.encode("latin-1").decode("utf-8")
            except (UnicodeEncodeError, UnicodeDecodeError):
                break
        if t == s:
            break
        s = t
    return s


def norm(s):
    s = unicodedata.normalize("NFD", str(s or "").replace("&amp;", "&")).lower()
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in s if not unicodedata.combining(c)))


catalog = json.load(open(os.path.join(src, "catalog.json"), encoding="utf-8"))
chains = {}
for s in catalog["sources"]:
    name = fix(s["name"])
    for a in [name, *(s.get("aliases") or [])]:
        chains.setdefault(norm(fix(a)), name)
for p in catalog["products"]:
    chains.setdefault(norm(fix(p["store"])), fix(p["store"]))
extra = {"maurys": "Maury’s", "ipermaurys": "Maury’s", "acquaesapone": "Acqua & Sapone",
         "toyscenter": "Toys Center", "prenatal": "Prénatal", "tigota": "Tigotà"}
for k, v in extra.items():
    chains.setdefault(k, v)
chains = {k: v for k, v in chains.items() if len(k) >= 3}

KIDS = re.compile(r"bimb|bambin|baby|kids|junior|infanzia|prenatal|chicco|blukids|neonat|mamma|petit|enfant|piccol", re.I)
KIND = {"baby_goods": "Infanzia", "toys": "Giocattoli", "chemist": "Igiene e cura", "pharmacy": "Farmacia",
        "department_store": "Grandi magazzini", "variety_store": "Casa e varietà", "supermarket": "Supermercato",
        "clothes": "Abbigliamento bimbi"}

sd = json.load(open(os.path.join(src, "store-directory.json"), encoding="utf-8"))
cells = collections.defaultdict(list)
kept = collections.Counter()
for e in sd["elements"]:
    t = e["tags"]
    kind_key = t.get("shop") or t.get("amenity")
    name = fix(t.get("name") or t.get("brand") or "")
    if not name or "lat" not in e:
        continue
    chain = None
    for f in ("brand", "operator", "name"):
        v = norm(fix(t.get(f)))
        if v in chains:
            chain = chains[v]
            break
    if kind_key == "clothes" and not (chain or KIDS.search(name)):
        continue
    if kind_key not in KIND and not chain:
        continue
    addr = " ".join(x for x in [fix(t.get("addr:street")), t.get("addr:housenumber")] if x)
    city = fix(t.get("addr:city") or "")
    rec = [name, round(e["lat"], 5), round(e["lon"], 5), KIND.get(kind_key, "Negozio"), ", ".join(x for x in [addr, city] if x)]
    if chain:
        rec.append(chain)
    key = f"{int(e['lat'] // CELL)}_{int(e['lon'] // CELL)}"
    cells[key].append(rec)
    kept[rec[3]] += 1

out = os.path.join(www, "stores")
os.makedirs(out, exist_ok=True)
for f in os.listdir(out):
    os.remove(os.path.join(out, f))
for k, v in cells.items():
    with open(os.path.join(out, k + ".json"), "w", encoding="utf-8") as fh:
        json.dump(v, fh, ensure_ascii=False, separators=(",", ":"))

places = json.load(open(os.path.join(src, "places.json"), encoding="utf-8"))["places"]
plist = [[fix(p[0]), round(p[1], 4), round(p[2], 4), p[7] or 0] for p in places if p[6] in ("city", "town", "village")]
plist.sort(key=lambda p: -p[3])
with open(os.path.join(www, "places.json"), "w", encoding="utf-8") as fh:
    json.dump({"cell": CELL, "attribution": "© OpenStreetMap contributors (ODbL)", "places": plist}, fh, ensure_ascii=False, separators=(",", ":"))

print("celle", len(cells), "negozi", sum(kept.values()), dict(kept), "comuni", len(plist))
