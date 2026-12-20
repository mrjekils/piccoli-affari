"use strict";
{
  const CFG = window.PA_CONFIG || {};
  const CACHE_KEY = "pa.catalog.v1", FAV_KEY = "pa.favorites", FAVDATA_KEY = "pa.favdata", NOTIFIED_KEY = "pa.notified", LOC_KEY = "pa.location", FLY_KEY = "pa.flyers.v1";
  const PAGE = 48;
  const $ = (id) => document.getElementById(id);
  // Archivio grande (catalogo e volantini): IndexedDB, perché localStorage ha poco spazio (circa 5 MB).
  const big = (() => {
    let dbp = null;
    const db = () => dbp || (dbp = new Promise((ok, ko) => {
      const r = indexedDB.open("piccoli-affari", 1);
      r.onupgradeneeded = () => r.result.createObjectStore("kv");
      r.onsuccess = () => ok(r.result); r.onerror = () => ko(r.error);
    }));
    const tx = (mode, fn) => db().then((d) => new Promise((ok, ko) => { const t = d.transaction("kv", mode); const q = fn(t.objectStore("kv")); t.oncomplete = () => ok(q && q.result); t.onerror = () => ko(t.error); }));
    return {
      get: (k) => tx("readonly", (o) => o.get(k)).catch(() => undefined),
      set: (k, v) => tx("readwrite", (o) => o.put(v, k)).catch((e) => console.warn("Salvataggio non riuscito", e)),
    };
  })();
  const store = {
    get: (k, d) => { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch { return d; } },
    set: (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* spazio pieno */ } },
  };

  // Ogni categoria: due illustrazioni (piccola e grande) e il suo colore.
  const CAT_LOOK = {
    "Pannolini e igiene": ["🧷", "🦆", "#5bb4f5", "#3d8fe0"], "Abbigliamento": ["👕", "🧦", "#ff8fc0", "#f0609e"],
    "Alimentari": ["🫙", "🥄", "#ffa25c", "#f57a3a"], "Pappa e accessori": ["🍼", "🥣", "#ffc53d", "#f5a10c"],
    "Giochi": ["🧩", "🧸", "#b394f5", "#8b6ce6"], "Mamma": ["💕", "🎀", "#e683c0", "#c9579f"],
    "Passeggini e viaggio": ["🚼", "stroller", "#2fc2ab", "#14a08c"], "Cameretta": ["🌙", "🛏️", "#7f9dff", "#5874f0"],
    "Sicurezza e salute": ["🌡️", "🩹", "#f56b5f", "#d9473b"],
  };
  const KIND_LOOK = {
    "Infanzia": ["🍼", "#ffe3d6"], "Giocattoli": ["🧸", "#ece4ff"], "Farmacia": ["💊", "#dff5ef"], "Igiene e cura": ["🧴", "#e2f0fd"],
    "Supermercato": ["🛒", "#fff1c9"], "Abbigliamento bimbi": ["👕", "#ffe1ee"], "Grandi magazzini": ["🏬", "#e9e9f2"],
    "Casa e varietà": ["🏠", "#f2ece3"], "Negozio": ["🏪", "#efefef"],
  };
  const ONLINE = new Set((CFG.onlineOnly || []).map((s) => s.toLowerCase()));

  // All'avvio si parte sempre da tutta Italia (loc: null), anche se prima era stato scelto un paese.
  const state = {
    products: [], updatedAt: null, cat: "", q: "", store: "", ch: "", sort: "discount", onlyDeals: false,
    favOnly: false, shown: 0, list: [], fav: new Set(store.get(FAV_KEY, [])),
    loc: null, radius: store.get("pa.radius", 10), local: null, all: [], storeSet: null, nearShown: [], kind: "", stores: [], places: null,
  };

  // Alcuni testi delle fonti arrivano con la codifica rovinata (es. "TigotÃ ").
  const CP = { "€": 0x80, "‚": 0x82, "ƒ": 0x83, "„": 0x84, "…": 0x85, "†": 0x86, "‡": 0x87, "ˆ": 0x88, "‰": 0x89, "Š": 0x8a, "‹": 0x8b, "Œ": 0x8c, "Ž": 0x8e, "‘": 0x91, "’": 0x92, "“": 0x93, "”": 0x94, "•": 0x95, "–": 0x96, "—": 0x97, "˜": 0x98, "™": 0x99, "š": 0x9a, "›": 0x9b, "œ": 0x9c, "ž": 0x9e, "Ÿ": 0x9f };
  const fix = (s) => {
    if (typeof s !== "string" || !/[ÃÂâ][\u0080-\u00ff€™œ]/.test(s)) return s;
    if ([...s].some((c) => !(c in CP) && c.charCodeAt(0) > 255)) return s;
    try { return new TextDecoder("utf-8", { fatal: true }).decode(Uint8Array.from([...s].map((c) => CP[c] ?? c.charCodeAt(0)))); }
    catch { return s; }
  };
  const norm = (s) => (s || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  const eur = new Intl.NumberFormat("it-IT", { style: "currency", currency: "EUR" });
  const discount = (p) => (p.oldPrice && p.price && p.oldPrice > p.price) ? Math.round((1 - p.price / p.oldPrice) * 100) : 0;
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };

  /* ---------- Catalogo ---------- */
  function prepare(catalog) {
    const now = Date.now();
    const products = (catalog.products || [])
      .filter((p) => p && p.name && typeof p.price === "number" && !p.demo)
      .filter((p) => !p.endsAt || Date.parse(p.endsAt) >= now - 864e5)
      .filter((p) => !p.checkedAt || now - Date.parse(p.checkedAt) < 21 * 864e5)
      .map((p) => ({ ...p, name: fix(p.name), store: fix(p.store) || "Negozio" }))
      .filter((p) => PASearch.isKid(p.name, p.store)) // via gli articoli che non sono per bambini o neonati
      .map((p) => {
        const name = p.name, st = p.store, category = PASearch.classify(name, st, fix(p.category) || "Altro");
        const ch = p.channel === "online" || ONLINE.has(st.toLowerCase()) ? "online" : p.flyer ? "volantino" : "fisico";
        return { ...p, name, store: st, category, ch, d: discount(p), ...PASearch.index(name, p.brand), g: PASearch.groupKey(name), t: Date.parse(p.checkedAt) || 0 };
      });
    return { products, updatedAt: catalog.updatedAt || null };
  }
  function apply(data) {
    state.all = data.products; state.updatedAt = data.updatedAt;
    state.vocab = new Set(); for (const p of state.all) for (const w of p.stems) state.vocab.add(w);
    if (state.loc && state.stores.length) matchStores();
    applyVisible();
    try { checkExpiring(); } catch (err) { console.error(err); }
  }
  // Offerte visibili: con un paese scelto, solo quelle dei volantini dei negozi presenti in zona (niente negozi online).
  function applyVisible() {
    const ed = nearestEdition();
    state.products = state.loc ? state.all.filter((p) => p.ch === "volantino" && state.local && state.local.has(p.store) && editionOk(p, ed)) : state.all;
    $("channel").hidden = !!state.loc;
    if (state.loc) state.ch = "";
    buildTiles(); buildFilters(); if (view === "results") render(); if (view === "nearby") renderStores();
    setStatus(); placeUI();
  }
  // Abbinamento tra il nome del negozio dell'offerta e i negozi della zona.
  // Si confrontano parole intere: "Conad" va con "Conad City", ma "Ipercoop" NON va con "Coop".
  const squash = (x) => norm(x).replace(/[^a-z0-9]/g, "");
  const GENERIC = new Set(["farmacia", "parafarmacia", "supermercato", "market", "minimarket", "alimentari", "tabacchi", "negozio", "store", "discount", "iper", "super"]);
  const NOISE = new Set(["e", "di", "la", "il", "lo", "le", "del", "della", "srl", "spa", "snc", "sas", "the"]);
  const toks = (x) => norm(x).replace(/&/g, " e ").split(/[^a-z0-9]+/).filter((w) => w && !NOISE.has(w));
  function sameShop(offer, shopNames) {
    const o = toks(offer); if (!o.length || (o.length === 1 && GENERIC.has(o[0]))) return false;
    const so = squash(offer);
    return shopNames.some((n) => { if (!n) return false; if (squash(n) === so) return true; const t = new Set(toks(n)); return o.every((w) => t.has(w)); });
  }
  // Edizione locale del volantino: un'offerta letta per un'altra città non vale qui.
  function nearestEdition() {
    const C = window.PAFlyers && window.PAFlyers.CITIES; if (!C || !state.loc) return null;
    let best = null, bd = Infinity;
    for (const [k, [la, lo]] of Object.entries(C)) { const d = (la - state.loc.lat) ** 2 + (lo - state.loc.lon) ** 2; if (d < bd) { bd = d; best = k; } }
    return best;
  }
  const editionOk = (p, ed) => !/^Zona /.test(p.territory || "") || p.territory.slice(5).toLowerCase() === ed;
  function matchStores() {
    const names = [...new Set(state.all.filter((p) => p.ch === "volantino").map((p) => p.store))];
    for (const s of state.stores) s.offers = names.filter((n) => sameShop(n, [s.chain || "", s.name]));
    state.local = new Set(state.stores.flatMap((s) => s.offers));
  }
  let localReq = 0;
  async function updateLocal() {
    const id = ++localReq;
    if (!state.loc) { state.local = null; state.stores = []; applyVisible(); return; }
    const stores = await loadStores();
    if (id !== localReq) return;
    state.stores = stores; matchStores(); applyVisible();
  }
  function placeUI() {
    const has = !!state.loc;
    $("placeNow").hidden = !has;
    if (has) { $("placeName").textContent = state.loc.name; $("placeRadius").value = String(state.radius); }
    const withOff = state.stores.filter((s) => s.offers && s.offers.length).length;
    $("nearBtn").hidden = !has;
    if (has) {
      $("nearBtnTitle").textContent = `Negozi con offerte vicino a ${state.loc.name}`;
      $("nearBtnSub").textContent = state.stores.length ? `${withOff} ${withOff === 1 ? "negozio" : "negozi"} entro ${state.radius} km` : "Cerco i negozi…";
    }
  }
  function ago(iso) {
    if (!iso) return "data sconosciuta";
    const m = Math.round((Date.now() - Date.parse(iso)) / 6e4);
    if (m < 2) return "adesso";
    if (m < 60) return `${m} min fa`;
    const h = Math.round(m / 60);
    if (h < 24) return `${h} ${h === 1 ? "ora" : "ore"} fa`;
    const d = Math.round(h / 24);
    return d === 1 ? "ieri" : `${d} giorni fa`;
  }
  function setStatus(error) {
    const it = (x) => x.toLocaleString("it-IT", { useGrouping: "always" });
    const n = state.products.length;
    const txt = state.loc ? `${it(n)} ${n === 1 ? "offerta" : "offerte"} a volantino vicino a ${state.loc.name}` : `${it(n)} offerte`;
    $("homeStatus").textContent = error ? `${error} Offerte del ${ago(state.updatedAt)}` : `${txt} · aggiornate ${ago(state.updatedAt)}`;
  }
  async function fetchCatalog() {
    const urls = [CFG.catalogUrl, CFG.bundledCatalog || "catalog.json"].filter(Boolean);
    let lastErr;
    for (const url of urls) {
      try {
        const ctrl = new AbortController();
        const timer = setTimeout(() => ctrl.abort(), 30000);
        const res = await fetch(url + (url.includes("?") ? "&" : "?") + "t=" + Date.now(), { signal: ctrl.signal, cache: "no-store" });
        clearTimeout(timer);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const json = await res.json();
        if (!Array.isArray(json.products)) throw new Error("catalogo non valido");
        return json;
      } catch (e) { lastErr = e; }
    }
    throw lastErr;
  }
  let base = null, flyers = null, srvFlyers = null;
  // Volantini letti dal server (tutta Italia) + quelli letti dall'app per la zona scelta, senza doppioni.
  async function fetchServerFlyers() {
    for (const url of [CFG.flyersUrl, "flyers.json"].filter(Boolean)) {
      try {
        const ctrl = new AbortController(), timer = setTimeout(() => ctrl.abort(), 20000);
        const r = await fetch(url + "?t=" + Date.now(), { signal: ctrl.signal, cache: "no-store" }); clearTimeout(timer);
        if (!r.ok) continue;
        const j = await r.json();
        if (!Array.isArray(j.products)) continue;
        if (!srvFlyers || !srvFlyers.at || Date.parse(j.at) >= Date.parse(srvFlyers.at)) { srvFlyers = j; big.set("pa.srvflyers.v1", j); }
        return;
      } catch { /* si riprova con il file incluso nell'app */ }
    }
  }
  function rebuild() {
    if (!base) return;
    const seen = new Set(), extra = [];
    for (const p of [...((flyers && flyers.products) || []), ...((srvFlyers && srvFlyers.products) || [])]) if (!seen.has(p.id)) { seen.add(p.id); extra.push(p); }
    apply(prepare({ ...base, products: base.products.concat(extra) }));
  }
  let flyersBusy = false;
  async function refreshFlyers(force) {
    const P = window.PAFlyers;
    if (!P || !P.native() || flyersBusy) return;
    if (!force && flyers && Date.now() - Date.parse(flyers.at) < 6 * 36e5) return;
    flyersBusy = true; if (state.loc) buildTiles();
    const st = $("homeStatus");
    try {
      const res = await P.collect(state.loc, (d, t) => { st.textContent = `Leggo i volantini dei negozi… ${d}/${t}`; });
      if (res) { flyers = res; big.set(FLY_KEY, res); }
    } catch { /* volantini non raggiungibili: restano gli ultimi letti */ }
    flyersBusy = false;
    try { rebuild(); setStatus(); } catch (err) { console.error("Errore nel mostrare i volantini", err); }
  }
  async function refresh(e) {
    const manual = !!e;
    const btn = $("refresh");
    if (btn.disabled) return;
    btn.disabled = true; btn.classList.add("busy"); btn.querySelector(".label").textContent = "Aggiorno…";
    let json = null;
    const srv = fetchServerFlyers();
    try { json = await fetchCatalog(); }
    catch { setStatus(navigator.onLine === false ? "Sei offline." : "Aggiornamento non riuscito."); }
    await srv;
    if (json) {
      if (!base || !json.updatedAt || !base.updatedAt || Date.parse(json.updatedAt) >= Date.parse(base.updatedAt)) {
        base = json; big.set(CACHE_KEY, json);
      }
      // Un errore nel disegnare la pagina non deve sembrare un aggiornamento fallito.
      try { rebuild(); } catch (err) { console.error("Errore nel mostrare le offerte", err); }
    } else if (base) { try { rebuild(); setStatus(navigator.onLine === false ? "Sei offline." : "Aggiornamento non riuscito."); } catch {} }
    // Il catalogo è pronto: il pulsante torna subito disponibile, i volantini si leggono in sottofondo.
    btn.disabled = false; btn.classList.remove("busy"); btn.querySelector(".label").textContent = "Aggiorna";
    refreshFlyers(manual);
  }

  /* ---------- Home ---------- */
  function catCounts() {
    const m = new Map();
    for (const p of state.products) m.set(p.category, (m.get(p.category) || 0) + 1);
    return [...m].sort((a, b) => b[1] - a[1]);
  }
  // Disegno del passeggino (non esiste un'emoji adatta).
  function stroller() {
    const ns = "http://www.w3.org/2000/svg", svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", "0 0 64 64"); svg.setAttribute("class", "em l svg");
    const parts = [
      ["path", { d: "M10 30a22 22 0 0 1 22-22v22z", fill: "#ffb3cf" }],
      ["path", { d: "M32 30H10c0 9 7 16 17 16h10c7 0 13-6 13-14v-2z", fill: "#ffffff" }],
      ["path", { d: "M50 32V18c0-3 2-5 5-5h3", fill: "none", stroke: "#3c4a5a", "stroke-width": "3.5", "stroke-linecap": "round" }],
      ["circle", { cx: "20", cy: "53", r: "6", fill: "#3c4a5a" }], ["circle", { cx: "20", cy: "53", r: "2.4", fill: "#cfd8e3" }],
      ["circle", { cx: "42", cy: "53", r: "6", fill: "#3c4a5a" }], ["circle", { cx: "42", cy: "53", r: "2.4", fill: "#cfd8e3" }],
    ];
    for (const [tag, at] of parts) { const n = document.createElementNS(ns, tag); for (const k in at) n.setAttribute(k, at[k]); svg.append(n); }
    return svg;
  }
  function buildTiles() {
    const box = $("catTiles");
    const counts = catCounts();
    if (!counts.length && state.loc) {
      const reading = flyersBusy ? "Sto leggendo i volantini della zona, attendi qualche secondo. " : "";
      const p = el("p", "note-empty", `${reading}Per ora nessuna offerta a volantino nei negozi entro ${state.radius} km da ${state.loc.name}. Prova ad aumentare la distanza qui sopra.`);
      const b = el("button", "btn sun", "🇮🇹 Torna a tutta Italia"); b.type = "button"; b.addEventListener("click", () => $("placeClear").click());
      box.replaceChildren(p, b); return;
    }
    box.replaceChildren(...counts.map(([c, n]) => {
      const [e1, e2, c1, c2] = CAT_LOOK[c] || ["🎈", "🎁", "#ff8a7a", "#ff6b57"];
      const b = el("button", "tile"); b.type = "button"; b.style.background = `linear-gradient(150deg,${c1},${c2})`; b.dataset.cat = c;
      const art = el("span", "art"); art.setAttribute("aria-hidden", "true"); art.append(el("span", "em s", e1), e2 === "stroller" ? stroller() : el("span", "em l", e2));
      const foot = el("span", "foot"); foot.append(el("small", null, `${n.toLocaleString("it-IT")} offerte`), el("span", "go", "›"));
      b.append(art, el("b", null, c), foot);
      return b;
    }));
  }

  /* ---------- Risultati ---------- */
  function buildFilters() {
    const cats = $("cats");
    const mk = (value, label, n) => {
      const b = el("button", "chip" + (state.cat === value ? " active" : ""), label); b.type = "button"; b.dataset.cat = value;
      b.append(el("small", null, n)); return b;
    };
    cats.replaceChildren(mk("", "Tutte", state.products.length), ...catCounts().map(([c, n]) => mk(c, c, n)));
    const stores = new Map();
    for (const p of state.products) stores.set(p.store, (stores.get(p.store) || 0) + 1);
    const sel = $("store");
    sel.replaceChildren(new Option("Tutti i negozi", ""), ...[...stores].sort((a, b) => a[0].localeCompare(b[0], "it")).map(([s, n]) => new Option(`${s} (${n})`, s)));
    sel.value = stores.has(state.store) ? state.store : ""; state.store = sel.value;
  }
  function syncControls() {
    $("q").value = state.q; $("clearQ").hidden = !state.q;
    $("store").value = state.store; $("onlyDeals").checked = state.onlyDeals; $("sort").value = state.sort;
    $("cats").querySelectorAll(".chip").forEach((c) => c.classList.toggle("active", c.dataset.cat === state.cat));
    $("channel").querySelectorAll("button").forEach((b) => b.classList.toggle("on", b.dataset.ch === state.ch));
  }
  function filtered() {
    const qt = PASearch.query(state.q, state.vocab);
    const list = [];
    for (const p of (state.favOnly ? state.all : state.products)) {
      if ((state.favOnly && !state.fav.has(p.id)) || (state.cat && p.category !== state.cat) ||
        (state.store && p.store !== state.store) || (state.storeSet && !state.storeSet.has(p.store)) || (state.ch && (state.ch === "online" ? p.ch === "volantino" : p.ch !== state.ch)) ||
        (state.onlyDeals && !(p.d > 0))) continue;
      const sc = PASearch.score(p, qt);
      if (sc > 0) { p.sc = sc; list.push(p); }
    }
    const by = {
      discount: (a, b) => b.d - a.d || a.price - b.price, price: (a, b) => a.price - b.price,
      recent: (a, b) => b.t - a.t, name: (a, b) => a.name.localeCompare(b.name, "it"),
    }[state.sort];
    list.sort(qt.length ? (a, b) => b.sc - a.sc || by(a, b) : by);
    // Lo stesso articolo venduto da più negozi diventa una scheda sola, con il prezzo migliore davanti.
    const groups = new Map();
    for (const p of list) { const k = p.g || p.id; if (!groups.has(k)) groups.set(k, []); groups.get(k).push(p); }
    return [...groups.values()].map((items) => items.sort((a, b) => a.price - b.price));
  }
  // Sulle schede: "Volantino" per gli articoli del volantino, "Online" per tutto il resto (offerte lette dai siti dei negozi).
  const kindLabel = (p) => p.ch === "volantino" ? "📰 Volantino" : "🌐 Online";
  // Articoli del volantino: si apre l'immagine dentro l'app. Articoli online: si apre la pagina del negozio.
  function link(a, p) {
    if (p.ch === "volantino") {
      a.href = "#"; a.addEventListener("click", (e) => { e.preventDefault(); showFlyer(p); });
    } else { a.href = /^https:\/\//.test(p.sourceUrl || "") ? p.sourceUrl : "#"; a.target = "_blank"; a.rel = "noopener noreferrer"; }
  }
  function showFlyer(p) {
    const d = $("pic"), box = $("picImg");
    if ($("cmp").open) $("cmp").close();
    box.replaceChildren();
    if (p.image && /^https:\/\//.test(p.image)) {
      const img = el("img"); img.alt = p.name; img.referrerPolicy = "no-referrer"; img.src = p.image;
      img.addEventListener("error", () => img.replaceWith(el("span", "ph", "🧸")));
      box.append(img);
    } else box.append(el("span", "ph", "🧸"));
    $("picName").textContent = p.name;
    const pr = $("picPrice"); pr.replaceChildren(el("span", "price", eur.format(p.price)));
    if (p.d > 0) pr.append(el("span", "old", eur.format(p.oldPrice)), el("span", "badge-in", `-${p.d}%`));
    const when = p.endsAt ? " · fino al " + new Date(p.endsAt).toLocaleDateString("it-IT", { day: "numeric", month: "long" }) : "";
    $("picMeta").textContent = `📰 Volantino ${p.store}${when}`;
    d.showModal ? d.showModal() : d.setAttribute("open", "");
  }
  function card(items) {
    const p = items[0];
    const c = el("article", "card");
    const a = el("a"); link(a, p); a.title = p.name;
    const th = el("div", "thumb");
    if (p.image && /^https:\/\//.test(p.image)) {
      const img = el("img"); img.loading = "lazy"; img.decoding = "async"; img.alt = ""; img.referrerPolicy = "no-referrer"; img.src = p.image;
      img.addEventListener("error", () => img.replaceWith(el("span", "ph", "🧸")));
      th.append(img);
    } else th.append(el("span", "ph", "🧸"));
    const body = el("div", "body");
    const pr = el("div", "prices"); pr.append(el("span", "price", eur.format(p.price)));
    if (p.d > 0) pr.append(el("span", "old", eur.format(p.oldPrice)));
    const meta = el("div", "meta");
    meta.append(el("span", "store", p.store), el("span", "kind " + (p.ch === "volantino" ? "vol" : "onl"), kindLabel(p)));
    body.append(el("div", "name", p.name), pr, meta);
    const shops = new Set(items.map((x) => x.store));
    if (shops.size > 1) {
      const cmp = el("button", "compare", `In ${shops.size} negozi · confronta prezzi`); cmp.type = "button";
      cmp.addEventListener("click", (e) => { e.preventDefault(); e.stopPropagation(); compare(items); });
      body.append(cmp);
    }
    if (p.endsAt) {
      const d = daysLeft(p.endsAt);
      body.append(el("div", "meta" + (d <= 1 ? " ending" : ""), d === 0 ? "⏰ Scade oggi" : d === 1 ? "⏰ Scade domani" : "Fino al " + new Date(p.endsAt).toLocaleDateString("it-IT", { day: "numeric", month: "short" })));
    }
    a.append(th, body); c.append(a);
    if (p.d > 0) c.append(el("span", "badge", `-${p.d}%`));
    const on = state.fav.has(p.id);
    const f = el("button", "fav" + (on ? " on" : ""), "♥"); f.type = "button"; f.dataset.fav = p.id;
    f.setAttribute("aria-label", on ? "Togli dai preferiti" : "Aggiungi ai preferiti"); f.setAttribute("aria-pressed", on);
    c.append(f);
    return c;
  }
  function compare(items) {
    const d = $("cmp"), list = $("cmpList");
    $("cmpTitle").textContent = items[0].name;
    list.replaceChildren(...items.map((x) => {
      const li = el("li"), a = el("a");
      link(a, x);
      const left = el("span", "cmp-shop"); left.append(el("b", null, x.store), el("small", null, kindLabel(x)));
      const right = el("span", "cmp-price", eur.format(x.price));
      if (x.d > 0) right.append(el("small", "old", eur.format(x.oldPrice)));
      a.append(left, right); li.append(a); return li;
    }));
    d.showModal ? d.showModal() : d.setAttribute("open", "");
  }
  function render() {
    syncControls();
    state.list = filtered(); state.shown = 0;
    $("grid").replaceChildren();
    const n = state.list.length;
    $("count").textContent = state.favOnly ? `${n} ${n === 1 ? "preferito" : "preferiti"}` : `${n.toLocaleString("it-IT")} ${n === 1 ? "articolo" : "articoli"} in offerta`;
    $("empty").hidden = n > 0 || !state.products.length;
    $("emptyMsg").textContent = state.favOnly && !state.fav.size ? "Tocca ♥ su un'offerta per salvarla qui."
      : state.ch === "volantino" && !state.products.some((p) => p.ch === "volantino") ? "Le offerte dei volantini si caricano dopo “Aggiorna” nell'app (servono 10-20 secondi)."
     
      : "Nessuna offerta trovata.";
    $("favCount").textContent = state.fav.size || "";
    more();
  }
  function more() {
    const next = state.list.slice(state.shown, state.shown + PAGE);
    const frag = document.createDocumentFragment(); next.forEach((g) => frag.append(card(g)));
    $("grid").append(frag); state.shown += next.length;
    $("more").hidden = state.shown >= state.list.length;
  }
  function openResults(opts = {}) {
    Object.assign(state, { cat: "", q: "", store: "", storeSet: null, ch: "", onlyDeals: false, favOnly: false }, opts);
    go(state.favOnly ? "preferiti" : "offerte");
  }

  /* ---------- Negozi vicini ---------- */
  const R = 6371;
  const dist = (a, b, c, d) => { const r = Math.PI / 180, x = Math.sin((c - a) * r / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin((d - b) * r / 2) ** 2; return 2 * R * Math.asin(Math.sqrt(x)); };
  const cellCache = new Map();
  async function loadCell(key) {
    if (!cellCache.has(key)) cellCache.set(key, fetch(`stores/${key}.json`).then((r) => r.ok ? r.json() : []).catch(() => []));
    return cellCache.get(key);
  }
  async function loadStores() {
    const { lat, lon } = state.loc, r = state.radius, C = 1;
    const dLat = r / 111, dLon = r / (111 * Math.cos(lat * Math.PI / 180));
    const keys = [];
    for (let a = Math.floor((lat - dLat) / C); a <= Math.floor((lat + dLat) / C); a++)
      for (let b = Math.floor((lon - dLon) / C); b <= Math.floor((lon + dLon) / C); b++) keys.push(`${a}_${b}`);
    const cells = await Promise.all(keys.map(loadCell));
    return cells.flat().map(([name, la, lo, kind, addr, chain]) => ({ name, lat: la, lon: lo, kind, addr, chain, km: dist(lat, lon, la, lo) }))
      .filter((s) => s.km <= r).sort((a, b) => a.km - b.km);
  }
  async function showNearby() {
    if (!state.loc) { go("home"); return; }
    $("nearTitle").textContent = `Negozi con offerte a ${state.loc.name}`;
    if (!state.stores.length) { $("nearCount").textContent = "Cerco i negozi…"; $("nearList").replaceChildren(); await updateLocal(); }
    renderStores();
  }
  function renderStores() {
    if (!state.loc) return;
    const count = (s) => state.products.filter((p) => s.offers.includes(p.store)).length;
    const list = state.stores.filter((s) => s.offers && s.offers.length && count(s) > 0);
    $("nearCount").textContent = list.length ? `${list.length} negozi con offerte entro ${state.radius} km` : `Nessun negozio con offerte entro ${state.radius} km: aumenta la distanza dalla Home.`;
    $("nearList").replaceChildren(...list.slice(0, 200).map((s, i) => {
      const [em, bg] = KIND_LOOK[s.kind] || ["🏪", "#efefef"];
      const li = el("li", "st");
      const ico = el("span", "ico", em); ico.style.background = bg; ico.setAttribute("aria-hidden", "true");
      const info = el("div", "info");
      info.append(el("h3", null, s.name), el("p", "addr", [s.kind, s.addr].filter(Boolean).join(" · ")));
      const row = el("div", "row");
      const n = count(s);
      const b = el("button", "offers", `Vedi ${n} ${n === 1 ? "offerta" : "offerte"}`); b.type = "button"; b.dataset.i = i; row.append(b);
      const map = el("a", null, "🗺️ Mappa"); map.href = `https://www.google.com/maps/search/?api=1&query=${s.lat},${s.lon}`; map.target = "_blank"; map.rel = "noopener noreferrer";
      row.append(map);
      row.append(el("span", "dist", s.km < 1 ? `${Math.round(s.km * 1000)} m` : `${s.km.toFixed(1).replace(".", ",")} km`));
      info.append(row); li.append(ico, info);
      return li;
    }));
    state.nearShown = list;
  }
  function setLocation(loc) {
    const changed = !state.loc || Math.abs(state.loc.lat - loc.lat) + Math.abs(state.loc.lon - loc.lon) > 0.5;
    state.loc = loc; store.set(LOC_KEY, loc); state.stores = [];
    $("cityQ").value = ""; $("cityQ").placeholder = "Cambia paese";
    updateLocal();
    if (changed) refreshFlyers(true); // offerte dei volantini della nuova zona
  }

  async function loadPlaces() {
    if (!state.places) {
      const j = await fetch("places.json").then((r) => r.json());
      state.places = j.places.map(([n, la, lo, pop]) => ({ n, k: norm(n), la, lo, pop }));
    }
    return state.places;
  }
  let citySel = -1, cityMatches = [];
  async function suggestCities() {
    const q = norm($("cityQ").value.trim());
    const list = $("cityList");
    if (q.length < 2) { list.hidden = true; return; }
    const places = await loadPlaces();
    cityMatches = places.filter((p) => p.k.startsWith(q)).slice(0, 8);
    if (cityMatches.length < 8) cityMatches.push(...places.filter((p) => !p.k.startsWith(q) && p.k.includes(q)).slice(0, 8 - cityMatches.length));
    citySel = -1;
    list.replaceChildren(...cityMatches.map((p, i) => { const li = el("li", null, p.n); li.setAttribute("role", "option"); li.dataset.i = i; return li; }));
    if (!cityMatches.length) list.replaceChildren(el("li", null, "Nessun comune trovato"));
    list.hidden = false;
  }
  async function searchCity() {
    clearTimeout(cTimer);
    const sel = citySel;
    if (sel < 0 || !cityMatches[sel]) await suggestCities();
    if (cityMatches.length) pickCity(sel >= 0 && cityMatches[sel] ? sel : 0);
    else $("gpsMsg").textContent = $("cityQ").value.trim().length < 2 ? "Scrivi almeno due lettere del comune." : "Comune non trovato: controlla come è scritto.";
  }
  function pickCity(i) {
    $("gpsMsg").textContent = "";
    const p = cityMatches[i]; if (!p) return;
    $("cityList").hidden = true; $("cityQ").value = p.n;
    setLocation({ name: p.n, lat: p.la, lon: p.lo });
  }

  /* ---------- Avvisi: preferiti che stanno per scadere ---------- */
  let favData = store.get(FAVDATA_KEY, {});
  const dayStart = (d) => { const x = new Date(d); x.setHours(0, 0, 0, 0); return x.getTime(); };
  // Giorni che mancano alla fine dell'offerta: 1 = scade domani, 0 = scade oggi.
  const daysLeft = (endsAt) => Math.round((dayStart(endsAt) - dayStart(Date.now())) / 864e5);
  const hashId = (s) => { let h = 7; for (const c of s) h = (h * 31 + c.charCodeAt(0)) | 0; return Math.abs(h) % 2000000000 + 1; };
  // Sul telefono l'avviso arriva anche ad app chiusa (notifica programmata); su Windows arriva quando l'app è aperta.
  const Reminders = {
    plugin: () => window.Capacitor?.isNativePlatform?.() && window.Capacitor.Plugins?.LocalNotifications,
    async schedule(id, f) {
      const LN = this.plugin(); if (!LN || !f.endsAt) return;
      const at = new Date(dayStart(f.endsAt) - 864e5); at.setHours(9, 0, 0, 0);
      if (at.getTime() < Date.now()) return;
      try {
        const perm = await LN.requestPermissions(); if (perm.display !== "granted") return;
        await LN.schedule({ notifications: [{ id: hashId(id), title: "⏰ Domani scade un tuo preferito", body: `${f.name} · ${f.store} · ${eur.format(f.price)}`, schedule: { at, allowWhileIdle: true } }] });
      } catch (e) { console.warn("Notifica non programmata", e); }
    },
    async cancel(id) { const LN = this.plugin(); if (!LN) return; try { await LN.cancel({ notifications: [{ id: hashId(id) }] }); } catch {} },
  };
  function checkExpiring() {
    // aggiorna le date dei preferiti con quelle del catalogo più recente
    for (const id of state.fav) { const p = state.all.find((x) => x.id === id); if (p) favData[id] = { name: p.name, store: p.store, price: p.price, endsAt: p.endsAt || null }; }
    for (const id of Object.keys(favData)) if (!state.fav.has(id)) delete favData[id];
    // i preferiti scaduti da più di 3 giorni si tolgono da soli
    for (const id of [...state.fav]) { const f = favData[id]; if (f && f.endsAt && daysLeft(f.endsAt) < -3) { state.fav.delete(id); delete favData[id]; } }
    store.set(FAV_KEY, [...state.fav]);
    store.set(FAVDATA_KEY, favData);
    const soon = [...state.fav].map((id) => [id, favData[id]]).filter(([, f]) => f && f.endsAt && daysLeft(f.endsAt) >= 0 && daysLeft(f.endsAt) <= 1);
    $("favCount").textContent = state.fav.size || "";
    $("favAlert").hidden = !soon.length;
    const notified = store.get(NOTIFIED_KEY, {});
    const fresh = soon.filter(([id, f]) => notified[id] !== f.endsAt);
    if (!fresh.length) return;
    const box = $("toastList");
    box.replaceChildren(...fresh.map(([, f]) => {
      const li = el("li"); const d = daysLeft(f.endsAt);
      li.append(el("b", null, f.name), el("span", null, `${f.store} · ${eur.format(f.price)} · ${d === 0 ? "scade oggi" : "scade domani"}`));
      return li;
    }));
    $("toastTitle").textContent = fresh.length === 1 ? "⏰ Un tuo preferito sta per scadere" : `⏰ ${fresh.length} preferiti stanno per scadere`;
    $("toast").hidden = false;
    if (window.paDesktop && "Notification" in window) {
      try { new Notification($("toastTitle").textContent, { body: fresh.map(([, f]) => f.name).join("\n") }); } catch {}
    }
    for (const [id, f] of fresh) notified[id] = f.endsAt;
    store.set(NOTIFIED_KEY, notified);
  }
  $("toastClose").addEventListener("click", () => { $("toast").hidden = true; });
  $("toastGo").addEventListener("click", () => { $("toast").hidden = true; state.favOnly = true; go("preferiti"); });
  setInterval(() => { try { checkExpiring(); } catch {} }, 60 * 6e4);

  /* ---------- Navigazione ---------- */
  let view = "home";
  const ROUTES = { "": "home", home: "home", offerte: "results", preferiti: "results", vicino: "nearby" };
  function go(hash) { if (location.hash.slice(1) === hash) route(); else location.hash = hash; }
  function route() {
    const h = location.hash.slice(1);
    view = ROUTES[h] || "home";
    if (h === "preferiti") state.favOnly = true; else if (h === "offerte") state.favOnly = false;
    for (const v of ["home", "results", "nearby"]) $(v).hidden = v !== view;
    document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active",
      t.dataset.go === (view === "results" ? (state.favOnly ? "fav" : "results") : view)));
    window.scrollTo({ top: 0 });
    if (view === "results") render();
    if (view === "nearby") showNearby();
  }

  /* ---------- Eventi ---------- */
  $("homeSearch").addEventListener("submit", (e) => { e.preventDefault(); openResults({ q: $("homeQ").value.trim() }); });
  $("catTiles").addEventListener("click", (e) => { const t = e.target.closest(".tile"); if (t) openResults({ cat: t.dataset.cat }); });
  $("refresh").addEventListener("click", refresh);
  document.addEventListener("click", (e) => {
    const g = e.target.closest("[data-go]"); if (!g) return;
    const to = g.dataset.go;
    if (to === "home") go("home");
    else if (to === "vicino") go("vicino");
    else if (to === "fav") { state.favOnly = true; go("preferiti"); }
    else { state.favOnly = false; go("offerte"); }
  });
  let qTimer;
  $("q").addEventListener("input", (e) => { $("clearQ").hidden = !e.target.value; clearTimeout(qTimer); qTimer = setTimeout(() => { state.q = e.target.value; render(); }, 120); });
  $("resSearch").addEventListener("submit", (e) => { e.preventDefault(); state.q = $("q").value; render(); $("q").blur(); });
  $("clearQ").addEventListener("click", () => { state.q = ""; render(); $("q").focus(); });
  $("cats").addEventListener("click", (e) => { const b = e.target.closest(".chip"); if (b) { state.cat = b.dataset.cat; render(); } });
  $("channel").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) { state.ch = b.dataset.ch; render(); } });
  $("sort").addEventListener("change", (e) => { state.sort = e.target.value; render(); });
  $("store").addEventListener("change", (e) => { state.store = e.target.value; render(); });
  $("onlyDeals").addEventListener("change", (e) => { state.onlyDeals = e.target.checked; render(); });
  $("reset").addEventListener("click", () => { Object.assign(state, { cat: "", q: "", store: "", ch: "", onlyDeals: false }); render(); });
  $("grid").addEventListener("click", (e) => {
    const f = e.target.closest(".fav"); if (!f) return;
    const id = f.dataset.fav;
    const item = state.all.find((x) => x.id === id);
    if (state.fav.has(id)) { state.fav.delete(id); delete favData[id]; Reminders.cancel(id); }
    else { state.fav.add(id); if (item) { favData[id] = { name: item.name, store: item.store, price: item.price, endsAt: item.endsAt || null }; Reminders.schedule(id, favData[id]); } }
    store.set(FAV_KEY, [...state.fav]); store.set(FAVDATA_KEY, favData);
    checkExpiring();
    const on = state.fav.has(id);
    f.classList.toggle("on", on); f.setAttribute("aria-pressed", on); f.setAttribute("aria-label", on ? "Togli dai preferiti" : "Aggiungi ai preferiti");
    $("favCount").textContent = state.fav.size || "";
    if (state.favOnly) render();
  });
  new IntersectionObserver((es) => { if (es[0].isIntersecting && state.shown < state.list.length) more(); }, { rootMargin: "600px" }).observe($("more"));

  if (window.paDesktop) $("useGps").hidden = true; // su Windows si sceglie il comune
  $("useGps").addEventListener("click", () => {
    const msg = $("gpsMsg");
    if (!navigator.geolocation) { msg.textContent = "Posizione non disponibile: scrivi il tuo comune."; return; }
    msg.textContent = "Cerco la tua posizione…";
    navigator.geolocation.getCurrentPosition(
      (p) => { msg.textContent = ""; setLocation({ name: "la tua posizione", lat: p.coords.latitude, lon: p.coords.longitude }); },
      () => { msg.textContent = "Non riesco a leggere la posizione: scrivi il tuo comune qui accanto."; },
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 6e5 });
  });
  let cTimer;
  $("cityGo").addEventListener("click", searchCity);
  $("cityQ").addEventListener("input", () => { clearTimeout(cTimer); cTimer = setTimeout(suggestCities, 120); });
  $("cityQ").addEventListener("keydown", (e) => {
    const items = [...$("cityList").children];
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault(); citySel = Math.max(0, Math.min(cityMatches.length - 1, citySel + (e.key === "ArrowDown" ? 1 : -1)));
      items.forEach((li, i) => li.classList.toggle("sel", i === citySel));
    } else if (e.key === "Enter") { e.preventDefault(); searchCity(); }
    else if (e.key === "Escape") $("cityList").hidden = true;
  });
  $("cityList").addEventListener("click", (e) => { const li = e.target.closest("li[data-i]"); if (li) pickCity(+li.dataset.i); });
  document.addEventListener("click", (e) => { if (!e.target.closest(".citybox")) $("cityList").hidden = true; });
  $("placeRadius").addEventListener("change", (e) => { state.radius = +e.target.value; store.set("pa.radius", state.radius); state.stores = []; updateLocal(); });
  $("placeClear").addEventListener("click", () => { state.loc = null; try { localStorage.removeItem(LOC_KEY); } catch {} $("cityQ").placeholder = "Scrivi il tuo comune"; updateLocal(); });
  $("nearList").addEventListener("click", (e) => { const b = e.target.closest(".offers"); if (b) { const s = state.nearShown[+b.dataset.i]; openResults({ storeSet: new Set(s.offers), ch: "" }); } });
  window.addEventListener("hashchange", route);
  document.addEventListener("visibilitychange", () => { if (!document.hidden && state.updatedAt) setStatus(); });

  /* ---------- Avvio: offerte salvate subito, poi aggiornamento ---------- */
  if (state.loc) $("cityQ").placeholder = "Cambia paese";
  route();
  (async () => {
    // Dati salvati: prima da IndexedDB; le versioni vecchie li tenevano in localStorage (si spostano una volta sola).
    const legacy = (k) => { const v = store.get(k, null); try { localStorage.removeItem(k); } catch {} if (v) big.set(k, v); return v; };
    [base, flyers, srvFlyers] = await Promise.all([CACHE_KEY, FLY_KEY, "pa.srvflyers.v1"].map(async (k) => (await big.get(k)) || legacy(k)));
    if (base) { try { rebuild(); } catch { base = null; } }
    refresh();
    // Se l'app resta aperta a lungo, le offerte si aggiornano da sole ogni 6 ore.
    setInterval(() => { if (!document.hidden) refresh(); }, 6 * 36e5);
  })();
}
