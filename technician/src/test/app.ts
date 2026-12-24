import { act, renderRouter } from 'expo-router/testing-library';

import type { Ticket } from '@/lib/api/client';
import { clearPhone, closeApp, saveAccount } from '@/lib/phone';
import { loadSession } from '@/lib/session';
import { sync } from '@/lib/sync';

import { firm, ticket, user } from './data';
import { files } from './fake-files';
import { secrets } from './fake-secrets';
import { language } from './language';
import { server, startServer } from './server';

export const TICKETS = '/organisations/o1/tickets';

/** What was sent to the server, in order. */
export const sent = () => server.asked.filter(({ method }) => method !== 'GET').map(({ method, url, body }) => [`${method} ${url.pathname}`, body]);

/** The ticket as it is some minutes later. */
export const later = (changes: Partial<Ticket>, minutes = 5): Ticket => ({ ...ticket, changed_at: `2026-12-20T08:${String(minutes).padStart(2, '0')}:00Z`, ...changes });

export function online(tickets: Ticket[] = [ticket]) {
  server.answers['/organisations'] = [200, [{ ...firm, permissions: ['tickets.work'] }]];
  server.answers[TICKETS] = [200, tickets];
  for (const some of tickets) server.answers[`${TICKETS}/${some.id}`] = [200, some];
}

/** Without an answer to these and to everything that has been answered so far. */
export function offline(...paths: string[]) {
  for (const path of [...Object.keys(server.answers), ...paths]) server.answers[path] = 'no connection';
}

/** As if the app had been closed and opened again. */
export async function open(at = '/') {
  closeApp();
  await loadSession();
  await renderRouter('./src/app', { initialUrl: at });
}

export async function signedIn() {
  secrets.set('token', 'key');
  saveAccount({ user, organisations: [firm], organisation: 'o1' });
  await loadSession();
}

beforeEach(() => {
  language.code = 'en';
  clearPhone();
  secrets.clear();
  files.clear();
  startServer({});
  online();
});

// What was still asked for must not reach the next test.
afterEach(async () => {
  await act(async () => sync());
});
