import { useQuery } from '@tanstack/react-query';
import { get, type Options as Report } from '../api';
import { PricePanel } from '../Candles';
import { Flow, Meter } from '../charts';
import { amount, compact, day, num, rank, tidy } from '../format';
import { Controls, DayInput, Field, KnownUntil, Limits, Missing, Shell, Sources, useAssets, useMoves, useView } from '../shared';

const usual = (m: Report['metrics'][number]) => m.usual_low === null || m.usual_high === null ? 'Not enough history to compare yet' : `Usually ${amount(m.usual_low, m.unit).replace(' points', '')} to ${amount(m.usual_high, m.unit)}`;

export default function Options() {
  const view = useView('SPY'), assets = useAssets(), covered = assets.data?.filter((a) => a.options_last_day) ?? [];
  const ticker = view.active, on = view.day ?? covered.find((a) => a.ticker === ticker)?.options_last_day ?? undefined;
  const { data, error, isFetching, refetch } = useQuery({ queryKey: ['options', ticker, on], queryFn: () => get<Report>(`options/${ticker}`, { day: on }), enabled: !!view.day || assets.isFetched });
  const moves = useMoves(ticker, data?.day);
  const cut = data ? data.headline.indexOf('. ') : -1, head = data && (cut < 0 ? data.headline : data.headline.slice(0, cut)).replace(/\.$/, '');
  const text = (id: string) => data?.findings.find((f) => f.id === id)?.text;
  const names = covered.map((a) => a.ticker);
  return <Shell title="Options flow">
    <Controls button="Read the day" busy={isFetching} onSubmit={(f) => view.show({ t: f.t, day: f.day, open: undefined })}>
      <Field label="Ticker" basis={140}><select key={`${ticker}${names.length}`} name="t" defaultValue={ticker}>{[...new Set([...names, ticker])].sort((a, b) => ['IWM', 'QQQ', 'SPY'].indexOf(b) - ['IWM', 'QQQ', 'SPY'].indexOf(a)).map((t) => <option key={t}>{t}</option>)}</select></Field>
      <Field label="Replay day"><DayInput value={on} first="2008-01-02" /></Field>
    </Controls>
    <main id="main">
      {error ? <Missing error={error} what={`No ${ticker} options for this day`} onDay={(d) => view.show({ day: d })} retry={refetch}>
        {!names.includes(ticker) && names.map((t) => <button key={t} className="btn line" onClick={() => view.show({ t })}>Show {t}</button>)}</Missing> : <>
        <section className="hero pad" aria-live="polite"><h1 className="h1">{head ?? `Reading ${ticker} options`}</h1>
          <p className="lead">{data && tidy([cut < 0 ? '' : data.headline.slice(cut + 2), text('options.iv_30')].filter(Boolean).join(' '))}</p><KnownUntil report={data} /></section>
        <section className="panels pad">
          <div className="stack"><PricePanel ticker={ticker} prices={moves.data?.prices} height={330} />
            <div className="panel"><div className="bar apart"><h2 className="h3">Calls and puts traded each day</h2>
              <div className="key"><span><i style={{ background: 'var(--up)' }} />Calls, above</span><span><i style={{ background: 'var(--down)' }} />Puts, below</span></div></div>
              {data ? <Flow history={data.history} /> : <div className="wait" style={{ height: 276 }} />}</div></div>
          <div className="panel side" style={{ flexBasis: 400 }}><h2 className="h3">Against the past year</h2>
            <ul className="metrics">{data?.metrics.map((m) => { const p = m.percentile, hot = p !== null && p >= 95; return <li key={m.name}><span>{m.label}</span><b>{m.value === null ? 'Unknown' : amount(m.value, m.unit)}</b>
              {p !== null && <Meter value={p} hot={hot} />}<span className="small muted">{usual(m)}</span>{p !== null && <span className={`small right ${hot ? 'hot' : 'muted'}`}>{rank(p, 'the past year')}</span>}</li>; })}</ul>
            <p style={{ marginTop: 'auto' }}>{tidy(text('options.top_contract') ?? '')}</p></div></section>
        <section className="more pad"><div className="wide"><h2 className="h2">Contracts far above normal</h2>
          {data && !data.contracts.length ? <p>No contract traded far above normal that day.</p> : <div className="scroll" tabIndex={0} role="region" aria-label="Contracts far above normal"><table><thead><tr>{['Expires', 'Contract', 'Traded', 'Already open', 'Against similar', 'Premium'].map((h) => <th key={h} scope="col">{h}</th>)}</tr></thead>
            <tbody>{data?.contracts.slice(0, 6).map((c) => <tr key={c.contract_id}><th scope="row">{day(c.expiration)}</th><td>${num(c.strike, c.strike % 1 ? 1 : 0)} {c.type}</td><td>{num(c.volume)}</td><td>{num(c.open_interest)}</td><td>{num(c.times_normal)}×</td><td>${compact(c.premium)}</td></tr>)}</tbody></table></div>}</div>
          <div className="narrow">{data && <Limits items={data.limits.map((l) => tidy(l).replace(/: see \/v1\/evaluations\./, ' in our tests.'))} />}</div></section>
        {data && <Sources evidence={data.evidence} />}</>}
    </main></Shell>;
}
