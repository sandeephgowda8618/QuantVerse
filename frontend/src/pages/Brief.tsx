import { useQueries, useQuery } from '@tanstack/react-query';
import { Link } from 'react-router';
import { get, type Brief as Report, type Moves } from '../api';
import { PricePanel } from '../Candles';
import { day, num, ny, signed, tidy } from '../format';
import { Controls, DayInput, Field, Missing, Shell, Sources, useAssets, useView } from '../shared';

const KINDS: [string, string][] = [['index_etf', 'index funds'], ['stock', 'stocks'], ['sector_etf', 'sector funds']];

export default function Brief() {
  const view = useView(''), assets = useAssets();
  const { data: b, error, isFetching, refetch } = useQuery({ queryKey: ['brief', view.day], queryFn: () => get<Report>('brief', { day: view.day }) });
  const picks = b?.picks ?? [], open = Math.max(0, picks.findIndex((p) => p.ticker === view.active)), pick = picks[open];
  const moves = useQueries({ queries: picks.map((p) => ({ queryKey: ['moves', p.ticker, b!.day], queryFn: () => get<Moves>(`moves/${p.ticker}`, { day: b!.day }) })) });
  const stood = b?.headline.split('. '), skipped = Object.entries(b?.skipped ?? {});
  return <Shell title="Brief">
    <Controls button="Show the brief" busy={isFetching} onSubmit={(f) => view.show({ day: f.day, open: undefined, t: undefined })}><Field label="Replay day" grow={0} basis={260}><DayInput value={view.day ?? b?.day} first="2008-06-02" /></Field></Controls>
    <main id="main">{error ? <Missing error={error} what="No brief for this day" onDay={(d) => view.show({ day: d })} retry={refetch} /> : <>
      <section className="hero pad" aria-live="polite"><h1 className="h1">{stood ? stood[0].replace(/\.$/, '') : 'Checking 50 tickers'}</h1>
        <p className="lead">{b && picks.length > 0 && `${stood!.slice(1).join('. ')} ${picks.length > 1 ? `These ${picks.length} are the furthest from their own normal day.` : ''}`}</p>
        <p className="muted note">{b ? `Uses only what was public by the New York close on ${day(b.day)}.` : 'The first look at a day takes a few seconds.'}</p></section>
      {(!b || pick) && <section className="panels pad"><div className="picks"><div className="pick head"><span>Ticker</span><span>Day</span><span>Normal days</span><span>Score</span></div>
        {b ? picks.map((p, i) => { const m = moves[i]?.data; return <button key={p.ticker} className="pick" aria-pressed={i === open} onClick={() => view.show({ t: p.ticker }, true)}><span><strong>{p.ticker}</strong><small>{p.name}</small></span>
          <span className={m && m.parts.total < 0 ? 'down' : 'up'}>{m && `${signed(m.parts.total)}%`}</span><span>{m && `${num(Math.abs(m.normal_days), 1)}×`}</span><span>{num(p.score, 2)}</span></button>; }) : <div className="wait" style={{ height: 504 }} />}
        <p className="small muted" style={{ margin: '16px 0 0 17px', maxWidth: '52ch' }}>“Normal days” compares the move with that ticker’s usual daily move. The score adds up everything unusual about the day, so a quiet move can still rank high.</p></div>
        <PricePanel key={pick?.ticker} className="main" ticker={pick?.ticker ?? ''} prices={moves[open]?.data?.prices} height={330}><h2 className="h3" style={{ marginTop: 10 }}>Why it made the list</h2>
          <ul className="rows">{pick?.reasons.map((r) => <li key={r.id}>{tidy(r.text)}</li>)}</ul>{pick && b && <Link to={`/moves?t=${pick.ticker}&day=${b.day}`}>See {pick.ticker}’s day in full</Link>}</PricePanel></section>}
      {b && <section className="more pad"><div><h2 className="h2">Coming up</h2><ul className="rows">{b.upcoming.length ? b.upcoming.map((u) => <li key={u.at}><strong>{day(ny(u.at).date)}</strong> {u.title}, due at {ny(u.at).time} New York time</li>) : <li>No inflation, jobs or Fed release is on the calendar soon.</li>}</ul></div>
        <div><h2 className="h2">What was checked</h2><ul className="rows"><li>{b.scanned} tickers{!skipped.length && assets.data ? `: ${KINDS.map(([k, n]) => `${assets.data.filter((a) => a.kind === k).length} ${n}`).join(', ')}. None were skipped.` : '.'}</li>
          {skipped.length > 0 && <li>Skipped: {skipped.map(([t, why]) => `${t} (${tidy(why)})`).join(', ')}</li>}</ul></div></section>}
      {b && picks.length > 0 && <Sources evidence={b.evidence.filter((e) => e.id.includes(`-${pick.ticker}-`) || pick.reasons.some((r) => r.evidence.includes(e.id)))} />}</>}
    </main></Shell>;
}
