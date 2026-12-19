# Piccoli Affari

Offerte per neonati e bambini dai negozi italiani, fisici e solo online, con la ricerca dei negozi vicini.

## Come funziona

- **Ogni mattina alle 6** GitHub raccoglie le offerte (`raccolta/`) e salva il catalogo in `raccolta/dist/catalog.json`, da cui le app lo scaricano.
- **Le app** (Windows e Android) mostrano subito le ultime offerte salvate e scaricano il catalogo nuovo all'avvio o con il pulsante *Aggiorna*.
- **Negozi vicini**: elenco di farmacie, negozi per l'infanzia, giocattoli e supermercati incluso nell'app (dati © OpenStreetMap contributors, ODbL), funziona anche senza Internet.

## Cartelle

- `www/` – l'app (HTML, CSS, JavaScript), uguale per Windows e Android.
- `raccolta/` – i lettori delle fonti in Python (`scripts/`) e l'ultimo catalogo (`dist/catalog.json`).
- `desktop/` – confezione per Windows (Electron).
- `android-app/` – confezione per Android (Capacitor).
- `tools/build_data.py` – rigenera i file dei negozi e dei comuni.

## Comandi utili

- Aggiornare le offerte subito: scheda **Actions → Aggiorna offerte → Run workflow**.
- Creare le app: scheda **Actions → Crea le app → Run workflow**. I file compaiono nella pagina **Releases**.
- Provare la raccolta sul computer: `cd raccolta && python scripts/auto_update.py` (Python 3.10+, nessuna libreria aggiuntiva).

## Volantini

Le offerte dei volantini (anche quelli in PDF) arrivano da PromoQui, che li trascrive. PromoQui blocca i server di GitHub, quindi le legge direttamente l'app sul computer o sul telefono (`www/flyers.js`): all'avvio, ogni 6 ore e con il pulsante *Aggiorna*, per tutta Italia e per la città più vicina al comune scelto.
