import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { Link } from 'react-router';
import { Candles, type Candle, type Drawing } from '../Candles';
import examples, { type Demo } from '../examples.gen';
import { day, explain, ny, signed, tidy } from '../format';
import '../landing.css';
import { useMe } from '../me';
import { Ribbon } from '../ribbon';

const reduced = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const link = (page: string, params: Record<string, string>) => `/${page}?${new URLSearchParams(params)}`;
const askLink = (q: string, on: string) => link('ask', { q, day: on });
const UP = 'var(--up)', DOWN = 'var(--down)';
const RESULTS = '2023-05-25', FALL = '2025-04-04', JOBS = '2024-08-01';

const LOOKUPS = [['Moves', 'Why a price moved, and how much was the market, the sector or the stock'], ['Options', 'Option trading, puts and calls for SPY, QQQ and IWM'], ['Macro', 'The next open, the Fed, inflation and jobs'], ['Risk', 'Possible losses, and how today compares with the past'], ['Research', 'Company results, filings and news']];
const QUESTIONS: [string, string][][] = [[
  ['Why did NVDA jump on 25 May 2023?', askLink('Why did NVDA jump on 25 May 2023?', RESULTS)], ['Which tickers stood out on 25 May 2023?', link('brief', { day: RESULTS })],
  ['How unusual was SPY options trading on 4 April 2025?', askLink('How unusual was SPY options trading on 4 April 2025?', FALL)], ['How might SPY open on 2 August 2024?', link('gaps', { t: 'SPY', day: JOBS })]], [
  ['How risky was SPY on 4 April 2025?', link('risk', { t: 'SPY', day: FALL })], ['How did Coca-Cola do on SPY’s worst day of 2016?', askLink('How did Coca-Cola do on SPY’s worst day of 2016?', '2016-12-30')],
  ['What did AMD do on 25 May 2023?', link('moves', { t: 'AMD', day: RESULTS })], ['Did NVDA fall with the market on 13 September 2022?', link('moves', { t: 'NVDA', day: '2022-09-13' })]]];

/** Fades sections up the first time they are scrolled to. Without scripting, or with reduced motion, they are simply there. */
function useReveal(root: React.RefObject<HTMLElement | null>) {
  useEffect(() => {
    if (reduced()) return;
    const seen = new IntersectionObserver((entries) => entries.forEach(({ target, isIntersecting, boundingClientRect }) => {
      const x = target as HTMLElement;
      if (isIntersecting) {
        seen.unobserve(x);
        if (x.style.opacity === '0') { x.style.opacity = ''; x.animate([{ opacity: 0, transform: 'translateY(44px)' }, { opacity: 1, transform: 'none' }], { duration: 900, delay: Number(x.dataset.rv || 0), easing: 'cubic-bezier(.16,1,.3,1)', fill: 'backwards' }); }
      } else if (boundingClientRect.top > 0) x.style.opacity = '0';
    }), { threshold: 0.12 });
    const all = [...root.current!.querySelectorAll<HTMLElement>('[data-rv]')];
    all.forEach((x) => seen.observe(x));
    return () => { seen.disconnect(); all.forEach((x) => { x.style.opacity = ''; }); };
  }, []);
}

function Tape() {
  const canvas = useRef<HTMLCanvasElement>(null), [plain, setPlain] = useState(false);
  useEffect(() => {
    const ribbon = new Ribbon(examples.tape.map(([t, v]) => [t, `${signed(v)}%`, v >= 0 ? 1 : 0])), section = canvas.current!.parentElement!;
    try { ribbon.start(canvas.current!); } catch { setPlain(true); return; }
    let frame = 0;
    const roll = () => { frame = requestAnimationFrame(roll); ribbon.roll = (ribbon.roll ?? 0) + (window.scrollY / 700 - (ribbon.roll ?? 0)) * 0.08; };
    if (!reduced()) roll();
    const lean = (e: PointerEvent) => ribbon.lean(e);
    section.addEventListener('pointermove', lean);
    return () => { cancelAnimationFrame(frame); section.removeEventListener('pointermove', lean); ribbon.stop(); };
  }, []);
  return <canvas ref={canvas} hidden={plain} role="img" aria-label={`A ribbon of ticker names and their price changes on ${day(RESULTS)}, tied in a loose knot and turning in the air`} />;
}

/** The recorded steps of a real answer, in five rows. */
function rows(d: Demo) {
  const lines = d.trace.flatMap(explain), pick = (names: string[]) => lines.filter((l) => names.includes(l.who)).map((l) => l.what).join('. ');
  const found = lines.find((l) => l.what.startsWith('Found'));
  return [['Plan', pick(['Plan'])], ['Look up', found ? `${found.who}: ${found.what.toLowerCase()}` : ''], ['Code', pick(['Code'])], ['Writer', pick(['Writer'])], ['Fact check', pick(['Fact check'])]];
}

const START = 1.5, EACH = 0.9, END = 12, LAST = 99;

/** Replays three stored answers. It never calls the API, so the page works when nothing else is running. */
function Watch() {
  const box = useRef<HTMLElement>(null), clock = useRef(LAST), [t, setT] = useState(LAST), [which, setWhich] = useState(0), [play, setPlay] = useState(true), [visible, setVisible] = useState(false), begun = useRef(false);
  const go = (n: number) => { setWhich(n); begun.current = true; clock.current = reduced() ? LAST : 0; setT(clock.current); if (!reduced()) setPlay(true); };
  useEffect(() => {
    const seen = new IntersectionObserver(([e]) => { setVisible(e.isIntersecting); if (e.isIntersecting && !begun.current && !reduced()) go(0); }, { threshold: 0.12 });
    seen.observe(box.current!);
    return () => seen.disconnect();
  }, []);
  useEffect(() => {
    if (!play || !visible || reduced()) return;
    let frame = 0, last = 0;
    const tick = (now: number) => {
      frame = requestAnimationFrame(tick);
      clock.current += Math.min(0.05, (now - (last || now)) / 1000); last = now;
      if (clock.current > END) { clock.current = 0; setWhich((w) => (w + 1) % examples.demo.length); }
      setT(clock.current);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [play, visible]);

  const d = examples.demo[which], typed = Math.min(d.question.length, Math.floor(t / 1.2 * d.question.length)), typing = typed < d.question.length;
  const step = Math.max(0, Math.min(5, Math.floor((t - START) / EACH))), done = t > START + 5 * EACH + 0.5, all = d.candles;
  const shown = Math.max(2, Math.ceil(all.length * (1 - (1 - Math.min(1, t / 1.5)) ** 2))), whole = shown === all.length, open = d.tab === 'Next open', tail = open ? 7 : 1, close = all[all.length - 1].close, last = all[all.length - 1];
  const filed = examples.sources[0], when = ny(filed.at);
  const drawing: Drawing = { data: all.slice(0, shown), pad: all.length - shown + tail, include: [Math.min(...all.map((c) => c.low)), Math.max(...all.map((c) => c.high))],
    marks: d.ticker === 'NVDA' && step > 1 ? [{ date: when.date, label: `Results filed ${day(when.date, false)}` }] : [],
    shade: !whole ? [] : open ? [[shown, shown + tail, 'rgba(12,19,23,.035)', 'Next open']] : step > 1 ? [[shown - 1, shown, last.close > all[all.length - 2].close ? 'rgba(14,159,110,.12)' : 'rgba(229,56,74,.11)']] : [],
    range: open && whole && step > 1 ? [close * (1 + examples.range[0] / 100), close * (1 + examples.range[1] / 100)] : undefined };
  const small = window.innerWidth <= 860;
  return <section id="demo" ref={box} className="sec" style={{ paddingTop: 'clamp(60px,6vw,96px)' }}>
    <div className="bar apart"><h2 className="t1">Watch one get answered</h2><button className="btn line" style={{ minWidth: 104 }} onClick={() => { if (!play && clock.current > 50) clock.current = 0; begun.current = true; setPlay(!play); }}>{play ? 'Pause' : 'Play'}</button></div>
    <div role="group" aria-label="Example" className="dtabs">{examples.demo.map((x, i) => <button key={x.tab} aria-pressed={i === which} onClick={() => go(i)}>{x.tab}</button>)}</div>
    <div className="dq" aria-label={d.question}><span aria-hidden>{d.question.slice(0, typed)}<span className="car" /></span></div>
    <div className="dgrid"><div><Candles key={which} label={`${d.ticker} candles for the example question, ending ${day(d.day)}.`} height={small ? 340 : 470} header={<strong className="h3">{d.ticker}</strong>} {...drawing} /></div>
      <ol>{rows(d).map(([who, what], i) => <li key={who} className={step > i ? 'done' : ''}><strong>{who}</strong><span>{step > i ? what : step === i && !typing ? 'Working' : 'Waiting'}</span></li>)}</ol></div>
    <div className="dans"><p className={done ? 'done' : ''}>{done ? tidy(d.short).replace(/\.$/, '') : typing ? 'Reading the question' : 'Checking the evidence'}</p>
      <div className="dcheck"><div><b>{step > 4 ? d.kept : 0} of {d.kept}</b><span>sentences passed the fact check</span></div><i aria-hidden><span style={{ transform: `scaleX(${step / 5})` }} /></i>
        <Link className="lk" to={askLink(d.question, d.day)} style={{ textDecoration: 'underline', visibility: done ? 'visible' : 'hidden', fontSize: 18 }}>Ask it yourself</Link></div></div>
  </section>;
}

function FillIn({ text }: { text: string }) {
  const box = useRef<HTMLParagraphElement>(null);
  useEffect(() => {
    if (reduced()) return;
    const words = [...box.current!.children] as HTMLElement[];
    const fill = () => { const r = box.current!.getBoundingClientRect(), vh = window.innerHeight, p = Math.min(1, Math.max(0, (0.85 * vh - r.top) / (0.5 * vh + r.height)));
      words.forEach((w, i) => { w.style.opacity = String(0.14 + 0.86 * Math.min(1, Math.max(0, (p - i / words.length * 0.92) / 0.08))); }); };
    fill(); window.addEventListener('scroll', fill, { passive: true });
    return () => window.removeEventListener('scroll', fill);
  }, []);
  return <section className="sec flat"><p className="fill" ref={box}>{text.split(' ').map((w, i) => <span key={i}>{w} </span>)}</p></section>;
}

function CountUp({ to }: { to: number }) {
  const [v, setV] = useState(to), el = useRef<HTMLElement>(null);
  useEffect(() => {
    if (reduced()) return;
    let frame = 0;
    const seen = new IntersectionObserver(([e]) => {
      if (!e.isIntersecting) return;
      seen.disconnect();
      const start = performance.now() + 300, tick = (now: number) => { const u = Math.max(0, Math.min(1, (now - start) / 1500)); setV(to * (1 - (1 - u) ** 3)); if (u < 1) frame = requestAnimationFrame(tick); };
      setV(0); frame = requestAnimationFrame(tick);
    }, { threshold: 0.4 });
    seen.observe(el.current!);
    return () => { seen.disconnect(); cancelAnimationFrame(frame); setV(to); };
  }, [to]);
  return <b ref={el} aria-label={`${to}%`}>{v.toFixed(1)}%</b>;
}

/** Candles drawn as shapes, so they can drop in one after another. */
function Falling({ data, width, room = 0, include = [], children }: { data: Candle[]; width: number; room?: number; include?: number[]; children?: (y: (p: number) => number, x: number) => React.ReactNode }) {
  const slot = (width - room) / data.length, hi = Math.max(...data.map((c) => c.high), ...include), lo = Math.min(...data.map((c) => c.low), ...include), y = (p: number) => 6 + (hi - p) / (hi - lo) * 238, w = slot * 0.62;
  return <svg viewBox={`0 0 ${width} 250`} aria-hidden>{data.map((c, i) => { const x = (i + 0.5) * slot, a = y(Math.max(c.open, c.close)), b = y(Math.min(c.open, c.close));
    return <g key={c.date} className="cd" style={{ animationDelay: `${i * 0.09}s` }} fill={c.close >= c.open ? UP : DOWN}><rect x={x - 1} y={y(c.high)} width="2" height={y(c.low) - y(c.high)} /><rect x={x - w / 2} y={a} width={w} height={Math.max(3, b - a)} /></g>; })}{children?.(y, width - room)}</svg>;
}

function Tools() {
  const last = examples.spy[examples.spy.length - 1].close, band = examples.range.map((v) => last * (1 + v / 100)), most = Math.max(...examples.flow.flat());
  return <section id="tools" className="sec flat"><h2 data-rv="0" className="t1" style={{ marginBottom: 'clamp(32px,3.4vw,52px)' }}>Go deeper on any part</h2><div className="tg">
    <Link data-rv="0" className="tool" to={link('brief', { day: RESULTS })} style={{ gridColumn: 'span 12' }}><h3>The brief</h3><p>Which of 50 tickers deserve a look, and why. These six led on {day(RESULTS)}.</p>
      <div className="six">{examples.led.map(([t, v], i) => <span key={t} className={`ce ${v < 0 ? 'down' : 'up'}`} style={{ animationDelay: `${i * 0.12}s` }}><strong>{t}</strong>{signed(v)}%</span>)}</div></Link>
    <Link data-rv="0" className="tool" to={link('moves', { t: 'NVDA', day: RESULTS })} style={{ gridColumn: 'span 7' }}><h3>Price moves</h3><p>Split a move into the market, the sector and the stock, and see what came out around it.</p><Falling data={examples.nvda} width={760} /></Link>
    <Link data-rv="90" className="tool" to={link('options', { t: 'SPY', day: FALL })} style={{ gridColumn: 'span 5' }}><h3>Options flow</h3><p>See whether a day’s options trading was unusual, and which way it leaned.</p>
      <svg viewBox="0 0 460 250" aria-hidden>{examples.flow.map(([c, p], i) => <g key={i}><rect className="gr" style={{ animationDelay: `${i * 0.1}s`, transformOrigin: '50% 100%' }} x={i * 67} width="52" y={121 - c / most * 119} height={c / most * 119} fill={UP} /><rect className="gr" style={{ animationDelay: `${i * 0.1}s`, transformOrigin: '50% 0' }} x={i * 67} width="52" y="127" height={p / most * 119} fill={DOWN} /></g>)}</svg></Link>
    <Link data-rv="0" className="tool" to={link('gaps', { t: 'SPY', day: JOBS })} style={{ gridColumn: 'span 5' }}><h3>Opening gap</h3><p>See how likely a large gap is, and where the next open should land.</p>
      <Falling data={examples.spy} width={460} room={120} include={band}>{(y, x) => <rect className="ce" style={{ animationDelay: '1.1s' }} x={x + 4} y={y(band[1])} width="112" height={y(band[0]) - y(band[1])} fill="#0C1317" fillOpacity=".2" stroke="#0C1317" strokeWidth="2" />}</Falling></Link>
    <Link data-rv="90" className="tool" to={link('risk', { t: 'SPY', day: FALL })} style={{ gridColumn: 'span 7' }}><h3>Risk</h3><p>Compare a ticker with its own past three years.</p>
      <svg viewBox="0 0 760 250" aria-hidden>{examples.drivers.map((p, i) => <g key={i}><rect y={8 + i * 50} width="760" height="30" fill="#fff" /><rect className="ce" style={{ animationDelay: `${i * 0.12}s` }} y={8 + i * 50} width={p * 7.6} height="30" fill={p >= 95 ? DOWN : '#F6B4BB'} /></g>)}</svg></Link>
  </div></section>;
}

export default function Landing() {
  const root = useRef<HTMLDivElement>(null), { data: me } = useMe();
  useReveal(root);
  useLayoutEffect(() => { document.title = 'QuantVerse | See why the price moved'; window.scrollTo(0, 0); }, []);
  return <div className="app land" ref={root}>
    <a className="skip" href="#demo">Skip to the example</a>
    <section className="hero3"><Tape />
      <header className="bar3 pad"><Link to="/" className="brand">QuantVerse</Link><nav aria-label="Main"><a className="lk" href="#demo">How it works</a><a className="lk opt" href="#lookups">Lookups</a><a className="lk opt" href="#tools">Tools</a><a className="lk" href="#tests">Test results</a></nav>{me ? <Link className="big" to={`/${me.settings.start_page}`}>Open QuantVerse</Link> : <Link className="big" to="/login">Sign in</Link>}</header>
      <div aria-hidden className="fade3" />
      <h1 className="hh pad"><span className="ln"><span>See why the</span></span> <span className="ln"><span style={{ animationDelay: '.1s' }}>price moved</span></span></h1>
      <p className="cap in pad" style={{ animationDelay: '.25s' }}>Fifty tickers.<br />One place to ask why.</p>
      <div className="foot3 pad"><p className="in" style={{ animationDelay: '.35s' }}>Pick a ticker and a past trading day. Answers use only what was public by the close.</p>
        <div className="in bar" style={{ animationDelay: '.5s', gap: 12 }}><Link className="big" to="/ask">Ask about a day</Link><a className="big o" href="#demo">Watch it work</a></div></div></section>
    <main><Watch />
      <FillIn text="A chart shows the move. QuantVerse looks for the reason." />
      <section id="lookups" className="sec"><h2 data-rv="0" className="t1" style={{ marginBottom: 'clamp(36px,4vw,60px)' }}>Five lookups, one answer</h2><ul>{LOOKUPS.map(([n, x]) => <li key={n} data-rv="0" className="ag"><b>{n}</b><span>{x}</span></li>)}</ul></section>
      <Tools />
      <section id="tests" className="sec flat miss"><h2 className="t1">It publishes its misses too</h2><div><CountUp to={examples.held} /><p>of opens landed inside a range built to hold {examples.meant}%, across eight tickers from 2012 to 2025. <strong>Guessing the direction was no better than quoting the usual rate,</strong> and the app says so.</p></div></section>
      <section className="sec src" style={{ paddingTop: 'clamp(40px,5vw,70px)' }}><h2 data-rv="0" className="t1">Every source has a time</h2><ol>{examples.sources.map((s, i) => { const t = ny(s.at); return <li key={s.title} data-rv={i * 70} className="ev"><strong>{day(t.date)}, {t.time}</strong><span>{s.source}</span><em>{s.title.replace(/\d{4}-\d\d-\d\d/g, (d) => day(d))}</em></li>; })}</ol></section>
      <section aria-label="Questions you can ask" className="mw">{QUESTIONS.map((qs, n) => <div key={n} className={`mq ${n ? 'r' : ''}`}>{[0, 1, 2, 3].flatMap((copy) => qs.map(([q, to]) => <Link key={q + copy} to={to} aria-hidden={copy > 0 || undefined} tabIndex={copy ? -1 : undefined}>{q}</Link>))}</div>)}</section>
      <section className="sec last"><h2 data-rv="0">Pick a day</h2><Link className="big" to="/ask">Ask about a day</Link></section></main>
    <footer className="end"><span>Not investment advice</span><span>Prices from Yahoo Finance. Filings from SEC EDGAR. Releases from FRED and the Federal Reserve. Times are New York.</span></footer>
  </div>;
}
