import { fireEvent, renderRouter, screen, waitFor } from 'expo-router/testing-library';
import { openBrowserAsync } from 'expo-web-browser';

import type { Site, SiteDetails } from '@/lib/api/client';

import { camera } from '../test/fake-map';

let mockLanguage = 'en';
let mockGranted = false;
jest.mock('expo-localization', () => ({ getLocales: () => [{ languageCode: mockLanguage }] }));
jest.mock('expo-web-browser', () => ({ openBrowserAsync: jest.fn() }));
jest.mock('@maplibre/maplibre-react-native', () => jest.requireActual('../test/fake-map'));
jest.mock('expo-location', () => ({
  Accuracy: { Balanced: 3 },
  getForegroundPermissionsAsync: async () => ({ granted: false }),
  requestForegroundPermissionsAsync: async () => ({ granted: mockGranted }),
  getLastKnownPositionAsync: async () => null,
  getCurrentPositionAsync: async () => ({ coords: { latitude: 52.37, longitude: 9.73 } }),
}));
// The testing library's own mock of Reanimated comes out empty here, and is already loaded.
Object.assign(jest.requireMock('react-native-reanimated'), jest.requireActual('../test/fake-reanimated'));

const harbour: Site = { id: 'a1', name: 'Hafen West', address: 'Kai 4, Kiel', position: { latitude: 52.4, longitude: 9.7 }, points: 4, free: 1, kilowatts: 150, plugs: ['ccs'] };
const market: Site = { ...harbour, id: 'b2', name: 'Markthalle', position: { latitude: 52.9, longitude: 9.1 }, free: 0, kilowatts: 22, plugs: ['type_2'] };
const prices = { currency: 'EUR', tax_percent: '19', idle_free_minutes: 10, parts: [{ kind: 'energy', price: '0.5', times: null }, { kind: 'idle', price: '6', times: null }] };
const details = {
  id: 'a1',
  organisation: 'Nordlicht Laden',
  name: 'Hafen West',
  address: 'Kai 4, Kiel',
  position: harbour.position,
  reserve: 5000,
  stations: [{ code: 'k7m2', name: 'Einfahrt', kilowatts: 150, plug: 'ccs', prices, points: [{ evse: 1, state: 'free' }, { evse: 2, state: 'in_use' }] }],
} as unknown as SiteDetails;

let asked: URL[];
let answers: Record<string, [number, unknown?] | 'no connection'>;

beforeEach(() => {
  asked = [];
  mockLanguage = 'en';
  mockGranted = false;
  answers = { '/guests/sites': [200, { sites: [harbour, market], more: false }], '/guests/sites/a1': [200, details] };
  jest.clearAllMocks();
  globalThis.fetch = jest.fn(async (request: Request) => {
    const url = new URL(request.url);
    asked.push(url);
    const answer = answers[url.pathname] ?? [500, {}];
    if (answer === 'no connection') throw new TypeError('Network request failed');
    return new Response(JSON.stringify(answer[1] ?? {}), { status: answer[0], headers: { 'Content-Type': 'application/json' } });
  }) as jest.Mock;
});

test('shows the sites in view, and those that fit', async () => {
  await renderRouter('./src/app');
  expect(await screen.findByRole('link', { name: /Hafen West.*1 of 4 free.*CCS · up to 150\skW/ })).toBeOnTheScreen();
  expect(Object.fromEntries(asked[0].searchParams)).toEqual({ west: '9', south: '52', east: '10', north: '53' });
  await fireEvent.press(screen.getByRole('button', { name: 'Free now' }));
  expect(screen.queryByRole('link', { name: /Markthalle/ })).toBeNull();
  await fireEvent.press(screen.getByRole('button', { name: 'Type 2' }));
  expect(screen.getByText(/Nothing here fits/)).toBeOnTheScreen();
  await fireEvent.press(screen.getByRole('button', { name: 'Free now' }));
  expect(screen.getByRole('link', { name: /Markthalle/ })).toBeOnTheScreen();
});

test('leads from the map to the prices and to paying', async () => {
  await renderRouter('./src/app');
  await fireEvent.press(await screen.findByRole('button', { name: 'Hafen West, 1 of 4 free' }));
  expect(await screen.findByRole('header', { name: 'Hafen West' })).toBeOnTheScreen();
  expect(screen.getByText('€0.50 / kWh')).toBeOnTheScreen();
  expect(screen.getByText('€50.00 are reserved on your card. You pay only what it costs.')).toBeOnTheScreen();
  expect(screen.getByText('With 19 % tax. 10 minutes without charging are free.')).toBeOnTheScreen();
  expect(screen.getByRole('link', { name: /Charging point 2.*In use/ })).toBeOnTheScreen();
  await fireEvent.press(screen.getByRole('link', { name: /Charging point 1.*Free/ }));
  expect(openBrowserAsync).toHaveBeenCalledWith('http://localhost:3000/en/charge/k7m2/1');
});

test('asks for the position only when somebody wants it', async () => {
  await renderRouter('./src/app');
  await fireEvent.press(await screen.findByRole('button', { name: 'Near me' }));
  expect(await screen.findByText(/Your position couldn’t be found/)).toBeOnTheScreen();
  expect(camera.flyTo).not.toHaveBeenCalled();
  mockGranted = true;
  await fireEvent.press(screen.getByRole('button', { name: 'Near me' }));
  await waitFor(() => expect(camera.flyTo).toHaveBeenCalledWith(expect.objectContaining({ center: [9.73, 52.37] })));
  expect(screen.queryByText(/Your position couldn’t be found/)).toBeNull();
});

test('says so without a connection, in German', async () => {
  mockLanguage = 'de';
  answers['/guests/sites'] = 'no connection';
  answers['/guests/sites/a1'] = 'no connection';
  await renderRouter('./src/app');
  expect(await screen.findByText(/Keine Verbindung zum Server/)).toBeOnTheScreen();
  await renderRouter('./src/app', { initialUrl: '/sites/a1' });
  expect(await screen.findByText('Das kann gerade nicht geladen werden.')).toBeOnTheScreen();
  answers['/guests/sites/a1'] = [200, details];
  await fireEvent.press(screen.getByRole('button', { name: 'Noch einmal versuchen' }));
  expect(await screen.findByText('Stehen ohne Laden')).toBeOnTheScreen();
});

test('a site where guests can’t pay any more', async () => {
  answers['/guests/sites/a1'] = [404, { code: 'not_found' }];
  await renderRouter('./src/app', { initialUrl: '/sites/a1' });
  expect(await screen.findByText('Guests can’t pay here any more.')).toBeOnTheScreen();
});
