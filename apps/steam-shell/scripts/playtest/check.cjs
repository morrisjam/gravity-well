'use strict';

const assert = require('node:assert/strict');
const { execFileSync, spawnSync } = require('node:child_process');
const { mkdirSync, mkdtempSync, writeFileSync, rmSync } = require('node:fs');
const { join, resolve } = require('node:path');

const out = resolve(__dirname, '../../../../build-artifacts/windows-playtest');
const temp = mkdtempSync(join(out, 'Clean install '));
const profile = join(temp, 'verification-profile');
const exe = join(temp, 'Gravity Well Private Playtest', 'GravityWellPlaytest.exe');
mkdirSync(profile);

function launch() {
  const child = spawnSync(exe, [
    '--check-playtest', '--user-data-dir=' + profile, '--mute-audio', '--use-angle=swiftshader', '--disable-breakpad',
  ], {
    windowsHide: true, cwd: temp, encoding: 'utf8', timeout: 90000,
    env: { ...process.env, APPDATA: temp, LOCALAPPDATA: temp, TEMP: temp, TMP: temp },
  });
  if (child.error) throw child.error;
  assert.equal(child.status, 0, child.stderr + child.stdout);
  const line = child.stdout.split(/\r?\n/).find(text => text.startsWith('PLAYTEST '));
  assert.ok(line, child.stderr + child.stdout);
  const result = JSON.parse(line.slice(9));
  assert.deepEqual(result.fighters.sort(), ['abyssal', 'bell', 'duelist', 'vanguard', 'void_seer']);
  assert.equal(result.errors, 0);
  assert.equal(result.blockedRequests, 0);
  assert.equal(result.after, '80%');
  return result;
}

try {
  execFileSync('tar.exe', ['-xf', join(out, 'GravityWellPlaytest-win32-x64.zip'), '-C', temp]);
  const first = launch();
  assert.equal(first.before, '70%');
  const restart = launch();
  assert.equal(restart.before, first.after);
  const report = {
    sourceSha: require(join(temp, 'Gravity Well Private Playtest/resources/app/package.json')).sourceSha,
    first, restart,
  };
  writeFileSync(join(out, 'check.json'), JSON.stringify(report, null, 2));
  console.log(report);
} finally {
  rmSync(temp, { recursive: true, force: true, maxRetries: 5 });
}
