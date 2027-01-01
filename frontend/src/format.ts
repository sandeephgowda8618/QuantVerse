import type { Step } from './api';

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

/** 2023-05-25 becomes 25 May 2023. */
export function day(iso: string, year = true): string {
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number);
  return `${d} ${MONTHS[m - 1]}${year ? ` ${y}` : ''}`;
}

const newYork = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });

/** The New York date and time of an instant. */
export function ny(at: string): { date: string; time: string } {
  const p = Object.fromEntries(newYork.formatToParts(new Date(at)).map((x) => [x.type, x.value]));
  return { date: `${p.year}-${p.month}-${p.day}`, time: `${Number(p.hour)}:${p.minute}` };
}
export const stamp = (at: string) => { const t = ny(at); return `${day(t.date)}, ${t.time} New York`; };

/** "4 pm", or "1 pm" on the short days before a holiday. */
export function close(at: string): string {
  const [h, m] = ny(at).time.split(':').map(Number);
  return `${h % 12 || 12}${m ? `:${String(m).padStart(2, '0')}` : ''} ${h < 12 ? 'am' : 'pm'}`;
}

export const num = (v: number, digits = 0) => v.toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits }).replace('-', '−');
export const signed = (v: number, digits = 2) => (v > 0 ? '+' : '') + num(v, digits);
export const compact = (v: number) => (Math.abs(v) >= 1e9 ? `${num(v / 1e9, 1)}bn` : Math.abs(v) >= 1e6 ? `${num(v / 1e6, Math.abs(v) < 1e7 ? 1 : 0)}m` : Math.abs(v) >= 1e4 ? `${num(v / 1e3)}k` : num(v));

/** The API writes "02 Aug" and "-0.61%". */
export const tidy = (text: string) => text.replace(/\b0(\d (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b)/g, '$1').replace(/(^|[\s(])-(?=\d)/g, '$1−');

/** Whole percentages come from the API's own sentence, so a rounding tie never shows two different numbers. */
export const whole = (text: string | undefined, fallback: number) => text?.match(/(\d+)(?:%| out of)/)?.[1] ?? num(fallback);

export function rank(percentile: number, period: string): string {
  if (percentile >= 100) return `Highest in ${period}`;
  if (percentile <= 0) return `Lowest in ${period}`;
  if (percentile >= 99.5) return 'Top 1%';
  const n = Math.max(1, Math.round(percentile)), last = n % 10, teen = n > 10 && n < 14;
  return `${n}${!teen && last === 1 ? 'st' : !teen && last === 2 ? 'nd' : !teen && last === 3 ? 'rd' : 'th'} percentile`;
}

export function amount(value: number, unit: string | null): string {
  if (unit === '%') return `${num(value, Math.abs(value) < 1 ? 2 : 1)}%`;
  if (unit === 'x') return `${num(value, 1)}×`;
  if (unit === 'points') return `${num(value, 1)} points`;
  return num(value, 2);
}

const LOOKUPS: Record<string, string> = { moves: 'price moves', options: 'options flow', macro: 'the open and releases', risk: 'risk', research: 'results, filings and news' };
const NAMES: Record<string, string> = { ...{ moves: 'Moves', options: 'Options', macro: 'Macro', risk: 'Risk', research: 'Research' }, planner: 'Plan', lead: 'Lead', code: 'Code', writer: 'Writer', skeptic: 'Skeptic' };

const list = (items: string[]) => items.length < 2 ? items.join('') : `${items.slice(0, -1).join(', ')} and ${items[items.length - 1]}`;

/** "moves: KO on 2016-06-24; moves: SPY on 2016-06-24" becomes "price moves for KO and SPY, 24 Jun 2016". */
function tasks(detail: string): string {
  const groups = new Map<string, { what: Set<string>; who: Set<string> }>();
  for (const [, agent, ticker, on] of detail.matchAll(/(\w+): ([\w.]+) on (\d{4}-\d\d-\d\d)/g)) {
    const g = groups.get(on) ?? { what: new Set(), who: new Set() };
    groups.set(on, g); g.what.add(LOOKUPS[agent] ?? agent); g.who.add(ticker);
  }
  return groups.size ? [...groups].map(([on, g]) => `${list([...g.what])} for ${list([...g.who])}, ${day(on)}`).join('; ') : detail;
}
const count = (n: number, one: string) => `${n} ${one}${n === 1 ? '' : 's'}`;

export interface Line { who: string; what: string }

/** One trace step in plain words. Only what the step really did: a rule is not called an agent. */
export function explain(s: Step): Line[] {
  const who = NAMES[s.agent] ?? s.agent, by = s.model ? ` with ${s.model}` : '';
  if (s.action === 'skip') return [{ who, what: `Skipped: ${s.detail}` }];
  if (s.agent === 'planner') return [{ who, what: s.action === 'stop' ? tidy(s.detail) : `Chose ${tasks(s.detail)}${by}` }];
  if (s.agent === 'lead') return [{ who, what: s.action === 'assign' ? `Asked for ${tasks(s.detail)}${by}` : `Nothing more to look up${by}` }];
  if (s.action === 'lookup') {
    const result = s.detail.replace(/^\w+\(.*?\): /, ''), facts = result.match(/^(\d+) facts$/);
    return [{ who, what: facts ? `Found ${count(Number(facts[1]), 'fact')}` : tidy(result) }];
  }
  if (s.agent === 'code') return [{ who, what: `Gathered ${s.detail.replace(/\b1 (\w+)s\b/g, '1 $1')}` }];
  const draft = s.agent === 'writer' && s.detail.match(/^(\d+) sentences kept, (\d+) rejected/);
  if (draft) {
    const kept = Number(draft[1]), cut = Number(draft[2]);
    return [{ who, what: `Wrote ${count(kept + cut, 'sentence')} in ${num(s.seconds, 1)} seconds${by}` },
      { who: 'Fact check', what: `Kept ${kept}, rejected ${cut || 'none'}` }];
  }
  return [{ who, what: `${tidy(s.detail)}${by}` }];
}

/** The whole trace, with lookups that ran side by side joined into one line. */
export function story(trace: Step[]): Line[] {
  const lines: (Line & { facts?: number; runs?: number })[] = [];
  for (const s of trace) for (const line of explain(s)) {
    const facts = s.action === 'lookup' ? Number(line.what.match(/^Found (\d+) fact/)?.[1] ?? NaN) : NaN, before = lines.at(-1);
    if (facts && before?.facts && before.who === line.who) {
      before.facts += facts; before.runs!++;
      before.what = `Found ${count(before.facts, 'fact')} in ${before.runs} lookups`;
    } else lines.push(facts ? { ...line, facts, runs: 1 } : line);
  }
  return lines;
}
