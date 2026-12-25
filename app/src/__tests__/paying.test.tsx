import { fireEvent, renderRouter, screen, waitFor } from 'expo-router/testing-library';
import { openBrowserAsync } from 'expo-web-browser';
import { act } from 'react';
import { Alert, Platform, type AlertButton } from 'react-native';

import type { Cost, Payment } from '@/lib/api/client';
import { pointOf } from '@/lib/code';
import { payments } from '@/lib/payments';

import { server, startServer } from '../test/server';

const mockStore = new Map<string, string>();
let mockStoreWorks = true;
let mockScan: ((code: { data: string }) => void) | undefined;
let mockCamera = { granted: true, canAskAgain: true };
jest.mock('expo-localization', () => ({ getLocales: () => [{ languageCode: 'en' }] }));
jest.mock('expo-web-browser', () => ({ openBrowserAsync: jest.fn(async () => ({ type: 'opened' })), dismissBrowser: jest.fn(async () => undefined) }));
jest.mock('expo-secure-store', () => ({
  getItemAsync: async (key: string) => {
    if (!mockStoreWorks) throw new Error('locked');
    return mockStore.get(key) ?? null;
  },
  setItemAsync: async (key: string, value: string) => void mockStore.set(key, value),
}));
jest.mock('expo-file-system', () => jest.requireActual('../test/fake-files'));
jest.mock('expo-sharing', () => ({ shareAsync: jest.fn() }));
jest.mock('expo-constants', () => ({ __esModule: true, default: { expoConfig: { extra: { push: true } } } }));
let mockAllowed = true;
jest.mock('expo-notifications', () => ({
  AndroidImportance: { HIGH: 4 },
  setNotificationHandler: jest.fn(),
  setNotificationChannelAsync: jest.fn(),
  requestPermissionsAsync: async () => ({ granted: mockAllowed }),
  getDevicePushTokenAsync: async () => ({ type: 'android', data: 'phone-1' }),
  useLastNotificationResponse: () => mockTapped,
}));
let mockTapped: unknown = null;
jest.mock('expo-camera', () => ({
  useCameraPermissions: () => [mockCamera, jest.fn()],
  CameraView: ({ onBarcodeScanned }: { onBarcodeScanned: typeof mockScan }) => {
    mockScan = onBarcodeScanned;
    return null;
  },
}));
jest.mock('@maplibre/maplibre-react-native', () => jest.requireActual('../test/fake-map'));
jest.mock('expo-location', () => ({ getForegroundPermissionsAsync: async () => ({ granted: false }) }));
Object.assign(jest.requireMock('react-native-reanimated'), jest.requireActual('../test/fake-reanimated'));

const prices = { currency: 'EUR', tax_percent: '19', idle_free_minutes: 0, parts: [{ kind: 'energy', price: '0.5', times: null }] };
const point = { organisation: 'Nordlicht Laden', site: 'Hafen West', address: 'Kai 4, Kiel', station: 'Einfahrt', evse: 1, state: 'free', prices, reserve: 5000 };
const cost: Cost = { currency: 'EUR', total: 235, tax: 38, lines: [{ part: 0, kind: 'energy', price: 0.5, quantity: 4.7, amount: 235, spans: [] }] };
const unpaid: Payment = {
  brand: { name: 'Nordlicht Laden', colours: null, logo: null },
  step: 'paying',
  site: 'Hafen West',
  address: 'Kai 4, Kiel',
  station: 'Einfahrt',
  evse: 1,
  code: 'k7m2',
  created_at: '2027-01-08T17:00:00Z',
  currency: 'EUR',
  reserved: 5000,
  captured: 0,
  refunded: 0,
  plug_in_until: null,
  can_tell_phone: false,
  session: null,
  invoices: [],
};
const session = { started_at: '2027-01-08T17:05:00Z', ended_at: null, kwh: 4.7, power_w: 11000, soc: 40, cost };
const charging: Payment = { ...unpaid, step: 'charging', session };
const paid: Payment = {
  ...unpaid,
  step: 'paid',
  captured: 235,
  session: { ...session, ended_at: '2027-01-08T18:10:00Z', power_w: null },
  invoices: [{ id: 'i1', number: 'NL-00001', cancels: null }],
};

const PAY = 'POST /guests/points/k7m2/1/payments';
const ASK = '/guests/payments/secret-token';

/** As if the app had paid once before and was closed since. */
function paidBefore(payment: Payment) {
  mockStore.set('payments', '1');
  mockStore.set('payments.1', JSON.stringify({ token: 'secret-token', url: 'https://pay.test/1' }));
  mockStore.set('payments.1.seen', JSON.stringify({ at: '2027-01-08T17:30:00Z', payment }));
}

let alert: jest.SpyInstance;

beforeEach(() => {
  mockStore.clear();
  mockStoreWorks = true;
  mockAllowed = true;
  mockTapped = null;
  jest.replaceProperty(Platform, 'OS', 'ios');
  mockCamera = { granted: true, canAskAgain: true };
  payments.forget();
  jest.clearAllMocks();
  alert = jest.spyOn(Alert, 'alert').mockImplementation(() => undefined);
  startServer({
    '/guests/sites': [200, { sites: [], more: false }],
    '/guests/points/k7m2/1': [200, point],
    [PAY]: [201, { url: 'https://pay.test/1', token: 'secret-token' }],
    [ASK]: [200, unpaid],
  });
});

test('pays, charges, stops and shows the receipt', async () => {
  await renderRouter('./src/app', { initialUrl: '/charge/k7m2/1' });
  await fireEvent.press(await screen.findByText('I need an invoice for a company'));
  await fireEvent.changeText(screen.getByLabelText('Name and address for the invoice'), 'Kowalski GmbH\nKiel ');
  await fireEvent.press(screen.getByRole('button', { name: 'Reserve €50.00 and charge' }));
  expect(await screen.findByRole('header', { name: 'Waiting for your payment' })).toBeOnTheScreen();
  expect(server.asked.find(({ method }) => method === 'POST')?.body).toEqual({ language: 'en', bill_to: 'Kowalski GmbH\nKiel', app: true });
  expect(openBrowserAsync).toHaveBeenCalledWith('https://pay.test/1');
  expect(JSON.parse(mockStore.get('payments.1')!)).toEqual({ token: 'secret-token', url: 'https://pay.test/1' });

  server.answers[ASK] = [200, charging];
  expect(await screen.findByRole('header', { name: 'Your car is charging' }, { timeout: 4000 })).toBeOnTheScreen();
  expect(screen.getByText('4.70\u00a0kWh')).toBeOnTheScreen();
  expect(screen.getByText('€2.35')).toBeOnTheScreen();
  expect(screen.getByRole('progressbar', { value: { now: 5 } })).toBeOnTheScreen();
  expect(screen.queryByRole('button', { name: 'Go to the payment page' })).toBeNull();

  await fireEvent.press(screen.getByRole('button', { name: 'Stop charging' }));
  const [goOn, stop] = alert.mock.calls[0][2] as AlertButton[];
  expect(goOn.text).toBe('Go on');
  expect(server.asked.some(({ url }) => url.pathname.endsWith('/stop'))).toBe(false);
  server.answers[`POST ${ASK}/stop`] = [202, { ...charging, step: 'stopping' }];
  server.answers[ASK] = [200, paid];
  await act(async () => stop.onPress!());
  expect(await screen.findByRole('header', { name: 'Thank you and have a good trip' }, { timeout: 4000 })).toBeOnTheScreen();
  expect(screen.getByText('€47.65 of what was reserved have been released. Your bank may take a few days to show it.')).toBeOnTheScreen();
  expect(screen.getByText(/1\sh\s5\smin/)).toBeOnTheScreen();

  await fireEvent.press(screen.getByRole('button', { name: 'Invoice NL-00001' }));
  expect(openBrowserAsync).toHaveBeenLastCalledWith('http://localhost:3000/en/guest/secret-token/invoices/i1');
  server.answers[`POST ${ASK}/invoices/email`] = [422, {}];
  await fireEvent.changeText(screen.getByLabelText('Email'), 'mira');
  await fireEvent.press(screen.getByRole('button', { name: 'Send by email' }));
  expect(await screen.findByText('Please check the address.')).toBeOnTheScreen();
  server.answers[`POST ${ASK}/invoices/email`] = [204];
  await fireEvent.press(screen.getByRole('button', { name: 'Send by email' }));
  expect(await screen.findByText('Sent. Please look in your inbox.')).toBeOnTheScreen();
}, 15_000);

test('goes on after the app was closed, also without a signal', async () => {
  paidBefore(charging);
  server.answers[ASK] = 'no connection';
  await renderRouter('./src/app');
  await fireEvent.press(await screen.findByRole('link', { name: /Your car is charging.*4.70\skWh · €2.35/ }));
  expect(await screen.findByText(/This is how it was at \d\d:30/)).toBeOnTheScreen();
  expect(screen.getByText('The car goes on charging without the app.')).toBeOnTheScreen();
  const { onPress } = (await fireEvent.press(screen.getByRole('button', { name: 'Stop charging' })), alert.mock.calls[0][2][1]);
  server.answers[`POST ${ASK}/stop`] = 'no connection';
  await act(async () => onPress());
  expect(await screen.findByText('That didn’t work. Please check your connection and try again.')).toBeOnTheScreen();
});

test('has the phone told when the car is full', async () => {
  jest.replaceProperty(Platform, 'OS', 'android');
  paidBefore(charging);
  server.answers[ASK] = [200, { ...charging, can_tell_phone: true }];
  server.answers[`PUT ${ASK}/phone`] = [204];
  mockAllowed = false;
  await renderRouter('./src/app', { initialUrl: '/payments/1' });
  await fireEvent.press(await screen.findByRole('button', { name: 'Tell me when the car is full' }));
  expect(await screen.findByText(/Notifications are turned off/)).toBeOnTheScreen();
  expect(server.asked.some(({ method }) => method === 'PUT')).toBe(false);
  mockAllowed = true;
  await fireEvent.press(screen.getByRole('button', { name: 'Tell me when the car is full' }));
  expect(await screen.findByText(/This phone hears when the car is full/)).toBeOnTheScreen();
  expect(server.asked.find(({ method }) => method === 'PUT')?.body).toEqual({ phone: 'phone-1' });
  expect(JSON.parse(mockStore.get('payments.1')!)).toMatchObject({ token: 'secret-token', heard: true });

  // Somebody taps the message.
  mockTapped = { notification: { request: { identifier: 'n1' } } };
  await renderRouter('./src/app');
  expect(await screen.findByRole('header', { name: 'Your car is charging' })).toBeOnTheScreen();
});

test('offers no messages if the server or the app can’t send them', async () => {
  paidBefore(charging);
  server.answers[ASK] = [200, { ...charging, can_tell_phone: true }];
  await renderRouter('./src/app', { initialUrl: '/payments/1' });
  await waitFor(() => expect(server.asked.some(({ url }) => url.pathname === ASK)).toBe(true));
  expect(screen.queryByRole('button', { name: /Tell me/ })).toBeNull();
});

test('comes back from paying by link', async () => {
  paidBefore(unpaid);
  server.answers[ASK] = [200, { ...unpaid, step: 'starting', plug_in_until: '2027-01-08T17:45:00Z' }];
  await renderRouter('./src/app', { initialUrl: '/charging' });
  expect(await screen.findByRole('header', { name: 'Plug in now' })).toBeOnTheScreen();
  expect(screen).toHavePathname('/payments/1');
  expect(screen.getByText(/^\d\d:45$/)).toBeOnTheScreen();
});

test('a payment that was forgotten on the server', async () => {
  paidBefore(paid);
  server.answers[ASK] = [404, { code: 'not_found' }];
  await renderRouter('./src/app', { initialUrl: '/payments/1' });
  // What the phone knows stays.
  expect(await screen.findByRole('header', { name: 'Receipt' })).toBeOnTheScreen();
  await renderRouter('./src/app', { initialUrl: '/payments/7' });
  expect(await screen.findByText('This payment isn’t known any more.')).toBeOnTheScreen();
});

test.each([
  [409, 'point_not_free', 'The charging point isn’t free any more.'],
  [429, 'too_many_tries', 'Too many tries. Please wait a few minutes.'],
  [500, undefined, /That didn’t work. Nothing was reserved./],
])('says why paying is refused: %s %s', async (status, code, text) => {
  server.answers[PAY] = [status, { code }];
  await renderRouter('./src/app', { initialUrl: '/charge/k7m2/1' });
  await fireEvent.press(await screen.findByRole('button', { name: /^Reserve/ }));
  expect(await screen.findByText(text)).toBeOnTheScreen();
  expect(openBrowserAsync).not.toHaveBeenCalled();
});

test('begins no payment that the phone can’t remember', async () => {
  mockStoreWorks = false;
  await renderRouter('./src/app', { initialUrl: '/charge/k7m2/1' });
  await fireEvent.press(await screen.findByRole('button', { name: /^Reserve/ }));
  expect(await screen.findByText(/Nothing was reserved/)).toBeOnTheScreen();
  expect(server.asked.some(({ method }) => method === 'POST')).toBe(false);
});

test('offers no payment where none is possible', async () => {
  server.answers['/guests/points/k7m2/1'] = [200, { ...point, state: 'in_use' }];
  await renderRouter('./src/app', { initialUrl: '/charge/k7m2/1' });
  expect(await screen.findByText(/Someone is charging here/)).toBeOnTheScreen();
  expect(screen.queryByRole('button', { name: /^Reserve/ })).toBeNull();
  server.answers['/guests/points/k7m2/1'] = [200, { ...point, reserve: null }];
  await renderRouter('./src/app', { initialUrl: '/charge/k7m2/1' });
  expect(await screen.findByText(/only cards that its operator knows/)).toBeOnTheScreen();
});

test('scans the code on a charging point', async () => {
  await renderRouter('./src/app');
  await fireEvent.press(await screen.findByRole('button', { name: 'Scan the code' }));
  await waitFor(() => expect(mockScan).toBeDefined());
  await act(async () => mockScan!({ data: 'https://example.org/charge/k7m2/1' }));
  expect(await screen.findByText('This isn’t a code for charging here.')).toBeOnTheScreen();
  await act(async () => mockScan!({ data: 'http://localhost:3000/charge/k7m2/1' }));
  expect(await screen.findByRole('header', { name: 'Hafen West' })).toBeOnTheScreen();
});

test('leads to the settings if the camera was forbidden for good', async () => {
  mockCamera = { granted: false, canAskAgain: false };
  await renderRouter('./src/app', { initialUrl: '/scan' });
  expect(await screen.findByRole('button', { name: 'Open the settings' })).toBeOnTheScreen();
  expect(screen.queryByRole('button', { name: 'Allow the camera' })).toBeNull();
});

test('knows its own codes', () => {
  const web = 'http://localhost:3000';
  expect(pointOf(`${web}/charge/k7m2/1`)).toEqual({ code: 'k7m2', evse: '1' });
  expect(pointOf(`${web}/de/charge/k7m2/12/`)).toEqual({ code: 'k7m2', evse: '12' });
  for (const other of [`${web}.example.org/charge/k7m2/1`, `${web}/map`, `${web}/charge/k7m2/1/x`, `${web}/charge/../1`, 'k7m2', '']) expect(pointOf(other)).toBeUndefined();
});
