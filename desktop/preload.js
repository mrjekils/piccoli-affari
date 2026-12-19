const { contextBridge, ipcRenderer } = require("electron");
contextBridge.exposeInMainWorld("paDesktop", true);
// Lettura dei volantini dal computer dell'utente (solo PromoQui).
contextBridge.exposeInMainWorld("paFetch", (url) => ipcRenderer.invoke("pa-fetch", url));
