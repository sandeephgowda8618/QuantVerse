// Rebuilds the landing page's examples from the running API, so none of its numbers are typed by hand.
// Needs the API and Ollama: npm run examples
import { writeFileSync } from 'node:fs';

const API = process.env.API_URL ?? 'http://127.0.0.1:8000';
// The API wants a signed-in user, so this makes one and deletes it, with its questions, at the end.
const password = crypto.randomUUID();
let cookie = '';
async function send(path, body) {
  const r = await fetch(`${API}/v1/${path}`, { headers: { cookie, ...(body && { 'content-type': 'application/json' }) }, ...(body && { method: 'POST', body: JSON.stringify(body) }) });
  if (!r.ok) throw new Error(`${path}: ${r.status} ${await r.text()}`);
  return r;
}
const read = async (path, body) => (await send(path, body)).json();
cookie = (await send('auth/signup', { email: `examples-${Date.now()}@example.com`, name: 'Examples', password })).headers.get('set-cookie').split(';')[0];
const leave = () => send('me/delete', { password });
process.on('uncaughtException', async (e) => { console.error(e.message); await leave().catch(() => {}); process.exit(1); });
const round = (v) => Number(v.toFixed(4));
const candles = (prices, n) => prices.slice(-n).map((p) => ({ date: p.date, open: round(p.open), high: round(p.high), low: round(p.low), close: round(p.close), volume: Math.round(p.volume / 1e5) / 10 }));
const moves = (t, day) => read(`moves/${t}?day=${day}`);

const RESULTS = '2023-05-25', FALL = '2025-04-04', JOBS = '2024-08-01';
const TAPE = ['NVDA', 'INTC', 'AMD', 'VZ', 'ADBE', 'AMZN', 'SPY', 'CVX', 'ORCL', 'AVGO', 'PFE', 'MSFT', 'JNJ', 'QQQ', 'NFLX', 'GOOGL', 'UNH', 'META'];

const tape = (await Promise.all(TAPE.map((t) => moves(t, RESULTS)))).map((m) => [m.ticker, m.parts.total]);
const [nvda, spy, before, options, gap, risk, brief, evaluations, cpi, tesla] = await Promise.all([moves('NVDA', RESULTS), moves('SPY', FALL), moves('SPY', JOBS),
  read(`options/SPY?day=${FALL}`), read(`gaps/SPY?day=${JOBS}`), read(`risk/SPY?day=${FALL}`), read(`brief?day=${RESULTS}`), read('evaluations'), moves('SPY', '2022-09-13'), moves('TSLA', '2024-10-24')]);
const led = await Promise.all(brief.picks.map((p) => moves(p.ticker, RESULTS)));

const demo = [];
for (const [tab, question, day, m] of [['Why it moved', 'Why did NVDA jump on 25 May 2023?', RESULTS, nvda], ['Options', 'How unusual was SPY options trading on 4 April 2025?', FALL, spy], ['Next open', 'How might SPY open tomorrow?', JOBS, before]]) {
  const { answer } = await read('ask', { question, day });
  if (!answer.answered || answer.mode !== 'ai') throw new Error(`No AI answer for: ${question}`);
  demo.push({ tab, question, day, ticker: m.ticker, short: answer.short, kept: answer.sentences.length, trace: answer.trace, candles: candles(m.prices, 32) });
}

const cause = (m, word) => m.evidence.find((e) => e.title.includes(word));
const sources = [cause(nvda, 'filed'), cause(spy, 'jobs'), cause(tesla, 'filed'), cause(cpi, 'inflation'), nvda.evidence.find((e) => e.kind === 'prices')].filter(Boolean).map(({ title, source, at }) => ({ title, source, at }));
const data = { tape, demo, sources, range: [gap.range_low, gap.range_high],
  led: led.map((m) => [m.ticker, m.parts.total]), nvda: candles(nvda.prices, 24), spy: candles(before.prices, 11),
  flow: options.history.slice(-7).map((h) => [h.call_volume, h.put_volume]), drivers: risk.drivers.map((d) => d.percentile).sort((a, b) => b - a),
  held: evaluations.gaps.range_held_pct, meant: evaluations.gaps.range_meant_to_hold_pct, directionGain: evaluations.gaps.direction.improvement_pct };
writeFileSync(new URL('../src/examples.gen.ts', import.meta.url), `// Written by scripts/examples.mjs from the API. Do not edit.\nimport type { Step } from './api';\nimport type { Candle } from './Candles';\n
export interface Demo { tab: string; question: string; day: string; ticker: string; short: string; kept: number; trace: Step[]; candles: Candle[] }
export interface Examples { tape: [string, number][]; demo: Demo[]; sources: { title: string; source: string; at: string }[]; range: [number, number]; led: [string, number][]; nvda: Candle[]; spy: Candle[]; flow: [number, number][]; drivers: number[]; held: number; meant: number; directionGain: number }
const examples: Examples = ${JSON.stringify(data)};\nexport default examples;\n`);
console.log(demo.map((d) => `${d.question}\n  ${d.short}\n  ${d.trace.map((s) => `${s.agent}/${s.action}: ${s.detail}`).join('\n  ')}`).join('\n'), '\n', sources, data.led, data.drivers, data.held);
await leave();
