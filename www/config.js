// Catalogo aggiornato ogni mattina da GitHub (Actions → Aggiorna offerte).
// Finché il server non è attivo, l'app usa il catalogo incluso (catalog.json).
window.PA_CONFIG = {
  catalogUrl: "https://raw.githubusercontent.com/mrjekils/piccoli-affari/main/raccolta/dist/catalog.json",
  bundledCatalog: "catalog.json",
  // Volantini di tutta Italia, letti dal computer con tools/publish_flyers.js
  flyersUrl: "https://raw.githubusercontent.com/mrjekils/piccoli-affari/main/raccolta/dist/flyers.json",
  // Negozi che vendono solo su Internet (senza punti vendita). Gli altri sono catene con negozi fisici.
  onlineOnly: ["Farmaè", "1000Farmacie", "Farmacia Igea"]
};
