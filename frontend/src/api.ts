import type { components } from './api.gen';

/** Responses always include every field, but the schema marks the ones with defaults as optional. */
type Full<T> = T extends object ? { [K in keyof T]-?: Full<T[K]> } : T;
type Schemas = { [K in keyof components['schemas']]: Full<components['schemas'][K]> };
export type Asset = Schemas['Asset'];
export type Brief = Schemas['Brief'];
export type Moves = Schemas['MovesReport'];
export type BigMove = Schemas['BigMove'];
export type Options = Schemas['OptionsReport'];
export type Gaps = Schemas['GapsReport'];
export type Risk = Schemas['RiskReport'];
export type Evidence = Schemas['Evidence'];
export type Finding = Schemas['Finding'];
export type Saved = Schemas['Saved'];
export type Answer = Schemas['TeamAnswer'];
export type Step = Schemas['Step'];
export type User = Schemas['User'];
export type Preferences = Schemas['Preferences'];
export type Session = Schemas['Session'];
export type Listed = Schemas['Listed'];
export type Health = Schemas['Health'];
export type Price = Moves['prices'][number];

/** The API says why something is missing, and often the nearest day that has it. */
export class Problem extends Error {
  constructor(reason: string, readonly nearest: string | null = null, readonly status = 0) { super(reason); }
}

async function check(response: Response): Promise<Response> {
  if (response.ok) return response;
  const body = await response.json().catch(() => null);
  const invalid = Array.isArray(body?.detail) ? body.detail[0]?.msg.replace(/^Value error, /, '') : body?.detail;
  if (response.status === 401 && !new URL(response.url).pathname.startsWith('/v1/auth/')) window.dispatchEvent(new Event('signed-out'));
  throw new Problem(body?.reason ?? invalid ?? 'The API is not answering. Start it with: docker compose up -d', body?.nearest_date, response.status);
}

function send(path: string, init?: RequestInit): Promise<Response> {
  return fetch(`/v1/${path}`, init).catch((e) => {
    if (e.name === 'AbortError') throw e;
    throw new Problem('The API is not answering. Start it with: docker compose up -d');
  }).then(check);
}

export async function get<T>(path: string, params: Record<string, string | undefined> = {}): Promise<T> {
  const query = new URLSearchParams(Object.entries(params).filter((p): p is [string, string] => !!p[1])).toString();
  return (await send(path + (query && `?${query}`))).json();
}

/** Sends a change. Resolves to undefined when the API has nothing to say back. */
export async function change<T = void>(method: 'POST' | 'PUT' | 'DELETE', path: string, body?: unknown): Promise<T> {
  const response = await send(path, { method, ...(body !== undefined && { headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) }) });
  return response.status === 204 ? undefined as T : response.json();
}

/** Server-sent events from a POST, which EventSource cannot do. */
export async function* events(body: ReadableStream<Uint8Array>): AsyncGenerator<{ event: string; data: unknown }> {
  const reader = body.getReader(), decoder = new TextDecoder();
  let text = '';
  try {
    for (;;) {
      const { value, done } = await reader.read();
      text += decoder.decode(value, { stream: !done });
      const parts = text.split('\n\n');
      text = parts.pop()!;
      for (const part of parts) {
        const field = (name: string) => part.split('\n').find((l) => l.startsWith(`${name}: `))?.slice(name.length + 2);
        const data = field('data');
        if (data) yield { event: field('event') ?? 'message', data: JSON.parse(data) };
      }
      if (done) return;
    }
  } finally { reader.cancel().catch(() => {}); }
}

export async function ask(question: { question: string; day?: string; conversation?: string; full_team?: boolean }, onStep: (s: Step) => void, signal: AbortSignal): Promise<Saved> {
  const response = await send('ask/stream', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(question), signal });
  for await (const { event, data } of events(response.body!)) {
    if (event === 'step') onStep(data as Step);
    else if (event === 'answer') return data as Saved;
    else if (event === 'error') throw new Problem((data as { reason: string }).reason);
  }
  throw new Problem('The answer stopped before it finished. Please ask again.');
}
