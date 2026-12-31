import { useQuery } from '@tanstack/react-query';
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react';
import { Link, NavLink, useLocation, useSearchParams } from 'react-router';
import { get, Problem, type Asset, type Evidence, type Moves } from './api';
import { close, day, stamp } from './format';
import { useMe, useSignOut } from './me';

const PAGES = [['/brief', 'Brief'], ['/ask', 'Ask'], ['/moves', 'Price moves'], ['/options', 'Options flow'], ['/gaps', 'Opening gap'], ['/risk', 'Risk']];

/** The replay day and tickers live in the address, so a view can be reloaded, shared and carried between pages. */
export function useView(fallback: string) {
  const [params, set] = useSearchParams();
  const tickers = [...new Set((params.get('t') || fallback).toUpperCase().split(/[\s,]+/).filter(Boolean))].slice(0, 6);
  const open = params.get('open')?.toUpperCase();
  return { day: params.get('day') || undefined, tickers, active: open && tickers.includes(open) ? open : tickers[0],
    show: (next: Record<string, string | undefined>, replace = false) => set((old) => {
      const p = new URLSearchParams(old);
      Object.entries(next).forEach(([k, v]) => (v ? p.set(k, v) : p.delete(k)));
      return p;
    }, { replace, preventScrollReset: true }) };
}

/** The tickers a page starts with when the address names none. */
export const useWatchlist = () => useMe().data?.settings.watchlist ?? ['SPY'];

function Account() {
  const { data: me } = useMe(), out = useSignOut(), [open, setOpen] = useState(false), box = useRef<HTMLDivElement>(null), { pathname } = useLocation();
  useEffect(() => setOpen(false), [pathname]);
  useEffect(() => {
    if (!open) return;
    const away = (e: Event) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    const key = (e: KeyboardEvent) => { if (e.key === 'Escape') { setOpen(false); box.current?.querySelector('button')?.focus(); } };
    document.addEventListener('pointerdown', away); document.addEventListener('focusin', away); document.addEventListener('keydown', key);
    return () => { document.removeEventListener('pointerdown', away); document.removeEventListener('focusin', away); document.removeEventListener('keydown', key); };
  }, [open]);
  if (!me) return null;
  return <div className={`account ${open ? 'open' : ''}`} ref={box}><button aria-expanded={open} aria-controls="account" aria-label={`Account of ${me.name}`} onClick={() => setOpen(!open)}><span>{me.name.split(' ')[0]}</span><svg width="12" height="8" viewBox="0 0 12 8" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden><path d="m1 1 5 5 5-5" /></svg></button>
    <ul id="account"><li><NavLink to="/profile">Profile</NavLink></li><li><NavLink to="/settings">Settings</NavLink></li><li><button onClick={() => out.mutate()}>Sign out</button></li></ul></div>;
}

export function Shell({ title, children }: { title: string; children: ReactNode }) {
  const [open, setOpen] = useState(false), { pathname, search } = useLocation(), now = new URLSearchParams(search);
  const keep = new URLSearchParams();
  const ticker = now.get('open') || now.get('t')?.split(',')[0];
  if (now.get('day')) keep.set('day', now.get('day')!);
  if (ticker) keep.set('t', ticker);
  useEffect(() => { document.title = `${title} | QuantVerse`; }, [title]);
  useEffect(() => { setOpen(false); window.scrollTo(0, 0); }, [pathname]);
  return <div className="app">
    <a className="skip" href="#main">Skip to the content</a>
    <header className="top"><Link to="/" className="brand">QuantVerse</Link>
      <button className="btn line menu" aria-expanded={open} aria-controls="nav" onClick={() => setOpen(!open)}>{open ? 'Close' : 'Menu'}</button>
      <nav id="nav" aria-label="Main" className={open ? 'open' : ''}>{PAGES.map(([to, name]) => <NavLink key={to} to={{ pathname: to, search: keep.toString() }}>{name}</NavLink>)}<Account /></nav></header>
    {children}
  </div>;
}

export const useAssets = () => useQuery({ queryKey: ['assets'], queryFn: () => get<Asset[]>('assets'), staleTime: Infinity });
export const useMoves = (ticker: string | undefined, on: string | undefined) => useQuery({ queryKey: ['moves', ticker, on], queryFn: () => get<Moves>(`moves/${ticker}`, { day: on }), enabled: !!ticker });

export function Field({ label, grow = 1, basis = 150, children }: { label: string; grow?: number; basis?: number; children: ReactNode }) {
  return <label className="field" style={{ flex: `${grow} 1 ${basis}px` }}><span>{label}</span>{children}</label>;
}

/** The input row. Fields are uncontrolled and remount when the address changes. */
export function Controls({ button, busy, onSubmit, children }: { button: string; busy?: boolean; onSubmit: (f: Record<string, string>) => void; children: ReactNode }) {
  const submit = (e: FormEvent<HTMLFormElement>) => { e.preventDefault(); onSubmit(Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>); };
  return <form className="controls pad" onSubmit={submit}>{children}<button className="btn" aria-busy={busy}>{button}</button></form>;
}

export function DayInput({ value, first = '2007-01-03' }: { value: string | undefined; first?: string }) {
  const { data } = useAssets(), last = data?.map((a) => a.last_day ?? '').sort().at(-1);
  return <input key={value} type="date" name="day" defaultValue={value} min={first} max={last || undefined} />;
}

export function TickerList() {
  const { data } = useAssets();
  return <datalist id="tickers">{data?.map((a) => <option key={a.ticker} value={a.ticker}>{a.name}</option>)}</datalist>;
}

export function KnownUntil({ report }: { report: { day: string; requested?: string | null; known_until: string } | undefined }) {
  if (!report) return <p className="muted note">&nbsp;</p>;
  const moved = report.requested && report.requested !== report.day;
  return <p className="muted note">{moved && `The market was closed on ${day(report.requested!)}, so this is the session before. `}
    Uses only what was public by the {close(report.known_until)} New York close on {day(report.day)}.</p>;
}

/** Says what is missing and why, and offers the nearest day that has it. */
export function Missing({ error, what, onDay, retry, children }: { error: unknown; what: string; onDay?: (day: string) => void; retry?: () => void; children?: ReactNode }) {
  const problem = error instanceof Problem ? error : new Problem('Something went wrong while reading the answer.');
  return <section className="hero pad" role="alert"><h1 className="h1">{what}</h1><p className="lead">{problem.message}</p>
    <div className="bar">{problem.nearest && onDay && <button className="btn" onClick={() => onDay(problem.nearest!)}>Go to {day(problem.nearest)}</button>}
      {problem.status !== 404 && retry && <button className="btn" onClick={retry}>Try again</button>}{children}</div></section>;
}

export function Sources({ evidence }: { evidence: Evidence[] }) {
  return <section className="pad sources"><h2 className="small muted">Sources</h2><ul>{evidence.map((e) => <li key={e.id}><SourceLink e={e}>{e.title.replace(/\d{4}-\d\d-\d\d/g, (d) => day(d))}</SourceLink> <span className="muted">{e.source}{e.at && `, ${stamp(e.at)}`}</span></li>)}</ul></section>;
}

export function SourceLink({ e, children }: { e: Evidence; children: ReactNode }) {
  return e.url ? <a href={e.url} target="_blank" rel="noreferrer">{children}</a> : <>{children}</>;
}

export function Limits({ items }: { items: string[] }) {
  return <div><h2 className="h2">What this can’t tell you</h2><ul className="rows">{items.map((x) => <li key={x}>{x}</li>)}</ul></div>;
}

export function Tabs({ tickers, active, value, pick }: { tickers: string[]; active: string; value: (t: string) => string; pick: (t: string) => void }) {
  if (tickers.length < 2) return null;
  return <div role="group" aria-label="Ticker" className="tabs">{tickers.map((t) => <button key={t} aria-pressed={t === active} onClick={() => pick(t)}><b>{t}</b><span>{value(t)}</span></button>)}</div>;
}
