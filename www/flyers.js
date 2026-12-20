"use strict";
// Offerte dei VOLANTINI dei negozi (anche quelli in PDF), trascritte da PromoQui.
// PromoQui blocca i server, quindi le legge direttamente l'app (Windows e Android) dal computer o telefono dell'utente.
window.PAFlyers = (() => {
  // Pagine di PromoQui che esistono davvero (controllate il 20/12/2026; quelle inesistenti davano errore 404).
  const KEYWORDS = ["pannolini", "salviettine", "omogeneizzati", "latte-in-polvere", "pastina", "biscotti-plasmon", "biberon",
    "passeggini", "seggiolini-auto", "lego", "peluche", "bambole", "puzzle", "plasmon", "mellin", "humana", "aptamil", "pampers",
    "huggies", "chicco", "fissan", "mustela", "abbigliamento-bambini", "abbigliamento-neonato"];
  const CITIES = { roma: [41.9, 12.49], milano: [45.46, 9.19], napoli: [40.85, 14.27], torino: [45.07, 7.69], palermo: [38.12, 13.36],
    bari: [41.12, 16.87], firenze: [43.77, 11.25], bologna: [44.49, 11.34], cagliari: [39.22, 9.12], sassari: [40.73, 8.56],
    catania: [37.5, 15.09], verona: [45.44, 10.99], genova: [44.41, 8.93], venezia: [45.44, 12.33], pescara: [42.46, 14.21],
    "reggio-calabria": [38.11, 15.65], perugia: [43.11, 12.39], trieste: [45.65, 13.78], ancona: [43.62, 13.52], lecce: [40.35, 18.17] };
  const EXCLUDE = /adult|incontinen|\btena\b|assorbenti|\bcane\b|\bgatto\b|vino|birra|caff[eè]/i;
  const KIDS = /bimb|bamb|baby|neonat|infanzia|pannolin|omogeneizz|latte|pastin|biberon|ciucc|passeggin|seggiol|culla|lettin|gioc|lego|peluche|bambol|puzzle|plasmon|mellin|pampers|huggies|chicco|mustela|fissan|nidina|humana|aptamil|hipp|kids|junior|salviett|giocattol|pupazz|disney|frozen|paw patrol|peppa|bluey|barbie|playmobil/i;

  const native = () => !!(window.paFetch || window.Capacitor?.isNativePlatform?.());
  const withTimeout = (p, ms) => Promise.race([p, new Promise((_, rej) => setTimeout(() => rej(new Error("timeout")), ms))]);
  async function getText(url) {
    if (window.paFetch) return withTimeout(window.paFetch(url), 12000);            // Windows (Electron)
    const r = await withTimeout(fetch(url, { headers: { "Accept-Language": "it-IT,it;q=0.9" } }), 12000); // Android: fetch nativo di Capacitor
    if (!r.ok) throw new Error("HTTP " + r.status);
    return withTimeout(r.text(), 12000);
  }
  const num = (v) => { const d = (v && v.digits) || ""; const n = parseFloat(d.includes(",") ? d.replace(/\./g, "").replace(",", ".") : d); return isFinite(n) ? n : null; };
  const clean = (s) => { const t = document.createElement("textarea"); t.innerHTML = String(s || ""); return t.value.replace(/\s+/g, " ").trim(); };

  function parse(raw, kw, city) {
    const m = raw.match(/<script id="__NEXT_DATA__"[^>]*>([\s\S]*?)<\/script>/);
    if (!m) return [];
    let res;
    try { res = JSON.parse(m[1]).props.pageProps.apiResources; } catch { return []; }
    const gibs = [...(res.flyerGibsData?.flyerGibs || []), ...(res.offersTable?.flyerGibs || [])];
    const out = [];
    for (const g of gibs) {
      const s = g.settings || {}, title = clean(g.title), desc = clean(g.description), store = clean(g.retailerName);
      const all = `${title} ${desc}`;
      if (!title || !store || EXCLUDE.test(all) || !KIDS.test(`${all} ${kw}`)) continue;
      const price = num(s.price_extended), old = num(s.starting_price);
      if (!price || price <= 0) continue;
      const fl = g.flyer || {};
      out.push({
        id: "volantino-" + g.id, name: (!desc || title.length > 40 ? title : `${title} – ${desc}`).slice(0, 140),
        category: guessCat(`${all} ${kw}`), price, oldPrice: old && old > price ? old : price, store, channel: "fisico",
        image: /^https:\/\//.test(g.image || "") ? g.image : "", startsAt: fl.start_date || null, endsAt: fl.end_date || null,
        sourceUrl: `https://next.promoqui.it/${g.retailerId}/${g.flyer_id}?productId=${g.id}`,
        sourceType: "Volantino del negozio", priceScope: "Prezzo del volantino · verificare nel punto vendita",
        territory: city ? `Zona ${city}` : "Italia", checkedAt: new Date().toISOString(), flyer: true,
      });
    }
    return out;
  }
  function guessCat(t) {
    const rules = [["Pannolini e igiene", /pannolin|salviett|shampoo|bagno|fissan|mustela|detergent/i], ["Alimentari", /omogeneizz|latte|pastin|biscott|liofilizz|merend|plasmon|mellin|hipp|nidina|humana|aptamil/i],
      ["Pappa e accessori", /biberon|ciucc|tettarell|seggiolon|pappa/i], ["Passeggini e viaggio", /passeggin|seggiolin|trio|navicell|ovetto/i],
      ["Cameretta", /culla|lettin|materass|box\b/i], ["Abbigliamento", /abbigliam|pigiam|body|tutin|scarp|calzin|felpa/i], ["Giochi", /gioc|lego|peluche|bambol|puzzle|costruz|playmobil|barbie/i]];
    for (const [c, r] of rules) if (r.test(t)) return c;
    return "Giochi";
  }
  function nearestCity(loc) {
    if (!loc) return null;
    let best = null, bd = Infinity;
    for (const [k, [la, lo]] of Object.entries(CITIES)) { const d = (la - loc.lat) ** 2 + (lo - loc.lon) ** 2; if (d < bd) { bd = d; best = k; } }
    return best;
  }
  async function collect(loc, onProgress) {
    if (!native()) return null;                       // nell'anteprima web non è possibile
    const city = nearestCity(loc);
    const jobs = KEYWORDS.flatMap((k) => [["", k], ...(city ? [[city, k]] : [])]);
    const found = new Map(); let done = 0, ok = 0;
    const deadline = Date.now() + 90000; // al massimo un minuto e mezzo
    const worker = async () => {
      while (jobs.length && Date.now() < deadline) {
        const [c, k] = jobs.shift();
        try { const raw = await getText(`https://www.promoqui.it/${c ? c + "/" : ""}offerte/${k}`); ok++; for (const p of parse(raw, k, c)) if (!found.has(p.id)) found.set(p.id, p); }
        catch { /* pagina non disponibile */ }
        onProgress?.(++done, done + jobs.length);
      }
    };
    await Promise.all(Array.from({ length: 5 }, worker));
    if (!ok) throw new Error("Volantini non raggiungibili");
    return { at: new Date().toISOString(), city, products: [...found.values()] };
  }
  return { collect, native, parse, KEYWORDS, CITIES };
})();
