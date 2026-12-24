import createClient from 'openapi-fetch';

import type { components, paths } from './schema';

/** Without a signal a phone may wait for an answer much longer than anybody wants to. */
const PATIENCE = 20_000;

async function fetchInTime(request: Request): Promise<Response> {
  let timer: ReturnType<typeof setTimeout> | undefined;
  const late = new Promise<never>((_, reject) => {
    timer = setTimeout(() => reject(new Error('The API took too long')), PATIENCE);
  });
  try {
    // Looked up on each call, so tests can replace fetch.
    return await Promise.race([fetch(request), late]);
  } finally {
    clearTimeout(timer);
  }
}

/** The Chargeweave API. For a phone, set EXPO_PUBLIC_API_URL to the computer's address. */
export const api = createClient<paths>({
  baseUrl: (process.env.EXPO_PUBLIC_API_URL || 'http://localhost:8400').replace(/\/+$/, ''),
  fetch: fetchInTime,
});

type Schemas = components['schemas'];
export type User = Schemas['Me'];
export type Organisation = Pick<Schemas['OrganisationOut'], 'id' | 'name' | 'role'>;
type Story = Schemas['TicketStory'];
/** The values before and after, whose number the client's types lose on the way. */
export type Entry = Omit<Story['entries'][number], 'changes'> & { changes: Record<string, (string | null)[]> };
export type Ticket = Omit<Story, 'entries'> & { entries: Entry[] };
export type TicketState = Ticket['state'];
export type Checklist = Ticket['checklists'][number];
export type Step = Checklist['steps'][number];
export type AlarmKind = NonNullable<Ticket['alarm']>['kind'];
