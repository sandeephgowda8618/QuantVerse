import { useState } from 'react';
import type { Moves, Options } from './api';
import { compact, day, num, signed } from './format';

/** A bar from 0 to 100, for a percentile or a chance. */
export function Meter({ value, hot = false }: { value: number; hot?: boolean }) {
  return <span aria-hidden className="meter"><span style={{ width: `${Math.max(0, Math.min(100, value))}%`, background: hot ? 'var(--hot)' : 'var(--ink)' }} /></span>;
}

/** How much of a move was the market, the sector and the ticker itself. The parts add up to the move. */
export function Parts({ ticker, parts }: { ticker: string; parts: Moves['parts'] }) {
  const rows: [string, number][] = [['The whole market', parts.market], ['Its sector', parts.sector], [`${ticker} itself`, parts.own]];
  const most = Math.max(...rows.map((r) => Math.abs(r[1])), 0.01);
  return <><ul className="parts">{rows.map(([name, v]) => {
    const w = Math.abs(v) / most * 46;
    return <li key={name}><span>{name}</span>
      <span aria-hidden className="part"><i /><b style={{ left: `${v < 0 ? 50 - w : 50}%`, width: `${w}%`, background: v < 0 ? 'var(--down)' : 'var(--up)' }} /></span>
      <span className="right">{signed(v)}</span></li>;
  })}</ul><p className="muted after">Percentage points. The three add up to the day’s move.</p></>;
}

/** Calls above the line, puts below it, so the two never rely on colour alone. */
export function Flow({ history }: { history: Options['history'] }) {
  const days = history.slice(-45), [at, setAt] = useState<number | null>(null);
  const most = Math.max(...days.flatMap((d) => [d.call_volume, d.put_volume]), 1), read = days[at ?? days.length - 1];
  return <>
    <div className="flow" role="img" aria-label={`Calls and puts traded each day for ${days.length} days. On ${day(read.date)}, ${compact(read.call_volume)} calls and ${compact(read.put_volume)} puts traded.`} onPointerLeave={() => setAt(null)}>
      {days.map((d, i) => <div key={d.date} className={at !== null && i !== at ? 'dim' : ''} onPointerEnter={() => setAt(i)} onPointerDown={() => setAt(i)}>
        <span><b style={{ height: `${d.call_volume / most * 100}%`, background: 'var(--up)' }} /></span>
        <span><b style={{ height: `${d.put_volume / most * 100}%`, background: 'var(--down)' }} /></span></div>)}
    </div>
    <div className="bar apart small muted"><span>{day(days[0].date)}</span><span>{day(read.date)}: {compact(read.call_volume)} calls, {compact(read.put_volume)} puts</span></div>
  </>;
}

/** Opening gaps after past releases of the same kind. */
export function PastGaps({ events, release }: { events: { date: string; gap: number }[]; release: string }) {
  const [at, setAt] = useState<number | null>(null), most = Math.max(...events.map((e) => Math.abs(e.gap)), 0.01);
  const read = at === null ? null : events[at];
  return <>
    <div className="flow past" role="img" aria-label={`Opening gaps after the last ${events.length} ${release}s, from ${day(events[0].date)} to ${day(events[events.length - 1].date)}.`} onPointerLeave={() => setAt(null)}>
      {events.map((e, i) => <div key={e.date} className={at !== null && i !== at ? 'dim' : ''} onPointerEnter={() => setAt(i)} onPointerDown={() => setAt(i)}>
        <span><b style={{ height: `${Math.max(0, e.gap) / most * 100}%`, background: 'var(--up)' }} /></span>
        <span><b style={{ height: `${Math.max(0, -e.gap) / most * 100}%`, background: 'var(--down)' }} /></span></div>)}
    </div>
    <div className="bar apart small muted"><span>{day(events[0].date)}</span><span>{read ? `${day(read.date)}: opened ${read.gap < 0 ? 'down' : 'up'} ${num(Math.abs(read.gap), 2)}%` : day(events[events.length - 1].date)}</span></div>
  </>;
}
