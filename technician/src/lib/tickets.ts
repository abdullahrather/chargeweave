import type { Part, Photo, Step, Ticket } from './api/client';
import type { Change } from './phone';

/** The ticket with what was done to it on this phone, also what the server doesn't have yet. */
export function withChanges(ticket: Ticket, changes: Change[], me: string): Ticket {
  return changes
    .filter((change) => change.ticket === ticket.id && change.refused === null)
    .reduce((now, { id: change, work, at }) => {
      if (work.kind === 'change') {
        if (!work.state) return now;
        return { ...now, state: work.state, done_at: work.state === 'done' ? (now.done_at ?? at) : null };
      }
      if (work.kind === 'photo') {
        const { photo: id, step: step_id, width, height } = work;
        return withPhotos(now, [...now.photos, { id, step_id, at, by: me, width, height }]);
      }
      if (work.kind === 'unphoto') return withPhotos(now, now.photos.filter(({ id }) => id !== work.photo));
      // A copy that an older version of the app kept has no parts.
      const used = now.parts ?? [];
      if (work.kind === 'part') {
        const { part: part_id, name: part, number, from: place, count } = work;
        return { ...now, parts: [...used, { id: change, part_id, part, number, place, count, at, by: me }] };
      }
      if (work.kind === 'unpart') return { ...now, parts: used.filter(({ id }) => id !== work.use) };
      const answered = work.value === null ? { answered_at: null, answered_by: null } : { answered_at: at, answered_by: me };
      const steps = (all: Step[]) => all.map((step) => (step.id === work.step ? { ...step, value: work.value, ...answered } : step));
      return { ...now, checklists: now.checklists.map((checklist) => ({ ...checklist, steps: steps(checklist.steps) })) };
    }, ticket);
}

/** The answer to a step that asks for a photo is that there is one. */
function withPhotos(ticket: Ticket, photos: Photo[]): Ticket {
  const steps = (all: Step[]) =>
    all.map((step) => {
      const latest = step.answer === 'photo' ? photos.findLast(({ step_id }) => step_id === step.id) : undefined;
      if (step.answer !== 'photo' || Boolean(latest) === Boolean(step.value)) return step;
      return { ...step, value: latest ? true : null, answered_at: latest?.at ?? null, answered_by: latest?.by ?? null };
    });
  return { ...ticket, photos, checklists: ticket.checklists.map((checklist) => ({ ...checklist, steps: steps(checklist.steps) })) };
}

/** How many of a part should be in a place, without those the server doesn't know about yet. */
export function countIn({ id, stock }: Part, place: string, changes: Change[]): number {
  const known = stock.find(({ place_id }) => place_id === place)?.count ?? 0;
  return changes
    .filter(({ refused }) => refused === null)
    .reduce((left, { work }) => (work.kind === 'part' && work.part === id && work.place === place ? left - work.count : left), known);
}

/** How far a checklist is, and how many checks found something wrong. */
export const progressOf = (steps: Step[]) => ({
  all: steps.length,
  answered: steps.filter(({ value }) => value !== null).length,
  wrong: steps.filter(({ value }) => value === false).length,
  missing: steps.filter(({ value, required }) => required && value === null).length,
});

/** What was typed as the API takes it. Null takes an answer back, undefined can't be sent. */
export function readAnswer(kind: 'number' | 'text', typed: string): string | number | null | undefined {
  const text = typed.trim();
  if (!text) return null;
  if (kind === 'text') return text;
  const number = text.replace(',', '.').replace('−', '-');
  return /^-?\d+(\.\d+)?$/.test(number) ? Number(number) : undefined;
}

/** Whether the day it was due on is over, by the phone's calendar. */
export function isLate({ due_on, state }: Pick<Ticket, 'due_on' | 'state'>, now = new Date()): boolean {
  const two = (value: number) => String(value).padStart(2, '0');
  return due_on !== null && state !== 'done' && due_on < `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;
}
