import { useQueries } from '@tanstack/react-query';
import { get, type Gaps as Report } from '../api';
import { PricePanel } from '../Candles';
import { Meter, PastGaps } from '../charts';
import { day, num, ny, signed, tidy, whole } from '../format';
import { Controls, DayInput, Field, KnownUntil, Limits, Missing, Shell, Sources, Tabs, useMoves, useView, useWatchlist } from '../shared';

const RELEASE: Record<string, string> = { jobs: 'jobs report', cpi: 'inflation report', fomc: 'Fed decision' };

export default function Gaps() {
  const view = useView(useWatchlist().join()), all = useQueries({ queries: view.tickers.map((t) => ({ queryKey: ['gaps', t, view.day], queryFn: () => get<Report>(`gaps/${t}`, { day: view.day }) })) });
  const { data: g, error, isFetching, refetch } = all[view.tickers.indexOf(view.active)], moves = useMoves(view.active, g?.day);
  const text = (id: string, r = g) => tidy(r?.findings.find((f) => f.id === `gaps.${id}`)?.text ?? ''), chance = (r: Report) => `${whole(r.headline, r.chance_large)}%`;
  return <Shell title="Opening gap">
    <Controls button="Estimate the open" busy={isFetching} onSubmit={(f) => view.show({ t: f.t, day: f.day, open: undefined })}>
      <Field label="Tickers" grow={2} basis={280}><input key={view.tickers.join()} name="t" defaultValue={view.tickers.join(', ')} required autoComplete="off" autoCapitalize="characters" /></Field>
      <Field label="Replay day"><DayInput value={view.day ?? g?.day} /></Field>
    </Controls>
    <main id="main"><div className="pad"><Tabs tickers={view.tickers} active={view.active} pick={(t) => view.show({ open: t }, true)} value={(t) => { const q = all[view.tickers.indexOf(t)]; return q.data ? chance(q.data) : q.error ? 'Not available' : ''; }} /></div>
      {error ? <Missing error={error} what={`No estimate for ${view.active}`} onDay={(d) => view.show({ day: d })} retry={refetch} /> : <>
        <section className="hero tabbed pad" aria-live="polite"><h1 className="h1">{g ? `${g.ticker} has a ${chance(g)} chance of a large opening gap` : `Estimating ${view.active}`}</h1>
          <p className="lead">{g && `${text('release')} The usual chance is ${num(g.usual_large)}%.`}</p><KnownUntil report={g} /></section>
        <section className="panels pad"><PricePanel className="main" ticker={view.active} prices={moves.data?.prices} height={420} start={22} note="The grey band is where the next open should land on 8 days out of 10."
          draw={(data) => { if (!g) return {}; const last = data[data.length - 1].close, range: [number, number] = [last * (1 + g.range_low / 100), last * (1 + g.range_high / 100)], pad = Math.max(3, Math.round(data.length * 0.16));
            return { pad, range, include: range, shade: [[data.length, data.length + pad, 'rgba(12,19,23,.035)', 'Next open']] }; }} />
          <div className="panel side"><h2 className="h3">{g ? `The open on ${day(g.next_session)}` : 'The next open'}</h2>{g ? <div>
            <div className="chance"><div><span>Chance of a large gap</span><b>{chance(g)}</b></div><Meter value={g.chance_large} /><span className="small muted">Large means more than {num(g.large_means, 2)}% either way</span></div>
            <div className="chance"><div><span>Expected range</span><b className="range">{signed(g.range_low)}% to {signed(g.range_high)}%</b></div><span className="small muted">8 days out of 10</span></div>
            <div className="chance"><div><span>Chance of opening higher</span><b>{whole(text('up'), g.chance_up)}%</b></div><Meter value={g.chance_up} /><span className="small muted">{text('up').replace(/^.*against a usual/, 'Usually')}</span></div></div> : <div className="wait" style={{ height: 330 }} />}</div></section>
        {g && <section className="more pad"><div className="wide">{g.past_events.length > 1 && g.release ? <><h2 className="h2">After the last {g.past_events.length} {RELEASE[g.release] ?? 'release'}s</h2><PastGaps events={g.past_events} release={RELEASE[g.release] ?? 'release'} />
          <p className="after" style={{ fontSize: 19, color: 'var(--ink)' }}>The average gap was {num(g.past_events.reduce((s, e) => s + Math.abs(e.gap), 0) / g.past_events.length, 2)}% either way, and {g.past_events.filter((e) => e.gap > 0).length} of {g.past_events.length} opened higher.</p></>
          : <><h2 className="h2">Coming up</h2><ul className="rows">{g.upcoming.length ? g.upcoming.map((u) => <li key={u.at}><strong>{day(ny(u.at).date)}</strong> {u.title}, due at {ny(u.at).time} New York time</li>) : <li>No inflation, jobs or Fed release is on the calendar soon.</li>}</ul></>}</div>
          <div className="narrow"><Limits items={g.limits} /></div></section>}
        {g && <Sources evidence={g.evidence} />}</>}
    </main></Shell>;
}
