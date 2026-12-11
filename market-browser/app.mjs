import { decide, eventsFromGamma, buildFeed, TOPICS, NOISE, GAMMA } from './core.mjs';

// ---------- small helpers ----------
const $ = (s, el = document) => el.querySelector(s);
const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const safeUrl = (u) => (typeof u === 'string' && /^https:\/\/[^\s"'<>]+$/i.test(u) ? u : '');
const H = 3600e3;
const DAY = 24 * H;
const PENDING = new Set(['pending', 'proposed', 'disputed']);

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
const cents = (p) => (p == null ? '–' : p < 0.01 ? `${(p * 100).toFixed(1)}¢` : `${Math.round(p * 1000) / 10}¢`);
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
function hue(s) { let h = 0; for (const c of String(s)) h = (h * 31 + c.charCodeAt(0)) % 360; return h; }
function initials(t) { return String(t || '?').replace(/[^\p{L}\p{N} ]/gu, ' ').trim().split(/\s+/).slice(0, 2).map((w) => w[0]).join('').toUpperCase() || '?'; }
function pic(e, cls = 'pic') {
  const src = safeUrl(e.img);
  const av = `<div class="${cls} av" style="--h:${hue(e.id)}">${esc(initials(e.title))}</div>`;
  return src ? `<img class="${cls}" src="${esc(src)}" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer" data-av="${esc(initials(e.title))}" data-h="${hue(e.id)}">` : av;
}
function api(path) {
  return fetch(path, { headers: { accept: 'application/json' } }).then((r) => {
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.json();
  });
}

// ---------- preferences ----------
const PREF_KEY = 'markets.prefs.v1';
const DEFAULTS = { sort: 'trending', topic: 'all', within: 'any', minVol: 1000, odds: 'any', hide: ['weather', 'counts', 'prices', 'mentions', 'odds', 'props', 'certain'] };
const HIDES = { ...NOISE, certain: 'Near-certain markets', games: 'Single games' };
const HIDE_NOTES = {
  weather: 'Temperatures, rain, storms', counts: 'How many times someone posts', prices: 'Up or down, above $X on a date',
  mentions: 'Will they say a word', odds: 'Markets on another market’s odds', props: 'Spreads, totals, exact scores, props',
  certain: 'Already 98.5% one way', games: 'Today’s matches: soccer, NBA, tennis, esports…',
};
function loadPrefs() {
  try {
    const p = JSON.parse(localStorage.getItem(PREF_KEY) || '{}');
    let hide = Array.isArray(p.hide) ? p.hide : DEFAULTS.hide;
    // a switch added since these were saved starts in its default position
    const known = new Set(Array.isArray(p.known) ? p.known : Object.keys(HIDES));
    hide = [...new Set([...hide, ...DEFAULTS.hide.filter((k) => !known.has(k))])];
    return { ...DEFAULTS, ...p, hide };
  } catch { return { ...DEFAULTS }; }
}
let prefs = loadPrefs();
function savePrefs() { try { localStorage.setItem(PREF_KEY, JSON.stringify({ ...prefs, known: Object.keys(HIDES) })); } catch { /* private mode */ } }

// ---------- state ----------
const state = {
  events: [], byId: new Map(), at: 0, loadedAt: 0, error: null, loading: true,
  query: '', found: [], searching: false, shown: 120,
  open: null, detail: null,
};

// ---------- what a row shows ----------
const isYesNo = (m) => m.out.length === 2 && /^yes$/i.test(m.out[0]) && /^no$/i.test(m.out[1]);
const side = (m) => (m.p == null ? null : Math.max(m.p, 1 - m.p));
const certain = (m) => m.p != null && (m.p >= 0.985 || m.p <= 0.015);
const winners = (e) => e.markets.filter((m) => m.smt === 'moneyline');
const isGame = (e) => e.markets.some((m) => m.gs || m.smt);
const label = (m) => { const t = m.t || m.q; return /^draw\b/i.test(t) ? 'Draw' : t; };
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
    const name = x.t ? `${label(x)}${isYesNo(x) ? '' : ` · ${x.out[0]}`}` : isYesNo(x) ? 'Yes' : x.out[0];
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
  return `<div class="odds">${outcomes(e).slice(0, 2).map((x, i) => `<div class="o${i ? '' : ' lead'}"><span>${esc(label(x))}</span><b>${fmtPct(x.p)}</b></div>`).join('')}</div>`;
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
      return { main: t, sub: { scheduled: 'Scheduled', deadline: 'Deadline', dated: 'On the day', ends: 'End date' }[d.kind] || '', text: t };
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
const WITHIN = { any: Infinity, '1d': DAY, '3d': 3 * DAY, '7d': 7 * DAY, '30d': 30 * DAY };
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
  let pool = state.events;
  if (terms.length) {
    const seen = new Set();
    pool = [];
    for (const e of [...state.events, ...state.found]) {
      if (seen.has(e.id)) continue;
      if (!e.found && !terms.every((t) => haystack(e).includes(t))) continue;
      seen.add(e.id); pool.push(e);
    }
  }
  const counts = { all: 0 };
  const rows = [];
  const lim = now + WITHIN[prefs.within];
  for (const e of pool) {
    const info = analyze(e, now, hideCertain);
    if (!terms.length) {
      if (e.noise.some((n) => prefs.hide.includes(n))) continue;
      if (hideCertain && info.allCertain) continue;
      if (prefs.hide.includes('games') && isGame(e)) continue;
      if (prefs.minVol && e.vol < prefs.minVol) continue;
      if (prefs.within !== 'any' && (!info.when || info.when.d.at > lim)) continue;
      if (prefs.odds !== 'any') {
        const f = info.fav;
        if (f == null) continue;
        if (prefs.odds === 'close' && !(f >= 0.35 && f <= 0.65)) continue;
        if (prefs.odds === 'fav' && !(f >= 0.75 && f <= 0.95)) continue;
        if (prefs.odds === 'heavy' && !(f > 0.95)) continue;
      }
    }
    if (!terms.length && prefs.sort === 'movers') {
      const mv = info.move;
      if (!mv || Math.abs(mv.d1) < 0.02) continue;
      if (isGame(e) && info.when && (info.when.d.kind === 'live' || PENDING.has(info.when.d.kind))) continue;
    }
    if (!terms.length && prefs.sort === 'new' && isGame(e)) continue;
    counts.all++;
    counts[e.topic] = (counts[e.topic] || 0) + 1;
    if (prefs.topic !== 'all' && e.topic !== prefs.topic) continue;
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
  if (terms.length && s !== 'soon') {
    // keep the best text matches near the top: titles that contain the whole query first
    rows.sort((a, b) => (words(b.e.title).includes(q) ? 1 : 0) - (words(a.e.title).includes(q) ? 1 : 0));
  }
  return { rows, counts, now };
}

// ---------- rendering ----------
const listEl = $('#list');
const SORT_NOTE = { trending: 'by money traded in the last 24 hours', soon: 'by when the outcome is likely decided', top: 'by total money traded', new: 'newest first, games left out', movers: 'moved 2+ points in 24 hours, live games left out' };
let view = null;
function render() {
  view = compute();
  const { rows, counts, now } = view;
  renderTopics(counts);
  renderSort();
  renderFilterBadge();
  const sum = $('#summary');
  if (state.loading && !state.events.length) { sum.textContent = 'Loading live markets…'; return; }
  const q = state.query.trim();
  sum.innerHTML = `<span><b>${rows.length.toLocaleString()}</b> ${rows.length === 1 ? 'market' : 'markets'}${q ? ` matching “${esc(q)}”` : ''} · ${esc(q ? (state.searching ? 'searching all of Polymarket…' : 'all open markets, filters off') : SORT_NOTE[prefs.sort])}</span>${activeFilters() && !q ? '<button type="button" data-act="reset">Clear filters</button>' : ''}`;
  if (!rows.length) {
    listEl.innerHTML = state.error && !state.events.length
      ? `<div class="empty"><b>Couldn’t reach Polymarket</b>${esc(state.error)}<br><button type="button" data-act="retry">Try again</button></div>`
      : `<div class="empty"><b>No markets here</b>${q ? 'Nothing open matches that search.' : 'Nothing matches these filters right now.'}${!q && activeFilters() ? '<br><button type="button" data-act="reset">Clear filters</button>' : ''}</div>`;
    return;
  }
  const out = [];
  let sec = -1;
  const n = Math.min(rows.length, state.shown);
  for (let i = 0; i < n; i++) {
    const { e, info } = rows[i];
    if (prefs.sort === 'soon' && rows[i].sec !== sec) {
      sec = rows[i].sec;
      let k = 0; for (let j = i; j < rows.length && rows[j].sec === sec; j++) k++;
      out.push(`<div class="sec">${SECTIONS[sec]} <small>${k}</small></div>`);
    }
    out.push(rowHtml(e, info, now));
  }
  if (rows.length > n) out.push(`<div class="more" id="more"><button type="button" data-act="more">Show more</button></div>`);
  listEl.innerHTML = out.join('');
  if (rows.length > n) moreObserver.observe($('#more'));
}
function rowHtml(e, info, now) {
  const w = whenParts(info, e, now);
  const showTotal = prefs.sort === 'top' || prefs.sort === 'new';
  const vol = showTotal ? e.vol : e.v24;
  const topic = TOPICS[e.topic] || 'Other';
  return `<div class="row" role="option" data-id="${esc(e.id)}" aria-selected="${state.open === e.id}">
    ${pic(e)}
    <div><div class="t">${esc(e.title)}</div>
      <div class="m"><span>${esc(topic)}</span><i class="dot"></i><span class="mvol">${fmtUsd(vol)} ${showTotal ? 'vol' : '24h'}</span><i class="dot mvol"></i><span class="mob">${w.live ? `${w.main}${w.sub !== 'In play' ? `<span>${w.sub.split(' · ')[0]}</span>` : ''}` : esc(w.text || '')}</span><i class="dot mob"></i><span class="tx">${fmtUsd(e.vol)} total</span></div></div>
    ${oddsCell(e, info, prefs.sort)}
    <div class="when"><b>${w.main}</b><small>${w.sub}</small></div>
    <div class="vol"><b>${fmtUsd(vol)}</b><small>${showTotal ? 'total' : '24h'}</small></div>
  </div>`;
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
  const order = ['all', 'politics', 'world', 'sports', 'finance', 'tech', 'culture', 'crypto', 'esports', 'science', 'other'];
  const el = $('#topics');
  el.innerHTML = order.filter((k) => k === 'all' || counts[k] || prefs.topic === k)
    .map((k) => `<button type="button" class="chip" data-topic="${k}" aria-pressed="${prefs.topic === k}">${k === 'all' ? 'All' : TOPICS[k]} <small>${(counts[k] || 0).toLocaleString()}</small></button>`).join('');
}
function renderSort() {
  for (const b of $('#sort').children) b.setAttribute('aria-pressed', String(b.dataset.sort === prefs.sort));
}
function activeFilters() {
  let n = 0;
  if (prefs.within !== 'any') n++;
  if (prefs.minVol !== DEFAULTS.minVol) n++;
  if (prefs.odds !== 'any') n++;
  const d = new Set(DEFAULTS.hide);
  if (prefs.hide.length !== d.size || prefs.hide.some((h) => !d.has(h))) n++;
  return n;
}
function renderFilterBadge() {
  const n = activeFilters();
  $('#fbtn').classList.toggle('on', n > 0);
  $('#fcount').textContent = n;
}

// ---------- status ----------
function renderStatus() {
  const el = $('#status');
  const now = Date.now();
  const age = state.at ? now - state.at : 0;
  el.classList.toggle('err', !!state.error && !state.events.length);
  el.classList.toggle('stale', !!state.events.length && (age > 5 * 60e3 || !!state.error));
  $('#statusText').textContent = !state.events.length ? (state.error ? 'Offline' : 'Loading') : `Live · ${ago(state.at, now)}`;
  el.title = state.at ? `Data from ${tf.full.format(state.at)}. Click to refresh.` : 'Refresh';
}

// ---------- data ----------
let inflight = null;
async function load(force = false) {
  if (inflight) return inflight;
  inflight = (async () => {
    try {
      let feed;
      try {
        feed = await api(force ? `/api/feed?t=${Date.now() >> 15}` : '/api/feed');
      } catch (err) {
        // no feed function (or it failed): build the same feed here, through the proxy or straight from Gamma
        try { feed = await buildFeed((u) => api(u), Date.now(), '/gamma'); } catch { feed = await buildFeed((u) => api(u), Date.now(), GAMMA); }
      }
      if (!feed || !Array.isArray(feed.events)) throw new Error('Unexpected answer');
      state.events = feed.events;
      state.byId = new Map(feed.events.map((e) => [e.id, e]));
      state.at = feed.at || Date.now();
      state.loadedAt = Date.now();
      state.error = null;
    } catch (err) {
      state.error = String(err.message || err);
    } finally {
      state.loading = false;
      inflight = null;
      render(); renderStatus();
      if (state.open) refreshDrawerQuiet();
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
  if (q.length < 3) { state.found = []; state.searching = false; render(); return; }
  state.searching = true;
  render();
  searchTimer = setTimeout(async () => {
    const seq = ++searchSeq;
    try {
      const res = await api(`/gamma/public-search?q=${encodeURIComponent(q)}&limit_per_type=30&events_status=active&search_tags=false&search_profiles=false`);
      if (seq !== searchSeq) return;
      const evs = eventsFromGamma(res.events || [], Date.now());
      for (const e of evs) { e.found = true; if (!state.byId.has(e.id)) state.byId.set(e.id, e); }
      state.found = evs.map((e) => (state.events.find((x) => x.id === e.id) || e));
    } catch { if (seq === searchSeq) state.found = []; }
    if (seq === searchSeq) { state.searching = false; render(); }
  }, 320);
});
$('#qclear').addEventListener('click', () => { qEl.value = ''; qEl.dispatchEvent(new Event('input')); qEl.focus(); });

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
  const a = ev.target.closest('[data-act]');
  if (!a) return;
  if (a.dataset.act === 'reset') { resetFilters(); }
  if (a.dataset.act === 'retry') { state.loading = true; render(); load(true); }
  if (a.dataset.act === 'more') { state.shown += 150; render(); }
});
function resetFilters() {
  prefs = { ...prefs, within: DEFAULTS.within, minVol: DEFAULTS.minVol, odds: DEFAULTS.odds, hide: [...DEFAULTS.hide] };
  savePrefs(); renderPop(); render();
}

// filter popover
const pop = $('#pop'); const scrim = $('#scrim'); const fbtn = $('#fbtn');
function renderPop() {
  for (const g of pop.querySelectorAll('.opts')) {
    for (const b of g.children) b.setAttribute('aria-pressed', String(String(prefs[g.dataset.f]) === b.dataset.v));
  }
  $('#hides').innerHTML = Object.entries(HIDES).map(([k, label]) => `<label class="tog"><span>${esc(label)}<small>${esc(HIDE_NOTES[k])}</small></span><input class="sw" type="checkbox" data-hide="${k}" ${prefs.hide.includes(k) ? 'checked' : ''}></label>`).join('');
}
function openPop() {
  renderPop();
  const r = fbtn.getBoundingClientRect();
  pop.style.top = `${r.bottom + 8}px`;
  pop.style.left = `${Math.max(12, Math.min(window.innerWidth - 392, r.right - 380))}px`;
  pop.style.maxHeight = `${Math.max(320, window.innerHeight - r.bottom - 20)}px`;
  pop.classList.add('show'); scrim.classList.add('show'); fbtn.setAttribute('aria-expanded', 'true');
}
function closePop() { pop.classList.remove('show'); scrim.classList.remove('show'); fbtn.setAttribute('aria-expanded', 'false'); }
fbtn.addEventListener('click', () => (pop.classList.contains('show') ? closePop() : openPop()));
scrim.addEventListener('click', () => { closePop(); if (window.innerWidth < 1180) closeDrawer(); });
$('#fdone').addEventListener('click', closePop);
$('#freset').addEventListener('click', resetFilters);
pop.addEventListener('click', (ev) => {
  const b = ev.target.closest('.opts button');
  if (!b) return;
  const f = b.parentElement.dataset.f;
  prefs[f] = f === 'minVol' ? Number(b.dataset.v) : b.dataset.v;
  state.shown = 120; savePrefs(); renderPop(); render();
});
pop.addEventListener('change', (ev) => {
  const k = ev.target.dataset.hide;
  if (!k) return;
  prefs.hide = ev.target.checked ? [...new Set([...prefs.hide, k])] : prefs.hide.filter((h) => h !== k);
  state.shown = 120; savePrefs(); render();
});

// ---------- the detail drawer ----------
const drawer = $('#drawer'); const dbody = $('#dbody');
listEl.addEventListener('click', (ev) => {
  const row = ev.target.closest('.row');
  if (row) openEvent(row.dataset.id);
});
$('#dclose').addEventListener('click', () => closeDrawer());

// copy the market's Polymarket link
const COPY_ICON = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="5.5" y="5.5" width="8" height="8" rx="2"/><path d="M10.5 5.5V4A1.5 1.5 0 0 0 9 2.5H4A1.5 1.5 0 0 0 2.5 4v5A1.5 1.5 0 0 0 4 10.5h1.5"/></svg>';
const CHECK_ICON = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 8.5l3 3 7-7"/></svg>';
const copyBtn = $('#dcopy');
let copyTimer = 0;
function copyIdle() { clearTimeout(copyTimer); copyBtn.className = 'copy-pm'; copyBtn.innerHTML = `${COPY_ICON}<span>Copy link</span>`; copyBtn.setAttribute('aria-label', 'Copy link'); }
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
  const e = state.detail?.rec;
  if (!e || !e.slug) return;
  const ok = await copyText(pmLink(e));
  clearTimeout(copyTimer);
  copyBtn.className = `copy-pm ${ok ? 'done' : 'fail'}`;
  copyBtn.innerHTML = ok ? `${CHECK_ICON}<span>Copied</span>` : `${COPY_ICON}<span>Couldn’t copy</span>`;
  copyBtn.setAttribute('aria-label', ok ? 'Link copied' : 'Couldn’t copy the link');
  copyTimer = setTimeout(copyIdle, 1600);
}
copyIdle();
copyBtn.addEventListener('click', copyLink);

const pmLink = (e) => `https://polymarket.com/event/${encodeURIComponent(e.slug)}`;
function findEvent(id) { return state.byId.get(id) || state.found.find((e) => e.id === id) || null; }
function setUrl(slug) {
  const u = new URL(location.href);
  if (slug) u.searchParams.set('m', slug); else u.searchParams.delete('m');
  history.replaceState(null, '', u);
}
async function openEvent(id, slug) {
  const e = id ? findEvent(id) : null;
  state.open = id || null;
  state.detail = { id, rec: e, raw: null, sel: null, range: (state.detail && state.detail.range) || '1w', all: false, seq: (state.detail?.seq || 0) + 1 };
  document.body.classList.add('open');
  drawer.setAttribute('aria-hidden', 'false');
  copyIdle();
  scrim.classList.add('dim');
  for (const r of listEl.querySelectorAll('.row')) r.setAttribute('aria-selected', String(r.dataset.id === id));
  if (e) { setUrl(e.slug); drawDetail(); } else { dbody.innerHTML = '<div class="dskel">Loading…</div>'; }
  dbody.scrollTop = 0;
  await refreshDetail(slug);
}
function closeDrawer() {
  state.open = null; state.detail = null;
  document.body.classList.remove('open');
  drawer.setAttribute('aria-hidden', 'true');
  scrim.classList.remove('dim');
  for (const r of listEl.querySelectorAll('.row[aria-selected="true"]')) r.setAttribute('aria-selected', 'false');
  setUrl(null);
  clearInterval(detailTimer);
}
let detailTimer = 0;
async function refreshDetail(slug) {
  const det = state.detail;
  if (!det) return;
  const seq = det.seq;
  try {
    const raw = await api(det.id ? `/gamma/events/${encodeURIComponent(det.id)}` : `/gamma/events/slug/${encodeURIComponent(slug)}`);
    if (!state.detail || state.detail.seq !== seq) return;
    const [rec] = eventsFromGamma([raw], Date.now());
    if (!rec) throw new Error('This market is closed.');
    det.raw = raw;
    det.rec = rec;
    det.id = rec.id; state.open = rec.id;
    if (!det.sel || !rec.markets.some((m) => m.id === det.sel)) det.sel = defaultSel(rec);
    setUrl(rec.slug);
    drawDetail();
    loadChart(); loadBook();
  } catch (err) {
    if (!state.detail || state.detail.seq !== seq) return;
    if (!det.rec) dbody.innerHTML = `<div class="dskel">Couldn’t load this market. ${esc(err.message || err)}</div>`;
  }
  clearInterval(detailTimer);
  detailTimer = setInterval(() => { if (document.visibilityState === 'visible') refreshDrawerQuiet(); }, 30e3);
}
async function refreshDrawerQuiet() {
  const det = state.detail;
  if (!det || !det.id) return;
  try {
    const raw = await api(`/gamma/events/${encodeURIComponent(det.id)}`);
    if (state.detail !== det) return;
    const [rec] = eventsFromGamma([raw], Date.now());
    if (!rec) return;
    det.raw = raw; det.rec = rec;
    const top = dbody.scrollTop;
    drawDetail(true);
    dbody.scrollTop = top;
    if (det.hist) drawChart(); else loadChart();
    loadBook();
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
  const m = (raw?.markets || []).find((x) => String(x.id) === String(id));
  if (!m) return [];
  let t = m.clobTokenIds;
  if (typeof t === 'string') { try { t = JSON.parse(t); } catch { t = null; } }
  if (!Array.isArray(t) || !t.length) t = m.positionIds;
  return Array.isArray(t) ? t.map(String) : [];
}
function rawMarket(raw, id) { return (raw?.markets || []).find((x) => String(x.id) === String(id)) || null; }

const KIND_LABEL = { live: 'Live now', game: 'Game', scheduled: 'Scheduled', deadline: 'Deadline', dated: 'Set date', ends: 'End date', pending: 'Result pending', proposed: 'Result proposed', disputed: 'Result disputed' };
function explain(d, m, e, now) {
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
function drawDetail(quiet = false) {
  const det = state.detail;
  if (!det || !det.rec) return;
  const e = det.rec; const raw = det.raw;
  const now = Date.now();
  $('#dlink').href = pmLink(e);
  const ms = orderMarkets(e);
  const sel = ms.find((m) => m.id === det.sel) || ms[0];
  if (sel) det.sel = sel.id;
  const d = sel ? decide(sel, e, now) : null;
  const when = !d || !d.at ? '–'
    : d.kind === 'live' ? (liveText(e, true) || 'In play')
      : PENDING.has(d.kind) ? (sel.end ? tf.full.format(sel.end) : 'Ended')
        : d.kind === 'game' ? tf.full.format(d.start)
          : d.allDay ? tf.date.format(dayOf(d.at))
            : d.at - now < 2 * DAY ? tf.full.format(d.at) : tf.date.format(d.at);
  const rel = !d || !d.at ? '' : d.kind === 'live' ? '<span class="livepill">Live</span>' : PENDING.has(d.kind) ? KIND_LABEL[d.kind]
    : d.allDay && dayDiff(now, dayOf(d.at)) < 2 ? relDay(dayOf(d.at), now) : relSpan(d.kind === 'game' ? d.start : d.at, now);
  const single = ms.length === 1;
  const show = det.all ? ms : ms.slice(0, 8);
  const outRows = single ? twoSides(sel) : show.map((m) => outRow(m, m.id === det.sel)).join('');
  const rm = raw ? rawMarket(raw, sel?.id) : null;
  const rules = (raw && (raw.description || rm?.description)) || '';
  const src = safeUrl(rm?.resolutionSource || raw?.resolutionSource || '');
  const spread = sel && sel.bid != null && sel.ask != null ? sel.ask - sel.bid : null;
  const html = `
    <div class="dhead">${pic(e)}<div><div class="kick"><span>${esc(TOPICS[e.topic] || 'Other')}</span>${e.noise.length ? `<i class="dot"></i><span>${esc(NOISE[e.noise[0]])}</span>` : ''}</div><h2>${esc(e.title)}</h2></div></div>
    ${d && d.at ? `<div class="decides"><div class="lbl">${d.kind === 'live' ? 'Being decided now' : PENDING.has(d.kind) ? 'Ended' : `Likely decided · ${esc(KIND_LABEL[d.kind] || '')}`}</div><div class="big">${esc(when)}</div><div class="rel">${rel}</div><p>${explain(d, sel, e, now)}</p></div>` : ''}
    <div class="blk"><h3><span id="chartTitle">${esc(sel ? chartLabel(sel, single) : '')}</span><span class="r rng" id="rng">${['1d', '1w', '1m', 'all'].map((r) => `<button type="button" data-r="${r}" aria-pressed="${det.range === r}">${r === 'all' ? 'All' : r.toUpperCase()}</button>`).join('')}</span></h3>
      <div class="chart" id="chart"><div class="msg">Loading price history…</div></div></div>
    <div class="blk"><h3>${single ? 'Outcomes' : `${ms.length} outcomes`}</h3><div class="outs" id="outs">${outRows}</div>${!single && ms.length > 8 ? `<button type="button" class="showall" data-act="all">${det.all ? 'Show fewer' : `Show all ${ms.length}`}</button>` : ''}</div>
    <div class="blk"><h3>Order book · ${esc(sel ? bookLabel(sel) : '')}</h3><div id="book"><div class="booknote">Loading…</div></div></div>
    <div class="blk"><h3>Numbers</h3><div class="stats">
      <div><small>24h volume</small><b>${fmtUsd(e.v24)}</b></div>
      <div><small>Total volume</small><b>${fmtUsd(e.vol)}</b></div>
      <div><small>Liquidity</small><b>${fmtUsd(e.liq)}</b></div>
      <div><small>Spread</small><b>${spread == null ? '–' : cents(spread)}</b></div>
      <div><small>Ends</small><b>${sel && sel.end ? esc(tf.md.format(sel.end)) : '–'}</b></div>
      <div><small>Opened</small><b>${e.created ? esc(tf.mdy.format(e.created)) : '–'}</b></div>
    </div></div>
    ${rules ? `<div class="blk"><h3>Rules</h3><div class="rules${rules.length > 420 ? ' clip' : ''}" id="rules">${esc(rules)}</div>${rules.length > 420 ? '<button type="button" class="showall" data-act="rules">Read all</button>' : ''}${src ? `<div class="src">Resolution source: <a href="${esc(src)}" target="_blank" rel="noopener noreferrer">${esc(src.replace(/^https:\/\//, ''))}</a></div>` : ''}</div>` : (raw ? '' : '<div class="dskel">Loading details…</div>')}
  `;
  const chartEl = $('#chart');
  const keep = quiet && chartEl && det.hist ? chartEl : null;
  dbody.innerHTML = html;
  if (keep) { $('#chart').replaceWith(keep); }
  if (quiet && det.book) drawBook();
}
function chartLabel(m, single) {
  if (single) return isYesNo(m) ? 'Chance of Yes' : `Chance of ${m.out[0]}`;
  return `${label(m)}${isYesNo(m) ? '' : ` · ${m.out[0]}`}`;
}
function bookLabel(m) { return isYesNo(m) ? (m.t ? `${label(m)} · Yes` : 'Yes') : (m.t ? `${label(m)} · ${m.out[0]}` : m.out[0]); }
function twoSides(m) {
  if (!m) return '';
  const a = { l: m.out[0] || 'Yes', p: m.p, d: m.d1 };
  const b = { l: m.out[1] || 'No', p: m.p == null ? null : 1 - m.p, d: m.d1 == null ? null : -m.d1 };
  return [a, b].map((x) => `<div class="out" aria-pressed="false"><span class="nm">${esc(x.l)}</span>${chg(x.d)}<span class="pc">${fmtPct(x.p)}</span><span class="bar"><i style="width:${Math.round((x.p || 0) * 100)}%"></i></span></div>`).join('')
    + `<div class="out" style="cursor:default"><span class="sub">${m.bid != null ? `<span>Bid ${cents(m.bid)}</span>` : ''}${m.ask != null ? `<span>Ask ${cents(m.ask)}</span>` : ''}<span>${fmtUsd(m.vol)} traded</span>${m.liq ? `<span>${fmtUsd(m.liq)} liquidity</span>` : ''}</span></div>`;
}
function outRow(m, on) {
  const end = m.end ? tf.md.format(m.end) : '';
  return `<button type="button" class="out" data-m="${esc(m.id)}" aria-pressed="${on}"><span class="nm">${esc(label(m))}${isYesNo(m) ? '' : ` · ${esc(m.out[0])}`}</span>${chg(m.d1)}<span class="pc">${fmtPct(m.p)}</span><span class="bar"><i style="width:${Math.round((m.p || 0) * 100)}%"></i></span><span class="sub">${m.bid != null ? `<span>Bid ${cents(m.bid)}</span>` : ''}${m.ask != null ? `<span>Ask ${cents(m.ask)}</span>` : ''}<span>${fmtUsd(m.vol)} traded</span>${end ? `<span>Ends ${esc(end)}</span>` : ''}</span></button>`;
}
dbody.addEventListener('click', (ev) => {
  const det = state.detail;
  if (!det) return;
  const o = ev.target.closest('.out[data-m]');
  if (o) { det.sel = o.dataset.m; det.hist = null; det.book = null; drawDetail(); loadChart(); loadBook(); return; }
  const r = ev.target.closest('#rng button');
  if (r) { det.range = r.dataset.r; det.hist = null; for (const b of $('#rng').children) b.setAttribute('aria-pressed', String(b === r)); loadChart(); return; }
  const a = ev.target.closest('[data-act]');
  if (a && a.dataset.act === 'all') { det.all = !det.all; drawDetail(true); }
  if (a && a.dataset.act === 'rules') { $('#rules').classList.remove('clip'); a.remove(); }
});

// price history
const RANGES = { '1d': 'interval=1d&bucket_seconds=300', '1w': 'interval=1w&bucket_seconds=3600', '1m': 'interval=1m&bucket_seconds=10800', all: 'interval=max' };
async function loadChart() {
  const det = state.detail;
  if (!det || !det.raw) return;
  const tok = tokensOf(det.raw, det.sel)[0];
  const key = `${det.sel}|${det.range}`;
  if (!tok) { const c = $('#chart'); if (c) c.innerHTML = '<div class="msg">No price history for this market.</div>'; return; }
  try {
    const res = await api(`/data/v2/prices-history?token_id=${encodeURIComponent(tok)}&${RANGES[det.range]}`);
    if (state.detail !== det || `${det.sel}|${det.range}` !== key) return;
    det.hist = (res.data || res.history || []).map((x) => ({ t: (x.timestamp ?? x.t) * 1000, p: Number(x.price ?? x.p) })).filter((x) => Number.isFinite(x.p) && x.t);
    const m = det.rec.markets.find((x) => x.id === det.sel);
    if (m && m.p != null && det.hist.length) det.hist.push({ t: Math.max(Date.now(), det.hist[det.hist.length - 1].t), p: m.p });
    drawChart();
  } catch {
    const c = $('#chart'); if (c && state.detail === det) c.innerHTML = '<div class="msg">Price history is unavailable right now.</div>';
  }
}
function drawChart() {
  const det = state.detail; const el = $('#chart');
  if (!det || !el) return;
  const pts = det.hist || [];
  if (pts.length < 2) { el.innerHTML = '<div class="msg">Not enough trading yet to draw a chart.</div>'; return; }
  const W = Math.max(280, el.clientWidth); const Hh = el.clientHeight || 210;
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
  const short = t1 - t0 < 2 * DAY;
  const last = pts[pts.length - 1];
  const up = last.p >= pts[0].p;
  const color = 'var(--accent)';
  el.innerHTML = `<svg viewBox="0 0 ${W} ${Hh}" preserveAspectRatio="none" aria-label="Price history">
    <defs><linearGradient id="ga" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="${color}" stop-opacity=".22"/><stop offset="1" stop-color="${color}" stop-opacity="0"/></linearGradient></defs>
    ${ticks.map((v) => `<line x1="${padL}" x2="${W - padR}" y1="${y(v).toFixed(1)}" y2="${y(v).toFixed(1)}" stroke="var(--line)" stroke-width="1"/><text x="${W - padR + 6}" y="${(y(v) + 4).toFixed(1)}" font-size="11" fill="var(--muted)">${Math.round(v * 100)}%</text>`).join('')}
    ${xticks.slice(0, -1).map((t, i) => `<text x="${x(t).toFixed(1)}" y="${Hh - 6}" font-size="11" fill="var(--muted)" text-anchor="${i === 0 ? 'start' : 'middle'}">${esc(short ? tf.hm.format(t) : tf.axisD.format(t))}</text>`).join('')}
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
    let lo2 = 0; let hi2 = pts.length - 1;
    while (hi2 - lo2 > 1) { const mid = (lo2 + hi2) >> 1; if (pts[mid].t < t) lo2 = mid; else hi2 = mid; }
    const q = Math.abs(pts[lo2].t - t) < Math.abs(pts[hi2].t - t) ? pts[lo2] : pts[hi2];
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
  void up;
}
const chartResize = new ResizeObserver(() => { if (state.detail?.hist) drawChart(); });
chartResize.observe(dbody);

// order book
async function loadBook() {
  const det = state.detail;
  if (!det || !det.raw) return;
  const tok = tokensOf(det.raw, det.sel)[0];
  const sel = det.sel;
  if (!tok) { const b = $('#book'); if (b) b.innerHTML = '<div class="booknote">No order book.</div>'; return; }
  try {
    const book = await api(`/clob/book?token_id=${encodeURIComponent(tok)}`);
    if (state.detail !== det || det.sel !== sel) return;
    det.book = {
      bids: (book.bids || []).map((l) => ({ p: +l.price, s: +l.size })).sort((a, b) => b.p - a.p).slice(0, 6),
      asks: (book.asks || []).map((l) => ({ p: +l.price, s: +l.size })).sort((a, b) => a.p - b.p).slice(0, 6),
    };
    drawBook();
  } catch {
    const b = $('#book'); if (b && state.detail === det) b.innerHTML = '<div class="booknote">The order book is unavailable right now.</div>';
  }
}
function drawBook() {
  const det = state.detail; const el = $('#book');
  if (!det || !det.book || !el) return;
  const { bids, asks } = det.book;
  const max = Math.max(1, ...bids.map((l) => l.s * l.p), ...asks.map((l) => l.s * l.p));
  const side = (ls, cls, name) => `<div class="${cls}"><h4><span>${name}</span><span>Shares</span></h4>${ls.length ? ls.map((l) => `<div class="lv"><i style="width:${Math.max(3, Math.round((l.s * l.p / max) * 100))}%"></i><b>${cents(l.p)}</b><span>${Math.round(l.s).toLocaleString()}</span></div>`).join('') : '<div class="booknote">Empty</div>'}</div>`;
  const spread = bids[0] && asks[0] ? asks[0].p - bids[0].p : null;
  el.innerHTML = `<div class="book">${side(bids, 'bids', 'Bids')}${side(asks, 'asks', 'Asks')}</div><div class="booknote">${spread != null ? `Spread ${cents(spread)} · ` : ''}live from Polymarket’s order book</div>`;
}

// ---------- keyboard ----------
document.addEventListener('keydown', (ev) => {
  const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName || '');
  if (ev.key === '/' && !typing) { ev.preventDefault(); qEl.focus(); qEl.select(); return; }
  if (ev.key === 'Escape') {
    if (pop.classList.contains('show')) { closePop(); return; }
    if (state.open) { closeDrawer(); return; }
    if (typing && qEl.value) { qEl.value = ''; qEl.dispatchEvent(new Event('input')); return; }
    if (typing) qEl.blur();
    return;
  }
  if (!typing && state.open && (ev.key === 'c' || ev.key === 'C') && !ev.metaKey && !ev.ctrlKey && !ev.altKey) { ev.preventDefault(); copyLink(); return; }
  if (typing || !view || !view.rows.length) return;
  if (['ArrowDown', 'ArrowUp', 'j', 'k'].includes(ev.key) && state.open) {
    ev.preventDefault();
    const ids = view.rows.slice(0, state.shown).map((r) => r.e.id);
    const i = ids.indexOf(state.open);
    const next = ids[Math.max(0, Math.min(ids.length - 1, i + (ev.key === 'ArrowDown' || ev.key === 'j' ? 1 : -1)))];
    if (next && next !== state.open) {
      openEvent(next);
      listEl.querySelector(`.row[data-id="${CSS.escape(next)}"]`)?.scrollIntoView({ block: 'nearest' });
    }
  }
});

// ---------- start ----------
render();
load();
const deep = new URL(location.href).searchParams.get('m');
if (deep) openEvent(null, deep);
if ('serviceWorker' in navigator) { /* no offline mode: the data is live */ }
