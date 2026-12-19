const { contextBridge } = require("electron");
contextBridge.exposeInMainWorld("paDesktop", true);
