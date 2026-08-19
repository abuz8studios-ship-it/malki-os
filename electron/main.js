// Malki OS — Electron main process.
// Single-instance lock. Splash. Spawn FastAPI backend. Health check loop. Tray.
const { app, BrowserWindow, Tray, Menu, ipcMain, shell } = require('electron');
const path = require('path');
const { spawn } = require('child_process');
const http = require('http');
const fs = require('fs');

const isDev = process.env.NODE_ENV === 'development';
const BACKEND_PORT = 8900;
const BACKEND_URL = `http://127.0.0.1:${BACKEND_PORT}`;

let mainWindow = null;
let splashWindow = null;
let tray = null;
let backendProcess = null;

// Single-instance lock
const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
} else {
  app.on('second-instance', () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore();
      mainWindow.focus();
    }
  });
}

function createSplash() {
  splashWindow = new BrowserWindow({
    width: 460,
    height: 320,
    frame: false,
    transparent: true,
    alwaysOnTop: true,
    resizable: false,
    show: false,
    backgroundColor: '#F8FAFC',
    webPreferences: { contextIsolation: true, nodeIntegration: false },
  });
  splashWindow.loadFile(path.join(__dirname, 'splash.html'));
  splashWindow.once('ready-to-show', () => splashWindow.show());
}

function spawnBackend() {
  if (isDev) {
    // In dev, expect user to run `npm run dev:backend` themselves OR auto-spawn:
    backendProcess = spawn('python', ['-m', 'uvicorn', 'backend.main:app',
      '--port', String(BACKEND_PORT)],
      { cwd: path.resolve(__dirname, '..'), shell: true });
  } else {
    // Prod: PyInstaller binary at resources/bin/malki-backend
    const binDir = path.join(process.resourcesPath, 'bin');
    const exe = process.platform === 'win32' ? 'malki-backend.exe' : 'malki-backend';
    const binPath = path.join(binDir, exe);
    if (fs.existsSync(binPath)) {
      backendProcess = spawn(binPath, [], { shell: false });
    } else {
      console.error('Backend binary missing at', binPath);
    }
  }
  if (backendProcess) {
    backendProcess.stdout.on('data', d => console.log('[backend]', d.toString().trim()));
    backendProcess.stderr.on('data', d => console.error('[backend]', d.toString().trim()));
    backendProcess.on('exit', code => console.log('[backend] exit', code));
  }
}

function checkHealth() {
  return new Promise(resolve => {
    const req = http.get(BACKEND_URL + '/health', { timeout: 1500 }, res => {
      let body = '';
      res.on('data', c => (body += c));
      res.on('end', () => {
        try { resolve(JSON.parse(body).status === 'ok'); }
        catch { resolve(false); }
      });
    });
    req.on('error', () => resolve(false));
    req.on('timeout', () => { req.destroy(); resolve(false); });
  });
}

async function waitForBackend(timeoutMs = 30000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    if (await checkHealth()) return true;
    await new Promise(r => setTimeout(r, 500));
  }
  return false;
}

function createMainWindow() {
  mainWindow = new BrowserWindow({
    width: 1440,
    height: 900,
    minWidth: 1024,
    minHeight: 700,
    backgroundColor: '#F8FAFC',
    show: false,
    title: 'Malki OS',
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  if (isDev) {
    mainWindow.loadURL('http://localhost:5173');
  } else {
    mainWindow.loadFile(path.join(__dirname, '..', 'frontend', 'dist', 'index.html'));
  }

  mainWindow.once('ready-to-show', () => {
    mainWindow.show();
    if (splashWindow && !splashWindow.isDestroyed()) splashWindow.destroy();
  });

  mainWindow.on('close', async (e) => {
    e.preventDefault();
    try {
      // Save session before exit
      await new Promise(r => {
        const req = http.request(BACKEND_URL + '/api/session', {
          method: 'POST', headers: { 'Content-Type': 'application/json' }
        }, () => r());
        req.on('error', () => r());
        req.write(JSON.stringify({ state_json: {} }));
        req.end();
      });
    } catch {}
    if (backendProcess) {
      try { backendProcess.kill('SIGTERM'); } catch {}
      setTimeout(() => { try { backendProcess.kill('SIGKILL'); } catch {} }, 5000);
    }
    mainWindow.destroy();
  });
}

function createTray() {
  try {
    const iconPath = path.join(__dirname, 'icons', 'tray.png');
    if (!fs.existsSync(iconPath)) return;
    tray = new Tray(iconPath);
    const menu = Menu.buildFromTemplate([
      { label: 'Open Malki OS', click: () => mainWindow && mainWindow.show() },
      { label: 'Cost Dashboard', click: () => {
          if (mainWindow) {
            mainWindow.show();
            mainWindow.webContents.send('navigate', '/cost');
          }
        }
      },
      { type: 'separator' },
      { label: 'Quit', click: () => { app.quit(); } },
    ]);
    tray.setContextMenu(menu);
    tray.setToolTip('Malki OS — Sovereign');
  } catch {}
}

app.whenReady().then(async () => {
  createSplash();
  spawnBackend();
  const ok = await waitForBackend();
  if (!ok) {
    console.error('Backend failed to start in 30s.');
    if (splashWindow) splashWindow.webContents.send('boot-error',
      'Backend failed to start. Check logs.');
  }
  createMainWindow();
  createTray();
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit();
});

ipcMain.handle('open-external', (_e, url) => shell.openExternal(url));
ipcMain.handle('get-backend-url', () => BACKEND_URL);
