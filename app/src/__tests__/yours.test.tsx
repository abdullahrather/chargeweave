import { fireEvent, renderRouter, screen, waitFor } from 'expo-router/testing-library';
import { shareAsync } from 'expo-sharing';
import { act } from 'react';
import { Alert } from 'react-native';

import type { Payment, SiteDetails } from '@/lib/api/client';
import { favourites } from '@/lib/favourites';
import { payments } from '@/lib/payments';

import { files, remote } from '../test/fake-files';
import { server, startServer } from '../test/server';

const mockStore = new Map<string, string>();
jest.mock('expo-localization', () => ({ getLocales: () => [{ languageCode: 'en' }] }));
jest.mock('expo-web-browser', () => ({ openBrowserAsync: jest.fn(), dismissBrowser: jest.fn(async () => undefined) }));
jest.mock('expo-secure-store', () => ({
  getItemAsync: async (key: string) => mockStore.get(key) ?? null,
  setItemAsync: async (key: string, value: string) => void mockStore.set(key, value),
  deleteItemAsync: async (key: string) => void mockStore.delete(key),
}));
jest.mock('expo-file-system', () => jest.requireActual('../test/fake-files'));
jest.mock('expo-sharing', () => ({ shareAsync: jest.fn() }));
jest.mock('expo-camera', () => ({}));
jest.mock('@maplibre/maplibre-react-native', () => jest.requireActual('../test/fake-map'));
jest.mock('expo-location', () => ({ getForegroundPermissionsAsync: async () => ({ granted: false }) }));
Object.assign(jest.requireMock('react-native-reanimated'), jest.requireActual('../test/fake-reanimated'));

const prices = { currency: 'EUR', tax_percent: '19', idle_free_minutes: 0, parts: [{ kind: 'energy', price: '0.5', times: null }] };
const site = {
  id: 'a1',
  organisation: 'Nordlicht Laden',
  name: 'Hafen West',
  address: 'Kai 4, Kiel',
  position: { latitude: 52.4, longitude: 9.7 },
  reserve: 5000,
  stations: [{ code: 'k7m2', name: 'Einfahrt', kilowatts: 150, plug: 'ccs', prices, points: [{ evse: 1, state: 'free' }, { evse: 2, state: 'in_use' }] }],
} as unknown as SiteDetails;

const receipt = (over: Partial<Payment>): Payment => ({
  brand: { name: 'Nordlicht Laden', colours: null, logo: null },
  step: 'paid',
  site: 'Hafen West',
  address: 'Kai 4, Kiel',
  station: 'Einfahrt',
  evse: 1,
  code: 'k7m2',
  created_at: '2027-01-08T17:00:00Z',
  currency: 'EUR',
  reserved: 5000,
  captured: 235,
  refunded: 0,
  plug_in_until: null,
  can_tell_phone: false,
  session: { started_at: '2027-01-08T17:05:00Z', ended_at: '2027-01-08T18:10:00Z', kwh: 4.7, power_w: null, soc: null, cost: null },
  invoices: [
    { id: 'i1', number: 'NL/00001', cancels: null },
    { id: 'i2', number: 'NL/00002', cancels: 'NL/00001' },
  ],
  ...over,
});

function keep(number: number, payment: Payment) {
  mockStore.set('payments', String(number));
  mockStore.set(`payments.${number}`, JSON.stringify({ token: `token-${number}`, url: 'https://pay.test' }));
  mockStore.set(`payments.${number}.seen`, JSON.stringify({ at: '2027-01-08T18:30:00Z', payment }));
}

beforeEach(() => {
  mockStore.clear();
  files.clear();
  remote.clear();
  payments.forget();
  favourites.forget();
  jest.clearAllMocks();
  startServer({ '/guests/sites': [200, { sites: [], more: false }], '/guests/sites/a1': [200, site] });
});

test('keeps a favourite, also without a signal', async () => {
  await renderRouter('./src/app', { initialUrl: '/sites/a1' });
  await fireEvent.press(await screen.findByRole('button', { name: 'Add to favourites' }));
  expect(await screen.findByRole('button', { name: 'Remove from favourites' })).toBeOnTheScreen();

  // The app is closed, and opened again.
  favourites.forget();
  await renderRouter('./src/app', { initialUrl: '/yours' });
  expect(await screen.findByRole('link', { name: /Hafen West.*Kai 4, Kiel.*1 of 2 free/ })).toBeOnTheScreen();

  favourites.forget();
  server.answers['/guests/sites/a1'] = 'no connection';
  await renderRouter('./src/app', { initialUrl: '/yours' });
  const row = await screen.findByRole('link', { name: /Hafen West/ });
  // What was free back then helps nobody.
  await waitFor(() => expect(row).not.toHaveTextContent(/free/));
  await fireEvent.press(row);
  expect(await screen.findByText('No connection to the server. What you see may be out of date.')).toBeOnTheScreen();
  expect(screen.getByText('€0.50 / kWh')).toBeOnTheScreen();
  await fireEvent.press(screen.getByRole('button', { name: 'Remove from favourites' }));
  await waitFor(() => expect(JSON.parse(files.get('file:///document/favourites.json')!)).toEqual([]));
});

test('lists where somebody charged, and removes a receipt', async () => {
  keep(1, receipt({}));
  keep(2, receipt({ step: 'expired', site: 'Never paid' }));
  keep(3, receipt({ site: 'Markthalle', captured: 1000, refunded: 250 }));
  server.answers['/guests/payments/token-3'] = [200, receipt({ site: 'Markthalle', captured: 1000, refunded: 250 })];
  await renderRouter('./src/app');
  await fireEvent.press(await screen.findByRole('button', { name: 'Your charging' }));
  const rows = await screen.findAllByRole('link');
  expect(rows[0]).toHaveTextContent(/Markthalle.*4.70\skWh.*€7.50/);
  expect(rows[1]).toHaveTextContent(/Hafen West.*€2.35/);
  expect(screen.queryByText('Never paid')).toBeNull();

  await fireEvent.press(rows[0]);
  const alert = jest.spyOn(Alert, 'alert').mockImplementation(() => undefined);
  await fireEvent.press(await screen.findByRole('button', { name: 'Remove from this phone' }));
  await act(async () => alert.mock.calls[0][2]![1].onPress!());
  expect(await screen.findByRole('header', { name: 'Your charging' })).toBeOnTheScreen();
  expect(screen.queryByText('Markthalle')).toBeNull();
  expect([...mockStore.keys()].some((key) => key.startsWith('payments.3'))).toBe(false);
  // The next payment doesn't take its number.
  expect(mockStore.get('payments')).toBe('3');
});

test('shares the newest invoice as a file', async () => {
  keep(1, receipt({}));
  server.answers['/guests/payments/token-1'] = [200, receipt({})];
  await renderRouter('./src/app', { initialUrl: '/payments/1' });
  await fireEvent.press(await screen.findByRole('button', { name: 'Share the invoice' }));
  expect(await screen.findByText('The invoice can’t be loaded right now.')).toBeOnTheScreen();
  remote.set('http://localhost:8400/guests/payments/token-1/invoices/i2', '%PDF-');
  await fireEvent.press(screen.getByRole('button', { name: 'Share the invoice' }));
  await waitFor(() => expect(shareAsync).toHaveBeenCalledWith('file:///cache/NL_00002.pdf', expect.objectContaining({ mimeType: 'application/pdf' })));
  expect(screen.queryByText('The invoice can’t be loaded right now.')).toBeNull();
});
