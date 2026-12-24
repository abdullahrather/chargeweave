import { act, fireEvent, renderRouter, screen, waitFor } from 'expo-router/testing-library';

import type { Ticket } from '@/lib/api/client';
import { clearPhone, closeApp, phone, saveAccount, saveTickets } from '@/lib/phone';
import { loadSession } from '@/lib/session';
import { sync } from '@/lib/sync';

import { firm, ticket, user } from '../test/data';
import { secrets } from '../test/fake-secrets';
import { server, startServer } from '../test/server';

let mockLanguage = 'en';
jest.mock('expo-localization', () => ({ getLocales: () => [{ languageCode: mockLanguage }] }));
jest.mock('expo-secure-store', () => jest.requireActual('../test/fake-secrets'));
jest.mock('expo-sqlite', () => jest.requireActual('../test/fake-sqlite'));
jest.mock('expo-crypto', () => ({ randomUUID: () => jest.requireActual('node:crypto').randomUUID() }));
jest.mock('expo-network', () => ({ addNetworkStateListener: () => ({ remove: () => undefined }) }));

const TICKETS = '/organisations/o1/tickets';
const PATCH = `PATCH ${TICKETS}/t1`;
const CHECK = `PUT ${TICKETS}/t1/steps/p1`;
const NUMBER = `PUT ${TICKETS}/t1/steps/p2`;

const sent = () => server.asked.filter(({ method }) => method !== 'GET').map(({ method, url, body }) => [`${method} ${url.pathname}`, body]);
const has = (path: string, some: Ticket) => {
  server.answers[path] = [200, some];
};
const later = (changes: Partial<Ticket>, minutes = 5): Ticket => ({ ...ticket, changed_at: `2026-12-20T08:${String(minutes).padStart(2, '0')}:00Z`, ...changes });

function online(tickets: Ticket[] = [ticket]) {
  server.answers['/organisations'] = [200, [firm]];
  server.answers[TICKETS] = [200, tickets];
  for (const some of tickets) has(`${TICKETS}/${some.id}`, some);
}

function offline() {
  for (const path of ['/organisations', TICKETS, PATCH, CHECK, NUMBER]) server.answers[path] = 'no connection';
}

/** As if the app had been closed and opened again. */
async function open(at = '/') {
  closeApp();
  await loadSession();
  await renderRouter('./src/app', { initialUrl: at });
}

async function signedIn() {
  secrets.set('token', 'key');
  saveAccount({ user, organisations: [firm], organisation: 'o1' });
  await loadSession();
}

beforeEach(() => {
  mockLanguage = 'en';
  clearPhone();
  secrets.clear();
  startServer({});
  online();
});

// What was still asked for must not reach the next test.
afterEach(async () => {
  await act(async () => sync());
});

test('signs in and shows the tickets', async () => {
  server.answers['POST /auth/sign-in'] = [401, { code: 'invalid_credentials', detail: '' }];
  await open();
  await fireEvent.changeText(await screen.findByLabelText('Email address'), ' mara@example.com ');
  await fireEvent.changeText(screen.getByLabelText('Password'), 'long enough');
  await fireEvent.press(screen.getByRole('button', { name: 'Sign in' }));
  expect(await screen.findByText('The email address or password is wrong.')).toBeOnTheScreen();

  server.answers['POST /auth/sign-in'] = [200, { token: 'key', expires_at: '2027-01-23T00:00:00Z', user }];
  await fireEvent.press(screen.getByRole('button', { name: 'Sign in' }));
  expect(await screen.findByText('Cable is torn')).toBeOnTheScreen();
  expect(screen.getByText('Nordlicht Laden')).toBeOnTheScreen();
  expect(screen.getByText('0 of 2 answered')).toBeOnTheScreen();
  expect(secrets.get('token')).toBe('key');
  expect(server.asked.find(({ url }) => url.pathname === TICKETS)!.url.searchParams.get('mine')).toBe('true');
});

test('somebody with several organisations chooses one, and viewers have none', async () => {
  const other = { id: 'o2', name: 'Leine Energie', role: 'operator' };
  server.answers['/organisations'] = [200, [firm, other, { id: 'o3', name: 'Only to look at', role: 'viewer' }]];
  secrets.set('token', 'key');
  saveAccount({ user, organisations: [], organisation: null });
  await open();
  await fireEvent.press(await screen.findByRole('button', { name: 'Nordlicht Laden' }));
  expect(screen.queryByText('Only to look at')).toBeNull();
  expect(await screen.findByText('Cable is torn')).toBeOnTheScreen();
});

test('works without a connection, also after the app was closed, and sends everything in order', async () => {
  await signedIn();
  saveTickets('o1', [ticket]);
  offline();
  await open('/tickets/t1');
  await fireEvent.press(await screen.findByRole('button', { name: 'Housing undamaged: Fine' }));
  await fireEvent.changeText(screen.getByLabelText('Insulation resistance'), '2,5');
  await fireEvent.press(screen.getByRole('button', { name: 'Save' }));
  await fireEvent.changeText(screen.getByLabelText('Note'), 'New cable fitted');
  await fireEvent.press(screen.getByRole('button', { name: 'Add the note' }));
  await fireEvent.press(screen.getByRole('button', { name: 'Done' }));
  expect(await screen.findByText('4 changes wait to be sent')).toBeOnTheScreen();
  expect(screen.getByLabelText('Note').props.value).toBe('');
  screen.unmount();

  await open('/tickets/t1');
  expect(await screen.findByText('2 of 2 answered')).toBeOnTheScreen();
  expect(screen.getByRole('button', { name: 'Done' })).toBeSelected();
  const ids = phone().changes.map(({ id }) => id);

  server.asked = [];
  const answered = later({ state: 'done', done_at: new Date().toISOString() });
  online([]);
  for (const path of [CHECK, NUMBER, PATCH]) has(path, answered);
  await act(async () => sync());
  expect(sent()).toEqual([
    [CHECK, { value: true }],
    [NUMBER, { value: 2.5 }],
    [PATCH, { id: ids[2], note: 'New cable fitted' }],
    [PATCH, { id: ids[3], state: 'done' }],
  ]);
  expect(phone().changes).toEqual([]);
  // It is no longer listed, but stays for a while.
  expect(screen.getByText('Cable is torn')).toBeOnTheScreen();
});

test('a change that got no answer is sent again with the same id', async () => {
  await signedIn();
  saveTickets('o1', [ticket]);
  server.answers[PATCH] = 'no connection';
  await open('/tickets/t1');
  await fireEvent.press(await screen.findByRole('button', { name: 'Waiting' }));
  await waitFor(() => expect(sent()).toHaveLength(1));
  // Neither a problem of the server nor the page of a hotel's network is a refusal.
  server.answers[PATCH] = [503, {}];
  await act(async () => sync());
  server.answers[PATCH] = [403, '<html>'];
  await act(async () => sync());
  expect(phone().changes).toEqual([expect.objectContaining({ refused: null })]);
  has(PATCH, later({ state: 'waiting' }));
  online([later({ state: 'waiting' })]);
  await act(async () => sync());
  const ids = sent().map(([, body]) => (body as { id: string }).id);
  expect(ids.length).toBeGreaterThanOrEqual(4);
  expect(new Set(ids).size).toBe(1);
  expect(phone().changes).toEqual([]);
});

test('what the server refuses stays until the person decides, and holds back only that ticket', async () => {
  const other = { ...ticket, id: 't2', number: 8, title: 'Paint the posts' };
  await signedIn();
  saveTickets('o1', [ticket, other]);
  online([ticket, other]);
  server.answers[CHECK] = [409, { code: 'ticket_done', detail: '' }];
  has(PATCH, later({}));
  has(`PATCH ${TICKETS}/t2`, { ...other, state: 'waiting' });
  await open('/tickets/t1');
  await fireEvent.press(await screen.findByRole('button', { name: 'Housing undamaged: Not fine' }));
  expect(await screen.findByText('The ticket was already done.')).toBeOnTheScreen();
  expect(screen.getByText('Housing undamaged: Not fine')).toBeOnTheScreen();
  // It doesn't look as if it had been taken.
  expect(screen.getByText('0 of 2 answered')).toBeOnTheScreen();

  await fireEvent.changeText(screen.getByLabelText('Note'), 'Crack in the lid');
  await fireEvent.press(screen.getByRole('button', { name: 'Add the note' }));
  const { work } = jest.requireActual<typeof import('@/lib/sync')>('@/lib/sync');
  await act(async () => {
    work('o1', 't2', { kind: 'change', state: 'waiting' });
    await sync();
  });
  expect(sent().map(([path]) => path)).toEqual([CHECK, `PATCH ${TICKETS}/t2`]);

  // Opened again first, then everything as it was done.
  server.asked = [];
  has(CHECK, later({ state: 'in_progress' }));
  await fireEvent.press(screen.getByRole('button', { name: 'Open the ticket again and send it' }));
  await waitFor(() => expect(phone().changes).toEqual([]));
  expect(sent()).toEqual([
    [PATCH, { id: expect.any(String), state: 'in_progress' }],
    [CHECK, { value: false }],
    [PATCH, { id: expect.any(String), note: 'Crack in the lid' }],
  ]);
});

test('a refused change can be discarded', async () => {
  await signedIn();
  saveTickets('o1', [ticket]);
  server.answers[PATCH] = [409, { code: 'something_new', detail: '' }];
  await open('/tickets/t1');
  await fireEvent.press(await screen.findByRole('button', { name: 'Waiting' }));
  expect(await screen.findByText('The server didn’t take it (something_new).')).toBeOnTheScreen();
  await fireEvent.press(screen.getByRole('button', { name: 'Discard' }));
  await waitFor(() => expect(screen.queryByText('Not accepted')).toBeNull());
  expect(phone().changes).toEqual([]);
});

test('the work outlives a sign-in that has run out, and nobody else gets it', async () => {
  await signedIn();
  saveTickets('o1', [ticket]);
  server.answers[PATCH] = [401, { code: 'not_signed_in', detail: '' }];
  await open('/tickets/t1');
  await fireEvent.press(await screen.findByRole('button', { name: 'Waiting' }));
  await fireEvent.press(await screen.findByRole('button', { name: 'Sign in' }));
  expect(phone().changes).toHaveLength(1);

  server.answers['POST /auth/sign-in'] = [200, { token: 'other', expires_at: '', user: { ...user, id: 'u2' } }];
  await fireEvent.changeText(await screen.findByLabelText('Password'), 'long enough');
  const buttons = () => screen.getAllByRole('button', { name: 'Sign in' });
  await fireEvent.press(buttons().at(-1)!);
  expect(await screen.findByText(/still has the work of Mara Lind/)).toBeOnTheScreen();
  expect(secrets.size).toBe(0);

  server.answers['POST /auth/sign-in'] = [200, { token: 'new', expires_at: '', user }];
  has(PATCH, later({ state: 'waiting' }));
  await fireEvent.press(buttons().at(-1)!);
  await waitFor(() => expect(phone().changes).toEqual([]));
  expect(secrets.get('token')).toBe('new');
});

test('signing out warns about unsent work and leaves nothing behind', async () => {
  await signedIn();
  saveTickets('o1', [ticket]);
  offline();
  await open('/tickets/t1');
  await fireEvent.press(await screen.findByRole('button', { name: 'Waiting' }));
  screen.unmount();
  await open('/account');
  await fireEvent.press(await screen.findByRole('button', { name: 'Sign out' }));
  expect(screen.getByText(/It would be lost/)).toBeOnTheScreen();
  await fireEvent.press(screen.getByRole('button', { name: 'Sign out and lose it' }));
  expect(await screen.findByLabelText('Password')).toBeOnTheScreen();
  closeApp();
  expect(phone()).toEqual({ account: null, copies: [], changes: [], drafts: {}, checkedAt: null });
  expect(secrets.size).toBe(0);
});

test('what was typed is still there after the app was closed, even if the ticket is somebody else’s now', async () => {
  await signedIn();
  saveTickets('o1', [ticket]);
  await open('/tickets/t1');
  await fireEvent.changeText(await screen.findByLabelText('Insulation resistance'), 'abc');
  await fireEvent(screen.getByLabelText('Insulation resistance'), 'endEditing');
  expect(await screen.findByText('That isn’t a number.')).toBeOnTheScreen();
  screen.unmount();
  online([]);
  await open('/tickets/t1');
  await act(async () => sync());
  expect((await screen.findByLabelText('Insulation resistance')).props.value).toBe('abc');
  // Without that the ticket goes.
  await fireEvent.changeText(screen.getByLabelText('Insulation resistance'), '');
  await act(async () => sync());
  expect(await screen.findByText(/isn’t on this phone any more/)).toBeOnTheScreen();
});

test('asks only for tickets that have changed', async () => {
  const other = { ...ticket, id: 't2', number: 8, title: 'Paint the posts' };
  await signedIn();
  saveTickets('o1', [ticket, other]);
  online([ticket, { ...other, title: 'Paint all posts', changed_at: '2026-12-21T08:00:00Z' }]);
  await open();
  expect(await screen.findByText('Paint all posts')).toBeOnTheScreen();
  const stories = server.asked.map(({ url }) => url.pathname).filter((path) => path.startsWith(`${TICKETS}/`));
  expect(new Set(stories)).toEqual(new Set([`${TICKETS}/t2`]));
});

test('speaks German', async () => {
  mockLanguage = 'de';
  await signedIn();
  saveTickets('o1', [{ ...ticket, due_on: '2026-01-05' }]);
  offline();
  await open();
  expect(await screen.findByText('Dringend · Überfällig seit 05.01.2026')).toBeOnTheScreen();
  expect(await screen.findByText(/Keine Verbindung/)).toBeOnTheScreen();
});
