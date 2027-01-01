import { useQueries } from '@tanstack/react-query';
import { get, type Risk as Report } from '../api';
import { PricePanel } from '../Candles';
import { Meter } from '../charts';
import { amount, day, num, ny, rank, tidy, whole } from '../format';
import { Controls, DayInput, Field, KnownUntil, Missing, Shell, Sources, Tabs, useMoves, useView, useWatchlist } from '../shared';

export default function Risk() {
  const view = useView(useWatchlist().join()), all = useQueries({ queries: view.tickers.map((t) => ({ queryKey: ['risk', t, view.day], queryFn: () => get<Report>(`risk/${t}`, { day: view.day }) })) });
  const { data: r, error, isFetching, refetch } = all[view.tickers.indexOf(view.active)], moves = useMoves(view.active, r?.day);
  const score = (x: Report) => whole(x.headline, x.score);
  return <Shell title="Risk">
    <Controls button="Judge the risk" busy={isFetching} onSubmit={(f) => view.show({ t: f.t, day: f.day, open: undefined })}>
      <Field label="Tickers" grow={2} basis={280}><input key={view.tickers.join()} name="t" defaultValue={view.tickers.join(', ')} required autoComplete="off" autoCapitalize="characters" /></Field>
      <Field label="Replay day"><DayInput value={view.day ?? r?.day} /></Field>
    </Controls>
    <main id="main"><div className="pad"><Tabs tickers={view.tickers} active={view.active} pick={(t) => view.show({ open: t }, true)} value={(t) => { const q = all[view.tickers.indexOf(t)]; return q.data ? score(q.data) : q.error ? 'Not available' : ''; }} /></div>
      {error ? <Missing error={error} what={`No risk reading for ${view.active}`} onDay={(d) => view.show({ day: d })} retry={refetch} /> : <>
        <section className="hero tabbed pad" aria-live="polite"><div className="split"><h1 className="h1">{r ? `${r.ticker} risk is ${r.level}` : `Reading ${view.active}`}</h1>{r && <div className="figure"><b>{score(r)}</b><span>out of 100</span></div>}</div>
          <p className="lead">Each score compares a ticker with its own past three years, not with the others.</p><KnownUntil report={r} /></section>
        <section className="panels pad"><PricePanel className="main" ticker={view.active} prices={moves.data?.prices} height={440} start={90} />
          <div className="panel side"><h2 className="h3">What drives the score</h2>{r ? <ul className="metrics">{[...r.drivers].sort((a, b) => b.percentile - a.percentile).map((d) => <li key={d.name}><span>{d.label}</span><b>{amount(d.value, d.unit)}</b><Meter value={d.percentile} hot={d.percentile >= 95} /><span className="small muted">{rank(d.percentile, 'three years')}</span></li>)}</ul> : <div className="wait" style={{ height: 420 }} />}</div></section>
        {r && <section className="more pad"><div><h2 className="h2">The next day’s loss</h2>
          <div className="loss"><b>{num(r.loss_limit_95, 1)}%</b><span>The loss should be smaller than this on 19 days out of 20</span></div>
          <div className="loss"><b>{num(r.loss_limit_99, 1)}%</b><span>And smaller than this on 99 days out of 100</span></div>
          <div className="loss"><b>{num(r.average_bad_loss, 1)}%</b><span>The average loss on the 1 day in 20 that is worse</span></div></div>
          <div><h2 className="h2">Looking further</h2><ul className="rows">
            {r.month_ahead && <li>A move of roughly {num(r.month_ahead.move, 1)}% either way over 20 sessions, going by {r.month_ahead.basis}.</li>}
            <li>{r.beta === null ? r.ticker === 'SPY' ? 'SPY tracks the S&P 500 itself, so it has no separate market link.' : 'There is not enough history to measure its link to the market.' : `${r.ticker} has recently moved ${num(r.beta, 2)}% for each 1% move in the S&P 500.`}</li>
            {r.upcoming.slice(0, 2).map((u) => <li key={u.at}>{u.title} is due on {day(ny(u.at).date)}.</li>)}
            {r.limits.slice(1).map((l) => <li key={l} className="muted">{tidy(l)}</li>)}</ul></div></section>}
        {r && <Sources evidence={r.evidence} />}</>}
    </main></Shell>;
}
