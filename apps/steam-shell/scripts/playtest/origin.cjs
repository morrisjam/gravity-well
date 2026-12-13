'use strict';

const { stat } = require('node:fs/promises');
const { createReadStream } = require('node:fs');
const { Readable } = require('node:stream');
const { extname, join } = require('node:path');

const origin = 'gwplay://game';
const entry = origin + '/index.html';
const types = {
  '.html': 'text/html', '.css': 'text/css', '.js': 'text/javascript',
  '.jpg': 'image/jpeg', '.png': 'image/png', '.svg': 'image/svg+xml',
  '.glb': 'model/gltf-binary', '.json': 'application/json', '.woff2': 'font/woff2',
  '.mp3': 'audio/mpeg', '.mp4': 'video/mp4',
};
const policy = [
  "default-src 'none'", "script-src 'self'", "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:", "media-src 'self' blob:", "font-src 'self'",
  "connect-src 'self' data: blob:", "base-uri 'none'", "form-action 'none'", "frame-ancestors 'none'",
].join('; ');

// Match literal generated asset URLs only. No decoding, Windows drive names,
// device paths, alternate streams or arbitrary file fallback. Strip only the
// numeric version tag used by the required sprite atlases.
function assetPath(url) {
  if (url === entry) return 'index.html';
  if (!url.startsWith(origin + '/assets/')) return null;
  const file = url.slice(origin.length + 1).replace(/\.png\?v=\d+$/, '.png');
  const safe = file.split('/').every(part =>
    /^[a-zA-Z0-9_-][a-zA-Z0-9_.-]*$/.test(part) && !part.endsWith('.')
    && !/^(con|prn|aux|nul|com\d|lpt\d)(\.|$)/i.test(part));
  const ext = extname(file);
  return safe && types[ext] && ext !== '.html' ? file : null;
}

async function respond(root, request) {
  const file = assetPath(request.url);
  if (!file || request.method !== 'GET') return new Response(null, { status: 403 });
  const headers = {
    'Content-Type': types[extname(file)],
    'Content-Security-Policy': policy,
    'X-Content-Type-Options': 'nosniff',
    'Cache-Control': 'no-store',
  };
  const path = join(root, file);
  let size;
  try {
    const info = await stat(path);
    if (!info.isFile() || !info.size) return new Response(null, { status: 404 });
    size = info.size;
  } catch {
    return new Response(null, { status: 404 });
  }
  // Chromium seeks within the opening film and music using byte ranges.
  const range = request.headers.get('range');
  let start = 0;
  let end = size - 1;
  if (range) {
    const match = /^bytes=(\d+)-(\d*)$/.exec(range);
    start = Number(match?.[1]);
    end = Math.min(Number(match?.[2] || size - 1), size - 1);
    if (!match || start > end) {
      return new Response(null, { status: 416, headers: { 'Content-Range': 'bytes */' + size } });
    }
    headers['Content-Range'] = `bytes ${start}-${end}/${size}`;
  }
  headers['Accept-Ranges'] = 'bytes';
  headers['Content-Length'] = String(end - start + 1);
  const bytes = Readable.toWeb(createReadStream(path, { start, end }));
  return new Response(bytes, { status: range ? 206 : 200, headers });
}

module.exports = { entry, assetPath, respond };
