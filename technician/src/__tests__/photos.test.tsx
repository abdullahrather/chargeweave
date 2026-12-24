import { act, fireEvent, screen, waitFor } from 'expo-router/testing-library';

import type { Photo, Ticket } from '@/lib/api/client';
import { phone, saveTickets } from '@/lib/phone';
import { fitting } from '@/lib/photos';
import { sync } from '@/lib/sync';

import { later, offline, online, open, sent, signedIn, TICKETS } from '../test/app';
import { ticket as plain } from '../test/data';
import { camera } from '../test/fake-camera';
import { files } from '../test/fake-files';
import { server } from '../test/server';

const step = { id: 'p3', text: 'The socket', answer: 'photo' as const, unit: null, required: true, value: null, answered_at: null, answered_by: null };
const ticket: Ticket = { ...plain, checklists: [{ id: 'l1', name: 'After a repair', steps: [step] }] };
const there: Photo = { id: 'f1', step_id: null, at: '2026-12-20T09:00:00Z', by: 'Jonas Weber', width: 800, height: 600 };

const waiting = () => phone().changes.flatMap(({ work }) => (work.kind === 'photo' ? [work] : []));

beforeEach(() => {
  Object.assign(camera, { granted: true, width: 4000, height: 3000, closesApp: false, pending: null });
});

async function openTicket(some = ticket) {
  await signedIn();
  saveTickets('o1', [some]);
  online([some]);
  await open('/tickets/t1');
}

test('photos are made smaller, wait on the phone, and are sent with the step they belong to', async () => {
  await openTicket();
  offline();
  expect(await screen.findByText('Before it is done, 1 required step needs an answer.')).toBeOnTheScreen();
  await fireEvent.press(screen.getByRole('button', { name: 'Take a photo: The socket' }));
  expect(await screen.findByRole('imagebutton', { name: 'Open photo 1: The socket' })).toBeOnTheScreen();
  // The photo is the answer.
  expect(screen.getByText('1 of 1 answered')).toBeOnTheScreen();
  expect(screen.getByRole('button', { name: 'Done' })).toBeEnabled();
  const [{ photo }] = waiting();
  expect([...files]).toEqual([[`file:///document/photos/${photo}.jpg`, '2000x1500']]);
  screen.unmount();

  await open('/tickets/t1');
  expect(await screen.findByRole('imagebutton', { name: 'Open photo 1: The socket' })).toBeOnTheScreen();
  const path = `PUT ${TICKETS}/t1/photos/${photo}`;
  const answer = later({ photos: [{ ...there, id: photo, step_id: 'p3' }] });
  server.answers = { [path]: [200, answer] };
  online([answer]);
  await act(async () => sync());
  const [request] = server.asked.filter(({ method, url }) => `${method} ${url.pathname}` === path);
  expect(request.url.searchParams.get('step_id')).toBe('p3');
  expect(request.body).toBe('2000x1500');
  // The server has it now.
  expect(phone().changes).toEqual([]);
  expect(files.size).toBe(0);
});

test('small photos stay as large as they are', () => {
  expect(fitting(1600, 1200)).toBeUndefined();
  expect(fitting(3000, 4000)).toEqual({ height: 2000 });
});

test('several photos can be chosen for the ticket, and one deleted before it is sent', async () => {
  await openTicket();
  offline();
  await fireEvent.press(await screen.findByRole('button', { name: 'Choose photos' }));
  await fireEvent.press(await screen.findByRole('imagebutton', { name: 'Open photo 2' }));
  await fireEvent.press(screen.getByRole('button', { name: 'Delete the photo' }));
  await waitFor(() => expect(screen.queryByRole('imagebutton', { name: 'Open photo 2' })).toBeNull());
  expect(waiting()).toHaveLength(1);
  expect(waiting()[0].step).toBeNull();
  expect(sent().filter(([path]) => String(path).startsWith('DELETE'))).toEqual([]);
});

test('a photo that the server has is deleted there, also if somebody else was faster', async () => {
  await openTicket({ ...ticket, photos: [there] });
  const path = `DELETE ${TICKETS}/t1/photos/f1`;
  server.answers[path] = [404, { code: 'not_found', detail: '' }];
  await fireEvent.press(await screen.findByRole('imagebutton', { name: 'Open photo 1' }));
  const picture = screen.getByLabelText('Photos');
  expect(picture.props.source).toEqual({ uri: `http://localhost:8400${TICKETS}/t1/photos/f1`, headers: { Authorization: 'Bearer key' } });
  await fireEvent.press(screen.getByRole('button', { name: 'Delete the photo' }));
  await waitFor(() => expect(sent()).toEqual([[path, null]]));
  await waitFor(() => expect(phone().changes).toEqual([]));
});

test('a photo isn’t lost if Android closes the app while the camera is open', async () => {
  await openTicket();
  offline();
  camera.closesApp = true;
  await fireEvent.press(await screen.findByRole('button', { name: 'Take a photo: The socket' }));
  await waitFor(() => expect(camera.pending).not.toBeNull());
  screen.unmount();
  await open('/tickets/t1');
  expect(await screen.findByRole('imagebutton', { name: 'Open photo 1: The socket' })).toBeOnTheScreen();
  expect(phone().taking).toBeNull();
});

test('says so if the camera isn’t allowed', async () => {
  camera.granted = false;
  await openTicket();
  await fireEvent.press(await screen.findByRole('button', { name: 'Take a photo' }));
  expect(await screen.findByText(/The camera isn’t allowed/)).toBeOnTheScreen();
  expect(phone().changes).toEqual([]);
});
