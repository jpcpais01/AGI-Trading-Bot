// node market-browser/test.mjs: the rules in core.mjs, offline (no network).
import assert from 'node:assert/strict';
import { namedDates, ruleHint, decide, buildEvents } from './core.mjs';

const H = 3600e3;
const DAY = 24 * H;
const now = Date.UTC(2026, 11, 11, 16);
const eod = (y, m, d) => Date.UTC(y, m - 1, d, 23, 59, 59);
let n = 0;
const eq = (a, b, msg) => { assert.deepEqual(a, b, msg); n++; };

// the dates a question names
eq(namedDates('Will X happen by 2027?', now), [eod(2026, 12, 31)], '"by 2027" is the end of 2026');
eq(namedDates('Will X happen before 2028?', now), [eod(2027, 12, 31)], '"before 2028" is the end of 2027');
eq(namedDates('Will X happen in 2027?', now), [eod(2027, 12, 31)], '"in 2027" is the end of 2027');
eq(namedDates('Government shutdown by December 12?', now), [eod(2026, 12, 12)], 'a day with no year is the nearest one');
eq(namedDates('Will Y resign before March?', now), [eod(2027, 2, 28)], '"before March" ends with February');

// a date the rules name
eq(ruleHint('The ceremony is scheduled for December 12, 2026. More text.', eod(2026, 12, 27), now)?.at, eod(2026, 12, 12), 'scheduled date');
eq(ruleHint('The FOMC meeting is scheduled for January 26-27, 2027.', Date.UTC(2027, 1, 10), now)?.at, eod(2027, 1, 27), 'a range counts to its last day');
eq(ruleHint('Nominations are expected on January 21, followed by the ceremony on March 14.', Date.UTC(2027, 3, 1), now), null, 'two dates in one sentence: none');
eq(ruleHint('The vote is scheduled for December 30, 2026.', Date.UTC(2026, 11, 31, 12), now), null, 'no hint when the end date is honest');

// when a market is decided
const game = { lane: 'sports', gh: 2, start: null, live: false, ended: false };
let d = decide({ q: 'A vs. B', gs: now + 5 * H, end: now + 8 * DAY }, game, now);
eq([d.kind, d.at, d.start], ['game', now + 7 * H, now + 5 * H], 'a game: its start plus its usual length, not the end date');
d = decide({ q: 'A vs. B', gs: now - H, end: now + 6 * DAY }, game, now);
eq([d.kind, d.at], ['live', now + H], 'a game being played');
d = decide({ q: 'A vs. B', gs: now - H, end: now + 6 * DAY }, { ...game, live: true }, now);
eq([d.kind, d.at], ['live', now + H], 'a live game ends at its start plus its length');
d = decide({ q: 'A vs. B', gs: now - 5 * H, end: now + 6 * DAY }, game, now);
eq(d.kind, 'pending', 'a game past its usual length waits for the result');
d = decide({ q: 'A vs. B', gs: now - 5 * H, end: now + 6 * DAY, uma: 'proposed' }, game, now);
eq(d.kind, 'proposed', 'a result in its challenge window');
const pol = { lane: 'politics' };
d = decide({ q: 'Will X leave OPEC in 2026?', end: Date.UTC(2026, 11, 31, 12), named: [eod(2026, 12, 31)] }, pol, now);
eq([d.kind, d.allDay], ['deadline', false], '"in 2026" is a deadline; the market\'s own clock wins when sooner');
d = decide({ q: 'How many US births in 2026?', end: Date.UTC(2027, 0, 20), named: [eod(2026, 12, 31)] }, pol, now);
eq([d.kind, d.at, d.allDay], ['dated', eod(2026, 12, 31), true], 'a measure is taken on the day');
d = decide({ q: 'Heisman winner?', end: eod(2026, 12, 27), hint: { at: eod(2026, 12, 12), text: 'scheduled for December 12' } }, pol, now);
eq([d.kind, d.at, d.allDay], ['scheduled', eod(2026, 12, 12), true], 'the rules\' date beats a later end date');
d = decide({ q: 'Who wins the 2028 election?', end: Date.UTC(2028, 10, 8) }, pol, now);
eq([d.kind, d.at], ['ends', Date.UTC(2028, 10, 8)], 'otherwise the end date');
d = decide({ q: 'Will X happen by June 30?', end: Date.UTC(2027, 11, 31), named: [eod(2027, 6, 30)] }, pol, now);
eq(d.at, eod(2027, 6, 30), 'the question\'s own date when the end date is a far placeholder');

// noise flags and side bets
const mk = (id, q, ev, extra = {}) => ({ id, question: q, outcomes: '["Yes","No"]', outcomePrices: '["0.5","0.5"]', active: true, events: [ev], ...extra });
const evs = buildEvents([
  mk(1, 'Highest temperature in NYC on December 12?', { id: 'w', title: 'NYC temperature', tags: [{ slug: 'weather' }] }),
  mk(2, 'Will Bitcoin be above $150,000 on December 31?', { id: 'c', title: 'Bitcoin above', tags: [{ slug: 'crypto' }] }),
  mk(3, 'Will Elon Musk post 400+ tweets this week?', { id: 't', title: 'Elon tweets', tags: [{ slug: 'tech' }] }),
  mk(4, 'O/U 2.5', { id: 'p', title: 'A vs. B - More Markets', tags: [{ slug: 'soccer' }] }, { sportsMarketType: 'totals' }),
  mk(5, 'A vs. B', { id: 'g', title: 'A vs. B', tags: [{ slug: 'soccer' }] }, { sportsMarketType: 'moneyline', gameStartTime: '2026-12-12 20:00:00+00' }),
  mk(6, 'Spread -1.5', { id: 'g', title: 'A vs. B', tags: [{ slug: 'soccer' }] }, { sportsMarketType: 'spreads' }),
  mk(7, 'O/U 2.5', { id: 'g', title: 'A vs. B', tags: [{ slug: 'soccer' }] }, { sportsMarketType: 'totals' }),
  mk(8, 'Will the Fed cut rates in January?', { id: 'f', title: 'Fed decision', tags: [{ slug: 'economy' }] }),
], now);
const by = Object.fromEntries(evs.map((e) => [e.id, e]));
eq(by.w.noise, ['weather'], 'weather');
eq(by.c.noise, ['prices'], 'a crypto price tick');
eq(by.t.noise, ['counts'], 'a tweet count');
eq(by.p.noise, ['props'], 'a game\'s side bets');
eq([by.g.noise, by.g.topic, by.g.gh], [[], 'sports', 2], 'the game itself is not a side bet');
eq([by.f.noise, by.f.topic], [[], 'finance'], 'a plain market');

console.log(`ok: ${n} checks`);
