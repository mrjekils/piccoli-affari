"use strict";
// Ricerca, categorie e raggruppamento degli articoli. Tutto in locale, nessun servizio esterno.
window.PASearch = (() => {
  const norm = (s) => String(s || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[’'`]/g, " ");
  const STOP = new Set("di da del della dei delle degli per con e ed il lo la le i gli un una uno al alla allo ai agli in su a o pz pezzi pezzo conf confezione confezioni x n nr formato pack set da per the and with".split(" "));

  // Radice semplice per l'italiano: pannolino / pannolini / pannolina -> pannolin
  function stem(w) {
    if (/^\d/.test(w)) return w;
    if (w.length > 5 && /(ini|ine|ino|ina)$/.test(w)) w = w.slice(0, -3) + "in";
    else if (w.length > 4 && /(chi|ghi|che|ghe)$/.test(w)) w = w.slice(0, -2);
    if (w.length > 4) w = w.replace(/[aeiou]$/, "");
    return w;
  }
  const words = (s) => norm(s).split(/[^a-z0-9]+/).filter((w) => w && !STOP.has(w));

  // Parole equivalenti: chi cerca una trova anche le altre.
  const SYN = [
    ["ciuccio", "succhietto", "succhiotto", "ciucci"], ["biberon", "poppatoio"], ["passeggino", "carrozzina", "trio", "passeggini"],
    ["seggiolino", "ovetto", "seggiolini"], ["omogeneizzato", "omogeneizzati", "omogeneizzata"], ["salvietta", "salviettina", "salviette", "salviettine"],
    ["body", "tutina", "tutine"], ["gioco", "giocattolo", "giochi", "giocattoli"], ["pannolino", "pannolini", "mutandina", "pants"],
    ["culla", "lettino", "culletta"], ["bavaglino", "bavetta", "bavaglio"], ["latte", "formula"], ["peluche", "pupazzo", "orsetto"],
    ["scarpe", "scarpine", "calzature"], ["pigiama", "pigiamino", "tutina notte"], ["vasino", "riduttore"], ["tiralatte", "estrattore latte"],
    ["termometro", "termometri"], ["seggiolone", "alzasedia"], ["marsupio", "fascia porta bebe", "porta bebe"], ["costruzioni", "lego", "mattoncini"],
    ["crema", "pomata"], ["pasta lenitiva", "pasta protettiva", "crema cambio"], ["shampoo", "bagnoschiuma", "bagnetto", "detergente"], ["pastina", "pasta per bambini"],
  ];
  const synMap = new Map();
  for (const g of SYN) { const st = g.map((x) => words(x).map(stem).join(" ")); for (const s of st) synMap.set(s, st); }

  function editDistance1(a, b) { // vero se a e b differiscono al massimo di una lettera
    if (a === b) return true;
    const la = a.length, lb = b.length;
    if (Math.abs(la - lb) > 1) return false;
    let i = 0, j = 0, diff = 0;
    while (i < la && j < lb) {
      if (a[i] === b[j]) { i++; j++; continue; }
      if (++diff > 1) return false;
      if (la > lb) i++; else if (lb > la) j++; else { i++; j++; }
    }
    return diff + (la - i) + (lb - j) <= 1;
  }

  // Prepara la query: per ogni parola, le radici accettate con un peso.
  // La parola scritta vale di più; sinonimi ed errori di battitura valgono meno, così l'articolo esatto viene prima.
  function query(q, vocab) {
    return words(q).map((w) => {
      const s = stem(w), alts = new Map([[s, { w: 4, prefix: s.length >= 4 }]]);
      for (const x of synMap.get(s) || []) if (!alts.has(x)) alts.set(x, { w: 2, prefix: false });
      if (s.length >= 5 && vocab) for (const v of vocab) if (!alts.has(v) && v.length >= 5 && Math.abs(v.length - s.length) <= 1 && editDistance1(v, s)) alts.set(v, { w: 3, prefix: false });
      return [...alts].map(([a, o]) => ({ a, ...o }));
    });
  }
  // Punteggio dell'articolo (0 = non pertinente). Cerca solo nel nome e nella marca, non nella categoria.
  function score(item, qterms) {
    if (!qterms.length) return 1;
    let sc = 0;
    for (const alts of qterms) {
      let best = 0;
      for (const { a, w, prefix } of alts) {
        let pos = -1;
        if (a.includes(" ")) { if ((" " + item.stemText + " ").includes(" " + a + " ")) pos = 0; }
        else pos = item.stems.findIndex((t) => t === a || (prefix && t.startsWith(a)));
        if (pos >= 0) best = Math.max(best, w + (pos < 2 ? 1 : 0));
      }
      if (!best) return 0; // ogni parola cercata deve esserci
      sc += best;
    }
    return sc;
  }

  // ---- Categorie: regole sul nome, nell'ordine (la prima che corrisponde vince) ----
  const RULES = [
    ["Mamma", /coppett|assorbilatt|capezzol|perineal|tiralatte|allattament|coppette assorb|paracapezzol|gravidanza|premaman|reggiseno|post.?parto|smagliatur|cuscino.*allatt|mastite|ragadi/],
    ["Pannolini e igiene", /pannolin|mutandin|\bpants\b|salviett|bagnoschiuma|bagnetto|shampoo|detergen|pasta (lenitiva|protettiva|all.ossido|cambio)|crema (cambio|protettiva|lenitiva|al.?ossido)|ossido di zinco|vasino|riduttore (wc|water)|spazzol|pettin|forbic|polvere aspersoria|cotton fioc|olio (bimb|baby|neonat|corpo|da bagno)|talco|acqua micellare bimb|spugna|vaschetta|fasciatoio da vasca|dentifric/],
    ["Alimentari", /omogeneizz|latte (1|2|3|4|di crescita|crescita|in polvere|polvere|liquido|formula|neonat|infanzia|artificial)|\blatte\b.*(mesi|crescita|liquido|polvere)|nidina|aptamil|humana|mellin [0-9]|pastin|biscott|liofilizz|crema (di )?(riso|cereali|mais|tapioca|multicereali)|pappa pronta|merend|succo|nettare|tisana|cereali|semolino|brodo|sugo|purea|frutta frullata|yogurt|pouch|spremi|camomill|acqua oligominerale/],
    ["Pappa e accessori", /biberon|tettarell|ciucc|succhiett|succhiott|scaldabiberon|sterilizz|piatt|posat|cucchiai|tazz|bicchier|borraccia|bavagl|bavett|seggiolon|alzasedia|rialzo sedia|contenitor|cuocipappa|robot.*pappa|massaggiagengive|anello.*dentiz|dosatore latte|portaciuccio|catenella/],
    ["Passeggini e viaggio", /passeggin|\btrio\b|\bduo\b|navicell|ovetto|seggiolino(?!.*(bici|bagno|wc))|seggiolini auto|i-size|isofix|carrozzin|marsupi|fascia porta|porta ?beb|zaino porta|base auto|parasole|sacco (passeggino|invernale|termico)|coprigambe|parapioggia|borsa (fasciatoio|cambio|mamma)|specchietto auto/],
    ["Sicurezza e salute", /termometr|aspiratore|aspiratori|aerosol|baby monitor|videomonitor|radiolina|cancellett|barriera|paraspigol|copripres|soluzione fisiologica|integrator|vitamin|gocce|fermenti|probiotic|cerott|spray nasale|lavaggi nasali|siringa nasale|bilancia pesa|umidificator|zanzar/],
    ["Cameretta", /culla|cullett|lettin|\bbox\b|materass|lenzuol|copert|piumone|copripiumino|paracolpi|sacco nanna|sacco letto|fasciator|cassettier|armadi|sdraiett|dondol|lampad|luce notturna|proiettore|carillon|cuscin|tenda|trapunt|lettore white noise|nido.*(neonat|baby)|riduttore letto/],
    ["Abbigliamento", /\bbody\b|tutin|pigiam|calzin|calze|collant|scarp|sandal|stival|ciabatt|pantofol|sneaker|felp|magli|pantalon|\bjeans\b|legging|jegging|jogger|gonn|abit|vestit|giacc|giubb|piumin|cappott|cappell|berrett|sciarp|guant|costum|complet|salopett|camici|t-?shirt|\bpolo\b|canott|accappatoi|grembiul|tuta\b|bermuda|short|cardigan|gilet|parka|kimono|ghettin/],
    ["Giochi", /gioc|lego|duplo|peluche|pupazz|bambol|puzzle|costruzion|macchinin|trenin|pista|palla|pallon|libr|playmobil|barbie|hot wheels|sonagli|palestrin|tappeto (gioco|attivit)|cavalcabil|triciclo|bici|monopattin|cubi|didattic|colori|pastell|pennarell|acquerell|pongo|plastilin|slime|figur|action|robot|drone|carte|memory|tombola|bolle|scivol|altalen|cucina giocattolo|dinosaur|squishy|crelando|kit|valigett|lavagn|telo mare bimb/],
  ];
  const KID = /hoffmann|bbmilk|pedia|amido di riso|amidomio|eos primo|novalac|done by deer|batman|spider|cirmol|aspiratore nasale|pupazz|pigiam|pediatr|medela|fiocchi di riso|\d+\s?\/\s?\d+\s?m\b|\d+\s?m\+|\d+\s?mesi|swim|beanie|trudi|zigul|lansinoh|bambi|bimb|bamb|baby|beb[eè]|neonat|infanzia|junior|kids|\bkid\b|0.?\d+ ?mesi|\bmesi\b|prima infanzia|pannolin|omogeneizz|biberon|ciucc|succhiett|passeggin|ovetto|seggiolin|culla|lettin|tettarell|dentizione|cambio pannolino|nanna|scolastic|scuola|cartella|zaino scuola|lego|peluche|bambol|giocattol|gioco|giochi|puzzle|disney|frozen|paw patrol|peppa|bluey|barbie|playmobil|mustela|fissan|chicco|mellin|plasmon|hipp|nidina|aptamil|humana|pampers|huggies|nuk|avent|mam\b|suavinex|tommee|bebe|crelando|mamma|allattament|tiralatte|gravidanza/;
  const SPECIALIST = new Set(["iperbimbo", "bimbostore", "bimbo store", "prenatal", "prénatal", "nanan", "babylandia", "la culla", "la chiocciola baby", "blukids", "toys center", "b di bimbi", "paniate", "chicco", "trudi", "mister toys", "infanzia store", "baby shop italia"]);

  function classify(name, store, fallback) {
    const t = norm(name);
    for (const [cat, re] of RULES) if (re.test(t)) return cat;
    return fallback || "Giochi";
  }
  function isKid(name, store) {
    if (SPECIALIST.has(norm(store).trim())) return true;
    const t = norm(name);
    return KID.test(t) || RULES.some(([, re]) => re.test(t));
  }
  // Chiave per riconoscere lo stesso articolo in negozi diversi.
  function groupKey(name) {
    const toks = words(name).map(stem).filter((w) => w.length > 1);
    return [...new Set(toks)].sort().join(" ");
  }
  function index(name, brand) {
    const stems = words(`${name} ${brand || ""}`).map(stem);
    return { stems, stemText: stems.join(" ") };
  }
  return { classify, isKid, groupKey, index, query, score, words, stem };
})();
