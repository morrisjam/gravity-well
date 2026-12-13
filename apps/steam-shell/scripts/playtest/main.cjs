'use strict';

const { join, basename } = require('node:path');
const { app, BrowserWindow, protocol, session } = require('electron');
const { assetPath, entry, respond } = require('./origin.cjs');

app.enableSandbox();
app.commandLine.appendSwitch('disable-background-networking');
app.commandLine.appendSwitch('host-resolver-rules', 'MAP * ~NOTFOUND');
protocol.registerSchemesAsPrivileged([{
  scheme: 'gwplay',
  privileges: { standard: true, secure: true, supportFetchAPI: true, stream: true },
}]);

const checking = app.commandLine.hasSwitch('check-playtest');
let mainWindow;
app.on('window-all-closed', () => app.quit());

async function launch() {
  if (checking && basename(app.getPath('userData')) !== 'verification-profile') {
    throw new Error('Diagnostics require a separate verification profile.');
  }
  const local = session.defaultSession;
  app.on('before-quit', () => local.flushStorageData());
  local.setPermissionRequestHandler((_contents, _permission, done) => done(false));
  local.setPermissionCheckHandler(() => false);
  local.on('will-download', event => event.preventDefault());
  let blockedRequests = 0;
  local.webRequest.onBeforeRequest((details, done) => {
    const cancel = details.method !== 'GET' || !assetPath(details.url);
    if (cancel) blockedRequests++;
    done({ cancel });
  });
  local.protocol.handle('gwplay', request => respond(join(__dirname, 'web'), request));

  mainWindow = new BrowserWindow({
    width: 1600, height: 900, minWidth: 1100, minHeight: 650,
    backgroundColor: '#020817', show: false,
    webPreferences: {
      sandbox: true, contextIsolation: true, nodeIntegration: false,
      webSecurity: true, allowRunningInsecureContent: false, devTools: false,
      spellcheck: false, backgroundThrottling: !checking,
    },
  });
  mainWindow.removeMenu();
  const page = mainWindow.webContents;
  page.setWindowOpenHandler(() => ({ action: 'deny' }));
  for (const name of ['will-navigate', 'will-frame-navigate', 'will-redirect', 'will-attach-webview']) {
    page.on(name, event => event.preventDefault());
  }
  let errors = 0;
  if (checking) {
    page.setAudioMuted(true);
    page.on('console-message', details => {
      if (details.level === 'error') {
        errors++;
        console.error(details.message);
      }
    });
    setTimeout(() => app.exit(2), 60000).unref();
  } else {
    mainWindow.once('ready-to-show', () => mainWindow.show());
  }
  await mainWindow.loadURL(entry);
  if (checking) {
    const result = await require('./verify.cjs')(page);
    console.log('PLAYTEST ' + JSON.stringify({ ...result, blockedRequests, errors }));
    mainWindow.close();
  }
}

app.whenReady().then(launch).catch(error => {
  console.error(error);
  app.exit(1);
});
