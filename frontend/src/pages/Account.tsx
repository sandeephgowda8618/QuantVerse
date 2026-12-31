import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useState, type FormEvent, type ReactNode } from 'react';
import { Link, Navigate, Outlet, useLocation, useSearchParams } from 'react-router';
import { change, get, type Health, type Listed, type Preferences, type Session, type User } from '../api';
import { setColours } from '../Candles';
import { day } from '../format';
import { safeNext, useEnter, useMe } from '../me';
import { Missing, Shell, useAssets } from '../shared';

/** Everything but the landing page and the two forms below sits behind this. The API checks again on every call. */
export function Private() {
  const { data: me, error, isPending, refetch } = useMe(), { pathname, search } = useLocation(), enter = useEnter();
  useEffect(() => { const out = () => enter(null); window.addEventListener('signed-out', out); return () => window.removeEventListener('signed-out', out); });
  if (isPending) return null;
  if (error) return <div className="app"><main><Missing error={error} what="QuantVerse is not answering" retry={refetch} /></main></div>;
  if (!me) return <Navigate to={`/login?${new URLSearchParams({ next: pathname + search })}`} replace />;
  setColours(me.settings.candles);
  return <Outlet />;
}

type Fields = Record<string, string>;
/** A form that says what went wrong beside its button, and keeps what was typed. */
function Form({ button, save, done, children, clear }: { button: string; save: (f: Fields) => Promise<unknown>; done?: string; children: ReactNode; clear?: boolean }) {
  const go = useMutation({ mutationFn: ({ f }: { f: Fields; form: HTMLFormElement }) => save(f), onSuccess: (_, { form }) => { if (clear) form.reset(); } });
  const submit = (e: FormEvent<HTMLFormElement>) => { e.preventDefault(); if (!go.isPending) go.mutate({ f: Object.fromEntries(new FormData(e.currentTarget)) as Fields, form: e.currentTarget }); };
  return <form className="form" onSubmit={submit} onChange={() => { if (go.isSuccess || go.isError) go.reset(); }}>{children}<button className="btn" aria-busy={go.isPending}>{button}</button>
    <p role="alert" className="said bad">{go.error?.message}</p><p role="status" className="said">{go.isSuccess ? done : ''}</p></form>;
}

function Input({ label, hint, ...rest }: { label: string; hint?: string } & React.InputHTMLAttributes<HTMLInputElement>) {
  return <label className="field"><span>{label}</span><input required {...rest} />{hint && <small>{hint}</small>}</label>;
}
const EMAIL = { name: 'email', type: 'email', maxLength: 254 } as const, OLD = { type: 'password', autoComplete: 'current-password', maxLength: 200 } as const, NEW = { type: 'password', autoComplete: 'new-password', minLength: 10, maxLength: 200, hint: 'At least 10 characters' } as const;

function Gate({ joining }: { joining: boolean }) {
  const { data: me } = useMe(), enter = useEnter(), [params] = useSearchParams(), next = safeNext(params.get('next')), search = params.size ? `?${params}` : '';
  const health = useQuery({ queryKey: ['health'], queryFn: () => get<Health>('health') }), closed = joining && health.data?.signup === false;
  useEffect(() => { document.title = `${joining ? 'Create an account' : 'Sign in'} | QuantVerse`; }, [joining]);
  if (me) return <Navigate to={next ?? `/${me.settings.start_page}`} replace />;
  return <div className="app"><header className="top"><Link to="/" className="brand">QuantVerse</Link></header>
    <main className="gate pad"><div><h1 className="h1">{joining ? 'Create your account' : 'Sign in to QuantVerse'}</h1>
      <p className="lead">{joining ? 'Your questions and settings are kept with it.' : next ? 'Then you’ll go straight to the page you opened.' : 'Pick up where you left off.'}</p>
      <p>{joining ? 'Already have an account? ' : health.data?.signup === false ? '' : 'New here? '}{(joining || health.data?.signup !== false) && <Link to={{ pathname: joining ? '/login' : '/signup', search }}>{joining ? 'Sign in' : 'Create an account'}</Link>}</p></div>
      {closed ? <p className="lead">New accounts are closed on this server.</p> : <Form key={String(joining)} button={joining ? 'Create account' : 'Sign in'} save={async (f) => enter(await change<User>('POST', joining ? 'auth/signup' : 'auth/login', f))}>
        {joining && <Input label="Name" name="name" autoComplete="name" maxLength={80} />}
        <Input label="Email" autoComplete="username" {...EMAIL} />
        <Input label="Password" name="password" {...(joining ? NEW : OLD)} />
      </Form>}</main></div>;
}
export const Login = () => <Gate joining={false} />;
export const Signup = () => <Gate joining />;

function device(agent: string): string {
  const browser = agent.match(/Edg|OPR|Firefox|Chrome|Safari/)?.[0], system = agent.match(/iPhone|iPad|Android|Windows|Mac OS|Linux/)?.[0];
  return browser ? `${{ Edg: 'Edge', OPR: 'Opera' }[browser] ?? browser}${system ? ` on ${system === 'Mac OS' ? 'Mac' : system}` : ''}` : 'Another program';
}

export function Profile() {
  const me = useMe().data!, client = useQueryClient(), enter = useEnter(), [email, setEmail] = useState(me.email), [closing, setClosing] = useState(false);
  const devices = useQuery({ queryKey: ['sessions'], queryFn: () => get<Session[]>('me/sessions'), staleTime: 0 }), asked = useQuery({ queryKey: ['conversations'], queryFn: () => get<Listed[]>('me/conversations') });
  const others = useMutation({ mutationFn: () => change('DELETE', 'me/sessions'), onSuccess: () => devices.refetch() });
  const forget = useMutation({ mutationFn: (id: string) => change('DELETE', `conversations/${id}`), onSuccess: (_, id) => { client.removeQueries({ queryKey: ['conversation', id] }); asked.refetch(); } });
  return <Shell title="Profile"><main id="main">
    <section className="hero pad"><h1 className="h1">{me.name}</h1><p className="lead">{me.email}</p><p className="muted note">Member since {day(me.created_at)}</p></section>
    <section className="more pad"><div><h2 className="h2">Your questions</h2>{asked.error ? <p role="alert">{asked.error.message}</p> : asked.data?.length === 0 ? <p>Nothing yet. <Link to="/ask">Ask about a day</Link></p>
      : <ul className="list">{asked.data?.map((q) => <li key={q.conversation}><Link to={`/ask?${new URLSearchParams({ c: q.conversation, day: q.day })}`}>{q.question}</Link><span className="muted">{q.short} {q.questions > 1 && `(${q.questions} questions)`}</span><button className="btn line" disabled={forget.isPending} aria-label={`Delete: ${q.question}`} onClick={() => forget.mutate(q.conversation)}>Delete</button></li>)}</ul>}
      {forget.error && <p role="alert" className="said bad">{forget.error.message}</p>}</div>
      <div><h2 className="h2">Your details</h2><Form key={me.email} button="Save details" done="Saved." save={async (f) => client.setQueryData(['me'], await change<User>('PUT', 'me', { ...f, password: f.password || null }))}>
        <Input label="Name" name="name" defaultValue={me.name} autoComplete="name" maxLength={80} /><Input label="Email" autoComplete="email" {...EMAIL} defaultValue={me.email} onChange={(e) => setEmail(e.target.value)} />
        {email.trim().toLowerCase() !== me.email && <Input label="Current password, to change the email" name="password" {...OLD} />}</Form></div></section>
    <section className="more pad"><div><h2 className="h2">Where you’re signed in</h2><ul className="list">{devices.data?.map((s) => <li key={s.id}><strong>{device(s.agent)}</strong><span className="muted">{s.current ? 'This device' : `Last used ${day(s.seen_at)}`}</span></li>)}</ul>
      {(devices.data?.length ?? 0) > 1 && <button className="btn line" onClick={() => others.mutate()}>Sign out everywhere else</button>}{others.error && <p role="alert" className="said bad">{others.error.message}</p>}</div>
      <div><h2 className="h2">Password</h2><Form button="Change password" done="Changed. Other devices were signed out." clear save={async (f) => { await change('POST', 'me/password', f); devices.refetch(); }}>
        <input type="email" name="user" autoComplete="username" value={me.email} readOnly hidden /><Input label="Current password" name="current" {...OLD} /><Input label="New password" name="new" {...NEW} /></Form></div></section>
    <section className="more pad"><div><h2 className="h2">Delete account</h2><p style={{ marginBottom: 18, maxWidth: '56ch' }}>This removes your account, settings and saved questions for good.</p>
      {closing ? <Form button="Delete my account" save={async (f) => { await change('POST', 'me/delete', f); enter(null); }}><Input label="Password" name="password" autoFocus {...OLD} /></Form> : <button className="btn line" onClick={() => setClosing(true)}>Delete account</button>}</div></section>
  </main></Shell>;
}

function Choice({ name, legend, value, options }: { name: string; legend: string; value: string; options: [string, ReactNode][] }) {
  return <fieldset className="choice"><legend>{legend}</legend>{options.map(([v, text]) => <label key={v}><input type="radio" name={name} value={v} defaultChecked={v === value} />{text}</label>)}</fieldset>;
}

export function Settings() {
  const me = useMe().data!, s = me.settings, client = useQueryClient(), assets = useAssets();
  return <Shell title="Settings"><main id="main"><section className="hero pad"><h1 className="h1">Settings</h1><p className="lead">These follow your account to any device.</p></section>
    <section className="pad" style={{ paddingBottom: 64 }}><Form button="Save settings" done="Saved." save={async (f) => {
      const next = { start_page: f.start_page, watchlist: f.watchlist.split(/[\s,]+/).filter(Boolean), chart_days: f.chart_days ? Number(f.chart_days) : null, candles: f.candles, full_team: f.full_team === 'yes' } as Preferences;
      client.setQueryData(['me'], await change<User>('PUT', 'me/settings', next));
    }}>
      <label className="field"><span>Page to open after signing in</span><select name="start_page" defaultValue={s.start_page}>{[['brief', 'Brief'], ['ask', 'Ask'], ['moves', 'Price moves'], ['options', 'Options flow'], ['gaps', 'Opening gap'], ['risk', 'Risk']].map(([v, n]) => <option key={v} value={v}>{n}</option>)}</select></label>
      <label className="field"><span>Your tickers</span><input key={s.watchlist.join()} name="watchlist" defaultValue={s.watchlist.join(', ')} required autoComplete="off" autoCapitalize="characters" /><small>Up to six{assets.data ? ` of the ${assets.data.length} covered` : ''}. Opening gap and Risk start with all of them, Price moves with the first.</small></label>
      <label className="field"><span>Time shown on charts</span><select name="chart_days" defaultValue={s.chart_days ?? ''}><option value="">What suits each page</option><option value="22">1 month</option><option value="45">2 months</option><option value="90">4 months</option></select></label>
      <Choice name="candles" legend="Candle colours" value={s.candles} options={[['green-red', <span key="g">Green up, red down<i style={{ background: '#0E9F6E' }} /><i style={{ background: '#E5384A' }} /></span>], ['blue-orange', <span key="b">Blue up, orange down, easier with colour blindness<i style={{ background: '#2F6FE0' }} /><i style={{ background: '#E07A1F' }} /></span>]]} />
      <Choice name="full_team" legend="Who answers in Ask" value={s.full_team ? 'yes' : 'no'} options={[['no', 'A lead and a writer, about 6 seconds'], ['yes', 'The full agent team, about 30 seconds and no more accurate in our tests']]} />
    </Form></section></main></Shell>;
}
