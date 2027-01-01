import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router';
import { ask, get, type Saved, type Step } from '../api';
import { PricePanel } from '../Candles';
import { Parts } from '../charts';
import { day, num, stamp, story, tidy } from '../format';
import { useMe } from '../me';
import { Controls, DayInput, Field, Missing, Shell, SourceLink, useMoves, useView } from '../shared';
import { candleNote, causeMark } from './Moves';

const TRY: [string, string][] = [['Why did NVDA jump on 25 May 2023?', '2023-05-25'], ['How unusual was SPY options trading on 4 April 2025?', '2025-04-04'], ['How might SPY open tomorrow?', '2024-08-01'], ['How did Coca-Cola do on SPY’s worst day of 2016?', '2016-12-30']];

export default function Ask() {
  const view = useView(''), [params] = useSearchParams(), id = params.get('c') ?? undefined, q = params.get('q') ?? undefined, client = useQueryClient(), { data: me } = useMe();
  const [steps, setSteps] = useState<Step[]>([]), [pending, setPending] = useState<string>(), [error, setError] = useState<unknown>(), [pickAt, setPickAt] = useState<number | null>(null), running = useRef<AbortController>(undefined), last = useRef<[string, string?, string?]>(undefined);
  const saved = useQuery({ queryKey: ['conversation', id], queryFn: () => get<Saved[]>(`conversations/${id}`), enabled: !!id });
  const thread = saved.data ?? [], current = pending ? undefined : thread[pickAt ?? thread.length - 1], a = current?.answer;

  async function run(question: string, on?: string, conversation?: string) {
    running.current?.abort();
    last.current = [question, on, conversation];
    const mine = running.current = new AbortController();
    setSteps([]); setError(undefined); setPending(question); setPickAt(null);
    try {
      const answer = await ask({ question, day: on, conversation, full_team: me?.settings.full_team }, (s) => { if (!mine.signal.aborted) setSteps((old) => [...old, s]); }, mine.signal);
      if (mine.signal.aborted) return;
      client.invalidateQueries({ queryKey: ['conversations'] });
      client.setQueryData<Saved[]>(['conversation', answer.conversation], (old) => [...(old ?? []), answer]);
      view.show({ c: answer.conversation, q: undefined, day: answer.answer.day }, true);
    } catch (e) { if (!mine.signal.aborted) setError(e); }
    if (!mine.signal.aborted) setPending(undefined);
  }
  useEffect(() => { if (q) run(q, view.day); }, [q, q && view.day]);
  useEffect(() => () => running.current?.abort(), []);

  // The question can be about an earlier day than the replay day, so the chart follows the prices the answer cites.
  const cited = a?.evidence.map((e) => e.id.match(/^prices-(.+)-(\d{4}-\d\d-\d\d)$/)).find(Boolean), ticker = cited?.[1] ?? a?.ticker, on = cited?.[2] ?? a?.day;
  const moves = useMoves(a ? ticker : undefined, on), aboutMove = a?.sentences.some((s) => s.findings.some((f) => f.startsWith('moves.')));
  const lines = story(pending ? steps : a?.trace ?? []), idle = !pending && !q && !a && !error && !(id && saved.isPending);
  const again = () => last.current ? run(...last.current) : saved.refetch();
  return <Shell title="Ask">
    <Controls button="Ask" busy={!!pending} onSubmit={(f) => { const next = f.q.trim(); if (next.length < 3) return; if (next === q) run(next, f.day || undefined); else view.show({ q: next, day: f.day, c: undefined, t: undefined }); }}>
      <Field label="Question" grow={6} basis={340}><input key={q ?? thread[0]?.answer.question} name="q" defaultValue={q ?? thread[0]?.answer.question} placeholder="Why did NVDA jump on 25 May 2023?" minLength={3} maxLength={500} required autoComplete="off" /></Field>
      <Field label="Replay day"><DayInput value={view.day} /></Field>
    </Controls>
    <main id="main">
      {error || saved.error ? <Missing error={error ?? saved.error} what="That could not be answered" retry={again} onDay={(d) => last.current && run(last.current[0], d, last.current[2])} />
        : idle ? <section className="hero pad"><h1 className="h1">What happened that day?</h1><p className="lead">Name a ticker and a day, or start with one of these.</p><div className="tries">{TRY.map(([t, d]) => <button key={t} onClick={() => view.show({ q: t, day: d, c: undefined })}>{t}</button>)}</div>
          <p className="muted note">Without a replay day, answers use the latest loaded session.</p></section> : <>
          <section className="hero pad" aria-label="Answer" aria-live="polite">
            {thread.length > 1 && !pending && <div className="bar" role="group" aria-label="Questions in this conversation">{thread.map((t, i) => <button key={t.id} className="btn line" aria-pressed={t === current} style={t === current ? { background: 'var(--soft)' } : undefined} onClick={() => setPickAt(i)}>{t.answer.question}</button>)}</div>}
            <h1 className="h1" style={{ maxWidth: '22ch' }}>{a ? tidy(a.short).replace(/\.$/, '') : pending ?? 'Opening the answer'}</h1>
            {a && <div className="lead">{a.sentences.map((s) => <p key={s.text}>{tidy(s.text)} {a.evidence.filter((e) => s.evidence.includes(e.id)).map((e) => <a key={e.id} className="cite" href={`#${e.id}`}>{e.source}</a>).reduce<React.ReactNode[]>((all, x) => all.length ? [...all, ', ', x] : [x], [])}</p>)}</div>}
            {a?.note && <p style={{ maxWidth: '60ch' }}>{a.note}</p>}
            {a?.missing.map((m) => <p key={m} style={{ maxWidth: '60ch' }}>Not available: {tidy(m)}</p>)}
            {a && <p className="muted note">Uses only what was public by the New York close on {day(a.day)}.</p>}</section>
          <section className="panels pad">{a ? <PricePanel key={current!.id} className="main" ticker={ticker!} prices={moves.data?.prices} height={470} start={90} note={aboutMove ? candleNote(moves.data) : undefined} draw={() => ({ marks: aboutMove ? causeMark(moves.data) : [] })} /> : <div className="panel main"><div className="wait" style={{ height: 560 }} /></div>}
            <div className="panel side"><h2 className="h3">How it got here</h2>
              <ol className="steps">{lines.map((l, i) => <li key={i}><strong>{l.who}</strong><span>{l.what}</span></li>)}{pending && <li className="now"><strong>Working</strong><span>{steps.some((s) => s.agent === 'code') ? 'Writing the answer from the facts' : 'Reading the question'}</span></li>}</ol>
              {a && <form className="follow" onSubmit={(e) => { e.preventDefault(); const f = new FormData(e.currentTarget).get('f') as string; if (f.trim().length > 2) run(f.trim(), undefined, current!.conversation); }}>
                <Field label="Follow-up question"><input name="f" placeholder="And what about AMD?" minLength={3} maxLength={500} required autoComplete="off" /></Field><button className="btn line">Ask follow-up</button></form>}</div></section>
          {a && <section className="more pad">{aboutMove && moves.data && <div><h2 className="h2">Where the {num(Math.abs(moves.data.parts.total), 2)}% came from</h2><Parts ticker={moves.data.ticker} parts={moves.data.parts} /></div>}
            <div><h2 className="h2">Sources</h2>{a.evidence.length ? <div className="cards">{a.evidence.map((e) => <article key={e.id} id={e.id} className="card"><strong><SourceLink e={e}>{e.title.replace(/\d{4}-\d\d-\d\d/g, (d) => day(d))}</SourceLink></strong><span>{e.source}</span>{e.at && <span>{stamp(e.at)}</span>}</article>)}</div> : <p>This answer cites no sources.</p>}
              {aboutMove && <p className="after" style={{ color: 'var(--ink)', maxWidth: '56ch' }}>Matching times show what could have caused the move. They don’t prove it did.</p>}</div></section>}</>}
    </main></Shell>;
}
