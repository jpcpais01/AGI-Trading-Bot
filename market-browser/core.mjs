// Shared by the Vercel function (api/feed.mjs, which builds the feed) and the page (app.mjs, which reads it).
// It turns Gamma's heavy market objects into small records, files each market under a topic, flags the noise
// (weather, post counts, price ticks, mentions, odds-followers) and works out when the outcome is really decided.
// The topic, weather and post-count rules are ported from poly/scan.py and poly/config.py.

export const GAMMA = 'https://gamma-api.polymarket.com';
export const DATA = 'https://data-api.polymarket.com';
export const CLOB = 'https://clob.polymarket.com';

const H = 3600e3;
const DAY = 24 * H;

const num = (v) => {
  const n = typeof v === 'number' ? v : parseFloat(v);
  return Number.isFinite(n) ? n : null;
};
const list = (v) => {
  if (Array.isArray(v)) return v;
  if (typeof v === 'string' && v.trim().startsWith('[')) {
    try { return JSON.parse(v); } catch { return []; }
  }
  return [];
};
export const time = (s) => {
  if (!s) return null;
  let v = String(s).trim();
  if (!v.includes('T')) v = v.replace(' ', 'T');
  v = v.replace(/([+-]\d\d)$/, '$1:00');
  const t = Date.parse(v);
  return Number.isFinite(t) ? t : null;
};

// ---------- topics (poly/scan.py lane) ----------
const ESPORTS = /esport|counter-strike|\bcs2\b|\bcsgo\b|cs-go|league-of-legends|\blol\b|dota|valorant|\blck\b|\blec\b|\blpl\b|\bhltv\b|\bblast\b|\biem\b|\bpgl\b/;
const FEE_LANES = [['crypto', 'crypto'], ['sports', 'sports'], ['weather', 'science'], ['mentions', 'mentions'],
  ['economics', 'finance'], ['finance', 'finance'], ['culture', 'culture'], ['tech', 'tech'],
  ['politics', 'politics'], ['general', 'other']];
const TAG_LANES = [
  ['world', /geopolitic|ukraine|russia|israel|gaza|\biran\b|china|taiwan|middle-east|\bwar\b|ceasefire|\bnato\b|venezuela|north-korea|syria|military/],
  ['crypto', /crypto|bitcoin|ethereum|\bbtc\b|\beth\b|solana|\bxrp\b|memecoin|airdrop/],
  ['sports', /sport|\bnba\b|\bnfl\b|\bnhl\b|\bmlb\b|soccer|football|tennis|\bufc\b|golf|\bf1\b|formula-1|cricket|boxing|olympic|world-cup|fifa|uefa|premier-league|champions-league|super-bowl|\bmma\b/],
  ['finance', /econom|\bfed\b|inflation|\bcpi\b|interest-rate|stocks?|finance|business|earnings|\bipo\b|\bgdp\b|recession|tariff/],
  ['politics', /politic|election|congress|senate|trump|president|parliament|government|supreme-court|\bus-/],
  ['science', /weather|pandemic|epidemic|measles|disease|outbreak|vaccin|virus|h5n1|covid|mpox|ebola/],
  ['mentions', /mention/],
  ['tech', /\btech|\bai\b|artificial-intelligence|openai|science|\bspace\b|spacex|apple|google|nvidia|\bmeta\b/],
  ['culture', /culture|music|movie|film|oscar|grammy|award|\btv\b|television|celebrit|box-office|spotify|youtube|tiktok|billboard|entertainment/],
];

// ---------- noise (poly/config.py WEATHER, COUNTS_SKIP, ODDS_SKIP) ----------
const WEATHER = /temperature|[°º]\s*[cf]\b|\bweather\b|hurricanes?\b|(?<!eurofighter )typhoons?\b(?![- ](?:jets?|fighters?))|cyclones?\b|tornado(?:es|s)?\b(?![- ]cash)|(?:tropical|named|winter|ice)[- ]storms?\b|storm[- ]surge|blizzards?\b|(?<!jon )\bsnow(?:fall|storms?|s|y|ing)?\b(?![- ](?:white|patrol))|\brain(?:fall|s|y|ing)?\b|precipitation|heat[- ]?waves?\b|cold[- ]?(?:snaps?|waves?)\b|hottest(?![- ]100)|warmest|coldest|\bel[- ]ni[nñ]o\b|\bla[- ]ni[nñ]a\b|sea[- ]ice|white[- ]christmas|monsoons?\b|wind[- ]?(?:speeds?|chill|gusts?)\b|humidity/i;
const WEATHER_SOURCES = /weather\.(?:gov|com)|wunderground|noaa\.gov|metoffice|meteo(?!r)|jma\.go\.jp|bom\.gov\.au|weather\.gc\.ca|hko\.gov\.hk|knmi\.nl|dwd\.de|aemet\.es|smhi\.se|met\.no|imd\.gov\.in/i;
const WEATHER_GENERIC = new Set(['weather', 'weather-&-science', 'weather-science', 'climate-&-science', 'climate-science', 'science']);
const WEATHER_CATEGORY = new Set(['weather', 'weather-&-science', 'weather-science']);
const HEALTH = /pandemic|epidemic|measles|virus|disease|outbreak|vaccin|\bflu\b|h5n1|covid|mpox|monkeypox|ebola|polio|cholera|dengue/i;
const COUNTS = /\b(?:tweets?|truth social posts?|x posts?)\b|\bpost\s+[<>]?\s*\d|searched (?:person|people|term)|google (?:year in search|trends)/i;
const ODDS = /\bodds\b.{0,40}\b(?:dip|drop|fall|rise|hit|reach|climb|above|below)|\bodds (?:value|of happening)\b|predictionmarketodds|\b(?:polymarket|kalshi)(?:'s)? (?:odds|price|midpoint|probability)/i;
const TICK_TAGS = new Set(['up-or-down', '5m', '15m', '1h', '4h', 'hit-price', 'multi-strikes', 'crypto-prices',
  'finance-updown', 'pyth-finance', 'gpu-prices', 'fdv']);
const PROP_TITLE = /\s[-\u2013]\s(?:more markets|exact score|halftime result|player props?|props|first half|1st half|corners|cards|total goals|both teams to score|team totals)\s*$/i;
const PRICE_Q = /\bup or down\b|\b(?:above|below|between)\s+\$|\b(?:reach|dip to|hit)\s+(?:\((?:high|low)\)\s+)?\$|\bprice of\b|\bgreen days\b|\bclose (?:above|below|at)\b|\ball[- ]time high\b|\bfdv\b|\bmarket cap\b|\brental price\b/i;

export const NOISE = {
  weather: 'Weather',
  counts: 'Tweet & post counts',
  prices: 'Crypto & stock price ticks',
  mentions: 'Mention markets',
  odds: 'Bets on other odds',
  props: 'Game side bets',
};

export const TOPICS = {
  politics: 'Politics', world: 'World', sports: 'Sports', finance: 'Finance', tech: 'Tech', culture: 'Culture',
  crypto: 'Crypto', esports: 'Esports', science: 'Science', other: 'Other',
};

function tagsOf(m) {
  const out = [];
  for (const t of m.tags || []) if (t && typeof t === 'object') out.push(t.slug, t.label);
  for (const e of m.events || []) {
    for (const t of e.tags || []) if (t && typeof t === 'object') out.push(t.slug, t.label);
    if (e.seriesSlug) out.push(e.seriesSlug);
  }
  return out.filter(Boolean).map((t) => String(t).toLowerCase().replace(/ /g, '-'));
}

function isWeather(m, tg, ev) {
  const words = [m.question, m.groupItemTitle, m.slug, ev.title, ...tg.filter((t) => !WEATHER_GENERIC.has(t))]
    .map((x) => String(x || '')).join(' ');
  if (WEATHER.test(words) || WEATHER_SOURCES.test(String(m.resolutionSource || ''))) return true;
  const fee = String(m.feeType || '').toLowerCase();
  if (fee.startsWith('weather') || (!fee && tg.some((t) => WEATHER_CATEGORY.has(t)))) {
    return !HEALTH.test(`${words} ${tg.join(' ')}`);
  }
  return false;
}

function laneOf(m, tg, ev) {
  const text = tg.join(' ');
  if (ESPORTS.test(text)) return 'esports';
  const fee = String(m.feeType || '').toLowerCase();
  const base = (FEE_LANES.find(([p]) => fee.startsWith(p)) || [])[1]
    || (TAG_LANES.find(([, re]) => re.test(text)) || [])[0] || 'other';
  return base !== 'sports' && isWeather(m, tg, ev) ? 'weather' : base;
}

function noiseOf(m, tg, lane, ev) {
  const q = String(m.question || '');
  const out = [];
  if (lane === 'weather') out.push('weather');
  if (COUNTS.test(q) || tg.includes('tweets-markets')) out.push('counts');
  const fee = String(m.feeType || '').toLowerCase();
  if (fee.startsWith('crypto_btc_5m') || fee.startsWith('finance_prices') || tg.some((t) => TICK_TAGS.has(t))
      || ((lane === 'crypto' || lane === 'finance') && PRICE_Q.test(`${q} ${ev.title || ''}`))) out.push('prices');
  if (lane === 'mentions' || tg.includes('mentions')) out.push('mentions');
  if (ODDS.test(`${q} ${m.description || ''}`)) out.push('odds');
  return out;
}

export function topicOf(lane) {
  if (lane === 'weather') return 'science';
  if (lane === 'mentions') return 'other';
  return TOPICS[lane] ? lane : 'other';
}

// ---------- dates (poly/scan.py named_dates and due) ----------
const MONTH = '(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\\b\\.?';
const MONTHS = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'];
const MONTH_DAY = new RegExp(`\\b${MONTH}\\s+(\\d{1,2})(?:st|nd|rd|th)?\\b(?:,?\\s+(20\\d\\d)\\b)?`, 'gi');
const DAY_MONTH = new RegExp(`\\b(\\d{1,2})(?:st|nd|rd|th)?\\s+(?:of\\s+)?${MONTH}(?:,?\\s+(20\\d\\d)\\b)?`, 'gi');
const IN_MONTH = new RegExp(`\\b(in|by|before|until|through|end of)\\s+(?:the\\s+end\\s+of\\s+)?${MONTH}(?:,?\\s+(20\\d\\d)\\b)?`, 'gi');
const IN_YEAR = /\b(in|by|before|until|through|end of)\s+(?:the\s+end\s+of\s+)?(20\d\d)\b/gi;
const monthOf = (w) => MONTHS.indexOf(w.slice(0, 3).toLowerCase()) + 1;

function endOf(y, mo, d) {
  if (!(mo >= 1 && mo <= 12 && y >= 1970 && y <= 2200)) return null;
  const last = new Date(Date.UTC(y, mo, 0)).getUTCDate();
  if (d != null && !(d >= 1 && d <= last)) return null;
  return Date.UTC(y, mo - 1, d || last, 23, 59, 59);
}
function dated(mo, y, d, now) {
  if (y) return endOf(+y, mo, d);
  const yr = new Date(now).getUTCFullYear();
  const opts = [yr - 1, yr, yr + 1].map((yy) => endOf(yy, mo, d)).filter((t) => t != null);
  return opts.length ? opts.reduce((a, b) => (Math.abs(b - now) < Math.abs(a - now) ? b : a)) : null;
}

// The dates a question names, each as the last second (UTC) of that day, month or year.
export function namedDates(text, now) {
  text = String(text || '');
  let days = [];
  for (const mt of text.matchAll(MONTH_DAY)) days.push(dated(monthOf(mt[1]), mt[3], +mt[2], now));
  for (const mt of text.matchAll(DAY_MONTH)) days.push(dated(monthOf(mt[2]), mt[3], +mt[1], now));
  days = days.filter((t) => t != null);
  if (days.length) return days;
  let months = [];
  for (const mt of text.matchAll(IN_MONTH)) {
    let mo = monthOf(mt[2]); let y = mt[3];
    if (mt[1].toLowerCase() === 'before') {
      if (mo > 1) mo -= 1; else { mo = 12; y = y ? String(+y - 1) : null; }
    }
    months.push(dated(mo, y, null, now));
  }
  months = months.filter((t) => t != null);
  if (months.length) return months;
  // "by 2027" and "before 2027" mean before 2027 begins (Polymarket ends those on Dec 31); "in" and "end of" mean
  // the year itself (poly/scan.py reads "by" as the year's end, which marks honest ends as placeholders)
  return [...text.matchAll(IN_YEAR)]
    .map((mt) => endOf(+mt[2] - (/^(?:before|by|until)$/i.test(mt[1]) ? 1 : 0), 12, null)).filter((t) => t != null);
}

// A date the rules give for the deciding moment: "scheduled for December 16", "scheduled for January 26-27, 2027"
// (the last day of a range), "expected to be released on January 29". A sentence that names another date beside it
// ("nominations on January 21, followed by the ceremony on March 14") is ambiguous and gives none.
const HINT = new RegExp(`\\b(?:scheduled|expected|set|slated|planned|due)\\s+(?:to\\s+(?:take place|be held|be announced|be released|be published|occur|air|premiere|begin|start|conclude|end|launch)\\s+)?(?:for|on|to)?\\s*(?:the\\s+)?(?:(?:mon|tues|wednes|thurs|fri|satur|sun)day,?\\s+)?${MONTH}\\s+(\\d{1,2})(?:st|nd|rd|th)?(?:\\s*(?:-|\u2013|\u2014|to|and|&)\\s*(\\d{1,2})(?:st|nd|rd|th)?)?\\b(?:,?\\s+(20\\d\\d))?`, 'gi');
export function ruleHint(desc, end, now) {
  const text = String(desc || '');
  let best = null;
  for (const mt of text.matchAll(HINT)) {
    const t = dated(monthOf(mt[1]), mt[4], +(mt[3] || mt[2]), now);
    if (t == null || t <= now || (end && t > end - DAY)) continue;
    const from = Math.max(text.lastIndexOf('.', mt.index) + 1, text.lastIndexOf('\n', mt.index) + 1);
    const stop = text.slice(mt.index).search(/\.(?:\s|$)|\n/);
    const sentence = text.slice(from, stop < 0 ? text.length : mt.index + stop);
    const others = [...sentence.matchAll(MONTH_DAY), ...sentence.matchAll(DAY_MONTH)]
      .map((x) => x[0].replace(/\D+$/, '')).filter((x, i, a) => a.indexOf(x) === i);
    if (others.length > 1) continue;
    if (!best || t < best.at) best = { at: t, text: mt[0].replace(/\s+/g, ' ').trim() };
  }
  return best;
}

// Hours a game or match takes from its start, by sport.
function gameHours(tg, title) {
  const t = tg.join(' ');
  if (ESPORTS.test(t)) {
    const bo = /\bbo(\d)\b/i.exec(title || '');
    return bo ? ({ 1: 1.1, 2: 2, 3: 2.6, 5: 4.2, 7: 5.5 }[bo[1]] || 2.6) : 2.6;
  }
  const rules = [[/table-tennis|setka/, 1], [/soccer|football-club|epl|la-liga|bundesliga|serie-a|ligue-1|ucl|uel|mls/, 2],
    [/\bnfl\b|cfb|ncaaf|american-football/, 3.4], [/basketball|\bnba\b|ncaab|wnba|euroleague|cbb|cwbb/, 2.4],
    [/\bmlb\b|baseball|kbo|npb/, 3.1], [/\bnhl\b|hockey|\bkhl\b/, 2.6], [/tennis|\batp\b|\bwta\b|\butr\b/, 2.4],
    [/cricket|\bipl\b|\bt20\b/, 4], [/\bufc\b|\bmma\b/, 4.5], [/boxing/, 3], [/\bf1\b|formula|motogp|nascar|indycar/, 2.2],
    [/rugby/, 2], [/darts|snooker/, 3]];
  for (const [re, h] of rules) if (re.test(t)) return h;
  return 3;
}

// ---------- compact records (server side) ----------
function price(m) {
  const ps = list(m.outcomePrices).map(num);
  return ps.length ? ps[0] : null;
}

export function compactMarket(m, now) {
  const ev = (m.events && m.events[0]) || {};
  const tg = tagsOf(m);
  const lane = laneOf(m, tg, ev);
  const end = time(m.endDate) || time(ev.endDate);
  const uma = list(m.umaResolutionStatuses);
  const hint = ruleHint(m.description, end, now);
  const named = namedDates(m.question, now).filter((t) => t > now - 2 * DAY);
  const r = {
    id: String(m.id), slug: m.slug || '', q: m.question || '', t: m.groupItemTitle || '',
    out: list(m.outcomes).map(String), p: price(m),
    bid: num(m.bestBid), ask: num(m.bestAsk), d1: num(m.oneDayPriceChange),
    v24: num(m.volume24hr) || 0, vol: num(m.volumeNum ?? m.volume) || 0, liq: num(m.liquidityNum ?? m.liquidity) || 0,
    end, gs: time(m.gameStartTime) || null, smt: m.sportsMarketType || null,
    lane, noise: noiseOf(m, tg, lane, ev),
  };
  if (uma.length) r.uma = uma.includes('disputed') && uma[uma.length - 1] === 'disputed' ? 'disputed' : 'proposed';
  if (hint) r.hint = hint;
  if (named.length) r.named = named;
  if (m.image && m.image !== ev.image) r.img = m.image;
  return { r, ev, tg };
}

// Gamma market objects (each carrying its event) -> events with their compact markets, busiest first.
export function buildEvents(markets, now) {
  const byId = new Map();
  const seen = new Set();
  for (const raw of markets) {
    if (!raw || raw.closed || raw.active === false || raw.archived || seen.has(raw.id)) continue;
    seen.add(raw.id);
    const { r, ev, tg } = compactMarket(raw, now);
    const id = String(ev.id || `m${r.id}`);
    let e = byId.get(id);
    if (!e) {
      e = {
        id, slug: ev.slug || raw.slug || '', title: ev.title || raw.question || '',
        img: ev.image || ev.icon || raw.image || '',
        v24: num(ev.volume24hr) || 0, vol: num(ev.volume) || 0, liq: num(ev.liquidity) || 0,
        start: time(ev.startTime) || null, end: time(ev.endDate) || null,
        created: time(ev.creationDate || ev.createdAt), live: !!ev.live, ended: !!ev.ended,
        neg: !!(ev.negRisk || ev.enableNegRisk), markets: [], _tg: new Set(),
      };
      if (ev.score) e.score = String(ev.score);
      if (ev.period) e.period = String(ev.period);
      byId.set(id, e);
    }
    tg.forEach((t) => e._tg.add(t));
    e.markets.push(r);
  }
  const out = [];
  for (const e of byId.values()) {
    const tg = [...e._tg];
    delete e._tg;
    const ms = e.markets;
    // the event's topic and noise: what most of its markets are
    const lanes = {};
    for (const m of ms) lanes[m.lane] = (lanes[m.lane] || 0) + m.vol + 1;
    e.lane = Object.entries(lanes).sort((a, b) => b[1] - a[1])[0][0];
    e.topic = topicOf(e.lane);
    e.noise = Object.keys(NOISE).filter((k) => ms.filter((m) => m.noise.includes(k)).length * 2 > ms.length);
    // a game's side bets (spreads, totals, exact scores, props) live in their own events; the game itself (its
    // moneyline) never counts as one
    if (!ms.some((m) => m.smt === 'moneyline')
        && (PROP_TITLE.test(e.title) || ms.filter((m) => m.smt && m.smt !== 'child_moneyline').length * 2 > ms.length)) {
      e.noise.push('props');
    }
    if (ms.some((m) => m.gs) || e.lane === 'sports' || e.lane === 'esports') e.gh = gameHours(tg, e.title);
    if (!e.vol) e.vol = ms.reduce((s, m) => s + m.vol, 0);
    if (!e.v24) e.v24 = ms.reduce((s, m) => s + m.v24, 0);
    ms.sort((a, b) => b.vol - a.vol);
    out.push(e);
  }
  return out.sort((a, b) => b.v24 - a.v24);
}

// Gamma event objects (from /events/{id} or /public-search, markets nested inside) -> the same records.
export function eventsFromGamma(events, now) {
  const markets = [];
  for (const ev of events || []) {
    if (!ev || ev.closed) continue;
    const shell = { ...ev, markets: undefined };
    for (const m of ev.markets || []) markets.push({ ...m, events: [shell] });
  }
  return buildEvents(markets, now);
}

// ---------- when is it decided (shared: the page runs it with the current time) ----------
// Returns {at, kind, note}. Kinds: live, pending (ended, result not in), proposed/disputed (result being
// confirmed), game (a scheduled game: start + its usual length), scheduled (a date the rules name),
// deadline ("by <date>": No waits for the deadline, Yes can come sooner), dated (the question names the
// day), ends (only the market's end date).
// "Will X happen by/before/in <date>?": Yes can come any day, No waits for the date. "How many ... in 2026?" and
// "Highest grossing movie in 2026?" are measured on the date instead.
const DEADLINE_Q = new RegExp(`\\b(?:by|before)\\b|\\bwill\\b.*\\bin\\s+(?:20\\d\\d|${MONTH})`, 'i');
const MEASURE_Q = /^(?:how (?:many|much)|what will\b.*\b(?:be|close|end)|highest|lowest|largest|top)\b/i;
export function decide(m, e, now) {
  const gh = (e.gh || 3) * H;
  const start = m.gs || ((e.lane === 'sports' || e.lane === 'esports') ? e.start : null);
  if (e.live && !e.ended) return { at: start && e.gh ? Math.max(now, start + gh) : now, kind: 'live', start };
  if (start && e.gh) {
    if (start <= now && now < start + gh && !e.ended) return { at: start + gh, kind: 'live', start };
    if (start > now) return { at: start + gh, kind: 'game', start };
    if (!m.end || m.end > now) return { at: start + gh, kind: m.uma || 'pending', start };
  }
  if (e.ended) return { at: now, kind: m.uma || 'pending' };
  if (m.end && m.end <= now) return { at: m.end, kind: m.uma || 'pending' };
  let due = m.end;
  const ahead = (m.named || []).filter((t) => t > now);
  if (due && ahead.length) {
    const n = Math.max(...ahead);
    due = n > due + 30 * DAY ? n : Math.min(due, n);
  } else if (!due && ahead.length) due = Math.max(...ahead);
  // allDay: the date came from the words (a day, month or year, no time of day), not from the market's clock
  if (m.hint && m.hint.at > now && (!due || m.hint.at < due - DAY)) {
    return { at: m.hint.at, kind: 'scheduled', note: m.hint.text, end: m.end, allDay: true };
  }
  if (!due) return { at: null, kind: 'ends' };
  const allDay = due !== m.end;
  if (ahead.length && DEADLINE_Q.test(m.q) && !MEASURE_Q.test(m.q)) return { at: due, kind: 'deadline', end: m.end, allDay };
  if (ahead.length) return { at: due, kind: 'dated', end: m.end, allDay };
  return { at: due, kind: 'ends', end: m.end };
}

// ---------- the feed (server side) ----------
// Which slices of Gamma the feed reads: the busiest today, the biggest ever, the biggest due within a month
// (or just past due, awaiting a result), the newest with some money in them, and the busiest game winners (so a
// game whose side bets made the cut also shows who wins). About 4,500 markets.
export function feedQueries(now) {
  const iso = (t) => new Date(t).toISOString();
  const base = 'version=v1&version=v2&active=true&closed=false&archived=false&limit=100&include_tag=true';
  const qs = [];
  const add = (q, pages) => { for (let i = 0; i < pages; i++) qs.push(`/markets?${base}&${q}&offset=${i * 100}`); };
  add('order=volume24hr&ascending=false', 20);
  add('order=volumeNum&ascending=false', 10);
  add(`order=volumeNum&ascending=false&end_date_min=${iso(now - 14 * DAY)}&end_date_max=${iso(now + 31 * DAY)}`, 10);
  add('order=createdAt&ascending=false&volume_num_min=5000', 5);
  add('order=volume24hr&ascending=false&sports_market_types=moneyline', 6);
  return qs;
}

export async function buildFeed(fetchJson, now = Date.now(), base = GAMMA) {
  const qs = feedQueries(now);
  const pages = new Array(qs.length);
  let next = 0; let failed = 0;
  async function worker() {
    while (next < qs.length) {
      const i = next++;
      try { pages[i] = await fetchJson(base + qs[i]); } catch { pages[i] = []; failed++; }
    }
  }
  await Promise.all(Array.from({ length: 12 }, worker));
  if (failed === qs.length) throw new Error('Polymarket did not answer');
  const markets = pages.flat().filter(Boolean);
  const events = buildEvents(markets, now);
  return { at: now, n: events.reduce((s, e) => s + e.markets.length, 0), failed, events };
}
