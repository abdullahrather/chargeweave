import { fireEvent, screen, waitFor } from 'expo-router/testing-library';
import { openBrowserAsync } from 'expo-web-browser';

import { phone, saveTickets } from '@/lib/phone';
import { sync, work } from '@/lib/sync';

import { online, open, sent, signedIn, TICKETS } from '../test/app';
import { ticket, user } from '../test/data';
import { secrets } from '../test/fake-secrets';
import { server } from '../test/server';

jest.mock('expo-web-browser', () => ({ openBrowserAsync: jest.fn(async () => ({ type: 'opened' })), dismissBrowser: jest.fn(async () => undefined) }));

const PATCH = `PATCH ${TICKETS}/t1`;
const session = { token: 'key', expires_at: '2027-01-23T00:00:00Z', user };

test('goes to where the organisation has its accounts, and comes back', async () => {
  server.answers['POST /auth/sso'] = [404, { code: 'sso_unknown', message: '' }];
  await open();
  await fireEvent.changeText(await screen.findByLabelText('Email address'), ' mara@example.com ');
  const button = screen.getByRole('button', { name: 'Sign in with your organisation' });
  await fireEvent.press(button);
  expect(await screen.findByText(/There is no sign-in of an organisation/)).toBeOnTheScreen();
  expect(openBrowserAsync).not.toHaveBeenCalled();

  server.answers['POST /auth/sso'] = [200, { url: 'https://login.example/auth?x', browser_token: 'of this phone' }];
  await fireEvent.press(button);
  await waitFor(() => expect(openBrowserAsync).toHaveBeenCalledWith('https://login.example/auth?x'));
  expect(sent().at(-1)).toEqual(['POST /auth/sso', { email: 'mara@example.com', locale: 'en', app: true }]);

  // Android may have closed the app meanwhile.
  server.answers['POST /auth/sso/finish'] = [200, session];
  await open('/sign-in?state=s.app&code=c');
  expect(await screen.findByText('Cable is torn')).toBeOnTheScreen();
  const finished = sent().filter(([what]) => what === 'POST /auth/sso/finish');
  expect(finished).toEqual([['POST /auth/sso/finish', { state: 's.app', code: 'c', browser_token: 'of this phone', device_name: 'Chargeweave Field' }]]);
  expect(secrets.get('token')).toBe('key');
  expect(secrets.has('browser')).toBe(false);
});

test('a way back that did not begin here is good for nothing', async () => {
  await open('/sign-in?state=s.app&code=c');
  expect(await screen.findByText(/didn’t work or took too long/)).toBeOnTheScreen();
  expect(sent()).toEqual([]);
  await fireEvent.press(screen.getByRole('button', { name: 'Back to signing in' }));
  expect(await screen.findByLabelText('Password')).toBeOnTheScreen();
});

test('says so when the person is no member', async () => {
  secrets.set('browser', 'of this phone');
  server.answers['POST /auth/sso/finish'] = [403, { code: 'sso_not_member', message: '' }];
  await open('/sign-in?state=s.app&code=c');
  expect(await screen.findByText(/you aren’t a member here/)).toBeOnTheScreen();
});

test('work waits while the organisation wants its own sign-in', async () => {
  await signedIn();
  saveTickets('o1', [ticket]);
  server.answers[PATCH] = [403, { code: 'sso_required', message: '' }];
  work('o1', 't1', { kind: 'change', note: 'New cable fitted' });
  await sync();
  await open('/sign-in');
  expect(await screen.findByText(/wants you to sign in with its own accounts/)).toBeOnTheScreen();
  expect(phone().changes).toMatchObject([{ refused: null }]);

  secrets.set('browser', 'of this phone');
  server.answers['POST /auth/sso/finish'] = [200, session];
  online();
  server.answers[PATCH] = [200, ticket];
  await open('/sign-in?state=s.app&code=c');
  await waitFor(() => expect(phone().changes).toEqual([]));
});
