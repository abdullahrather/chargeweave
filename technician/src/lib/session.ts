import * as SecureStore from 'expo-secure-store';
import { openBrowserAsync } from 'expo-web-browser';
import { useSyncExternalStore } from 'react';

import { api, type Organisation, type OrganisationOut, type User } from './api/client';
import { sweepPhotos } from './photo-files';
import { clearPhone, phone, saveAccount } from './phone';

const KEY = 'token';
/** Shows that whoever comes back from the browser began here. Kept because Android may close the app meanwhile. */
const BROWSER = 'browser';

// Undefined until it is read. Null: signed out, or the server doesn't know it any more.
let token: string | null | undefined;
// Whether the last sign-in is over because the organisation wants its own one.
let needsSso = false;
const listeners = new Set<() => void>();

function set(next: string | null) {
  token = next;
  listeners.forEach((listener) => listener());
}

export async function loadSession(): Promise<void> {
  // A phone that can't read it any more, such as after a move to a new one, has to sign in again.
  set(await SecureStore.getItemAsync(KEY).catch(() => null));
}

export const currentToken = () => token ?? null;

export const useToken = () =>
  useSyncExternalStore(
    (listener) => {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    () => token,
  );

export const authorized = (key: string) => ({ Authorization: `Bearer ${key}` });

/** The organisations that somebody can do work for. */
export const workplaces = (all: OrganisationOut[]): Organisation[] =>
  all.filter(({ permissions }) => permissions.includes('tickets.work')).map(({ id, name, role, own_role }) => ({ id, name, role, roleName: own_role?.name }));

export const useNeedsSso = () =>
  useSyncExternalStore(
    (listener) => {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    () => needsSso,
  );

export type SignInProblem =
  | 'wrong'
  | 'notVerified'
  | 'tooMany'
  | 'offline'
  | 'generic'
  | 'somebodyElse'
  | 'ssoUnknown'
  | 'ssoUnreachable'
  | 'ssoFailed'
  | 'ssoNotAllowed';

export async function signIn(email: string, password: string): Promise<SignInProblem | undefined> {
  try {
    const { data, error, response } = await api.POST('/auth/sign-in', { body: { email, password, device_name: 'Chargeweave Field' } });
    if (!data) {
      if (response.status === 429) return 'tooMany';
      if (response.status === 401 || response.status === 422) return 'wrong';
      return error?.code === 'email_not_verified' ? 'notVerified' : 'generic';
    }
    return await enter(data);
  } catch {
    return 'offline';
  }
}

async function enter(data: { token: string; user: User }): Promise<SignInProblem | undefined> {
  const before = phone().account;
  // What is still on the phone is the work of the person before.
  if (before && before.user.id !== data.user.id) {
    void api.POST('/auth/sign-out', { headers: authorized(data.token) }).catch(() => undefined);
    return 'somebodyElse';
  }
  const all = await api.GET('/organisations', { headers: authorized(data.token) });
  if (!all.data) return 'generic';
  await SecureStore.setItemAsync(KEY, data.token);
  keepAccount(data.user, workplaces(all.data));
  needsSso = false;
  set(data.token);
  return undefined;
}

/** Opens the page where the person's organisation keeps its accounts. It leads back to /sign-in of this app. */
export async function startSso(email: string, locale: 'en' | 'de'): Promise<SignInProblem | undefined> {
  try {
    const { data, error, response } = await api.POST('/auth/sso', { body: { email, locale, app: true } });
    if (!data) {
      if (response.status === 429) return 'tooMany';
      if (error?.code === 'sso_unreachable') return 'ssoUnreachable';
      return response.status === 404 || response.status === 422 ? 'ssoUnknown' : 'generic';
    }
    await SecureStore.setItemAsync(BROWSER, data.browser_token);
    await openBrowserAsync(data.url);
    return undefined;
  } catch {
    return 'offline';
  }
}

export async function finishSso(state: string, code?: string): Promise<SignInProblem | undefined> {
  try {
    const browser = await SecureStore.getItemAsync(BROWSER);
    // Without a code the person wasn't signed in there. Without the other, somebody else began it.
    if (!browser || !code) return 'ssoFailed';
    const { data, error, response } = await api.POST('/auth/sso/finish', { body: { state, code, browser_token: browser, device_name: 'Chargeweave Field' } });
    await SecureStore.deleteItemAsync(BROWSER);
    if (data) return await enter(data);
    if (response.status === 429) return 'tooMany';
    if (error?.code === 'sso_unreachable') return 'ssoUnreachable';
    return response.status === 403 || response.status === 409 ? 'ssoNotAllowed' : 'ssoFailed';
  } catch {
    return 'offline';
  }
}

/** The organisation stays chosen as long as the person belongs to it. Somebody with only one has no choice. */
export function keepAccount(user: User, organisations: Organisation[]) {
  const before = phone().account;
  const chosen = organisations.find(({ id }) => id === before?.organisation) ?? (organisations.length === 1 ? organisations[0] : undefined);
  const account = { user, organisations, organisation: chosen?.id ?? null };
  if (JSON.stringify(account) !== JSON.stringify(before)) saveAccount(account);
}

/** The server doesn't take the token any more. The work stays on the phone until the person is back. */
export async function sessionOver(because?: 'sso'): Promise<void> {
  needsSso = because === 'sso';
  set(null);
  await SecureStore.deleteItemAsync(KEY).catch(() => undefined);
}

export async function signOut(): Promise<void> {
  const old = token;
  clearPhone();
  sweepPhotos();
  await sessionOver();
  // Without a connection the token runs out on its own.
  if (old) void api.POST('/auth/sign-out', { headers: authorized(old) }).catch(() => undefined);
}
