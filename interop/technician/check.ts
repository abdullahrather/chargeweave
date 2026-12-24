/** Whether the server has what the technician did without a signal, once and in the order it was done. */
import assert from "node:assert/strict";
import { call } from "../../web/e2e/people.ts";

type Story = {
  state: string;
  photos: { by: string; width: number }[];
  parts: { part: string; place: string; count: number; by: string }[];
  checklists: { steps: { value: unknown; answered_by: string | null }[] }[];
  entries: { by: string; note: string | null; changes: Record<string, [string, string]> }[];
};

const ticket = await call<Story>("GET", process.env.TICKET!, undefined, process.env.TOKEN);
assert.equal(ticket.state, "done");
assert.deepEqual(
  ticket.checklists[0]!.steps.map(({ value, answered_by }) => [value, answered_by]),
  [
    [true, "Mara Lind"],
    [2.5, "Mara Lind"],
    [true, "Mara Lind"],
  ],
);
assert.deepEqual(
  ticket.entries.slice(1).map(({ by, note, changes }) => [by, note ?? changes.state?.[1]]),
  [
    ["Mara Lind", "New cable fitted"],
    ["Mara Lind", "done"],
  ],
);
assert.deepEqual(
  ticket.photos.map(({ by, width }) => [by, width]),
  [["Mara Lind", 1024]],
);
assert.deepEqual(
  ticket.parts.map(({ part, place, count, by }) => [part, place, count, by]),
  [["Cable, 5 m", "Van 1", 2, "Mara Lind"]],
);
console.log("The server has everything, once and in order.");
