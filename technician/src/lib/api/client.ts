import createClient from 'openapi-fetch';

import type { components, paths } from './schema';

/** Without a signal a phone may wait for an answer much longer than anybody wants to. */
const PATIENCE = 20_000;
/** A photo is large, and the signal in a cellar is weak. */
const PATIENCE_FOR_PHOTOS = 180_000;

async function fetchInTime(request: Request): Promise<Response> {
  const patience = request.headers.get('Content-Type') === 'image/jpeg' ? PATIENCE_FOR_PHOTOS : PATIENCE;
  let timer: ReturnType<typeof setTimeout> | undefined;
  const late = new Promise<never>((_, reject) => {
    timer = setTimeout(() => reject(new Error('The API took too long')), patience);
  });
  try {
    // Looked up on each call, so tests can replace fetch.
    return await Promise.race([fetch(request), late]);
  } finally {
    clearTimeout(timer);
  }
}

const apiUrl = (process.env.EXPO_PUBLIC_API_URL || 'http://localhost:8400').replace(/\/+$/, '');

/** Where a photo of a ticket is. Small: 480 pixels at most. */
export const photoUrl = (organisation: string, ticket: string, photo: string, small: boolean) =>
  `${apiUrl}/organisations/${organisation}/tickets/${ticket}/photos/${photo}${small ? '?small=true' : ''}`;

/** The Chargeweave API. For a phone, set EXPO_PUBLIC_API_URL to the computer's address. */
export const api = createClient<paths>({
  baseUrl: apiUrl,
  fetch: fetchInTime,
});

type Schemas = components['schemas'];
export type User = Schemas['Me'];
export type OrganisationOut = Schemas['OrganisationOut'];
export type Organisation = Pick<OrganisationOut, 'id' | 'name' | 'role'> & {
  /** Of a role that the organisation made itself. */
  roleName?: string;
};
type StationOut = Schemas['StationOut'];
/** What the phone keeps of a station. */
export type Station = Pick<StationOut, 'id' | 'name' | 'identity' | 'vendor' | 'model' | 'serial_number' | 'firmware_version'> & {
  /** What its sign says. */
  code: string;
  site: string;
  address: string;
};
/** A ticket in a list, without its story. */
export type TicketRow = Schemas['TicketOut'];
type Story = Schemas['TicketStory'];
/** The values before and after, whose number the client's types lose on the way. */
export type Entry = Omit<Story['entries'][number], 'changes'> & { changes: Record<string, (string | null)[]> };
export type Ticket = Omit<Story, 'entries'> & { entries: Entry[] };
export type TicketState = Ticket['state'];
export type Checklist = Ticket['checklists'][number];
export type Step = Checklist['steps'][number];
export type Photo = Ticket['photos'][number];
export type UsedPart = Ticket['parts'][number];
/** What the phone keeps of a spare part. */
export type Part = Pick<Schemas['PartOut'], 'id' | 'name' | 'stock'> & { number: string | null };
export type PartPlace = Schemas['PlaceOut'];
export type AlarmKind = NonNullable<Ticket['alarm']>['kind'];
