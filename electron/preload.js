import { contextBridge, ipcRenderer } from 'electron'

contextBridge.exposeInMainWorld('electronAPI', {
  getAppVersion: () => ipcRenderer.invoke('get-app-version'),
  checkForUpdates: () => ipcRenderer.invoke('check-for-updates'),
  onUpdateStatus: (callback) => {
    const handler = (event, status) => callback(status)
    ipcRenderer.on('update-status', handler)
    ipcRenderer.send('update-listener-ready')
    return () => ipcRenderer.removeListener('update-status', handler)
  },
  onBackendError: (callback) => {
    const handler = (event, error) => callback(error)
    ipcRenderer.on('backend-error', handler)
    ipcRenderer.invoke('get-backend-error').then((error) => error && callback(error))
    return () => ipcRenderer.removeListener('backend-error', handler)
  },
  startDownload: () => ipcRenderer.invoke('start-download'),
  restartApp: () => ipcRenderer.invoke('restart-app')
})
