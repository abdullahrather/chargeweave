import { useSyncExternalStore } from 'react';

import { api, type Ticket } from './api/client';
import { addChange, changeSent, dropChange, markRefused, phone, reopenFirst, saveTickets, type Change, type Work } from './phone';
import { photoFile, sweepPhotos } from './photo-files';
import { authorized, currentToken, keepAccount, sessionOver, workplaces } from './session';

/** What became of the last try to reach the server. */
export type Reach = 'unknown' | 'busy' | 'reached' | 'offline';

let reach: Reach = 'unknown';
const listeners = new Set<() => void>();

function setReach(next: Reach) {
  if (next === reach) return;
  reach = next;
  listeners.forEach((listener) => listener());
}

export const useReach = () =>
  useSyncExternalStore(
    (listener) => {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    () => reach,
  );

/** The server can't be asked now: no connection, or it has a problem of its own. */
class NoAnswer extends Error {}
/** The person has signed out meanwhile, or has to sign in again. */
class Over extends Error {}

type Answer<T> = { data?: T; error?: { code?: string }; response: Response };

/** Asks the server as the person who is signed in. Only what it refuses comes back without data. */
async function ask<T>(token: string, request: (options: { headers: { Authorization: string } }) => Promise<Answer<T>>): Promise<Answer<T>> {
  let answer: Answer<T>;
  try {
    answer = await request({ headers: authorized(token) });
  } catch {
    throw new NoAnswer();
  }
  if (currentToken() !== token) throw new Over();
  const { status } = answer.response;
  if (status >= 500 || status === 429 || status === 408) throw new NoAnswer();
  // What refuses without a reason isn't the API but something in between, such as a hotel's network.
  if (!answer.data && typeof answer.error?.code !== 'string') throw new NoAnswer();
  if (status === 401) {
    await sessionOver();
    throw new Over();
  }
  return answer;
}

/**
 * The next change to send: the oldest one. If the server refuses something about a ticket, what was
 * done to it afterwards waits for the person to decide, because it may depend on it.
 */
export function nextToSend(changes: Change[]): Change | undefined {
  const held = new Set<string>();
  for (const change of changes) {
    if (change.refused !== null) held.add(change.ticket);
    else if (!held.has(change.ticket)) return change;
  }
  return undefined;
}

async function send(token: string, { id, organisation, ticket, work }: Change): Promise<Answer<Ticket>> {
  const path = { organisation_id: organisation, ticket_id: ticket };
  switch (work.kind) {
    case 'change': {
      const { state, note } = work;
      return ask(token, (options) =>
        api.PATCH('/organisations/{organisation_id}/tickets/{ticket_id}', { ...options, params: { path }, body: { id, state, note } }),
      );
    }
    case 'answer': {
      const params = { path: { ...path, step_id: work.step } };
      return ask(token, (options) =>
        api.PUT('/organisations/{organisation_id}/tickets/{ticket_id}/steps/{step_id}', { ...options, params, body: { value: work.value } }),
      );
    }
    case 'photo': {
      const file = photoFile(work.photo);
      if (!file.exists) return { error: { code: 'photo_lost' }, response: new Response() };
      const image = await file.bytes();
      const params = { path: { ...path, photo_id: work.photo }, query: { step_id: work.step ?? undefined } };
      return ask(token, ({ headers }) =>
        api.PUT('/organisations/{organisation_id}/tickets/{ticket_id}/photos/{photo_id}', {
          headers: { ...headers, 'Content-Type': 'image/jpeg' },
          params,
          body: '',
          bodySerializer: () => image,
        }),
      );
    }
    case 'unphoto': {
      const params = { path: { ...path, photo_id: work.photo } };
      return ask(token, (options) => api.DELETE('/organisations/{organisation_id}/tickets/{ticket_id}/photos/{photo_id}', { ...options, params }));
    }
  }
}

async function sendAll(token: string) {
  for (let change = nextToSend(phone().changes); change; change = nextToSend(phone().changes)) {
    const { data, error } = await send(token, change);
    if (data) changeSent(change, data);
    // It is gone, as it should be. Perhaps the answer to the first try got lost.
    else if (change.work.kind === 'unphoto' && error?.code === 'not_found') dropChange(change.id);
    else markRefused(change.id, error?.code ?? 'unknown');
  }
}

const PAGE = 100;
const WEEK = 7 * 24 * 60 * 60 * 1000;

async function refresh(token: string) {
  const { account } = phone();
  if (!account) return;
  const all = await ask(token, (options) => api.GET('/organisations', options));
  if (all.data) keepAccount(account.user, workplaces(all.data));
  const organisation = phone().account?.organisation;
  if (!organisation) return;
  const path = { organisation_id: organisation };
  const listed: { id: string; changed_at: string }[] = [];
  for (let more = true; more; ) {
    const query = { mine: true, limit: PAGE, skip: listed.length };
    const { data } = await ask(token, (options) => api.GET('/organisations/{organisation_id}/tickets', { ...options, params: { path, query } }));
    if (!data) return;
    listed.push(...data);
    more = data.length === PAGE;
  }
  const before = new Map(phone().copies.map(({ ticket }) => [ticket.id, ticket]));
  const tickets: Ticket[] = [];
  for (const { id, changed_at } of listed) {
    const known = before.get(id);
    if (known?.changed_at === changed_at) tickets.push(known);
    else {
      const params = { path: { ...path, ticket_id: id } };
      const { data } = await ask(token, (options) => api.GET('/organisations/{organisation_id}/tickets/{ticket_id}', { ...options, params }));
      if (data) tickets.push(data);
    }
  }
  // Read again: the person may have gone on working in the meantime.
  const { copies, changes, drafts } = phone();
  const there = new Set(tickets.map(({ id }) => id));
  const typed = (id: string) => Boolean(drafts[id]?.trim());
  const stays = (ticket: Ticket) =>
    changes.some((change) => change.ticket === ticket.id) ||
    typed(ticket.id) ||
    ticket.checklists.some(({ steps }) => steps.some((step) => typed(step.id))) ||
    (ticket.done_at !== null && Date.now() - Date.parse(ticket.done_at) < WEEK);
  const others = copies.filter((copy) => copy.organisation === organisation && !there.has(copy.ticket.id) && stays(copy.ticket));
  saveTickets(organisation, [...tickets, ...others.map(({ ticket }) => ticket)]);
}

let running: Promise<void> | undefined;
let wanted = false;

async function run() {
  while (wanted) {
    wanted = false;
    const token = currentToken();
    if (!token) break;
    setReach('busy');
    try {
      // First what the phone knows, or the answer would be older than what the person sees.
      await sendAll(token);
      await refresh(token);
      setReach('reached');
      sweepPhotos();
    } catch (problem) {
      setReach(problem instanceof NoAnswer ? 'offline' : 'unknown');
      if (!(problem instanceof NoAnswer || problem instanceof Over)) throw problem;
    }
  }
}

/** Sends what waits and gets what is new. Never twice at the same time; whoever asks meanwhile gets another turn. */
export function sync(): Promise<void> {
  wanted = true;
  running ??= run().finally(() => (running = undefined));
  return running;
}

/** Keeps what somebody did, then tries to send it. It doesn't matter whether that works now. */
export function work(organisation: string, ticket: string, done: Work, draft?: string) {
  addChange(organisation, ticket, done, draft);
  void sync();
}

export function tryAgain(change: Change) {
  markRefused(change.id, null);
  void sync();
}

export function reopenAndSend({ organisation, ticket }: Change) {
  reopenFirst(organisation, ticket);
  void sync();
}

/** What was done to the ticket afterwards goes on. */
export function giveUp(change: Change) {
  dropChange(change.id);
  void sync();
}
