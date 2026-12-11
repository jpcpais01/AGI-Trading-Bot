// GET /api/feed: the open markets worth browsing, packed small (about 1,200 events and 3,000 markets, ~400 KB
// gzipped) from ~45 Gamma pages. Vercel's CDN keeps each answer for a minute and serves it stale for ten while
// the next one builds, so a page load never waits on Polymarket.
import { buildFeed } from '../core.mjs';

async function getJson(url) {
  const r = await fetch(url, { headers: { accept: 'application/json' } });
  if (!r.ok) throw new Error(`HTTP ${r.status} from ${new URL(url).pathname}`);
  return r.json();
}

export default async function handler(req, res) {
  try {
    const feed = await buildFeed(getJson);
    res.statusCode = 200;
    res.setHeader('content-type', 'application/json; charset=utf-8');
    res.setHeader('cache-control', 'public, max-age=0, s-maxage=60, stale-while-revalidate=600');
    res.end(JSON.stringify(feed));
  } catch (err) {
    res.statusCode = 502;
    res.setHeader('content-type', 'application/json; charset=utf-8');
    res.setHeader('cache-control', 'no-store');
    res.end(JSON.stringify({ error: String((err && err.message) || err) }));
  }
}
