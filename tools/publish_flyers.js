// Legge le offerte dei volantini da PromoQui per tutta Italia e le salva in raccolta/dist/flyers.json.
// Va lanciato da un computer (PromoQui blocca i server di GitHub). Le app scaricano poi questo file.
// Uso: node tools/publish_flyers.js
const { execFile } = require("child_process");
const fs = require("fs"), path = require("path");
const ent = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", nbsp: " " };
global.document = { createElement: () => { const t = { set innerHTML(v) { t.value = String(v).replace(/&(#x?[0-9a-f]+|\w+);/gi, (m, e) => e[0] === "#" ? String.fromCodePoint(parseInt(e.slice(1).replace(/^x/i, ""), /^#x/i.test(e) ? 16 : 10)) : ent[e.toLowerCase()] ?? m); } }; return t; } };
global.window = {};
require(path.join(__dirname, "..", "www", "flyers.js"));
const P = window.PAFlyers;
const get = (url) => new Promise((ok, ko) => execFile("curl", ["-s", "-L", "-m", "20", "-f", "-A", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0 Safari/537.36", "-H", "Accept-Language: it-IT,it;q=0.9", url],
  { maxBuffer: 50 * 1024 * 1024 }, (e, out) => e ? ko(e) : ok(out)));
(async () => {
  const jobs = [];
  for (const c of ["", ...Object.keys(P.CITIES)]) for (const k of P.KEYWORDS) jobs.push([c, k]);
  const found = new Map(); let ok = 0, fail = 0;
  const worker = async () => {
    while (jobs.length) {
      const [c, k] = jobs.shift();
      try { const raw = await get(`https://www.promoqui.it/${c ? c + "/" : ""}offerte/${k}`); ok++; for (const p of P.parse(raw, k, c)) if (!found.has(p.id)) found.set(p.id, p); }
      catch { fail++; }
    }
  };
  await Promise.all(Array.from({ length: 6 }, worker));
  const now = Date.now();
  const products = [...found.values()].filter((p) => !p.endsAt || Date.parse(p.endsAt) >= now - 864e5);
  const out = path.join(__dirname, "..", "raccolta", "dist", "flyers.json");
  fs.writeFileSync(out, JSON.stringify({ at: new Date().toISOString(), products }));
  console.log(`pagine lette ${ok}, non riuscite ${fail}, offerte ${products.length}, negozi ${new Set(products.map((p) => p.store)).size}`);
})();
