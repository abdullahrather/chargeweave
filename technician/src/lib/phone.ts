import { randomUUID } from 'expo-crypto';
import { openDatabaseSync, type SQLiteDatabase } from 'expo-sqlite';
import { useSyncExternalStore } from 'react';

import type { Organisation, Part, PartPlace, Station, Step, Ticket, TicketState, User } from './api/client';

/** Who uses the app, and for whom they work. */
export type Account = { user: User; organisations: Organisation[]; organisation: string | null };

/** What somebody did to a ticket. */
export type Work =
  | { kind: 'change'; state?: TicketState; note?: string }
  | { kind: 'answer'; step: string; value: Step['value'] }
  | { kind: 'photo'; photo: string; step: string | null; width: number; height: number }
  | { kind: 'unphoto'; photo: string }
  | { kind: 'part'; part: string; name: string; number: string | null; place: string; from: string; count: number }
  /** The id of the change that noted it, which is also what the server calls it. */
  | { kind: 'unpart'; use: string; name: string };

/** What a photo is being taken for. */
export type Taking = { organisation: string; ticket: string; step: string | null };

/** Work that the server doesn't have yet. */
export type Change = {
  /** Made on the phone, so that it can be sent again if no answer came. */
  id: string;
  organisation: string;
  ticket: string;
  at: string;
  work: Work;
  /** Why the server didn't take it. Null: it hasn't been asked yet. */
  refused: string | null;
};

/** The stations of an organisation, to find one by its sign. */
export type Stations = { organisation: string; at: string; all: Station[] };

/** The spare parts of an organisation, and where they are. */
export type Parts = { organisation: string; at: string; all: Part[]; places: PartPlace[] };

type Copy = { organisation: string; ticket: Ticket };

type Kept = {
  account: Account | null;
  /** The tickets as the server had them last, in its order. */
  copies: Copy[];
  /** In the order they were made, which is also the one they are sent in. */
  changes: Change[];
  /** What was typed and not saved yet, by the ticket or step it is for. */
  drafts: Record<string, string>;
  stations: Stations | null;
  parts: Parts | null;
  /** Where the person took a part from last, which is mostly their own van. */
  partPlace: string | null;
  /** Kept because Android may close the app while its camera is open. */
  taking: Taking | null;
  /** When the server was last asked with success. */
  checkedAt: string | null;
};

const nothing: Kept = { account: null, copies: [], changes: [], drafts: {}, stations: null, parts: null, partPlace: null, taking: null, checkedAt: null };

let opened: SQLiteDatabase | undefined;
let kept: Kept | undefined;
const listeners = new Set<() => void>();

function database(): SQLiteDatabase {
  if (opened) return opened;
  opened = openDatabaseSync('field.db');
  opened.execSync(`
    PRAGMA journal_mode = WAL;
    CREATE TABLE IF NOT EXISTS facts (name TEXT PRIMARY KEY, value TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS tickets (
      id TEXT PRIMARY KEY, organisation TEXT NOT NULL, place INTEGER NOT NULL, story TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS changes (
      number INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT NOT NULL UNIQUE, organisation TEXT NOT NULL,
      ticket TEXT NOT NULL, at TEXT NOT NULL, work TEXT NOT NULL, refused TEXT
    );
    CREATE TABLE IF NOT EXISTS drafts (id TEXT PRIMARY KEY, text TEXT NOT NULL);
  `);
  return opened;
}

function read(): Kept {
  const db = database();
  const fact = <T>(name: string): T | null => {
    const row = db.getFirstSync<{ value: string }>('SELECT value FROM facts WHERE name = ?', name);
    return row && JSON.parse(row.value);
  };
  return {
    account: fact('account'),
    stations: fact('stations'),
    parts: fact('parts'),
    partPlace: fact('partPlace'),
    taking: fact('taking'),
    checkedAt: fact('checkedAt'),
    copies: db
      .getAllSync<{ organisation: string; story: string }>('SELECT organisation, story FROM tickets ORDER BY place')
      .map(({ organisation, story }) => ({ organisation, ticket: JSON.parse(story) })),
    changes: db
      .getAllSync<Omit<Change, 'work'> & { work: string }>('SELECT id, organisation, ticket, at, work, refused FROM changes ORDER BY number')
      .map((change) => ({ ...change, work: JSON.parse(change.work) })),
    drafts: Object.fromEntries(db.getAllSync<{ id: string; text: string }>('SELECT id, text FROM drafts').map(({ id, text }) => [id, text])),
  };
}

/** Everything the phone keeps, as it is now. */
export const phone = (): Kept => (kept ??= read());

/** The same for a screen, which is drawn again when it changes. */
export const usePhone = (): Kept => useSyncExternalStore(subscribe, phone);

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/** On the disk first: what a screen shows as saved has to be there after a crash too. */
function save(write: (db: SQLiteDatabase) => void, next: Partial<Kept>) {
  const before = phone();
  const db = database();
  db.withTransactionSync(() => write(db));
  kept = { ...before, ...next };
  listeners.forEach((listener) => listener());
}

const writeFact = (db: SQLiteDatabase, name: string, value: unknown) =>
  db.runSync('INSERT OR REPLACE INTO facts (name, value) VALUES (?, ?)', name, JSON.stringify(value));

export const saveAccount = (account: Account) => save((db) => writeFact(db, 'account', account), { account });

export const saveStations = (stations: Stations) => save((db) => writeFact(db, 'stations', stations), { stations });

export const saveParts = (parts: Parts) => save((db) => writeFact(db, 'parts', parts), { parts });

export const setPartPlace = (partPlace: string) => save((db) => writeFact(db, 'partPlace', partPlace), { partPlace });

export const setTaking = (taking: Taking | null) => save((db) => writeFact(db, 'taking', taking), { taking });

const newChange = (organisation: string, ticket: string, work: Work): Change => ({
  id: randomUUID(),
  organisation,
  ticket,
  at: new Date().toISOString(),
  work,
  refused: null,
});

const writeChange = (db: SQLiteDatabase, { id, organisation, ticket, at, work }: Change) =>
  db.runSync(
    'INSERT INTO changes (id, organisation, ticket, at, work) VALUES (?, ?, ?, ?, ?)',
    id,
    organisation,
    ticket,
    at,
    JSON.stringify(work),
  );

/** Work of the person, which is kept until the server has it. The draft that it was made from goes. */
export function addChange(organisation: string, ticket: string, work: Work, draft?: string) {
  const change = newChange(organisation, ticket, work);
  save(
    (db) => {
      writeChange(db, change);
      // Together: neither lost nor there twice.
      if (draft) db.runSync('DELETE FROM drafts WHERE id = ?', draft);
    },
    {
      changes: [...phone().changes, change],
      drafts: Object.fromEntries(Object.entries(phone().drafts).filter(([id]) => id !== draft)),
    },
  );
}

/** Opens a ticket again that was done already, before everything that waits to be done to it. */
export function reopenFirst(organisation: string, ticket: string) {
  const { changes } = phone();
  const waiting = changes.filter((change) => change.ticket === ticket).map((change) => ({ ...change, refused: null }));
  const inOrder = [newChange(organisation, ticket, { kind: 'change', state: 'in_progress' }), ...waiting];
  save(
    (db) => {
      db.runSync('DELETE FROM changes WHERE ticket = ?', ticket);
      inOrder.forEach((change) => writeChange(db, change));
    },
    { changes: [...changes.filter((change) => change.ticket !== ticket), ...inOrder] },
  );
}

/** Says why the server didn't take a change, or with null that it is to be asked again. */
export const markRefused = (id: string, refused: string | null) =>
  save((db) => db.runSync('UPDATE changes SET refused = ? WHERE id = ?', refused, id), {
    changes: phone().changes.map((change) => (change.id === id ? { ...change, refused } : change)),
  });

export const dropChange = (id: string) =>
  save((db) => db.runSync('DELETE FROM changes WHERE id = ?', id), { changes: phone().changes.filter((change) => change.id !== id) });

/** The server has the change. What it made of the ticket takes the place of both. */
export function changeSent({ id, ticket }: Change, story: Ticket) {
  save(
    (db) => {
      db.runSync('DELETE FROM changes WHERE id = ?', id);
      db.runSync('UPDATE tickets SET story = ? WHERE id = ?', JSON.stringify(story), ticket);
    },
    {
      changes: phone().changes.filter((change) => change.id !== id),
      copies: phone().copies.map((copy) => (copy.ticket.id === ticket ? { ...copy, ticket: story } : copy)),
    },
  );
}

/** Takes the place of all tickets of that organisation. */
export function saveTickets(organisation: string, tickets: Ticket[]) {
  const checkedAt = new Date().toISOString();
  save(
    (db) => {
      db.runSync('DELETE FROM tickets WHERE organisation = ?', organisation);
      tickets.forEach((ticket, place) =>
  
        db.runSync('INSERT OR REPLACE INTO tickets (id, organisation, place, story) VALUES (?, ?, ?, ?)', ticket.id, organisation, place, JSON.stringify(ticket)),
      );
      writeFact(db, 'checkedAt', checkedAt);
    },
    { copies: [...phone().copies.filter((copy) => copy.organisation !== organisation), ...tickets.map((ticket) => ({ organisation, ticket }))], checkedAt },
  );
}

/** Adds a ticket that the person has just taken. */
export function addTicket(organisation: string, ticket: Ticket) {
  save(
    (db) =>
      db.runSync('INSERT OR REPLACE INTO tickets (id, organisation, place, story) VALUES (?, ?, ?, ?)', ticket.id, organisation, -1, JSON.stringify(ticket)),
    { copies: [{ organisation, ticket }, ...phone().copies.filter((copy) => copy.ticket.id !== ticket.id)] },
  );
}

export function saveDraft(id: string, text: string) {
  save((db) => db.runSync('INSERT OR REPLACE INTO drafts (id, text) VALUES (?, ?)', id, text), { drafts: { ...phone().drafts, [id]: text } });
}

export function dropDraft(draft: string) {
  save((db) => db.runSync('DELETE FROM drafts WHERE id = ?', draft), {
    drafts: Object.fromEntries(Object.entries(phone().drafts).filter(([id]) => id !== draft)),
  });
}

/** Leaves nothing of the person who signed out. */
export const clearPhone = () => save((db) => db.execSync('DELETE FROM facts; DELETE FROM tickets; DELETE FROM changes; DELETE FROM drafts;'), nothing);

/** Only for tests: as if the app had been closed. */
export function closeApp() {
  kept = undefined;
}
