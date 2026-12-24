import { act, fireEvent, screen } from 'expo-router/testing-library';

import type { Ticket } from '@/lib/api/client';
import { markRefused, phone, saveTickets } from '@/lib/phone';
import { sync } from '@/lib/sync';

import { later, offline, open, sent, signedIn, TICKETS } from '../test/app';
import { ticket } from '../test/data';
import { server } from '../test/server';

const cable = { id: 'k1', name: 'Cable, 5 m', number: 'AB-7', few: 2, count: 5, running_out: false, stock: [{ place_id: 'v1', count: 1 }, { place_id: 'v2', count: 4 }] };
const fuse = { id: 'k2', name: 'Fuse', number: null, few: null, count: 3, running_out: false, stock: [{ place_id: 'v2', count: 3 }] };

function withParts() {
  server.answers['/organisations/o1/sites'] = [200, []];
  server.answers['/organisations/o1/stations'] = [200, []];
  server.answers['/organisations/o1/part-places'] = [200, [{ id: 'v1', name: 'Store' }, { id: 'v2', name: 'Van 1' }]];
  server.answers['/organisations/o1/parts'] = [200, [cable, fuse]];
}

const press = async (name: string) => fireEvent.press(await screen.findByRole('button', { name }));

test('notes a used part without a signal, and sends it later', async () => {
  await signedIn();
  withParts();
  await act(async () => sync());
  offline('/organisations/o1/tickets/t1');
  await open('/tickets/t1');
  await press('Add a spare part');
  await press('Van 1');
  await fireEvent.changeText(screen.getByLabelText('Name or number'), 'ab-7');
  expect(screen.queryByText('Fuse')).not.toBeOnTheScreen();
  await fireEvent.press(screen.getByText('Cable, 5 m'));
  expect(screen.getByText('AB-7 · There: 4')).toBeOnTheScreen();
  await press('One more');
  await press('Add 2');
  expect(await screen.findByText('AB-7 · 2 from Van 1')).toBeOnTheScreen();
  expect(screen.getByText('Cable, 5 m: 2 from Van 1')).toBeOnTheScreen();

  // The van is remembered, and what was taken is no longer in it.
  await open('/parts/t1');
  expect(await screen.findByText('AB-7 · There: 2')).toBeOnTheScreen();

  const { id } = phone().changes[0];
  const used: Ticket = later({ parts: [{ id, part_id: 'k1', part: 'Cable, 5 m', number: 'AB-7', place: 'Van 1', count: 2, at: ticket.created_at, by: 'Mara Lind' }] });
  const path = `${TICKETS}/t1/parts/${id}`;
  server.answers['/organisations'] = [200, []];
  server.answers[`PUT ${path}`] = [200, used];
  await act(async () => sync());
  expect(sent().at(-1)).toEqual([`PUT ${path}`, { part_id: 'k1', place_id: 'v2', count: 2 }]);
  expect(phone().changes).toEqual([]);

  // Put back, although somebody else has done that already.
  await open('/tickets/t1');
  server.answers[`DELETE ${path}`] = [404, { code: 'not_found' }];
  await press('Put it back: Cable, 5 m');
  await act(async () => sync());
  expect(sent().at(-1)?.[0]).toBe(`DELETE ${path}`);
  expect(phone().changes).toEqual([]);
});

test('a part that the server never got is just forgotten', async () => {
  await signedIn();
  withParts();
  await act(async () => sync());
  offline();
  await open('/parts/t1');
  await fireEvent.press(await screen.findByText('Fuse'));
  await press('Add 1');
  await open('/tickets/t1');
  await press('Put it back: Fuse');
  expect(phone().changes).toEqual([]);
  expect(screen.queryByText('Fuse')).not.toBeOnTheScreen();
});

test('counts again after parts were used', async () => {
  await signedIn();
  withParts();
  const asked = () => server.asked.filter(({ url }) => url.pathname.endsWith('/parts')).length;
  await act(async () => sync());
  await act(async () => sync());
  expect(asked()).toBe(1);
  await open('/parts/t1');
  await act(async () => sync());
  const before = asked();
  server.asked = [];
  await fireEvent.press(await screen.findByText('Fuse'));
  globalThis.fetch = answerAnyPut(globalThis.fetch);
  await press('Add 1');
  await act(async () => sync());
  expect(before).toBe(2);
  expect(asked()).toBe(1);
});

/** The id of what was used is made by the app, so its address isn't known beforehand. */
const answerAnyPut = (others: typeof fetch) =>
  (async (request: Request) =>
    request.method === 'PUT' ? new Response(JSON.stringify(later({})), { headers: { 'Content-Type': 'application/json' } }) : others(request)) as typeof fetch;

test('a copy from before there were parts can still be opened', async () => {
  await signedIn();
  const { parts: _, ...old } = ticket;
  saveTickets('o1', [old as Ticket]);
  offline();
  await open('/tickets/t1');
  expect(await screen.findByText('Cable is torn')).toBeOnTheScreen();
  expect(screen.queryByText('Spare parts')).not.toBeOnTheScreen();
});

test('is up to date although the parts couldn’t be asked for', async () => {
  await signedIn();
  withParts();
  server.answers['/organisations/o1/part-places'] = 'no connection';
  await open();
  await act(async () => sync());
  expect(server.asked.some(({ url }) => url.pathname.endsWith('/part-places'))).toBe(true);
  expect(await screen.findByText(/^Up to date/)).toBeOnTheScreen();
});

test('a part that the server refused still counts as there', async () => {
  await signedIn();
  withParts();
  await act(async () => sync());
  offline('/organisations/o1/tickets/t1');
  await open('/parts/t1');
  await press('Van 1');
  await fireEvent.press(await screen.findByText('Fuse'));
  await press('Add 1');
  await open('/parts/t1');
  expect(await screen.findByText('There: 2')).toBeOnTheScreen();
  await act(async () => markRefused(phone().changes[0].id, 'ticket_done'));
  expect(await screen.findByText('There: 3')).toBeOnTheScreen();
});
