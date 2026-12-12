// Local stand-in for Vercel: node market-browser/dev.mjs, then open http://localhost:8787
// Serves the static files, /api/feed (cached a minute, like the CDN) and the /gamma, /data and /clob proxies that
// vercel.json sets up. Behind a proxy, run it with NODE_USE_ENV_PROXY=1.
import http from 'node:http';
import { readFile } from 'node:fs/promises';
import { extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';
import feed from './api/feed.mjs';

const ROOT = fileURLToPath(new URL('.', import.meta.url));
const UPSTREAM = {
  '/gamma/': 'https://gamma-api.polymarket.com/',
  '/data/': 'https://data-api.polymarket.com/',
  '/clob/': 'https://clob.polymarket.com/',
};
const TYPES = {
  '.html': 'text/html; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.json': 'application/json', '.webmanifest': 'application/manifest+json',
  '.svg': 'image/svg+xml', '.png': 'image/png', '.ico': 'image/x-icon',
};
let cached = null;

http.createServer(async (req, res) => {
  const url = new URL(req.url, 'http://localhost');
  try {
    if (url.pathname === '/api/feed') {
      if (cached && Date.now() - cached.at < 60e3) {
        res.writeHead(200, { 'content-type': 'application/json; charset=utf-8' });
        return res.end(cached.body);
      }
      const chunks = [];
      const capture = {
        statusCode: 200, headers: {},
        setHeader(k, v) { this.headers[k] = v; },
        end(body) {
          if (this.statusCode === 200) cached = { at: Date.now(), body };
          res.writeHead(this.statusCode, this.headers);
          res.end(body);
        },
      };
      return feed(req, capture, chunks);
    }
    for (const [prefix, up] of Object.entries(UPSTREAM)) {
      if (url.pathname.startsWith(prefix)) {
        const r = await fetch(up + url.pathname.slice(prefix.length) + url.search);
        res.writeHead(r.status, { 'content-type': r.headers.get('content-type') || 'application/json' });
        return res.end(Buffer.from(await r.arrayBuffer()));
      }
    }
    const file = normalize(join(ROOT, url.pathname === '/' ? 'index.html' : decodeURIComponent(url.pathname)));
    if (!file.startsWith(ROOT) || file.includes(`${ROOT}api`)) { res.writeHead(404); return res.end('not found'); }
    const body = await readFile(file);
    res.writeHead(200, { 'content-type': TYPES[extname(file)] || 'application/octet-stream' });
    res.end(body);
  } catch (err) {
    res.writeHead(err.code === 'ENOENT' ? 404 : 502, { 'content-type': 'text/plain' });
    res.end(String(err.message || err));
  }
}).listen(Number(process.env.PORT) || 8787, () => {
  console.log(`markets: http://localhost:${Number(process.env.PORT) || 8787}`);
});
