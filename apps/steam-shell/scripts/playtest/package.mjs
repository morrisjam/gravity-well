import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { copyFileSync, mkdirSync, readFileSync, readdirSync, renameSync, rmSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { build } from 'vite';
import origin from './origin.cjs';

const shell = resolve(import.meta.dirname, '../..');
const game = resolve(shell, '../game-web');
const config = JSON.parse(readFileSync(join(shell, 'package.json')));
const electron = config.devDependencies.electron;
// From the locked electron@43.1.0 npm tarball's checksums.json.
const checksum = 'a07dc1e3d5e589593d37e3b19d1b373e02bb58270e2eb0d6633eee0198ad09f0';
const [archive, sourceSha] = process.argv.slice(2);
if (process.platform !== 'win32' || process.arch !== 'x64' || !archive || !/^[a-f0-9]{40}$/.test(sourceSha ?? '')) {
  throw new Error('Expected Windows x64, a cached Electron zip and the exact source Git SHA.');
}
const digest = file => createHash('sha256').update(readFileSync(file)).digest('hex');
if (electron !== '43.1.0' || digest(archive) !== checksum) throw new Error('Wrong Electron runtime.');

const out = resolve(shell, '../../build-artifacts/windows-playtest');
const name = 'Gravity Well Private Playtest';
const dir = join(out, name);
const app = join(dir, 'resources', 'app');
const web = join(app, 'web');
const exe = join(dir, 'GravityWellPlaytest.exe');
const zip = join(out, 'GravityWellPlaytest-win32-x64.zip');
rmSync(out, { recursive: true, force: true });
mkdirSync(dir, { recursive: true });
execFileSync('tar.exe', ['-xf', resolve(archive), '-C', dir]);
renameSync(join(dir, 'electron.exe'), exe);
rmSync(join(dir, 'resources', 'default_app.asar'));
mkdirSync(app);
for (const file of ['main.cjs', 'origin.cjs', 'verify.cjs']) {
  copyFileSync(join(import.meta.dirname, file), join(app, file));
}

const profile = {
  name: 'gravity-well-private-playtest', productName: name, version: config.version, main: 'main.cjs',
  releaseProfile: 'private-local-playtest', sourceSha, electron,
  rulesetVersion: config.gravityWell.rulesetVersion, balanceProfileId: config.gravityWell.balanceProfileId,
};
writeFileSync(join(app, 'package.json'), JSON.stringify(profile, null, 2));

// Build directly into this package. Never reuse web/alpha dist, env files,
// release plugins, auxiliary HTML inputs or ambient VITE_* credentials.
for (const key of Object.keys(process.env)) {
  if (/^VITE_/i.test(key)) delete process.env[key];
}
process.env.NODE_ENV = 'production';
const settings = {
  VITE_PLATFORM: 'steam', VITE_APP_ENV: 'production', VITE_APP_BUILD: sourceSha,
  VITE_RULESET_VERSION: profile.rulesetVersion, VITE_BALANCE_PROFILE_ID: profile.balanceProfileId,
  VITE_STEAM_ENTITLEMENT_MODE: 'open',
  VITE_FEATURE_ONLINE: false, VITE_FEATURE_RANKED: false, VITE_FEATURE_ONLINE_MATCH_RUNTIME: false,
  VITE_FEATURE_ONLINE_DIAGNOSTICS: false, VITE_FEATURE_ONLINE_DEV_MENU: false,
  VITE_FEATURE_DEBUG_TOOLS: false, VITE_FEATURE_ARCADE_MODE: true, VITE_FEATURE_TRAINING_MODE: true,
};
await build({
  root: game, configFile: false, envDir: false, mode: 'steam-playtest',
  define: Object.fromEntries(Object.entries(settings).map(([key, value]) =>
    ['import.meta.env.' + key, JSON.stringify(String(value))])),
  build: { outDir: web, emptyOutDir: true },
});
for (const file of readdirSync(web, { recursive: true, withFileTypes: true })) {
  if (file.isDirectory()) continue;
  const absolute = join(file.parentPath, file.name);
  const relative = absolute.slice(web.length + 1).replaceAll('\\', '/');
  if (file.name === 'README.md') rmSync(absolute);
  else if (!file.isFile() || !origin.assetPath('gwplay://game/' + relative)) {
    throw new Error('Unexpected bundled resource: ' + relative);
  }
}
execFileSync('tar.exe', ['-a', '-cf', zip, '-C', out, name]);
const report = { ...profile, electronSha256: checksum, exeSha256: digest(exe), zipSha256: digest(zip) };
writeFileSync(join(out, 'build.json'), JSON.stringify(report, null, 2));
console.log(report);
