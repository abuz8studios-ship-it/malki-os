// Secure IPC bridge — exposes a tiny API to the renderer.
const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('malki', {
  openExternal: (url) => ipcRenderer.invoke('open-external', url),
  getBackendUrl: () => ipcRenderer.invoke('get-backend-url'),
  onNavigate: (cb) => ipcRenderer.on('navigate', (_e, route) => cb(route)),
});
