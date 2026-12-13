'use strict';

const assert = require('node:assert/strict');
const test = require('node:test');
const { mkdtempSync, rmSync, writeFileSync, mkdirSync } = require('node:fs');
const { join } = require('node:path');
const { tmpdir } = require('node:os');
const { entry, assetPath, respond } = require('../scripts/playtest/origin.cjs');

test('only the playtest entry and packaged assets resolve', () => {
  assert.equal(assetPath(entry), 'index.html');
  assert.equal(assetPath('gwplay://game/assets/a/b.png?v=4'), 'assets/a/b.png');
  for (const url of [
    'file:///C:/private.js', 'https://game/assets/a.js', 'gwplay://game@other/assets/a.js',
    'gwplay://game:99/assets/a.js', entry + '?debug=1', 'gwplay://game/main.cjs',
    ...['../main.js', 'a/../../main.js', '%2e%2e/a.js', 'a%2fb.js', 'a\\b.js', 'a./b.js',
      '/b.js', 'CON.js', 'com1/a.js', 'C:/a.js', 'a:b.js', 'b.html', 'a.png?v=1&x=2',
      'a.js?v=1', 'a.js#x'].map(path => 'gwplay://game/assets/' + path),
  ]) assert.equal(assetPath(url), null, url);
});

test('restricted document, typed modules and bounded movie reads', async t => {
  const dir = mkdtempSync(join(tmpdir(), 'game test '));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  mkdirSync(join(dir, 'assets'));
  writeFileSync(join(dir, 'index.html'), '<html></html>');
  writeFileSync(join(dir, 'assets', 'game.js'), 'export {}');
  writeFileSync(join(dir, 'assets', 'film.mp4'), '0123456789');
  const get = (url, options) => respond(dir, new Request(url, options));
  const html = await get(entry);
  assert.match(html.headers.get('content-security-policy'), /default-src 'none'/);
  assert.doesNotMatch(html.headers.get('content-security-policy'), /https?:|wss:|file:|unsafe-eval/);
  assert.equal(await html.text(), '<html></html>');
  const script = await get('gwplay://game/assets/game.js');
  assert.equal(script.headers.get('content-type'), 'text/javascript');
  assert.equal(await script.text(), 'export {}');
  assert.equal((await get(entry, { method: 'POST' })).status, 403);
  assert.equal((await get('gwplay://game/assets/missing.jpg')).status, 404);
  const film = range => get('gwplay://game/assets/film.mp4', { headers: { range } });
  const slice = await film('bytes=1-3');
  assert.equal(slice.status, 206);
  assert.equal(slice.headers.get('content-range'), 'bytes 1-3/10');
  assert.equal(await slice.text(), '123');
  assert.equal(await (await film('bytes=8-')).text(), '89');
  assert.equal((await film('bytes=100-')).status, 416);
  assert.equal((await film('bytes=5-2')).status, 416);
});
