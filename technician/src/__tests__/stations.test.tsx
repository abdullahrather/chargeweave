import { act, fireEvent, screen, waitFor } from 'expo-router/testing-library';

import type { Ticket } from '@/lib/api/client';
import { codeIn } from '@/lib/code';
import { phone, saveTickets } from '@/lib/phone';
import { sync } from '@/lib/sync';

import { offline, online, open, sent, signedIn, TICKETS } from '../test/app';
import { ticket } from '../test/data';
import { scanner } from '../test/fake-scanner';
import { server } from '../test/server';

const station = { id: 'c1', site_id: 's1', name: 'Einfahrt', identity: 'CW-1', vendor: 'Voltwerk', model: 'V2', serial_number: null, firmware_version: '1.4', guest_code: 'k7m2p9' };
const other: Ticket = { ...ticket, id: 't2', number: 8, title: 'Paint the posts', assigned_to: 'u9', assignee: 'Jonas Weber' };

function withStations() {
  server.answers['/organisations/o1/sites'] = [200, [{ id: 's1', name: 'Hafen West', address: 'Kai 4, Kiel' }]];
  server.answers['/organisations/o1/stations'] = [200, [station]];
}

beforeEach(() => {
  scanner.granted = true;
});

test('finds the code in the address on a sign', () => {
  expect(codeIn('https://laden.example/de/charge/k7m2p9/1')).toBe('k7m2p9');
  expect(codeIn('http://localhost:3000/charge/k7m2p9/2/')).toBe('k7m2p9');
  expect(codeIn('https://laden.example/charge/k7m2p9')).toBeUndefined();
  expect(codeIn('WIFI:S:Hafen;;')).toBeUndefined();
});

test('scans a sign, shows what is open there, and takes a ticket over', async () => {
  await signedIn();
  withStations();
  await open();
  await fireEvent.press(await screen.findByRole('button', { name: 'Find a station' }));
  await act(async () => scanner.see('https://elsewhere.example/menu'));
  expect(screen.getByText(/isn’t the code of a charging station/)).toBeOnTheScreen();
  server.answers[TICKETS] = [200, [ticket, other]];
  await act(async () => scanner.see('https://laden.example/en/charge/k7m2p9/1'));
  expect(await screen.findByText('Hafen West · Kai 4, Kiel')).toBeOnTheScreen();
  expect(screen.getByText(/Voltwerk V2/)).toBeOnTheScreen();
  expect(await screen.findByText('Done by Jonas Weber')).toBeOnTheScreen();

  const path = `PATCH ${TICKETS}/t2`;
  server.answers[path] = 'no connection';
  await fireEvent.press(screen.getByRole('button', { name: 'Take it over: Paint the posts' }));
  expect(await screen.findByText(/That didn’t work/)).toBeOnTheScreen();
  const taken = { ...other, assigned_to: 'u1', assignee: 'Mara Lind' };
  server.answers[path] = [200, taken];
  online([ticket, taken]);
  await fireEvent.press(screen.getByRole('button', { name: 'Take it over: Paint the posts' }));
  await waitFor(() => expect(phone().copies.map((copy) => copy.ticket.id)).toContain('t2'));
  expect(sent().at(-1)).toEqual([path, { assigned_to: 'u1' }]);
  expect(await screen.findByRole('header', { name: 'Paint the posts' })).toBeOnTheScreen();
});

test('without a connection, a typed code still leads to the station and to one’s own tickets', async () => {
  scanner.granted = false;
  await signedIn();
  withStations();
  await act(async () => sync());
  saveTickets('o1', [ticket]);
  offline();
  await open('/scan');
  expect(await screen.findByRole('button', { name: 'Allow the camera' })).toBeOnTheScreen();
  await fireEvent.changeText(screen.getByLabelText('Code on the sign'), ' K7M2P9 ');
  await fireEvent.press(screen.getByRole('button', { name: 'Find it' }));
  expect(await screen.findByText(/only your own tickets are shown/)).toBeOnTheScreen();
  expect(screen.getByText('Cable is torn')).toBeOnTheScreen();
});

test('asks once more for a code that it doesn’t know', async () => {
  await signedIn();
  server.answers['/organisations/o1/sites'] = [200, []];
  server.answers['/organisations/o1/stations'] = [200, []];
  await act(async () => sync());
  await open('/stations/new1');
  expect(await screen.findByText(/There is no station with the code new1/)).toBeOnTheScreen();
  screen.unmount();
  server.answers['/organisations/o1/stations'] = [200, [{ ...station, guest_code: 'new1' }]];
  await open('/stations/new1');
  expect(await screen.findByText('Einfahrt')).toBeOnTheScreen();
});

test('asks for the stations only once an hour', async () => {
  await signedIn();
  withStations();
  await act(async () => sync());
  await act(async () => sync());
  expect(server.asked.filter(({ url }) => url.pathname.endsWith('/stations'))).toHaveLength(1);
});

test('is up to date although the stations couldn’t be asked for', async () => {
  await signedIn();
  await open();
  await act(async () => sync());
  expect(server.asked.some(({ url }) => url.pathname.endsWith('/sites'))).toBe(true);
  expect(await screen.findByText(/^Up to date/)).toBeOnTheScreen();
});

test('doesn’t say that there is no such station if it couldn’t ask', async () => {
  await signedIn();
  offline();
  await open('/stations/new1');
  expect(await screen.findByText(/the server can’t be asked now/)).toBeOnTheScreen();
  expect(screen.queryByText(/There is no station/)).not.toBeOnTheScreen();
});
