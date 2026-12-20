const { app, BrowserWindow, shell, ipcMain, net, protocol } = require("electron");
const path = require("path");
const { pathToFileURL } = require("url");

// L'app viene servita da "app://local/" invece che da file://: così fetch() può leggere
// i file inclusi (comuni, negozi, catalogo), cosa che con file:// non funziona.
protocol.registerSchemesAsPrivileged([{ scheme: "app", privileges: { standard: true, secure: true, supportFetchAPI: true, corsEnabled: true } }]);
const WWW = path.join(__dirname, "www");

ipcMain.handle("pa-fetch", async (_e, url) => {
  if (typeof url !== "string" || !/^https:\/\/www\.promoqui\.it\//.test(url)) throw new Error("Indirizzo non consentito");
  const res = await net.fetch(url, { signal: AbortSignal.timeout(12000), headers: { "Accept-Language": "it-IT,it;q=0.9", "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36" } });
  if (!res.ok) throw new Error("HTTP " + res.status);
  return res.text();
});

function createWindow() {
  const win = new BrowserWindow({
    width: 1200, height: 860, minWidth: 380, minHeight: 600,
    title: "Piccoli Affari", backgroundColor: "#fff8f0", autoHideMenuBar: true,
    icon: path.join(WWW, "icon.png"),
    webPreferences: { preload: path.join(__dirname, "preload.js"), contextIsolation: true, sandbox: true },
  });
  // I link ai negozi si aprono nel browser predefinito.
  win.webContents.setWindowOpenHandler(({ url }) => {
    if (/^https:\/\//.test(url)) shell.openExternal(url);
    return { action: "deny" };
  });
  win.webContents.on("will-navigate", (e, url) => {
    if (!url.startsWith("app://local/")) { e.preventDefault(); if (/^https:\/\//.test(url)) shell.openExternal(url); }
  });
  win.loadURL("app://local/index.html");
}

// Una sola finestra: se l'app è già aperta, la si porta in primo piano.
if (!app.requestSingleInstanceLock()) app.quit();
app.on("second-instance", () => { const w = BrowserWindow.getAllWindows()[0]; if (w) { if (w.isMinimized()) w.restore(); w.focus(); } });

app.whenReady().then(() => {
  protocol.handle("app", (req) => {
    const rel = decodeURIComponent(new URL(req.url).pathname).replace(/^\/+/, "") || "index.html";
    const file = path.normalize(path.join(WWW, rel));
    if (!file.startsWith(WWW)) return new Response("Non trovato", { status: 404 });
    return net.fetch(pathToFileURL(file).toString());
  });
  createWindow();
});
app.on("window-all-closed", () => app.quit());
