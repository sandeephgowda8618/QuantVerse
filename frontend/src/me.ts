import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { change, get, Problem, type User } from './api';

/** The signed-in user, or null for a stranger. */
export const useMe = () => useQuery<User | null>({ queryKey: ['me'], staleTime: Infinity,
  queryFn: () => get<User>('me').catch((e) => { if (e instanceof Problem && e.status === 401) return null; throw e; }) });

/** Switching user drops everything the last one loaded. */
export function useEnter() {
  const client = useQueryClient();
  return (user: User | null) => { client.removeQueries({ predicate: (q) => q.queryKey[0] !== 'me' }); client.setQueryData(['me'], user); };
}

export function useSignOut() {
  const enter = useEnter();
  return useMutation({ mutationFn: () => change('POST', 'auth/logout'), onSuccess: () => enter(null) });
}

/** Only paths inside this app, so a crafted link cannot send someone elsewhere after signing in. */
export function safeNext(next: string | null): string | null {
  if (!next?.startsWith('/') || /^\/[/\\]/.test(next)) return null;
  const url = new URL(next, 'http://app.invalid');
  return url.host === 'app.invalid' && !/^\/(login|signup)\b/.test(url.pathname) ? url.pathname + url.search : null;
}
