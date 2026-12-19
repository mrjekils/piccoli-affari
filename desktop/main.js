const { app, BrowserWindow, shell, ipcMain, net } = require("electron");

ipcMain.handle("pa-fetch", async (_e, url) => {
  if (typeof url !== "string" || !/^https:\/\/www\.promoqui\.it\//.test(url)) throw new Error("Indirizzo non consentito");
  const res = await net.fetch(url, { headers: { "Accept-Language": "it-IT,it;q=0.9", "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36" } });
  if (!res.ok) throw new Error("HTTP " + res.status);
  return res.text();
});
const path = require("path");

function createWindow() {
  const win = new BrowserWindow({
    width: 1200, height: 860, minWidth: 380, minHeight: 600,
    title: "Piccoli Affari", backgroundColor: "#fff8f0", autoHideMenuBar: true,
    icon: path.join(__dirname, "www", "icon.png"),
    webPreferences: { preload: path.join(__dirname, "preload.js"), contextIsolation: true, sandbox: true },
  });
  // I link ai negozi si aprono nel browser predefinito.
  win.webContents.setWindowOpenHandler(({ url }) => {
    if (/^https:\/\//.test(url)) shell.openExternal(url);
    return { action: "deny" };
  });
  win.webContents.on("will-navigate", (e, url) => {
    if (!url.startsWith("file://")) { e.preventDefault(); if (/^https:\/\//.test(url)) shell.openExternal(url); }
  });
  win.loadFile(path.join(__dirname, "www", "index.html"));
}

app.whenReady().then(createWindow);
app.on("window-all-closed", () => app.quit());
