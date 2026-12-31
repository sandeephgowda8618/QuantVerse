import { describe, expect, it } from 'vitest';
import { events, type Step } from './api';
import examples from './examples.gen';
import { amount, close, compact, day, explain, ny, rank, signed, stamp, story, tidy, whole } from './format';

const step = (agent: string, action: string, detail: string, more: Partial<Step> = {}): Step => ({ agent, action, detail, model: null, seconds: 0, tokens: 0, ...more });

describe('dates', () => {
  it('writes days without shifting them across time zones', () => { expect(day('2023-05-25')).toBe('25 May 2023'); expect(day('2024-01-01', false)).toBe('1 Jan'); });
  it('turns UTC into New York time in summer and winter', () => { expect(stamp('2023-05-24T20:22:18Z')).toBe('24 May 2023, 16:22 New York'); expect(ny('2023-01-01T02:30:00Z')).toEqual({ date: '2022-12-31', time: '21:30' }); expect(ny('2023-01-01T05:05:00Z').time).toBe('0:05'); });
  it('knows short trading days', () => { expect(close('2025-04-04T16:00:00-04:00')).toBe('4 pm'); expect(close('2024-11-29T13:00:00-05:00')).toBe('1 pm'); });
});

describe('numbers', () => {
  it('uses real minus signs and short sizes', () => { expect(signed(-2.93)).toBe('−2.93'); expect(signed(0)).toBe('0.00'); expect(compact(315757984)).toBe('316m'); expect(compact(5903000)).toBe('5.9m'); expect(compact(1.25e9)).toBe('1.3bn'); });
  it('only says highest when nothing was higher', () => { expect(rank(100, 'three years')).toBe('Highest in three years'); expect(rank(99.7, 'three years')).toBe('Top 1%'); expect(rank(11.9, 'x')).toBe('12th percentile'); expect(rank(12.6, 'x')).toBe('13th percentile'); expect(rank(92.2, 'x')).toBe('92nd percentile'); expect(rank(0.2, 'x')).toBe('1st percentile'); });
  it('repeats the percentage the API printed', () => { expect(whole('AAPL has a 31% chance of a large gap', 31.5)).toBe('31'); expect(whole('SPY risk is high (92 out of 100).', 92.1)).toBe('92'); expect(whole(undefined, 7)).toBe('7'); });
  it('keeps units', () => { expect(amount(0.03, '%')).toBe('0.03%'); expect(amount(1.4582, 'x')).toBe('1.5×'); expect(amount(14.9092, 'points')).toBe('14.9 points'); });
  it('tidies API sentences without touching ranges or tickers', () => { expect(tidy('due on 02 Aug, between -0.61% and +0.64%')).toBe('due on 2 Aug, between −0.61% and +0.64%'); expect(tidy('NVIDIA filed an 8-K')).toBe('NVIDIA filed an 8-K'); expect(tidy('30-day')).toBe('30-day'); });
});

describe('trace', () => {
  it('describes the default path', () => {
    expect(explain(step('planner', 'rule', 'moves: NVDA on 2023-05-25'))).toEqual([{ who: 'Plan', what: 'Chose price moves for NVDA, 25 May 2023' }]);
    expect(explain(step('moves', 'lookup', 'explain_move(day=2023-05-25, ticker=NVDA): 3 facts'))[0].what).toBe('Found 3 facts');
    expect(explain(step('code', 'collect', '5 facts from 1 sources'))[0].what).toBe('Gathered 5 facts from 1 source');
    expect(explain(step('lead', 'assign', 'moves: AMD on 2023-05-25', { model: 'llama3.1' }))[0].what).toBe('Asked for price moves for AMD, 25 May 2023 with llama3.1');
  });
  it('groups a plan by day and joins lookups that ran together', () => {
    expect(explain(step('planner', 'rule', 'moves: KO on 2016-12-30; moves: SPY on 2016-12-30; risk: KO on 2016-12-30'))[0].what).toBe('Chose price moves and risk for KO and SPY, 30 Dec 2016');
    expect(story([step('moves', 'lookup', 'a(x): 3 facts'), step('moves', 'lookup', 'a(y): 2 facts'), step('risk', 'lookup', 'b(x): 2 facts'), step('moves', 'lookup', 'a(z): No prices.')]).map((l) => l.what)).toEqual(['Found 5 facts in 2 lookups', 'Found 2 facts', 'No prices.']);
  });
  it('splits a draft into writing and checking', () => { expect(explain(step('writer', 'draft', '1 sentences kept, 1 rejected: "x" is wrong', { model: 'llama3.1', seconds: 4.52 }))).toEqual([{ who: 'Writer', what: 'Wrote 2 sentences in 4.5 seconds with llama3.1' }, { who: 'Fact check', what: 'Kept 1, rejected 1' }]); });
  it('says why a lookup or a model was skipped', () => { expect(explain(step('options', 'lookup', 'options_day(day=2023-05-25, ticker=NVDA): There is no NVDA options history yet.'))[0].what).toBe('There is no NVDA options history yet.'); expect(explain(step('writer', 'skip', 'Ollama is not running'))[0].what).toBe('Skipped: Ollama is not running'); });
});

it('reads server-sent events split at any byte', async () => {
  const bytes = new TextEncoder().encode('event: step\ndata: {"a":"é"}\n\nevent: answer\ndata: {"b":2}\n\n');
  for (const size of [1, 7, 500]) {
    const body = new ReadableStream<Uint8Array>({ start(c) { for (let i = 0; i < bytes.length; i += size) c.enqueue(bytes.slice(i, i + size)); c.close(); } });
    expect(await Array.fromAsync(events(body))).toEqual([{ event: 'step', data: { a: 'é' } }, { event: 'answer', data: { b: 2 } }]);
  }
});

it('has complete landing examples whose chart agrees with their answer', () => {
  expect(examples.tape).toHaveLength(18); expect(examples.demo).toHaveLength(3); expect(examples.sources).toHaveLength(5);
  const [a, b] = examples.demo[0].candles.slice(-2);
  expect(examples.demo[0].short).toContain(`${((b.close / a.close - 1) * 100).toFixed(2)}%`);
});
