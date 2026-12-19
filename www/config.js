// Indirizzo del catalogo condiviso sul server gratuito.
// Finché il server non è attivo, l'app usa il catalogo incluso (catalog.json).
window.PA_CONFIG = {
  catalogUrl: "",
  bundledCatalog: "catalog.json",
  // Negozi che vendono solo su Internet (senza punti vendita). Gli altri sono catene con negozi fisici.
  onlineOnly: ["Farmaè", "1000Farmacie", "Farmacia Igea"]
};
