import { decide, eventsFromGamma, buildFeed, time, TOPICS, NOISE, GAMMA } from './core.mjs';

// ---------- small helpers ----------
const $ = (s, el = document) => el.querySelector(s);
const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const safeUrl = (u) => (typeof u === 'string' && /^https:\/\/[^\s"'<>]+$/i.test(u) ? u : '');
const H = 3600e3;
const DAY = 24 * H;
const PENDING = new Set(['pending', 'proposed', 'disputed']);
const canHover = matchMedia('(hover: hover)').matches;
const tick = () => { if (!canHover && navigator.vibrate) { try { navigator.vibrate(8); } catch { /* not allowed */ } } };

const fmtPct = (p) => (p == null || !Number.isFinite(p) ? '–' : p < 0.005 ? '<1%' : p > 0.995 ? '>99%' : `${Math.round(p * 100)}%`);
const trim0 = (s) => s.replace(/\.0(?=[KMB]$)/, '');
function fmtUsd(v) {
  v = Number(v) || 0;
  const a = Math.abs(v);
  if (a < 1e3) return `$${Math.round(v)}`;
  if (a < 1e6) return trim0(`$${(v / 1e3).toFixed(a < 1e4 ? 1 : 0)}K`);
  if (a < 1e9) return trim0(`$${(v / 1e6).toFixed(a < 1e7 ? 1 : 0)}M`);
  return trim0(`$${(v / 1e9).toFixed(1)}B`);
}
const money = (v) => (v < 1e5 ? `$${Math.round(v).toLocaleString('en-US')}` : fmtUsd(v));
const shares = (s) => (s < 1e5 ? Math.round(s).toLocaleString('en-US') : fmtUsd(s).slice(1));
const cents = (p) => (p == null || !Number.isFinite(p) ? '–' : p < 0.01 ? `${(p * 100).toFixed(1)}¢` : `${Math.round(p * 1000) / 10}¢`);
// A book's spread and midpoint: to a hundredth of a cent, so a 57.3/57.4 book reads 57.35¢, not 57.3¢.
const centsFine = (p) => (p == null || !Number.isFinite(p) ? '–' : `${+(p * 100).toFixed(2)}¢`);
function chg(d, cls = '') {
  if (d == null || !Number.isFinite(d)) return '';
  const pts = d * 100;
  if (Math.abs(pts) < 0.5) return '';
  const up = pts > 0;
  return `<span class="chg ${up ? 'up' : 'down'} ${cls}">${up ? '▲' : '▼'} ${Math.abs(pts) < 10 ? Math.abs(pts).toFixed(1).replace(/\.0$/, '') : Math.round(Math.abs(pts))}</span>`;
}
const F = (o) => new Intl.DateTimeFormat(undefined, o);
const tf = {
  hm: F({ hour: '2-digit', minute: '2-digit' }),
  wd: F({ weekday: 'short' }),
  md: F({ month: 'short', day: 'numeric' }),
  my: F({ month: 'short', year: 'numeric' }),
  mdy: F({ month: 'short', day: 'numeric', year: 'numeric' }),
  full: F({ weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }),
  date: F({ weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' }),
  axisD: F({ month: 'short', day: 'numeric' }),
  wdhm: F({ weekday: 'short', hour: '2-digit', minute: '2-digit' }),
};
function dayDiff(now, at) {
  const a = new Date(now); a.setHours(0, 0, 0, 0);
  const b = new Date(at); b.setHours(0, 0, 0, 0);
  return Math.round((b - a) / DAY);
}
// A date read from the words is a whole day in UTC: show it as that calendar day wherever the reader is.
const dayOf = (t) => { const u = new Date(t); return new Date(u.getUTCFullYear(), u.getUTCMonth(), u.getUTCDate(), 12).getTime(); };
function relDay(at, now) {
  const dd = dayDiff(now, at);
  if (dd <= 0) return 'Today';
  if (dd === 1) return 'Tomorrow';
  if (dd < 7) return tf.wd.format(at);
  if (dd < 300) return tf.md.format(at);
  return tf.my.format(at);
}
// How far off, in words: "in 5 h", "in 4 days", "in 3 weeks", "in 23 months".
function relSpan(at, now) {
  const d = at - now;
  if (d <= 0) return 'now';
  if (d < H) return `in ${Math.max(1, Math.round(d / 60e3))} min`;
  if (d < 36 * H) return `in ${Math.round(d / H)} h`;
  if (d < 14 * DAY) return `in ${Math.round(d / DAY)} days`;
  if (d < 60 * DAY) return `in ${Math.round(d / (7 * DAY))} weeks`;
  if (d < 700 * DAY) return `in ${Math.round(d / (30.4 * DAY))} months`;
  return `in ${Math.round(d / (365 * DAY))} years`;
}
function relTime(at, now, withTime = true) {
  const d = at - now;
  if (d <= 0) return 'now';
  if (d < H) return `in ${Math.max(1, Math.round(d / 60e3))} min`;
  if (d < 6 * H) return `in ${Math.round(d / H)} h`;
  const dd = dayDiff(now, at);
  const hm = withTime ? ` ${tf.hm.format(at)}` : '';
  if (dd === 0) return withTime ? `Today${hm}` : 'Today';
  if (dd === 1) return withTime ? `Tomorrow${hm}` : 'Tomorrow';
  if (dd < 7) return `${tf.wd.format(at)}${hm}`;
  if (dd < 300) return tf.md.format(at);
  return tf.my.format(at);
}
function ago(t, now) {
  const s = Math.max(0, Math.round((now - t) / 1000));
  if (s < 50) return `${s}s ago`;
  if (s < 3600) return `${Math.round(s / 60)} min ago`;
  return `${Math.round(s / 3600)} h ago`;
}
const plural = (n, one, many) => `${n.toLocaleString()} ${n === 1 ? one : many}`;
function hue(s) { let h = 0; for (const c of String(s)) h = (h * 31 + c.charCodeAt(0)) % 360; return h; }
function initials(t) { return String(t || '?').replace(/[^\p{L}\p{N} ]/gu, ' ').trim().split(/\s+/).slice(0, 2).map((w) => w[0]).join('').toUpperCase() || '?'; }
function pic(e, cls = 'pic') {
  const src = safeUrl(e.img);
  const av = `<div class="${cls} av" style="--h:${hue(e.id)}">${esc(initials(e.title))}</div>`;
  return src ? `<img class="${cls}" src="${esc(src)}" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer" data-av="${esc(initials(e.title))}" data-h="${hue(e.id)}">` : av;
}
const listOf = (v) => { if (Array.isArray(v)) return v; try { const x = JSON.parse(v); return Array.isArray(x) ? x : []; } catch { return []; } };
function api(path) {
  return fetch(path, { headers: { accept: 'application/json' } }).then((r) => {
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.json();
  });
}
const STAR_PATH = '<path d="M10 2.6l2.27 4.6 5.08.74-3.68 3.58.87 5.06L10 14.2l-4.54 2.38.87-5.06L2.65 7.94l5.08-.74z"/>';
const ICON = {
  star: `<svg class="icon-star" viewBox="0 0 20 20" aria-hidden="true">${STAR_PATH}</svg>`,
  copy: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="5.5" y="5.5" width="8" height="8" rx="2"/><path d="M10.5 5.5V4A1.5 1.5 0 0 0 9 2.5H4A1.5 1.5 0 0 0 2.5 4v5A1.5 1.5 0 0 0 4 10.5h1.5"/></svg>',
  check: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 8.5l3 3 7-7"/></svg>',
  x: '<svg viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M3 3l6 6M9 3L3 9"/></svg>',
};

// ---------- preferences ----------
// The three range filters are sliders over fixed stops; a handle at either end means "no limit".
const WHEN_H = [0, 1, 6, 12, 24, 48, 72, 168, 336, 720, 2160, 4320, 8760, Infinity];
const WHEN_L = ['now', '1 hour', '6 hours', '12 hours', '1 day', '2 days', '3 days', '1 week', '2 weeks', '1 month', '3 months', '6 months', '1 year', 'any time'];
const VOL_V = [0, 100, 500, 1e3, 5e3, 1e4, 5e4, 1e5, 5e5, 1e6, 5e6, 1e7, Infinity];
const RANGE = {
  odds: { n: 101, def: [0, 100] },
  when: { n: WHEN_H.length, def: [0, WHEN_H.length - 1] },
  vol: { n: VOL_V.length, def: [VOL_V.indexOf(1e3), VOL_V.length - 1] },
};
const SORTS = ['trending', 'soon', 'top', 'new', 'movers'];
const HIDES = { ...NOISE, certain: 'Near-certain markets', games: 'Single games' };
const HIDE_NOTES = {
  weather: 'Temperatures, rain, storms', counts: 'How many times someone posts', prices: 'Up or down, above $X on a date',
  mentions: 'Will they say a word', odds: 'Markets on another market’s odds', props: 'Spreads, totals, exact scores, props',
  certain: 'Already 98.5% one way', games: 'Matches and games: soccer, NBA, tennis, esports…',
};
const DEFAULT_HIDE = ['weather', 'counts', 'prices', 'mentions', 'odds', 'props', 'certain'];
const PREF_KEY = 'markets.prefs.v1';
const defaultRanges = () => Object.fromEntries(Object.entries(RANGE).map(([k, r]) => [k, [...r.def]]));
function readRanges(p) {
  const r = defaultRanges();
  if (p.range && typeof p.range === 'object') {
    for (const k of Object.keys(r)) {
      const v = p.range[k];
      if (Array.isArray(v) && v.length === 2 && v.every(Number.isInteger) && v[0] >= 0 && v[1] < RANGE[k].n && v[0] < v[1]) r[k] = v;
    }
    return r;
  }
  // the first version kept presets: carry them over
  if (p.odds === 'close') r.odds = [35, 65];
  else if (p.odds === 'fav') r.odds = [75, 95];
  else if (p.odds === 'heavy') r.odds = [95, 100];
  const w = { '1d': 24, '3d': 72, '7d': 168, '30d': 720 }[p.within];
  if (w) r.when = [0, WHEN_H.indexOf(w)];
  const v = VOL_V.indexOf(p.minVol);
  if (v >= 0) r.vol = [v, VOL_V.length - 1];
  return r;
}
function loadPrefs() {
  try {
    const p = JSON.parse(localStorage.getItem(PREF_KEY) || '{}');
    let hide = Array.isArray(p.hide) ? p.hide.filter((k) => k in HIDES) : [...DEFAULT_HIDE];
    // a switch added since these were saved starts in its default position
    const known = new Set(Array.isArray(p.known) ? p.known : Object.keys(HIDES));
    hide = [...new Set([...hide, ...DEFAULT_HIDE.filter((k) => !known.has(k))])];
    return {
      sort: SORTS.includes(p.sort) ? p.sort : 'trending',
      topic: p.topic === 'all' || TOPICS[p.topic] ? p.topic : 'all',
      range: readRanges(p), hide,
    };
  } catch { return { sort: 'trending', topic: 'all', range: defaultRanges(), hide: [...DEFAULT_HIDE] }; }
}
let prefs = loadPrefs();
function savePrefs() { try { localStorage.setItem(PREF_KEY, JSON.stringify({ ...prefs, known: Object.keys(HIDES) })); } catch { /* private mode */ } }
const isDef = (k) => prefs.range[k][0] === RANGE[k].def[0] && prefs.range[k][1] === RANGE[k].def[1];
const atEnds = (k, [lo, hi]) => lo === 0 && hi === RANGE[k].n - 1;
// The slider's reading, and the short form a filter pill shows.
function rangeText(k, [lo, hi] = prefs.range[k], pill = false) {
  const last = RANGE[k].n - 1;
  if (k === 'odds') {
    if (atEnds(k, [lo, hi])) return pill ? 'Any odds' : 'Any';
    const s = hi === last ? `${lo}% or more` : lo === 0 ? `Up to ${hi}%` : `${lo}% – ${hi}%`;
    return pill ? `Favourite ${s.replace(/^Up/, 'up')}` : s;
  }
  if (k === 'when') {
    if (atEnds(k, [lo, hi])) return 'Any time';
    const s = lo === 0 ? `Within ${WHEN_L[hi]}` : hi === last ? `After ${WHEN_L[lo]}` : `In ${WHEN_L[lo]} – ${WHEN_L[hi]}`;
    return pill ? `Resolves ${s.toLowerCase()}` : s;
  }
  if (atEnds(k, [lo, hi])) return pill ? 'Any volume' : 'Any';
  const s = hi === last ? `${fmtUsd(VOL_V[lo])} or more` : lo === 0 ? `Under ${fmtUsd(VOL_V[hi])}` : `${fmtUsd(VOL_V[lo])} – ${fmtUsd(VOL_V[hi])}`;
  return pill ? `Volume ${s.replace(/^Under/, 'under')}` : s;
}

// ---------- state ----------
const urlView = () => (new URL(location.href).searchParams.get('view') === 'starred' ? 'starred' : 'all');
const state = {
  events: [], byId: new Map(), at: 0, loadedAt: 0, error: null, loading: true,
  query: '', found: [], searching: false, shown: 120,
  open: null, detail: null, view: urlView(),
  starFetched: new Map(), starLoading: false, fromCache: false,
};

// ---------- stars (kept in this browser) ----------
const STAR_KEY = 'markets.stars.v1';
function loadStars() {
  try {
    const v = JSON.parse(localStorage.getItem(STAR_KEY) || '[]');
    return new Map((Array.isArray(v) ? v : []).filter((x) => x && x.id != null).map((x) => [String(x.id), { ...x, id: String(x.id) }]));
  } catch { return new Map(); }
}
let stars = loadStars();
function saveStars() { try { localStorage.setItem(STAR_KEY, JSON.stringify([...stars.values()])); } catch { /* private mode */ } }
const isStarred = (id) => id != null && stars.has(String(id));
function toggleStar(e) {
  const id = String(e.id);
  if (stars.has(id)) stars.delete(id);
  else stars.set(id, { id, slug: e.slug || '', title: e.title || '', img: e.img || '', at: Date.now() });
  saveStars();
  starsChanged();
}
function starsChanged() {
  renderStarBtn();
  drawStarBtn();
  // keep the list where it is: only the star marks change, unless the starred list itself is showing
  if (state.view === 'starred') { render(); return; }
  for (const r of listEl.querySelectorAll('.row')) {
    const on = isStarred(r.dataset.id);
    r.classList.toggle('starred', on);
    const b = r.querySelector('.star');
    if (b) { b.setAttribute('aria-pressed', String(on)); b.setAttribute('aria-label', on ? 'Unstar' : 'Star'); b.title = on ? 'Unstar' : 'Star'; }
  }
}
window.addEventListener('storage', (ev) => { if (ev.key === STAR_KEY) { stars = loadStars(); starsChanged(); } });
function renderStarBtn() {
  const b = $('#starbtn');
  const on = state.view === 'starred';
  b.setAttribute('aria-pressed', String(on));
  b.classList.toggle('has', stars.size > 0);
  $('#starn').textContent = stars.size ? String(stars.size) : '';
  b.title = on ? 'Back to all markets' : `Starred markets${stars.size ? ` (${stars.size})` : ''}`;
}
function bumpStarBtn() { const b = $('#starbtn'); b.classList.remove('bump'); void b.offsetWidth; b.classList.add('bump'); }
// A starred market that is not in the feed (small, or closed): fetched on its own.
const stubOf = (s, raw, extra) => ({
  id: s.id, slug: raw?.slug || s.slug, title: raw?.title || s.title, img: raw?.image || raw?.icon || s.img,
  markets: [], noise: [], v24: 0, vol: Number(raw?.volume) || 0, liq: 0, topic: 'other', stub: true, ...extra,
});
async function ensureStarred() {
  if (state.starLoading) return;
  const fresh = (x) => x && Date.now() - x._at < 120e3;
  const need = [...stars.values()].filter((s) => !state.byId.has(s.id) && !fresh(state.starFetched.get(s.id)));
  if (!need.length) return;
  state.starLoading = true;
  let i = 0;
  async function worker() {
    while (i < need.length) {
      const s = need[i++];
      let rec;
      try {
        const raw = await api(`/gamma/events/${encodeURIComponent(s.id)}`);
        [rec] = raw && !raw.closed ? eventsFromGamma([raw], Date.now()) : [];
        if (!rec) rec = stubOf(s, raw, { closed: true });
      } catch { rec = stubOf(s, null, { failed: true }); }
      rec._at = Date.now();
      state.starFetched.set(s.id, rec);
    }
  }
  await Promise.all(Array.from({ length: Math.min(6, need.length) }, worker));
  state.starLoading = false;
  if (state.view === 'starred') render();
}

// ---------- what a row shows ----------
const isYesNo = (m) => m.out.length === 2 && /^yes$/i.test(m.out[0]) && /^no$/i.test(m.out[1]);
const side = (m) => (m.p == null ? null : Math.max(m.p, 1 - m.p));
const certain = (m) => m.p != null && (m.p >= 0.985 || m.p <= 0.015);
const winners = (e) => e.markets.filter((m) => m.smt === 'moneyline');
const isGame = (e) => e.markets.some((m) => m.gs || m.smt);
const label = (m) => { const t = m.t || m.q; return /^draw\b/i.test(t) ? 'Draw' : t; };
const MONTH_NAMES = /\b(January|February|March|April|June|July|August|September|October|November|December)\b/g;
const short = (s) => String(s).replace(MONTH_NAMES, (w) => w.slice(0, 3));
// An outcome's own name inside its event: "Game Spread +/-3.5", not "Copenhagen: A vs B Game Spread +/-3.5"; a game's
// main market (titled as the game) is its "Winner".
function outLabel(m, e) {
  const t = label(m); const title = String(e.title || '');
  if (words(t) === words(title)) return m.smt === 'moneyline' ? 'Winner' : m.q && words(m.q) !== words(title) ? m.q : 'Main market';
  if (title.length > 8 && words(t).startsWith(words(title))) {
    const rest = t.slice(title.length).replace(/^[\s:·\-–]+/, '');
    if (rest.length > 1) return rest;
  }
  return t;
}
// The market that is the event's own question: a game's winner market, the only market, or the one titled as the
// event. A soccer game has three winner markets (home, draw, away): no single one.
function mainMarket(e) {
  const ml = winners(e);
  if (ml.length) return ml.length === 1 ? ml[0] : null;
  if (e.markets.length === 1) return e.markets[0];
  return e.markets.find((m) => m.q === e.title && !m.t) || null;
}
// A Yes/No market that stands for one outcome of a bigger question ("Kevin Holland", "Draw") shows its name.
const named = (m, e) => !!m.t && words(m.t) !== words(e.title);
function isLadder(e) {
  if (e.neg || e.markets.length < 2) return false;
  return new Set(e.markets.map((m) => m.end)).size > 1;
}
const EMPTY_INFO = { when: null, main: null, lead: null, move: null, fav: null, allCertain: false };
function analyze(e, now, hideCertain) {
  const ms = e.markets;
  const allCertain = ms.every(certain);
  const pool = hideCertain && !allCertain ? ms.filter((m) => !certain(m)) : ms;
  let next = null; let pend = null;
  for (const m of pool) {
    const d = decide(m, e, now);
    if (!d.at) continue;
    if (PENDING.has(d.kind)) { if (!pend || d.at < pend.d.at) pend = { m, d }; } else if (!next || d.at < next.d.at) next = { m, d };
  }
  const when = next || pend;
  const main = mainMarket(e);
  let lead = main;
  if (!lead) {
    if (isLadder(e)) lead = (when && when.m) || pool[0];
    else lead = pool.reduce((a, b) => ((b.p ?? -1) > (a.p ?? -1) ? b : a), pool[0]);
  }
  let move = null;
  for (const m of ms) {
    if (m.d1 == null || (m.v24 < 500 && m.vol < 10000)) continue;
    if (!move || Math.abs(m.d1) > Math.abs(move.d1)) move = m;
  }
  const fav = e.neg && !main ? Math.max(...pool.map((m) => m.p ?? 0)) : side(lead);
  return { allCertain, when, main, lead, move, fav };
}
// The outcomes a row lists: a game's winners, else every market (the decided ones left out when hidden).
function outcomes(e) {
  const ml = winners(e);
  if (ml.length > 1) return [...ml].sort((p, q) => (q.p ?? -1) - (p.p ?? -1));
  let ms = e.markets.filter((x) => !(prefs.hide.includes('certain') && certain(x)));
  if (!ms.length) ms = e.markets;
  if (!isLadder(e)) return [...ms].sort((p, q) => (q.p ?? -1) - (p.p ?? -1));
  // a "by date" ladder: the dates still ahead, nearest first (the passed ones only when nothing is ahead)
  const now = Date.now();
  const ahead = ms.filter((x) => !x.end || x.end > now);
  return [...(ahead.length ? ahead : ms)].sort((p, q) => (p.end || 0) - (q.end || 0));
}
function oddsCell(e, info, sort) {
  const m = info.main;
  if (sort === 'movers' && info.move && !(info.move === m && isYesNo(m) && !named(m, e))) {
    const x = info.move;
    const name = x.t ? `${short(outLabel(x, e))}${isYesNo(x) ? '' : ` · ${x.out[0]}`}` : isYesNo(x) ? 'Yes' : x.out[0];
    return `<div class="odds"><div class="o lead"><span>${esc(name)}</span><b>${fmtPct(x.p)}</b></div><div class="o"><span></span>${chg(x.d1)}</div></div>`;
  }
  if (m && isYesNo(m) && !named(m, e)) {
    return `<div class="odds"><div class="solo"><b>${fmtPct(m.p)}</b><span>Yes</span>${chg(m.d1)}</div></div>`;
  }
  if (m && m.out.length === 2 && !isYesNo(m)) {
    const a = { l: m.out[0], p: m.p };
    const b = { l: m.out[1], p: m.p == null ? null : 1 - m.p };
    const [x, y] = (a.p ?? 0) >= (b.p ?? 0) ? [a, b] : [b, a];
    return `<div class="odds"><div class="o lead"><span>${esc(x.l)}</span><b>${fmtPct(x.p)}</b></div><div class="o"><span>${esc(y.l)}</span><b>${fmtPct(y.p)}</b></div></div>`;
  }
  // several outcomes: the leaders, or the next rungs of a "by date" ladder
  return `<div class="odds">${outcomes(e).slice(0, 2).map((x, i) => `<div class="o${i ? '' : ' lead'}"><span>${esc(short(outLabel(x, e)))}</span><b>${fmtPct(x.p)}</b></div>`).join('')}</div>`;
}
// A live game's state in a few words: "1–1 · Map 3", "Set 2 · 4–4", "1–0 · Half-time".
const PERIODS = { HT: 'Half-time', '1H': '1st half', '2H': '2nd half', ET: 'Extra time', PEN: 'Penalties', Q1: 'Q1', Q2: 'Q2', Q3: 'Q3', Q4: 'Q4', OT: 'Overtime', P1: '1st period', P2: '2nd period', P3: '3rd period' };
function liveText(e, long = false) {
  const s = String(e.score || '').trim(); const p = String(e.period || '').trim().toUpperCase();
  const dash = (x) => x.replace(/\s*-\s*/g, '–');
  if (/\|bo\d/i.test(s) || e.lane === 'esports') {
    const [rounds = '', series = ''] = s.split('|');
    const unit = /counter-strike|valorant|\bcs2?\b|rainbow six|overwatch/i.test(e.title) ? 'Map' : 'Game';
    const g = /^(\d+)\/(\d+)$/.exec(p);
    const cur = rounds.split(',').pop().trim();
    const out = [];
    if (/^\d+-\d+$/.test(series)) out.push(long ? `Series ${dash(series)}` : dash(series));
    if (g) out.push(long && /^\d+-\d+$/.test(cur) && !/^0+-0+$/.test(cur) ? `${unit} ${g[1]}: ${dash(cur)}` : `${unit} ${g[1]}`);
    return out.join(' · ');
  }
  if (/^S\d$/.test(p)) {
    const sets = s.split(',').map((x) => x.replace(/\(.*?\)/g, '').trim()).filter((x) => /^\d+-\d+$/.test(x));
    if (!sets.length) return `Set ${p.slice(1)}`;
    return long ? `Set ${p.slice(1)} · ${sets.map(dash).join(', ')}` : `Set ${p.slice(1)} · ${dash(sets[sets.length - 1])}`;
  }
  const inning = /^([TB])(\d+)$/.exec(p);
  const per = PERIODS[p] || (inning ? `${inning[1] === 'T' ? 'Top' : 'Bottom'} ${inning[2]}` : '');
  const sc = per && /^\d+\s*-\s*\d+$/.test(s) ? dash(s) : '';
  return [sc, per].filter(Boolean).join(' · ');
}
function whenParts(info, e, now) {
  if (!info.when) return { main: '–', sub: '' };
  const { d } = info.when;
  switch (d.kind) {
    case 'live': return { main: '<span class="livepill">Live</span>', sub: esc(liveText(e) || 'In play'), live: true };
    case 'game': return { main: relTime(d.start, now), sub: 'Starts', text: relTime(d.start, now) };
    case 'pending': return { main: 'Ended', sub: '<span class="warn">Result pending</span>', text: 'Result pending' };
    case 'proposed': return { main: 'Ended', sub: '<span class="warn">Result proposed</span>', text: 'Result proposed' };
    case 'disputed': return { main: 'Disputed', sub: '<span class="warn">Result disputed</span>', text: 'Disputed' };
    default: {
      const t = d.allDay ? relDay(dayOf(d.at), now) : relTime(d.at, now, d.at - now < 2 * DAY);
      return { main: t, sub: '', text: t };
    }
  }
}
const SECTIONS = ['Live now', 'Ended, awaiting the result', 'Today', 'Tomorrow', 'Next 7 days', 'Next 30 days', 'Later', 'No date'];
function sectionOf(info, now) {
  if (!info.when) return 7;
  const { d } = info.when;
  if (d.kind === 'live') return 0;
  if (PENDING.has(d.kind)) return 1;
  const dd = dayDiff(now, d.kind === 'game' ? d.start : d.allDay ? dayOf(d.at) : d.at);
  if (dd <= 0) return 2;
  if (dd === 1) return 3;
  if (dd < 7) return 4;
  if (dd < 31) return 5;
  return 6;
}

// ---------- filtering and sorting ----------
function words(s) { return String(s || '').toLowerCase().normalize('NFKD').replace(/[̀-ͯ]/g, ''); }
function haystack(e) {
  if (!e._hay) e._hay = words([e.title, ...e.markets.flatMap((m) => [m.t, m.q, ...m.out])].join(' '));
  return e._hay;
}
function compute() {
  const now = Date.now();
  const hideCertain = prefs.hide.includes('certain');
  const q = words(state.query).trim();
  const terms = q ? q.split(/\s+/) : [];
  const starred = state.view === 'starred';
  let pool = state.events;
  if (starred) {
    pool = [...stars.values()].map((s) => state.byId.get(s.id) || state.starFetched.get(s.id) || stubOf(s, null, { loading: true }));
    if (terms.length) pool = pool.filter((e) => terms.every((t) => haystack(e).includes(t)));
  } else if (terms.length) {
    const seen = new Set();
    pool = [];
    for (const e of [...state.events, ...state.found]) {
      if (seen.has(e.id)) continue;
      if (!e.found && !terms.every((t) => haystack(e).includes(t))) continue;
      seen.add(e.id); pool.push(e);
    }
  }
  const free = starred || terms.length > 0; // the starred list and search show everything
  const [oLo, oHi] = prefs.range.odds; const oddsOn = !isDef('odds');
  const [wLo, wHi] = prefs.range.when; const wAny = wHi === RANGE.when.n - 1; const whenOn = !isDef('when');
  const [vLo, vHi] = prefs.range.vol; const vAny = vHi === RANGE.vol.n - 1;
  const counts = { all: 0 };
  const rows = [];
  for (const e of pool) {
    const info = e.stub ? EMPTY_INFO : analyze(e, now, hideCertain);
    if (!free) {
      if (e.noise.some((n) => prefs.hide.includes(n))) continue;
      if (hideCertain && info.allCertain) continue;
      if (prefs.hide.includes('games') && isGame(e)) continue;
      if (e.vol < VOL_V[vLo] || (!vAny && e.vol > VOL_V[vHi])) continue;
      if (whenOn) {
        if (!info.when) continue;
        const dt = info.when.d.at - now;
        if ((wLo > 0 && dt < WHEN_H[wLo] * H) || (!wAny && dt > WHEN_H[wHi] * H)) continue;
      }
      if (oddsOn) {
        if (info.fav == null) continue;
        const f = Math.round(info.fav * 100);
        if (f < oLo || f > oHi) continue;
      }
      if (prefs.sort === 'movers') {
        const mv = info.move;
        if (!mv || Math.abs(mv.d1) < 0.02) continue;
        if (isGame(e) && info.when && (info.when.d.kind === 'live' || PENDING.has(info.when.d.kind))) continue;
      }
      if (prefs.sort === 'new' && isGame(e)) continue;
    }
    counts.all++;
    counts[e.topic] = (counts[e.topic] || 0) + 1;
    if (!starred && prefs.topic !== 'all' && e.topic !== prefs.topic) continue;
    rows.push({ e, info });
  }
  const s = prefs.sort;
  const big = 9e15;
  if (s === 'trending') rows.sort((a, b) => b.e.v24 - a.e.v24);
  else if (s === 'top') rows.sort((a, b) => b.e.vol - a.e.vol);
  else if (s === 'new') rows.sort((a, b) => (b.e.created || 0) - (a.e.created || 0));
  else if (s === 'movers') rows.sort((a, b) => Math.abs(b.info.move?.d1 || 0) - Math.abs(a.info.move?.d1 || 0));
  else if (s === 'soon') {
    for (const r of rows) r.sec = sectionOf(r.info, now);
    // soonest first; the games being played now, busiest first
    rows.sort((a, b) => a.sec - b.sec || (a.sec === 0 ? b.e.v24 - a.e.v24 : (a.info.when?.d.at ?? big) - (b.info.when?.d.at ?? big) || b.e.v24 - a.e.v24));
  }
  if (terms.length && s !== 'soon' && !starred) {
    // keep the best text matches near the top: titles that contain the whole query first
    rows.sort((a, b) => (words(b.e.title).includes(q) ? 1 : 0) - (words(a.e.title).includes(q) ? 1 : 0));
  }
  // in the starred list, markets that closed (or are still loading) come last
  if (starred && s !== 'soon') rows.sort((a, b) => (a.e.stub ? 1 : 0) - (b.e.stub ? 1 : 0));
  return { rows, counts, now };
}

// ---------- rendering ----------
const listEl = $('#list');
let view = null;
function render() {
  view = compute();
  const { rows, counts, now } = view;
  const starred = state.view === 'starred';
  document.body.classList.toggle('starred', starred);
  renderTopics(counts);
  renderSort();
  renderFilterBadge();
  renderStarBtn();
  renderSummary(rows);
  $('#fdone').textContent = state.events.length ? `Show ${plural(rows.length, 'market', 'markets')}` : 'Done';
  if (state.loading && !state.events.length && !starred) return;
  const q = state.query.trim();
  if (!rows.length) {
    listEl.innerHTML = starred && !stars.size
      ? `<div class="empty">${ICON.star}<b>No starred markets yet</b>Tap the star on any market to keep it here.<br><button type="button" data-act="all">Browse markets</button></div>`
      : state.error && !state.events.length && !starred
        ? `<div class="empty"><b>Couldn’t reach Polymarket</b>${esc(state.error)}<br><button type="button" data-act="retry">Try again</button></div>`
        : `<div class="empty"><b>No markets here</b>${q ? 'Nothing open matches that search.' : 'Nothing matches these filters right now.'}${!q && !starred && activeFilters() ? '<br><button type="button" data-act="reset">Clear filters</button>' : ''}</div>`;
    return;
  }
  const showTotal = prefs.sort === 'top' || prefs.sort === 'new';
  const out = [`<div class="lh" aria-hidden="true"><span></span><span>Market</span><span>Chance</span><span>Resolves</span><span class="c-vol">${showTotal ? 'Volume' : '24h volume'}</span><span></span></div>`];
  let sec = -1;
  const n = Math.min(rows.length, state.shown);
  for (let i = 0; i < n; i++) {
    const { e, info } = rows[i];
    if (prefs.sort === 'soon' && rows[i].sec !== sec) {
      sec = rows[i].sec;
      let k = 0; for (let j = i; j < rows.length && rows[j].sec === sec; j++) k++;
      out.push(`<div class="sec">${SECTIONS[sec]} <small>${k}</small></div>`);
    }
    out.push(rowHtml(e, info, now, showTotal));
  }
  if (rows.length > n) out.push('<div class="more" id="more"><button type="button" data-act="more">Show more</button></div>');
  listEl.innerHTML = out.join('');
  if (rows.length > n) moreObserver.observe($('#more'));
}
function rowHtml(e, info, now, showTotal) {
  const w = e.stub
    ? { main: e.loading ? '…' : e.closed ? 'Closed' : '–', sub: '', text: e.loading ? '' : e.closed ? 'Closed' : 'Unavailable' }
    : whenParts(info, e, now);
  const vol = showTotal ? e.vol : e.v24;
  const on = isStarred(e.id);
  const mob = w.live ? `${w.main}${w.sub && w.sub !== 'In play' ? `<span>${w.sub.split(' · ')[0]}</span>` : ''}` : esc(w.text || '');
  const volTxt = e.stub ? '' : `${fmtUsd(vol)} ${showTotal ? 'vol' : '24h'}`;
  return `<div class="row${on ? ' starred' : ''}${e.stub ? ' stub' : ''}" role="option" data-id="${esc(e.id)}" aria-selected="${state.open === e.id}">
    ${pic(e)}
    <div><div class="t">${esc(e.title)}</div><div class="m"><span class="st">${ICON.star}</span>${mob ? `<span class="mw">${mob}</span><i class="dot mw"></i>` : ''}<span>${volTxt}</span></div></div>
    ${e.stub ? '<div class="odds"></div>' : oddsCell(e, info, prefs.sort)}
    <div class="when"><b>${w.main}</b>${w.sub ? `<small>${w.sub}</small>` : ''}</div>
    <div class="vol"><b>${e.stub ? '' : fmtUsd(vol)}</b></div>
    <button type="button" class="star" data-star="${esc(e.id)}" aria-pressed="${on}" aria-label="${on ? 'Unstar' : 'Star'}" title="${on ? 'Unstar' : 'Star'}">${ICON.star}</button>
  </div>`;
}
function renderSummary(rows) {
  const sum = $('#summary');
  const q = state.query.trim();
  if (state.view === 'starred') {
    const links = rows.filter((r) => r.e.slug).length;
    const some = q && rows.length < stars.size;
    sum.innerHTML = `<span class="sv">${ICON.star}<span>Starred</span>${stars.size ? `<small>${some ? `${rows.length} of ${stars.size}` : stars.size}</small>` : ''}</span>`
      + (links ? `<button type="button" class="copyall" data-act="copyall">${ICON.copy}<span>${some ? `Copy ${plural(links, 'link', 'links')}` : 'Copy all links'}</span></button>` : '');
    return;
  }
  if (state.loading && !state.events.length) { sum.innerHTML = '<span>Loading live markets…</span>'; return; }
  if (q) {
    sum.innerHTML = `<span><span class="count">${plural(rows.length, 'result', 'results')}</span> for “${esc(q)}”${state.searching ? ' · searching all of Polymarket…' : ''}</span>`;
    return;
  }
  const pills = filterPills();
  sum.innerHTML = `<span class="count">${plural(rows.length, 'market', 'markets')}</span>`
    + pills.map(([k, t]) => `<button type="button" class="pill" data-unpill="${k}" title="Remove this filter">${esc(t)}${ICON.x}</button>`).join('')
    + (pills.length > 1 ? '<button type="button" class="linkbtn" data-act="reset">Clear all</button>' : '');
}
// One removable pill per filter that differs from the defaults.
function filterPills() {
  const out = [];
  for (const k of ['odds', 'when', 'vol']) if (!isDef(k)) out.push([k, rangeText(k, prefs.range[k], true)]);
  for (const k of Object.keys(HIDES)) {
    const on = prefs.hide.includes(k);
    if (on !== DEFAULT_HIDE.includes(k)) out.push([`h:${k}`, `${on ? 'Hiding' : 'Showing'} ${HIDES[k].toLowerCase()}`]);
  }
  return out;
}
const moreObserver = new IntersectionObserver((entries) => {
  if (entries.some((x) => x.isIntersecting)) { moreObserver.disconnect(); state.shown += 150; render(); }
}, { rootMargin: '600px' });
listEl.addEventListener('error', (ev) => {
  const img = ev.target;
  if (img.tagName !== 'IMG' || !img.dataset.av) return;
  const d = document.createElement('div');
  d.className = `${img.className} av`; d.style.setProperty('--h', img.dataset.h); d.textContent = img.dataset.av;
  img.replaceWith(d);
}, true);
function renderTopics(counts) {
  if (state.loading && !state.events.length && state.view !== 'starred') {
    $('#topics').innerHTML = [40, 72, 58, 64, 70, 56].map((w) => `<span class="chip ghost" style="width:${w}px" aria-hidden="true"></span>`).join('');
    return;
  }
  const order = ['all', 'politics', 'world', 'sports', 'finance', 'tech', 'culture', 'crypto', 'esports', 'science', 'other'];
  $('#topics').innerHTML = order.filter((k) => k === 'all' || counts[k] || prefs.topic === k)
    .map((k) => `<button type="button" class="chip" data-topic="${k}" aria-pressed="${prefs.topic === k}">${k === 'all' ? 'All' : TOPICS[k]}</button>`).join('');
}
function renderSort() {
  for (const b of $('#sort').children) b.setAttribute('aria-pressed', String(b.dataset.sort === prefs.sort));
}
function activeFilters() {
  let n = ['odds', 'when', 'vol'].filter((k) => !isDef(k)).length;
  if (prefs.hide.length !== DEFAULT_HIDE.length || prefs.hide.some((h) => !DEFAULT_HIDE.includes(h))) n++;
  return n;
}
function renderFilterBadge() {
  const n = activeFilters();
  $('#fbtn').classList.toggle('on', n > 0);
  $('#fcount').textContent = n;
}

// ---------- toast ----------
const toastEl = $('#toast');
let toastTimer = 0;
function toast(text, actLabel, act) {
  clearTimeout(toastTimer);
  toastEl.innerHTML = `<span>${esc(text)}</span>${actLabel ? `<button type="button">${esc(actLabel)}</button>` : ''}`;
  if (actLabel) toastEl.querySelector('button').addEventListener('click', () => { act(); hideToast(); });
  toastEl.classList.add('show');
  toastTimer = setTimeout(hideToast, actLabel ? 5000 : 2200);
}
function hideToast() { clearTimeout(toastTimer); toastEl.classList.remove('show'); }

// ---------- status ----------
function renderStatus() {
  const el = $('#status');
  const now = Date.now();
  const age = state.at ? now - state.at : 0;
  el.classList.toggle('err', !!state.error && !state.events.length);
  el.classList.toggle('wait', !state.error && !state.events.length);
  el.classList.toggle('stale', !!state.events.length && (age > 5 * 60e3 || !!state.error));
  $('#statusText').textContent = !state.events.length ? (state.error ? 'Offline' : 'Loading') : age > 5 * 60e3 ? `Updated ${ago(state.at, now)}` : 'Live';
  el.title = state.at ? `Prices from ${tf.full.format(state.at)}. Click to refresh.` : 'Refresh';
}

// ---------- data ----------
// The browser keeps a copy of the last feed, so the app opens on it at once (like a native app) and refreshes it
// in the background. A copy older than 12 hours is not shown.
const FEED_CACHE = 'markets-feed-v1';
async function readCachedFeed() {
  try {
    if (!('caches' in window)) return null;
    const r = await (await caches.open(FEED_CACHE)).match('/api/feed');
    const feed = r ? await r.json() : null;
    return feed && Array.isArray(feed.events) && feed.events.length && Date.now() - (feed.at || 0) < 12 * 3600e3 ? feed : null;
  } catch { return null; }
}
function keepFeed(res) {
  if (!('caches' in window)) return;
  caches.open(FEED_CACHE).then((c) => c.put('/api/feed', res)).catch(() => {});
}
function useFeed(feed) {
  state.events = feed.events;
  state.byId = new Map(feed.events.map((e) => [e.id, e]));
  for (const e of state.found) if (!state.byId.has(e.id)) state.byId.set(e.id, e);
  state.at = feed.at || Date.now();
}
let inflight = null;
async function load(force = false) {
  if (inflight) return inflight;
  // the logo turns while the list is empty, shows a kept copy, or the user asked for a refresh; not on quiet refreshes
  if (force || !state.events.length || state.fromCache) document.body.classList.add('fetching');
  inflight = (async () => {
    try {
      let feed;
      try {
        const res = await fetch(force ? `/api/feed?t=${Date.now() >> 15}` : '/api/feed', { headers: { accept: 'application/json' } });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const copy = res.clone();
        feed = await res.json();
        if (feed && Array.isArray(feed.events) && feed.events.length) keepFeed(copy);
      } catch {
        // no feed function (or it failed): build the same feed here, through the proxy or straight from Gamma
        try { feed = await buildFeed((u) => api(u), Date.now(), '/gamma'); } catch { feed = await buildFeed((u) => api(u), Date.now(), GAMMA); }
      }
      if (!feed || !Array.isArray(feed.events)) throw new Error('Unexpected answer');
      useFeed(feed);
      state.loadedAt = Date.now();
      state.error = null;
      state.fromCache = false;
    } catch (err) {
      state.error = String(err.message || err);
    } finally {
      state.loading = false;
      inflight = null;
      document.body.classList.remove('fetching');
      render(); renderStatus();
      if (state.view === 'starred') ensureStarred();
    }
  })();
  return inflight;
}
setInterval(() => {
  renderStatus();
  if (document.visibilityState === 'visible' && Date.now() - state.loadedAt > 60e3) load();
}, 5e3);
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible' && Date.now() - state.loadedAt > 60e3) load(); });
$('#status').addEventListener('click', () => load(true));

// ---------- search ----------
let searchTimer = 0; let searchSeq = 0;
const qEl = $('#q');
qEl.addEventListener('input', () => {
  state.query = qEl.value;
  $('#search').classList.toggle('has', !!qEl.value);
  state.shown = 120;
  clearTimeout(searchTimer);
  const q = qEl.value.trim();
  if (q.length < 3 || state.view === 'starred') { state.found = []; state.searching = false; render(); return; }
  state.searching = true;
  render();
  searchTimer = setTimeout(async () => {
    const seq = ++searchSeq;
    try {
      const res = await api(`/gamma/public-search?q=${encodeURIComponent(q)}&limit_per_type=30&events_status=active&search_tags=false&search_profiles=false`);
      if (seq !== searchSeq) return;
      const evs = eventsFromGamma(res.events || [], Date.now());
      for (const e of evs) { e.found = true; if (!state.byId.has(e.id)) state.byId.set(e.id, e); }
      state.found = evs.map((e) => state.byId.get(e.id) || e);
    } catch { if (seq === searchSeq) state.found = []; }
    if (seq === searchSeq) { state.searching = false; render(); }
  }, 320);
});
qEl.addEventListener('keydown', (ev) => {
  if (ev.key !== 'Enter') return;
  ev.preventDefault();
  qEl.blur();
  // on a computer Enter opens the best match; on a phone it just puts the keyboard away
  const first = view && view.rows[0];
  if (canHover && first) openEvent(first.e.id);
});
$('#qclear').addEventListener('click', () => { qEl.value = ''; qEl.dispatchEvent(new Event('input')); qEl.focus(); });

// ---------- views and the address bar ----------
// ?view=starred is the starred list, ?m=<slug> an open market. Opening a market or the starred list adds a step to
// the browser's history, so Back (or a phone's back swipe) closes it again.
let drawerPushed = false;
function writeUrl(push) {
  const u = new URL(location.href);
  u.searchParams.delete('m'); u.searchParams.delete('view');
  if (state.view === 'starred') u.searchParams.set('view', 'starred');
  if (state.detail && state.detail.slug) u.searchParams.set('m', state.detail.slug);
  if (u.href === location.href) return false;
  if (push) history.pushState({ markets: 1 }, '', u); else history.replaceState(history.state, '', u);
  return push;
}
function setView(v) {
  if (state.view === v) return;
  state.view = v; state.shown = 120;
  // each view starts unfiltered by words
  if (state.query) { qEl.value = ''; state.query = ''; state.found = []; state.searching = false; $('#search').classList.remove('has'); }
  drawerPushed = false;
  writeUrl(true);
  if (v === 'starred') ensureStarred();
  render();
  window.scrollTo({ top: 0 });
}
window.addEventListener('popstate', () => {
  const v = urlView();
  const m = new URL(location.href).searchParams.get('m');
  drawerPushed = false;
  if (v !== state.view) { state.view = v; state.shown = 120; if (v === 'starred') ensureStarred(); render(); }
  if (!m) { if (state.detail) closeDrawer({ pop: true }); } else if (!state.detail || state.detail.slug !== m) openEvent(null, m, false);
});
$('#starbtn').addEventListener('click', () => setView(state.view === 'starred' ? 'all' : 'starred'));
$('#brand').addEventListener('click', (ev) => {
  if (ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey || ev.button) return; // a new tab: let it through
  ev.preventDefault();
  if (state.query) { qEl.value = ''; qEl.dispatchEvent(new Event('input')); }
  if (state.detail) closeDrawer({ direct: true });
  if (state.view !== 'all') setView('all'); else window.scrollTo({ top: 0, behavior: 'smooth' });
});

// ---------- controls ----------
$('#sort').addEventListener('click', (ev) => {
  const b = ev.target.closest('button[data-sort]');
  if (!b) return;
  prefs.sort = b.dataset.sort; state.shown = 120; savePrefs(); render(); window.scrollTo({ top: 0 });
});
$('#topics').addEventListener('click', (ev) => {
  const b = ev.target.closest('button[data-topic]');
  if (!b) return;
  prefs.topic = b.dataset.topic; state.shown = 120; savePrefs(); render();
});
document.addEventListener('click', (ev) => {
  const pill = ev.target.closest('[data-unpill]');
  if (pill) {
    const k = pill.dataset.unpill;
    if (k.startsWith('h:')) {
      const h = k.slice(2);
      prefs.hide = DEFAULT_HIDE.includes(h) ? [...new Set([...prefs.hide, h])] : prefs.hide.filter((x) => x !== h);
    } else prefs.range[k] = [...RANGE[k].def];
    state.shown = 120; savePrefs(); renderPop(); render();
    return;
  }
  const a = ev.target.closest('[data-act]');
  if (!a || a.closest('#dbody')) return;
  const act = a.dataset.act;
  if (act === 'reset') resetFilters();
  else if (act === 'retry') { state.loading = true; render(); load(true); }
  else if (act === 'more') { state.shown += 150; render(); }
  else if (act === 'all') setView('all');
  else if (act === 'copyall') copyAll(a);
});
function resetFilters() {
  prefs = { ...prefs, range: defaultRanges(), hide: [...DEFAULT_HIDE] };
  state.shown = 120; savePrefs(); renderPop(); render();
}
async function copyAll(btn) {
  const links = (view?.rows || []).filter((r) => r.e.slug).map((r) => pmLink(r.e));
  if (!links.length) return;
  const ok = await copyText(links.join('\n'));
  if (ok) tick();
  toast(ok ? `Copied ${plural(links.length, 'link', 'links')}, one per line` : 'Couldn’t copy the links');
  if (!ok || !btn.isConnected) return;
  const was = btn.innerHTML;
  btn.classList.add('done'); btn.innerHTML = `${ICON.check}<span>Copied</span>`;
  setTimeout(() => { if (btn.isConnected) { btn.classList.remove('done'); btn.innerHTML = was; } }, 1800);
}

// ---------- the filter panel ----------
const pop = $('#pop'); const scrim = $('#scrim'); const fbtn = $('#fbtn');
const RANGE_UI = {
  odds: { title: 'Favourite’s chance', aria: ['Lowest chance', 'Highest chance'], presets: [['Close race', [35, 65]], ['Clear favourite', [75, 95]], ['Near sure', [95, 100]]] },
  when: { title: 'Resolves', aria: ['Earliest', 'Latest'], presets: [['Next 24 hours', [0, WHEN_H.indexOf(24)]], ['Next 7 days', [0, WHEN_H.indexOf(168)]], ['Next 30 days', [0, WHEN_H.indexOf(720)]]] },
  vol: { title: 'Volume traded', aria: ['Least traded', 'Most traded'], presets: ['1e4', '1e5', '1e6'].map((v) => [`${fmtUsd(+v)}+`, [VOL_V.indexOf(+v), VOL_V.length - 1]]) },
};
$('#ranges').innerHTML = Object.entries(RANGE_UI).map(([k, u]) => `<section class="fs">
  <div class="fh"><span>${esc(u.title)}</span><output id="out-${k}"></output></div>
  <div class="range" data-k="${k}"><i class="track"></i><i class="fill"></i>
    <input type="range" data-h="lo" min="0" max="${RANGE[k].n - 1}" step="1" aria-label="${esc(u.aria[0])}">
    <input type="range" data-h="hi" min="0" max="${RANGE[k].n - 1}" step="1" aria-label="${esc(u.aria[1])}">
  </div>
  <div class="presets" data-k="${k}">${u.presets.map(([t, v]) => `<button type="button" data-v="${v.join(',')}">${esc(t)}</button>`).join('')}</div>
</section>`).join('');
function stopText(k, i) {
  if (k === 'odds') return `${i}%`;
  if (k === 'when') return WHEN_L[i];
  return i === RANGE.vol.n - 1 ? 'no limit' : fmtUsd(VOL_V[i]);
}
function paintRange(k) {
  const el = pop.querySelector(`.range[data-k="${k}"]`);
  const [lo, hi] = prefs.range[k];
  const n = RANGE[k].n - 1;
  const [a, b] = el.querySelectorAll('input');
  a.value = lo; b.value = hi;
  a.setAttribute('aria-valuetext', stopText(k, lo)); b.setAttribute('aria-valuetext', stopText(k, hi));
  // the lower handle sits on top once it is past the middle, so two handles that meet can still be pulled apart
  a.style.zIndex = lo > n / 2 ? 3 : 2;
  el.style.setProperty('--lo', lo / n); el.style.setProperty('--hi', hi / n);
  const out = $(`#out-${k}`);
  out.textContent = rangeText(k);
  out.classList.toggle('any', atEnds(k, [lo, hi]));
  for (const p of pop.querySelectorAll(`.presets[data-k="${k}"] button`)) p.setAttribute('aria-pressed', String(p.dataset.v === `${lo},${hi}`));
}
function renderPop() {
  for (const k of Object.keys(RANGE)) paintRange(k);
  $('#hides').innerHTML = Object.entries(HIDES).map(([k, l]) => `<label class="tog"><span>${esc(l)}<small>${esc(HIDE_NOTES[k])}</small></span><input class="sw" type="checkbox" data-hide="${k}" ${prefs.hide.includes(k) ? 'checked' : ''}></label>`).join('');
}
let raf = 0;
function applySoon() {
  if (raf) return;
  raf = requestAnimationFrame(() => { raf = 0; state.shown = 120; savePrefs(); render(); });
}
function setRange(k, lo, hi) {
  prefs.range[k] = [lo, hi];
  paintRange(k);
  applySoon();
}
pop.addEventListener('input', (ev) => {
  const inp = ev.target.closest('.range input');
  if (!inp) return;
  const k = inp.closest('.range').dataset.k;
  const [lo, hi] = prefs.range[k];
  const v = Number(inp.value);
  if (inp.dataset.h === 'lo') setRange(k, Math.min(v, hi - 1), hi); else setRange(k, lo, Math.max(v, lo + 1));
});
// a press on the track moves the nearest handle there (and drags it)
for (const el of pop.querySelectorAll('.range')) {
  let drag = null;
  const valueAt = (x) => {
    const r = el.getBoundingClientRect();
    return Math.round(Math.max(0, Math.min(1, (x - r.left) / r.width)) * (RANGE[el.dataset.k].n - 1));
  };
  const moveTo = (which, v) => {
    const k = el.dataset.k; const [lo, hi] = prefs.range[k];
    if (which === 'lo') setRange(k, Math.min(v, hi - 1), hi); else setRange(k, lo, Math.max(v, lo + 1));
  };
  el.addEventListener('pointerdown', (ev) => {
    if (ev.target.tagName === 'INPUT' || ev.button) return;
    const v = valueAt(ev.clientX);
    const [lo, hi] = prefs.range[el.dataset.k];
    drag = Math.abs(v - lo) < Math.abs(v - hi) || (Math.abs(v - lo) === Math.abs(v - hi) && v < lo) ? 'lo' : 'hi';
    moveTo(drag, v);
    el.setPointerCapture(ev.pointerId);
    el.querySelector(`input[data-h="${drag}"]`).focus({ preventScroll: true });
  });
  el.addEventListener('pointermove', (ev) => { if (drag) moveTo(drag, valueAt(ev.clientX)); });
  const end = () => { drag = null; };
  el.addEventListener('pointerup', end); el.addEventListener('pointercancel', end);
}
pop.addEventListener('click', (ev) => {
  const p = ev.target.closest('.presets button');
  if (!p) return;
  const k = p.parentElement.dataset.k;
  const [lo, hi] = p.dataset.v.split(',').map(Number);
  // a second press on the chosen preset clears it
  if (prefs.range[k][0] === lo && prefs.range[k][1] === hi) setRange(k, ...RANGE[k].def); else setRange(k, lo, hi);
});
pop.addEventListener('change', (ev) => {
  const k = ev.target.dataset.hide;
  if (!k) return;
  prefs.hide = ev.target.checked ? [...new Set([...prefs.hide, k])] : prefs.hide.filter((h) => h !== k);
  state.shown = 120; savePrefs(); render();
});
function openPop() {
  renderPop();
  const r = fbtn.getBoundingClientRect();
  pop.style.top = `${r.bottom + 8}px`;
  pop.style.left = `${Math.max(12, Math.min(window.innerWidth - 396, r.right - 384))}px`;
  pop.style.maxHeight = `${Math.max(320, window.innerHeight - r.bottom - 20)}px`;
  pop.classList.add('show'); scrim.classList.add('show'); fbtn.setAttribute('aria-expanded', 'true');
  syncBars();
}
function closePop() { pop.classList.remove('show'); scrim.classList.remove('show'); fbtn.setAttribute('aria-expanded', 'false'); syncBars(); }

// The phone's filter sheet follows a drag down on its header and closes past a point, like a native sheet.
(() => {
  const head = pop.querySelector('.ph');
  let y0 = 0; let t0 = 0; let dy = 0; let dragging = false;
  head.addEventListener('pointerdown', (ev) => {
    if (ev.pointerType === 'mouse' || window.innerWidth > 700 || ev.target.closest('button')) return;
    dragging = true; y0 = ev.clientY; t0 = performance.now(); dy = 0;
    head.setPointerCapture(ev.pointerId);
    pop.classList.add('drag');
  });
  head.addEventListener('pointermove', (ev) => {
    if (!dragging) return;
    dy = Math.max(0, ev.clientY - y0);
    pop.style.transform = `translateY(${dy}px)`;
    scrim.style.opacity = String(Math.max(0, 1 - dy / 420));
  });
  const end = () => {
    if (!dragging) return;
    dragging = false;
    const fast = dy > 24 && dy / Math.max(1, performance.now() - t0) > 0.5;
    pop.classList.remove('drag');
    pop.style.transform = ''; scrim.style.opacity = '';
    if (dy > 110 || fast) closePop();
  };
  head.addEventListener('pointerup', end);
  head.addEventListener('pointercancel', end);
})();
fbtn.addEventListener('click', () => (pop.classList.contains('show') ? closePop() : openPop()));
scrim.addEventListener('click', () => { if (pop.classList.contains('show')) closePop(); else if (window.innerWidth < 1180) closeDrawer(); });
$('#fdone').addEventListener('click', closePop);
$('#freset').addEventListener('click', resetFilters);

// ---------- the market drawer ----------
const drawer = $('#drawer'); const dbody = $('#dbody');
listEl.addEventListener('click', (ev) => {
  const sb = ev.target.closest('.star');
  if (sb) { starToggle(sb.dataset.star, false); return; }
  const row = ev.target.closest('.row');
  if (row) openEvent(row.dataset.id);
});
$('#dclose').addEventListener('click', () => closeDrawer());
$('#dstar').addEventListener('click', () => starOpen());

// stars: from a row, from the drawer, or with S
function recFor(id) {
  const det = state.detail;
  if (det?.rec && det.rec.id === id) return det.rec;
  if (det?.raw && String(det.raw.id) === id) return { id, slug: det.raw.slug, title: det.raw.title, img: det.raw.image || det.raw.icon || '' };
  return findEvent(id) || stars.get(id) || null;
}
function starToggle(id, fromDrawer) {
  const e = recFor(id);
  if (!e) return;
  const was = isStarred(id);
  toggleStar(e);
  tick();
  if (was) toast('Removed from starred', 'Undo', () => { if (!isStarred(id)) { toggleStar(e); bumpStarBtn(); } });
  else { bumpStarBtn(); if (fromDrawer && !canHover) toast('Starred'); }
}
function starOpen() {
  const det = state.detail;
  const id = det && (det.rec?.id ?? (det.raw ? String(det.raw.id) : det.id));
  if (id != null) starToggle(id, true);
}
function drawStarBtn() {
  const b = $('#dstar');
  const det = state.detail;
  const id = det && (det.rec?.id ?? (det.raw ? String(det.raw.id) : det.id));
  const on = isStarred(id);
  b.disabled = id == null;
  b.setAttribute('aria-pressed', String(on));
  b.setAttribute('aria-label', on ? 'Unstar' : 'Star');
  b.title = on ? 'Unstar (S)' : 'Star (S)';
}

// copy the market's Polymarket link
const copyBtn = $('#dcopy');
let copyTimer = 0;
function copyIdle() { clearTimeout(copyTimer); copyBtn.className = 'copy-pm'; copyBtn.innerHTML = `${ICON.copy}<span>Copy link</span>`; copyBtn.setAttribute('aria-label', 'Copy link'); }
async function copyText(text) {
  try { await navigator.clipboard.writeText(text); return true; } catch { /* older browsers, or no permission */ }
  const ta = document.createElement('textarea');
  ta.value = text; ta.setAttribute('readonly', ''); ta.style.cssText = 'position:fixed;top:0;left:0;opacity:0';
  document.body.appendChild(ta); ta.select();
  let ok = false;
  try { ok = document.execCommand('copy'); } catch { ok = false; }
  ta.remove();
  return ok;
}
async function copyLink() {
  const det = state.detail;
  if (!det || !det.slug) return;
  const ok = await copyText(pmLink(det));
  if (ok) tick();
  clearTimeout(copyTimer);
  copyBtn.className = `copy-pm ${ok ? 'done' : 'fail'}`;
  copyBtn.innerHTML = ok ? `${ICON.check}<span>Copied</span>` : `${ICON.copy}<span>Couldn’t copy</span>`;
  copyBtn.setAttribute('aria-label', ok ? 'Link copied' : 'Couldn’t copy the link');
  copyTimer = setTimeout(copyIdle, 1600);
}
copyIdle();
copyBtn.addEventListener('click', copyLink);

const pmLink = (e) => `https://polymarket.com/event/${encodeURIComponent(e.slug)}`;
function findEvent(id) { return state.byId.get(id) || state.starFetched.get(id) || state.found.find((e) => e.id === id) || null; }
function markSelected() { for (const r of listEl.querySelectorAll('.row')) r.setAttribute('aria-selected', String(r.dataset.id === state.open)); }
let detailTimer = 0;
async function openEvent(id, slug, push = true) {
  const e = id != null ? findEvent(id) : null;
  const prev = state.detail;
  const det = {
    id: id ?? null, slug: e?.slug || slug || '', rec: e && !e.stub ? e : null, raw: null,
    sel: null, side: 0, range: prev?.range || '1w', all: false, hist: new Map(), books: new Map(),
  };
  state.detail = det; state.open = det.id;
  document.body.classList.add('open');
  drawer.setAttribute('aria-hidden', 'false');
  scrim.classList.add('dim');
  syncBars();
  copyIdle(); drawStarBtn(); markSelected();
  if (det.slug) $('#dlink').href = pmLink(det);
  if (det.rec) { det.sel = defaultSel(det.rec); drawDetail(); } else dbody.innerHTML = '<div class="dskel">Loading…</div>';
  dbody.scrollTop = 0;
  if (writeUrl(push && !prev)) drawerPushed = true;
  await refreshDetail();
}
function closeDrawer({ pop: fromPop = false, direct = false } = {}) {
  if (!state.detail) return;
  // the open market added a history step: going back closes it (popstate does the rest)
  if (!fromPop && !direct && drawerPushed) { drawerPushed = false; history.back(); return; }
  drawerPushed = false;
  state.open = null; state.detail = null;
  document.body.classList.remove('open');
  drawer.setAttribute('aria-hidden', 'true');
  scrim.classList.remove('dim');
  syncBars();
  markSelected();
  clearInterval(detailTimer);
  if (!fromPop) writeUrl(false);
}
async function refreshDetail() {
  const det = state.detail;
  if (!det) return;
  try {
    const raw = await api(det.id ? `/gamma/events/${encodeURIComponent(det.id)}` : `/gamma/events/slug/${encodeURIComponent(det.slug)}`);
    if (state.detail !== det) return;
    if (!raw || raw.id == null) throw new Error('HTTP 404');
    det.raw = raw; det.id = String(raw.id); det.slug = raw.slug || det.slug; state.open = det.id;
    const [rec] = raw.closed ? [] : eventsFromGamma([raw], Date.now());
    writeUrl(false); drawStarBtn(); markSelected();
    if (!rec) { det.rec = null; drawClosed(raw); return; }
    det.rec = rec;
    if (!det.sel || !rec.markets.some((m) => m.id === det.sel)) det.sel = defaultSel(rec);
    drawDetail(true);
    loadChart(); loadBook();
  } catch (err) {
    if (state.detail !== det) return;
    if (!det.rec) dbody.innerHTML = `<div class="dskel">${/HTTP 4\d\d/.test(String(err.message)) ? 'This market wasn’t found.' : `Couldn’t load this market. ${esc(err.message || err)}`}</div>`;
  }
  clearInterval(detailTimer);
  detailTimer = setInterval(() => { if (document.visibilityState === 'visible') refreshDrawerQuiet(); }, 30e3);
}
async function refreshDrawerQuiet() {
  const det = state.detail;
  if (!det || !det.rec || !det.id) return;
  try {
    const raw = await api(`/gamma/events/${encodeURIComponent(det.id)}`);
    if (state.detail !== det) return;
    const [rec] = raw && !raw.closed ? eventsFromGamma([raw], Date.now()) : [];
    if (!rec) return;
    det.raw = raw; det.rec = rec;
    if (!rec.markets.some((m) => m.id === det.sel)) det.sel = defaultSel(rec);
    det.hist.clear(); det.books.clear();
    drawDetail(true);
    loadChart(true); loadBook(true);
  } catch { /* keep what is shown */ }
}
function orderMarkets(e) {
  const ms = [...e.markets];
  if (isLadder(e)) return ms.sort((a, b) => (a.end || 0) - (b.end || 0));
  if (e.neg) return ms.sort((a, b) => (b.p ?? -1) - (a.p ?? -1));
  const main = mainMarket(e);
  return ms.sort((a, b) => (b === main) - (a === main) || b.vol - a.vol);
}
function defaultSel(e) {
  const info = analyze(e, Date.now(), true);
  if (info.main) return info.main.id;
  if (isLadder(e) && info.when) return info.when.m.id;
  return (info.lead || e.markets[0]).id;
}
function tokensOf(raw, id) {
  const m = rawMarket(raw, id);
  if (!m) return [];
  let t = listOf(m.clobTokenIds);
  if (!t.length) t = listOf(m.positionIds);
  return t.map(String);
}
function rawMarket(raw, id) { return (raw?.markets || []).find((x) => String(x.id) === String(id)) || null; }
// Each market has two sides (Yes/No, two teams, Over/Under). Gamma's bid and ask are the first side's; the second
// side's book is its mirror: buying No at 1 − (Yes bid).
const sideName = (m, s) => m.out[s] || (s ? 'No' : 'Yes');
const sidePrice = (m, s) => (m.p == null ? null : s ? 1 - m.p : m.p);
const sideAsk = (m, s) => (s ? (m.bid == null ? null : 1 - m.bid) : m.ask);

const KIND_LABEL = { live: 'Live now', game: 'Game', scheduled: 'Scheduled', deadline: 'Deadline', dated: 'Set date', ends: 'End date', pending: 'Result pending', proposed: 'Result proposed', disputed: 'Result disputed' };
function explain(d, m, e) {
  const end = m.end ? tf.date.format(m.end) : null;
  const hrs = e.gh ? `${String(e.gh).replace(/\.0$/, '')} h` : null;
  switch (d.kind) {
    case 'live': return `${d.start ? `Started ${tf.hm.format(d.start)}.` : 'Playing now.'}${hrs && d.start ? ` Games like this take about ${hrs}, so the result should be in around ${tf.hm.format(d.at)}.` : ''}`;
    case 'game': return `Starts ${tf.full.format(d.start)}.${hrs ? ` Games like this take about ${hrs}, so the result should be in around ${tf.hm.format(d.at)}.` : ''}${m.end && m.end - d.at > DAY ? ` The market’s end date (${end}) is only a buffer.` : ''}`;
    case 'scheduled': return `The rules say it is “${esc(d.note)}”.${end ? ` The market’s end date (${end}) is only the deadline.` : ''}`;
    case 'deadline': return `A “No” can only settle at the deadline; a “Yes” settles as soon as it happens.${m.end && d.at > m.end + DAY ? ` Polymarket’s end date (${end}) is earlier than the question’s own deadline, so expect it to be extended.` : ''}`;
    case 'dated': return 'Settles on the day the question names.';
    case 'ends': return 'The market’s own end date: the question names no other date.';
    case 'pending': return `The market ended${m.end ? ` ${tf.full.format(m.end)}` : ''}; the result has not been reported yet.`;
    case 'proposed': return 'A result has been proposed and sits in its challenge window before it settles.';
    case 'disputed': return 'The proposed result was disputed and goes to a vote of UMA token holders, which can take a few days.';
    default: return '';
  }
}
function drawDetail(keep = false) {
  const det = state.detail;
  if (!det || !det.rec) return;
  const e = det.rec; const raw = det.raw;
  const now = Date.now();
  $('#dlink').href = pmLink(e);
  const ms = orderMarkets(e);
  const sel = ms.find((m) => m.id === det.sel) || ms[0];
  if (!sel) return;
  det.sel = sel.id;
  const multi = ms.length > 1;
  const ladder = isLadder(e);
  const d = decide(sel, e, now);
  const when = !d.at ? '–'
    : d.kind === 'live' ? (liveText(e, true) || 'In play')
      : PENDING.has(d.kind) ? (sel.end ? tf.full.format(sel.end) : 'Ended')
        : d.kind === 'game' ? tf.full.format(d.start)
          : d.allDay ? tf.date.format(dayOf(d.at))
            : d.at - now < 2 * DAY ? tf.full.format(d.at) : tf.date.format(d.at);
  const rel = !d.at ? '' : d.kind === 'live' ? '<span class="livepill">Live</span>' : PENDING.has(d.kind) ? KIND_LABEL[d.kind]
    : d.allDay && dayDiff(now, dayOf(d.at)) < 2 ? relDay(dayOf(d.at), now) : relSpan(d.kind === 'game' ? d.start : d.at, now);
  const show = det.all ? ms : ms.slice(0, 6);
  const rm = raw ? rawMarket(raw, sel.id) : null;
  const rules = (raw && (raw.description || rm?.description)) || '';
  const src = safeUrl(rm?.resolutionSource || raw?.resolutionSource || '');
  const spread = sel.bid != null && sel.ask != null ? sel.ask - sel.bid : null;
  const s = det.side;
  const html = `
    <div class="dhead">${pic(e)}<div><div class="kick"><span>${esc(TOPICS[e.topic] || 'Other')}</span>${e.noise.length ? `<i class="dot"></i><span>${esc(NOISE[e.noise[0]])}</span>` : ''}</div><h2>${esc(e.title)}</h2></div></div>
    ${d.at ? `<div class="decides"><div class="lbl">${d.kind === 'live' ? 'Being decided now' : PENDING.has(d.kind) ? 'Ended' : `Likely decided · ${esc(KIND_LABEL[d.kind] || '')}`}</div><div class="big">${esc(when)}</div><div class="rel">${rel}</div><p>${explain(d, sel, e)}</p></div>` : ''}
    ${multi ? `<div class="blk"><h3><span>${ms.length} outcomes</span><span class="r">Chance</span></h3><div class="outs">${show.map((m) => outRow(m, e, m.id === det.sel, ladder)).join('')}</div>${ms.length > 6 ? `<button type="button" class="showall" data-act="all">${det.all ? 'Show fewer' : `Show all ${ms.length}`}</button>` : ''}</div>` : ''}
    <div class="blk" id="panel">
      <h3><span>${multi ? esc(outLabel(sel, e)) : 'Pick a side'}</span><span class="r">Price to buy one share</span></h3>
      <div class="sides${isYesNo(sel) ? ' yn' : ''}" role="group" aria-label="Side">${[0, 1].map((x) => {
        const ask = sideAsk(sel, x);
        return `<button type="button" data-side="${x}" aria-pressed="${s === x}" title="${esc(sideName(sel, x))}: ${ask == null ? 'no one is selling' : `best price to buy is ${cents(ask)}`}"><span>${esc(sideName(sel, x))}</span><b>${cents(ask)}</b></button>`;
      }).join('')}</div>
      <div class="ch"><div class="cv"><b>${fmtPct(sidePrice(sel, s))}</b><span>${esc(sideName(sel, s))}</span></div>
        <span class="rng" id="rng">${['1d', '1w', '1m', 'all'].map((r) => `<button type="button" data-r="${r}" aria-pressed="${det.range === r}">${r === 'all' ? 'All' : r.toUpperCase()}</button>`).join('')}</span></div>
      <div class="cchg" id="cchg"></div>
      <div class="chart" id="chart"><div class="msg">Loading price history…</div></div>
      <div class="bh">Order book · ${esc(sideName(sel, s))}</div>
      <div id="book"><div class="booknote">Loading the order book…</div></div>
    </div>
    <div class="blk"><h3>Numbers</h3><div class="stats">
      <div><small>24h volume</small><b>${fmtUsd(e.v24)}</b></div>
      <div><small>Total volume</small><b>${fmtUsd(e.vol)}</b></div>
      <div><small>Liquidity</small><b>${fmtUsd(e.liq)}</b></div>
      <div><small>Spread</small><b>${spread == null ? '–' : cents(spread)}</b></div>
      <div><small>Ends</small><b>${sel.end ? esc(tf.md.format(sel.end)) : '–'}</b></div>
      <div><small>Opened</small><b>${e.created ? esc(tf.mdy.format(e.created)) : '–'}</b></div>
    </div></div>
    ${rules ? `<div class="blk"><h3>Rules</h3><div class="rules${rules.length > 420 ? ' clip' : ''}" id="rules">${esc(rules)}</div>${rules.length > 420 ? '<button type="button" class="showall" data-act="rules">Read all</button>' : ''}${src ? `<div class="src">Resolution source: <a href="${esc(src)}" target="_blank" rel="noopener noreferrer">${esc(src.replace(/^https:\/\//, ''))}</a></div>` : ''}</div>` : (raw ? '' : '<div class="dskel">Loading details…</div>')}
  `;
  // keep the chart and the book on screen (dimmed) until the new ones arrive
  const oldChart = keep ? $('#chart') : null;
  const oldBook = keep ? $('#book') : null;
  const top = dbody.scrollTop;
  dbody.innerHTML = html;
  if (oldChart?.querySelector('svg')) $('#chart').replaceWith(oldChart);
  if (oldBook?.querySelector('.ob')) $('#book').replaceWith(oldBook);
  if (keep) dbody.scrollTop = top;
}
function outRow(m, e, on, ladder) {
  const end = ladder && m.end ? tf.md.format(m.end) : '';
  return `<button type="button" class="out" data-m="${esc(m.id)}" aria-pressed="${on}"><span class="nm">${esc(outLabel(m, e))}${isYesNo(m) ? '' : ` · ${esc(m.out[0])}`}</span>${chg(m.d1)}<span class="pc">${fmtPct(m.p)}</span><span class="bar"><i style="width:${Math.round((m.p || 0) * 100)}%"></i></span><span class="sub"><span>${esc(sideName(m, 0))} ${cents(sideAsk(m, 0))}</span><span>${esc(sideName(m, 1))} ${cents(sideAsk(m, 1))}</span><span>${fmtUsd(m.vol)} traded</span>${end ? `<span>Ends ${esc(end)}</span>` : ''}</span></button>`;
}
function drawClosed(raw) {
  $('#dlink').href = pmLink({ slug: raw.slug || state.detail.slug });
  const ms = raw.markets || [];
  const won = (m) => listOf(m.outcomePrices).map(Number).findIndex((x) => x >= 0.99);
  let result = '';
  if (ms.length === 1) {
    const i = won(ms[0]); const outs = listOf(ms[0].outcomes);
    if (i >= 0 && outs[i]) result = `Resolved ${outs[i]}`;
  } else {
    const names = ms.filter((m) => won(m) === 0).map((m) => m.groupItemTitle || m.question).filter(Boolean);
    if (names.length) result = `Resolved: ${names.slice(0, 3).join(', ')}`;
  }
  const at = time(raw.closedTime) || time(raw.endDate);
  dbody.innerHTML = `<div class="dhead">${pic({ id: String(raw.id), img: raw.image || raw.icon, title: raw.title })}<div><div class="kick"><span>Closed</span></div><h2>${esc(raw.title || '')}</h2></div></div>
    <div class="decides"><div class="lbl">Closed${at ? ` · ${esc(tf.date.format(at))}` : ''}</div><div class="big">${esc(result || 'This market has closed')}</div><p>It no longer trades. Polymarket shows the final result and the payouts.</p></div>`;
}
dbody.addEventListener('click', (ev) => {
  const det = state.detail;
  if (!det) return;
  const o = ev.target.closest('.out[data-m]');
  if (o) { if (det.sel !== o.dataset.m) { det.sel = o.dataset.m; drawDetail(true); loadChart(); loadBook(); } return; }
  const sb = ev.target.closest('.sides button');
  if (sb) { const x = Number(sb.dataset.side); if (det.side !== x) { det.side = x; drawDetail(true); loadChart(); loadBook(); } return; }
  const r = ev.target.closest('#rng button');
  if (r) { det.range = r.dataset.r; for (const b of $('#rng').children) b.setAttribute('aria-pressed', String(b === r)); loadChart(); return; }
  const a = ev.target.closest('[data-act]');
  if (a && a.dataset.act === 'all') { det.all = !det.all; drawDetail(true); loadChart(); loadBook(); }
  if (a && a.dataset.act === 'rules') { $('#rules').classList.remove('clip'); a.remove(); }
});

// price history, for the chosen side
const RANGES = { '1d': 'interval=1d&bucket_seconds=300', '1w': 'interval=1w&bucket_seconds=3600', '1m': 'interval=1m&bucket_seconds=10800', all: 'interval=max' };
const RANGE_WORDS = { '1d': 'past day', '1w': 'past week', '1m': 'past month', all: 'since it opened' };
const chartKey = (det) => `${det.sel}|${det.side}|${det.range}`;
async function loadChart(quiet = false) {
  const det = state.detail;
  if (!det || !det.raw || !det.rec) return;
  const key = chartKey(det);
  if (det.hist.has(key)) { drawChart(); return; }
  const tok = tokensOf(det.raw, det.sel)[det.side];
  const el = $('#chart');
  if (!tok) { if (el) el.innerHTML = '<div class="msg">No price history for this market.</div>'; setChange(null); return; }
  if (!quiet && el) el.classList.add('busy');
  try {
    const res = await api(`/data/v2/prices-history?token_id=${encodeURIComponent(tok)}&${RANGES[det.range]}`);
    if (state.detail !== det) return;
    const pts = (res.data || res.history || []).map((x) => ({ t: (x.timestamp ?? x.t) * 1000, p: Number(x.price ?? x.p) })).filter((x) => Number.isFinite(x.p) && x.t);
    const m = det.rec.markets.find((x) => x.id === det.sel);
    const now = m ? sidePrice(m, det.side) : null;
    if (now != null && pts.length) pts.push({ t: Math.max(Date.now(), pts[pts.length - 1].t), p: now });
    det.hist.set(key, pts);
    if (chartKey(det) === key) drawChart();
  } catch {
    if (state.detail !== det || chartKey(det) !== key) return;
    const c = $('#chart');
    if (c) { c.classList.remove('busy'); c.innerHTML = '<div class="msg">Price history is unavailable right now.</div>'; }
    setChange(null);
  }
}
function setChange(pts) {
  const el = $('#cchg');
  const det = state.detail;
  if (!el || !det) return;
  if (!pts || pts.length < 2) { el.innerHTML = ''; return; }
  const d = (pts[pts.length - 1].p - pts[0].p) * 100;
  const a = Math.abs(d);
  el.innerHTML = a < 0.05
    ? `No change · ${RANGE_WORDS[det.range]}`
    : `<span class="chg ${d > 0 ? 'up' : 'down'}">${d > 0 ? '▲' : '▼'} ${a < 10 ? a.toFixed(1) : Math.round(a)} pts</span> ${RANGE_WORDS[det.range]}`;
}
function drawChart() {
  const det = state.detail; const el = $('#chart');
  if (!det || !el) return;
  const pts = det.hist.get(chartKey(det));
  if (!pts) return;
  el.classList.remove('busy');
  setChange(pts);
  if (pts.length < 2) { el.innerHTML = '<div class="msg">Not enough trading yet to draw a chart.</div>'; return; }
  const W = Math.max(280, el.clientWidth); const Hh = el.clientHeight || 200;
  const padL = 4; const padR = 40; const padT = 10; const padB = 24;
  const t0 = pts[0].t; const t1 = pts[pts.length - 1].t;
  let lo = Math.min(...pts.map((x) => x.p)); let hi = Math.max(...pts.map((x) => x.p));
  const span = Math.max(0.06, hi - lo);
  lo = Math.max(0, lo - span * 0.15); hi = Math.min(1, hi + span * 0.15);
  const x = (t) => padL + ((t - t0) / Math.max(1, t1 - t0)) * (W - padL - padR);
  const y = (p) => padT + (1 - (p - lo) / Math.max(1e-9, hi - lo)) * (Hh - padT - padB);
  const path = pts.map((q, i) => `${i ? 'L' : 'M'}${x(q.t).toFixed(1)},${y(q.p).toFixed(1)}`).join('');
  const area = `${path}L${x(t1).toFixed(1)},${Hh - padB}L${x(t0).toFixed(1)},${Hh - padB}Z`;
  const step = [0.01, 0.02, 0.05, 0.1, 0.2, 0.25].find((s) => (hi - lo) / s <= 5) || 0.25;
  const ticks = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) ticks.push(v);
  const xticks = [];
  const nx = Math.max(2, Math.floor((W - padR) / 110));
  for (let i = 0; i <= nx; i++) xticks.push(t0 + ((t1 - t0) * i) / nx);
  const brief = t1 - t0 < 2 * DAY;
  const last = pts[pts.length - 1];
  const color = 'var(--accent)';
  el.innerHTML = `<svg viewBox="0 0 ${W} ${Hh}" preserveAspectRatio="none" aria-label="Price history">
    <defs><linearGradient id="ga" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="${color}" stop-opacity=".2"/><stop offset="1" stop-color="${color}" stop-opacity="0"/></linearGradient></defs>
    ${ticks.map((v) => `<line x1="${padL}" x2="${W - padR}" y1="${y(v).toFixed(1)}" y2="${y(v).toFixed(1)}" stroke="var(--line)" stroke-width="1"/><text x="${W - padR + 6}" y="${(y(v) + 4).toFixed(1)}" font-size="11" fill="var(--muted)">${Math.round(v * 100)}%</text>`).join('')}
    ${xticks.slice(0, -1).map((t, i) => `<text x="${x(t).toFixed(1)}" y="${Hh - 6}" font-size="11" fill="var(--muted)" text-anchor="${i === 0 ? 'start' : 'middle'}">${esc(brief ? (t1 - t0 > 16 * H ? tf.wdhm : tf.hm).format(t) : tf.axisD.format(t))}</text>`).join('')}
    <path d="${area}" fill="url(#ga)"/>
    <path d="${path}" fill="none" stroke="${color}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/>
    <circle cx="${x(last.t).toFixed(1)}" cy="${y(last.p).toFixed(1)}" r="4" fill="${color}" stroke="var(--surface)" stroke-width="2"/>
    <line id="hx" x1="0" x2="0" y1="${padT}" y2="${Hh - padB}" stroke="var(--line-2)" stroke-width="1" visibility="hidden"/>
    <circle id="hc" r="4.5" fill="${color}" stroke="var(--surface)" stroke-width="2" visibility="hidden"/>
  </svg><div class="tip" id="tip"></div>`;
  const svg = el.querySelector('svg'); const tip = el.querySelector('#tip');
  const hx = el.querySelector('#hx'); const hc = el.querySelector('#hc');
  const move = (ev) => {
    const r = svg.getBoundingClientRect();
    const px = ((ev.clientX - r.left) / r.width) * W;
    const t = t0 + ((px - padL) / (W - padL - padR)) * (t1 - t0);
    let a = 0; let b = pts.length - 1;
    while (b - a > 1) { const mid = (a + b) >> 1; if (pts[mid].t < t) a = mid; else b = mid; }
    const q = Math.abs(pts[a].t - t) < Math.abs(pts[b].t - t) ? pts[a] : pts[b];
    const cx = x(q.t); const cy = y(q.p);
    hx.setAttribute('x1', cx); hx.setAttribute('x2', cx); hx.setAttribute('visibility', 'visible');
    hc.setAttribute('cx', cx); hc.setAttribute('cy', cy); hc.setAttribute('visibility', 'visible');
    tip.innerHTML = `<div><b>${fmtPct(q.p)}</b></div><div style="color:var(--muted)">${esc(tf.full.format(q.t))}</div>`;
    tip.style.display = 'block';
    const left = (cx / W) * r.width;
    tip.style.left = `${Math.min(r.width - tip.offsetWidth, Math.max(0, left - tip.offsetWidth / 2))}px`;
    tip.style.top = `${Math.max(0, (cy / Hh) * r.height - 58)}px`;
  };
  const leave = () => { tip.style.display = 'none'; hx.setAttribute('visibility', 'hidden'); hc.setAttribute('visibility', 'hidden'); };
  svg.addEventListener('pointermove', move); svg.addEventListener('pointerleave', leave); svg.addEventListener('pointerdown', move);
}
const chartResize = new ResizeObserver(() => { if (state.detail && state.detail.hist.has(chartKey(state.detail))) drawChart(); });
chartResize.observe(dbody);

// the order book, for the chosen side: each side has its own book on Polymarket's exchange
const bookKey = (det) => `${det.sel}|${det.side}`;
async function loadBook(quiet = false) {
  const det = state.detail;
  if (!det || !det.raw || !det.rec) return;
  const key = bookKey(det);
  if (det.books.has(key)) { drawBook(); return; }
  const tok = tokensOf(det.raw, det.sel)[det.side];
  const el = $('#book');
  if (!tok) { if (el) el.innerHTML = '<div class="booknote">No order book for this market.</div>'; return; }
  if (!quiet) el?.querySelector('.ob')?.classList.add('busy');
  try {
    const book = await api(`/clob/book?token_id=${encodeURIComponent(tok)}`);
    if (state.detail !== det) return;
    const lv = (ls) => (ls || []).map((l) => ({ p: +l.price, s: +l.size })).filter((l) => l.p > 0 && l.s > 0);
    det.books.set(key, { bids: lv(book.bids).sort((a, b) => b.p - a.p), asks: lv(book.asks).sort((a, b) => a.p - b.p) });
    if (bookKey(det) === key) drawBook();
  } catch (err) {
    if (state.detail !== det || bookKey(det) !== key) return;
    const b = $('#book');
    if (b) b.innerHTML = `<div class="booknote">${/HTTP 404/.test(String(err.message)) ? 'This market has no live order book right now.' : 'The order book is unavailable right now.'}</div>`;
  }
}
function drawBook() {
  const det = state.detail; const el = $('#book');
  if (!det || !el) return;
  const bk = det.books.get(bookKey(det));
  if (!bk) return;
  const N = 6;
  const cum = (ls) => { let c = 0; let v = 0; return ls.slice(0, N).map((l) => { c += l.s; v += l.s * l.p; return { ...l, c, v }; }); };
  const asks = cum(bk.asks); const bids = cum(bk.bids);
  const max = Math.max(1, ...asks.map((l) => l.c), ...bids.map((l) => l.c));
  const row = (l, cls) => `<div class="lv ${cls}"><i style="width:${Math.max(1.5, (l.c / max) * 100).toFixed(1)}%"></i><b>${cents(l.p)}</b><span>${shares(l.s)}</span><span>${money(l.v)}</span></div>`;
  const spread = asks[0] && bids[0] ? asks[0].p - bids[0].p : null;
  const mid = spread != null ? (asks[0].p + bids[0].p) / 2 : null;
  el.innerHTML = `<div class="ob">
    <div class="obh"><span>Price</span><span>Shares</span><span>Total</span></div>
    ${asks.length ? asks.slice().reverse().map((l) => row(l, 'ask')).join('') : '<div class="obe">No one is selling</div>'}
    <div class="obm"><span>${spread != null ? `Spread ${centsFine(spread)}` : 'No spread'}</span>${mid != null ? `<span>Midpoint ${centsFine(mid)}</span>` : ''}</div>
    ${bids.length ? bids.map((l) => row(l, 'bid')).join('') : '<div class="obe">No one is buying</div>'}
  </div>`;
}

// ---------- keyboard ----------
document.addEventListener('keydown', (ev) => {
  const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName || '');
  const plain = !ev.metaKey && !ev.ctrlKey && !ev.altKey;
  if (ev.key === '/' && !typing && plain) { ev.preventDefault(); qEl.focus(); qEl.select(); return; }
  if (ev.key === 'Escape') {
    if (pop.classList.contains('show')) { closePop(); return; }
    if (state.detail) { closeDrawer(); return; }
    if (typing && qEl.value) { qEl.value = ''; qEl.dispatchEvent(new Event('input')); return; }
    if (typing) document.activeElement.blur();
    return;
  }
  if (typing || !plain || !state.detail) return;
  const k = ev.key.toLowerCase();
  if (k === 'c') { ev.preventDefault(); copyLink(); return; }
  if (k === 's') { ev.preventDefault(); starOpen(); return; }
  if (['arrowdown', 'arrowup', 'j', 'k'].includes(k) && view && view.rows.length) {
    ev.preventDefault();
    const ids = view.rows.slice(0, state.shown).map((r) => r.e.id);
    const i = ids.indexOf(state.open);
    const next = ids[Math.max(0, Math.min(ids.length - 1, i + (k === 'arrowdown' || k === 'j' ? 1 : -1)))];
    if (next && next !== state.open) {
      openEvent(next);
      listEl.querySelector(`.row[data-id="${CSS.escape(next)}"]`)?.scrollIntoView({ block: 'nearest' });
    }
  }
});

// ---------- system bars and the app bar ----------
// The status bar takes the colour of what sits under it: the page, a full-screen market (phones), or the dimmed page
// under a sheet. (An installed app's bottom bar takes the manifest's colour, which the page cannot change.)
const BARS = { light: { base: '#f3f3f6', panel: '#ffffff', dim: '#aaaaac' }, dark: { base: '#0a0a0c', panel: '#131316', dim: '#070708' } };
const barMetas = [...document.querySelectorAll('meta[name="theme-color"]')];
function syncBars() {
  const w = window.innerWidth;
  const mode = pop.classList.contains('show') ? 'dim' : state.detail ? (w <= 700 ? 'panel' : w < 1180 ? 'dim' : 'base') : 'base';
  for (const m of barMetas) m.setAttribute('content', BARS[(m.getAttribute('media') || '').includes('dark') ? 'dark' : 'light'][mode]);
}
window.addEventListener('resize', syncBars, { passive: true });
const onScroll = () => document.body.classList.toggle('scrolled', window.scrollY > 2);
window.addEventListener('scroll', onScroll, { passive: true });
onScroll();
document.addEventListener('touchstart', () => {}, { passive: true }); // lets iOS show :active press states

// ---------- start ----------
renderPop();
render();
readCachedFeed().then((feed) => {
  if (!feed || state.events.length) return;
  useFeed(feed);
  state.fromCache = true; state.loading = false;
  render(); renderStatus();
  if (state.view === 'starred') ensureStarred();
});
load();
if (state.view === 'starred') ensureStarred();
const deep = new URL(location.href).searchParams.get('m');
if (deep) openEvent(null, deep, false);
