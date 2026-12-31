import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';
import { change, get, type BigMove, type Moves as Report } from '../api';
import { colours, PricePanel } from '../Candles';
import { Parts } from '../charts';
import { day, num, ny, stamp } from '../format';
import { Controls, DayInput, Field, KnownUntil, Missing, Shell, SourceLink, Sources, TickerList, useMoves, useView, useWatchlist } from '../shared';

export const moved = (m: Report) => `${m.ticker} ${m.parts.total < 0 ? 'fell' : 'rose'} ${num(Math.abs(m.parts.total), 2)}%`;

/** Marks the most likely link on the chart, on the New York day it came out. */
export function causeMark(m: Report | undefined) {
  const e = m?.evidence.find((x) => x.id === m.causes[0]?.evidence_id);
  if (!e?.at) return [];
  const t = ny(e.at);
  return [{ date: t.date, label: `${e.kind === 'filing' ? 'Filed' : 'Out'} ${day(t.date, false)}, ${t.time}` }];
}

/** A rise can still end on a red candle, which looks wrong until it is explained. */
export function candleNote(m: Report | undefined) {
  const c = m?.prices.at(-1);
  if (!m || !c || c.close === c.open || (c.close > c.open) === (m.parts.total > 0)) return 'Each candle is one trading day.';
  return c.close < c.open ? `The last candle is ${colours.downName} because the price closed below where it opened. It still closed above the day before.`
    : `The last candle is ${colours.upName} because the price closed above where it opened. It still closed below the day before.`;
}

export default function Moves() {
  const view = useView(useWatchlist()[0]), ticker = view.active, client = useQueryClient();
  const { data, error, isFetching, refetch } = useMoves(ticker, view.day);
  const recent = useQuery({ queryKey: ['recent', ticker, view.day], queryFn: () => get<BigMove[]>(`moves/${ticker}/recent`, { day: view.day }) });
  const news = useMutation({ mutationFn: () => change<{ saved: number }>('POST', `news/${ticker}?day=${data!.day}`), onSuccess: () => client.invalidateQueries({ queryKey: ['moves', ticker] }) });
  const [left, setLeft] = useState(0), [playing, setPlaying] = useState(false), visible = useRef(0);
  useEffect(() => { setLeft(0); setPlaying(false); news.reset(); }, [ticker, view.day]);
  useEffect(() => {
    if (!playing) return;
    if (!left) return setPlaying(false);
    const t = setTimeout(() => setLeft(left - 1), 110);
    return () => clearTimeout(t);
  }, [playing, left]);
  const [cause, ...others] = data?.causes ?? [], source = (id: string) => data?.evidence.find((e) => e.id === id), up = (data?.parts.total ?? 0) >= 0;
  const why = data?.findings.find((f) => f.id === 'moves.parts')?.text.split(':')[0];
  return <Shell title="Price moves">
    <Controls button="Explain the day" busy={isFetching} onSubmit={(f) => view.show({ t: f.t, day: f.day, open: undefined })}>
      <Field label="Ticker" basis={110}><input key={ticker} name="t" defaultValue={ticker} list="tickers" required autoComplete="off" autoCapitalize="characters" /></Field><TickerList />
      <Field label="Replay day"><DayInput value={view.day ?? data?.day} /></Field>
      <Field label="Or its largest moves of the past year" grow={2} basis={260}><select value={recent.data?.some((r) => r.date === data?.day) ? data!.day : ''} onChange={(e) => view.show({ day: e.target.value })}>
        <option value="" disabled>{recent.data && !recent.data.length ? 'None stood out' : 'Choose one'}</option>{recent.data?.map((r) => <option key={r.date} value={r.date}>{day(r.date)}, {r.change < 0 ? 'down' : 'up'} {num(Math.abs(r.change), 2)}%</option>)}</select></Field>
    </Controls>
    <main id="main">{error ? <Missing error={error} what={`Nothing to show for ${ticker}`} onDay={(d) => view.show({ day: d })} retry={refetch} /> : <>
      <section className="hero pad" aria-live="polite"><div className="split"><h1 className="h1">{data ? moved(data) : `Reading ${ticker}`}</h1>
        {data && <div className="figure"><b className={up ? 'up' : 'down'}>{num(Math.abs(data.normal_days), 1)}×</b><span>a normal day’s move</span></div>}</div><KnownUntil report={data} /></section>
      <section className="panels pad"><PricePanel className="full" ticker={ticker} prices={data?.prices} height={440} note={left ? 'Replaying up to the day.' : candleNote(data)}
        extra={<button className="btn line" style={{ marginLeft: 'auto', minWidth: 160 }} disabled={!data} onClick={() => { if (!playing && !left) setLeft(Math.max(0, visible.current - 4)); setPlaying(!playing); }}>{playing ? 'Pause' : 'Replay candles'}</button>}
        draw={(all) => { visible.current = all.length; const n = Math.min(left, all.length - 4), shown = n ? all.slice(0, -n) : all;
          return { data: shown, pad: n + 1, include: [Math.min(...all.map((c) => c.low)), Math.max(...all.map((c) => c.high))], marks: n ? [] : causeMark(data),
            shade: n ? [] : [[shown.length - 1, shown.length, `${up ? colours.up : colours.down}1E`]] }; }} /></section>
      {data && <section className="more pad" aria-live="polite"><div><h2 className="h2">{why ?? 'Where the move came from'}</h2><Parts ticker={ticker} parts={data.parts} /></div>
        <div><h2 className="h2">{cause ? 'Most likely link' : 'No link found'}</h2>
          <div className="card">{cause ? <><strong>{source(cause.evidence_id) ? <SourceLink e={source(cause.evidence_id)!}>{cause.title}</SourceLink> : cause.title}</strong>{source(cause.evidence_id)?.at && <span>{source(cause.evidence_id)!.source}, {stamp(source(cause.evidence_id)!.at!)}</span>}</>
            : <strong>Nothing in the loaded filings, releases or news lines up with this move.</strong>}</div>
          {others.length > 0 && <ul className="rows after">{others.slice(0, 3).map((c) => <li key={c.evidence_id}>Also possible: {source(c.evidence_id) ? <SourceLink e={source(c.evidence_id)!}>{c.title}</SourceLink> : c.title}</li>)}</ul>}
          <p className="after" style={{ color: 'var(--ink)', maxWidth: '56ch' }}>Matching times show what could have caused the move. They don’t prove it did. Prices are daily, so moves inside the day aren’t separated.</p>
          {!cause && data.day >= '2017-01-01' && <div className="bar after"><button className="btn line" aria-busy={news.isPending} disabled={news.isPending} onClick={() => news.mutate()}>{news.isPending ? 'Fetching headlines' : 'Look for headlines'}</button>
            <span role="status">{news.isError ? news.error.message : news.isSuccess ? news.data.saved ? `${news.data.saved} headlines added.` : 'No headlines found for that day.' : ''}</span></div>}</div></section>}
      {data && <Sources evidence={data.evidence} />}</>}
    </main></Shell>;
}
