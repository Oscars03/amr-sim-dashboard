import { app, BrowserWindow, ipcMain } from 'electron'
import { fork } from 'child_process'
import fs from 'fs'
import path from 'path'
import { fileURLToPath } from 'url'
import pkg from 'electron-updater'
const { autoUpdater } = pkg

const __dirname = path.dirname(fileURLToPath(import.meta.url))
let mapServer, win
let updateDownloaded = false
let downloadedVersion = null
let installRequested = false

// A .deb lives in /opt and is installed through dpkg, so the update has to run
// as root and Linux asks for the password. The AppImage replaces itself and
// never asks. electron-updater picks its installer from the same file.
function isDebInstall() {
  try {
    return fs.readFileSync(path.join(process.resourcesPath, 'package-type'), 'utf8').trim() === 'deb'
  } catch {
    return false
  }
}

// The updater can emit after the window is gone (an install failing inside
// its quit handler), and webContents.send on a destroyed window throws.
function sendToWin(channel, payload) {
  if (win && !win.isDestroyed()) win.webContents.send(channel, payload)
}

// The server can fail before the page listens, so the page also asks for the
// last error when it starts listening (preload.js).
let backendError = null
ipcMain.handle('get-backend-error', () => backendError)
function reportBackendError(message) {
  backendError = { message }
  sendToWin('backend-error', backendError)
}

// electron-updater resets its own "already installing" flag when a second
// quitAndInstall is refused, so its quit handler then runs `pkexec dpkg -i`
// again. A double click on Restart now is enough to trigger that.
function installUpdate() {
  if (installRequested) return
  installRequested = true
  autoUpdater.quitAndInstall(false, true)
}

const gotTheLock = app.requestSingleInstanceLock()
if (!gotTheLock) {
  app.quit()
} else {
  app.on('second-instance', () => {
    if (win) {
      if (win.isMinimized()) win.restore()
      win.focus()
    }
  })
}

app.setName('IRiSH AMR Simulator')
if (process.platform === 'linux') {
  app.setAppUserModelId('com.oscars03.amrsimdashboard')
} else if (process.platform === 'win32') {
  app.setAppUserModelId('IRiSH AMR Simulator')
}

function createWindow() {
  win = new BrowserWindow({
    title: 'IRiSH AMR Simulator',
    width: 1400,
    height: 900,
    minWidth: 1000,
    minHeight: 700,
    webPreferences: {
      preload: path.join(__dirname, 'preload.cjs')
    },
    icon: path.join(__dirname, '../public/icon.png')
  })
  win.maximize()

  if (process.env.ELECTRON_RENDERER_URL) {
    win.loadURL(process.env.ELECTRON_RENDERER_URL)
  } else {
    win.loadFile(path.join(__dirname, '../dist/index.html'))
  }
  //win.webContents.openDevTools()
}

ipcMain.handle('get-app-version', () => {
  return app.getVersion()
})

ipcMain.handle('restart-app', () => {
  if (!app.isPackaged || !updateDownloaded) {
    console.log("Restarting app via relaunch...")
    app.relaunch()
    app.quit()
    return
  }
  installUpdate()
})

let devDownloadInterval = null;

ipcMain.handle('start-download', () => {
  if (!app.isPackaged) {
    if (devDownloadInterval) clearInterval(devDownloadInterval);
    let percent = 0;
    devDownloadInterval = setInterval(() => {
      percent += 2;
      if (percent >= 100) {
        clearInterval(devDownloadInterval);
        sendToWin('update-status', { status: 'downloaded', version: '0.3.0', message: 'Update ready.' });
      } else {
        sendToWin('update-status', {
          status: 'downloading',
          percent: percent,
          progress: percent,
          message: `Downloading update... ${percent}%`
        });
      }
    }, 100);
    return;
  }
  autoUpdater.downloadUpdate();
});

ipcMain.handle('check-for-updates', async () => {
  if (!app.isPackaged) {
    // Mock update flow: send checking, then send available (waits for start-download)
    sendToWin('update-status', { status: 'checking', message: 'Checking for updates...' })
    setTimeout(() => {
      sendToWin('update-status', { status: 'available', version: '0.3.0', message: 'New version v0.3.0 is available!' })
    }, 1000);
    return { status: 'dev', message: 'Auto-update is mocked in Development mode.' }
  }
  try {
    const result = await autoUpdater.checkForUpdates()
    return { status: 'checking', result }
  } catch (err) {
    sendToWin('update-status', { status: 'error', message: err.message })
    return { status: 'error', message: err.message }
  }
})

function checkAutoUpdate() {
  autoUpdater.autoDownload = false
  // Keep the updater's log on disk: an app relaunched by an update writes its
  // console to /dev/null, and pkexec's stderr is the only clue when it fails.
  const logFile = path.join(app.getPath('userData'), 'updater.log')
  const toFile = (level, args) => {
    try {
      fs.appendFileSync(logFile, `${new Date().toISOString()} ${level} ${args.map(String).join(' ')}\n`)
    } catch { /* logging must never break the update */ }
  }
  autoUpdater.logger = {
    info: (...a) => { console.log(...a); toFile('INFO', a) },
    warn: (...a) => { console.warn(...a); toFile('WARN', a) },
    error: (...a) => { console.error(...a); toFile('ERROR', a) },
    debug: () => {},
  }
  toFile('INFO', [`start v${app.getVersion()} pid=${process.pid} ppid=${process.ppid} stdinTTY=${Boolean(process.stdin.isTTY)}`])
  // Rehearse an update against a local feed before publishing a release:
  // AMR_UPDATE_FEED=http://localhost:8765 serves latest-linux.yml + artifacts.
  if (process.env.AMR_UPDATE_FEED) {
    autoUpdater.setFeedURL({ provider: 'generic', url: process.env.AMR_UPDATE_FEED })
  }

  autoUpdater.on('checking-for-update', () => {
    sendToWin('update-status', { status: 'checking', message: 'Checking for updates...' })
  })

  autoUpdater.on('update-available', (info) => {
    sendToWin('update-status', { status: 'available', version: info.version, message: `New version v${info.version} is available!` })
    // The front-end custom UI now displays a confirmation popup and calls start-download
  })

  autoUpdater.on('update-not-available', () => {
    sendToWin('update-status', { status: 'not-available', message: 'App is up to date.' })
  })

  autoUpdater.on('error', (err) => {
    if (err.message.includes('404')) return;
    // The install failed or the password prompt was cancelled: the app keeps
    // running, so put the Restart button back instead of leaving it stuck.
    if (installRequested) {
      installRequested = false
      sendToWin('update-status', {
        status: 'downloaded', version: downloadedVersion, needsPassword: isDebInstall(), installError: err.message
      })
      return
    }
    sendToWin('update-status', { status: 'error', message: err.message })
  })

  autoUpdater.on('download-progress', (progressObj) => {
    const percent = Math.floor(progressObj?.percent || 0)
    sendToWin('update-status', {
      status: 'downloading',
      percent: percent,
      progress: percent,
      message: `Downloading update... ${percent}%`
    })
  })

  autoUpdater.on('update-downloaded', (info) => {
    updateDownloaded = true
    downloadedVersion = info.version
    const needsPassword = isDebInstall()
    // The in-app update modal is the only restart prompt; a native dialog on
    // top of it asked the same question twice.
    sendToWin('update-status', { status: 'downloaded', version: info.version, message: 'Update ready to install.', needsPassword })
  })

  // Not before the page listens: a fast answer used to get lost, and the
  // update window never opened.
  ipcMain.once('update-listener-ready', () => autoUpdater.checkForUpdatesAndNotify())
}

// install.sh copies the icon out of the AppImage for the menu entry. An in-app
// update replaces only the AppImage, so bring that copy up to date here.
function refreshMenuIcon() {
  const copy = path.join(app.getPath('home'), '.local/share/icons/irish-amr-sim.png')
  if (!process.env.APPIMAGE || !fs.existsSync(copy)) return
  try {
    const icon = fs.readFileSync(path.join(__dirname, '../public/icon.png'))
    if (!icon.equals(fs.readFileSync(copy))) fs.writeFileSync(copy, icon)
  } catch { /* an old icon is not worth failing over */ }
}

app.whenReady().then(() => {
  refreshMenuIcon()
  mapServer = fork(path.join(__dirname, '../map-server.cjs'), [], {
    env: { ...process.env, ELECTRON_RUN_AS_NODE: '1' }
  })

  mapServer.on('error', (err) => {
    console.error('map-server process error:', err)
    reportBackendError(err.message)
  })

  mapServer.on('exit', (code, signal) => {
    if (!isQuitting) {
      console.warn(`map-server exited unexpectedly (code: ${code}, signal: ${signal})`)
      reportBackendError(code === 98
        ? 'Port 3001 is used by another program. Close it and reopen the app.'
        : `The simulation server stopped (code ${code}). Reopen the app.`)
    }
  })

  createWindow()

  if (!app.isPackaged) {
    // Optionally skip updates in dev
  } else {
    checkAutoUpdate()
  }

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow()
  })
})

// map-server owns every ROS process it spawned (they share its process group),
// so quitting means: SIGTERM it, wait for its own graceful shutdown, then go.
// The previous `pkill -f <name>` sweep matched on substrings -- `pkill -f gz`
// alone would kill any unrelated process whose command line contained "gz".
let isQuitting = false;

app.on('before-quit', (e) => {
  if (isQuitting || !mapServer) return;
  e.preventDefault();
  isQuitting = true;

  const child = mapServer;
  const finish = () => {
    mapServer = null;
    app.quit();
  };

  // If map-server already exited, quit immediately without waiting
  if (child.exitCode !== null || child.killed) {
    finish();
    return;
  }

  const forceTimer = setTimeout(() => {
    console.warn('map-server did not exit in time — killing it');
    try { child.kill('SIGKILL') } catch { /* already gone */ }
    finish();
  }, 4000);

  child.once('exit', () => {
    clearTimeout(forceTimer);
    finish();
  });
  child.kill('SIGTERM');
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    app.quit();
  }
})