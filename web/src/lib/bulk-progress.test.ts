import { expect, it } from "vitest";
import { progressOf } from "./bulk-progress";

it("says how far a bulk command is", () => {
  expect(progressOf({ rejected: 1, accepted: 4, queued: 10, waiting: 2, sent: 3, offline: 5 })).toMatchObject({
    all: 25,
    done: 10,
    queued: 10,
    statuses: [
      ["queued", 10],
      ["sent", 5],
      ["accepted", 4],
      ["rejected", 1],
      ["offline", 5],
    ],
  });
});

it("copes with stations that were all deleted", () => {
  expect(progressOf({})).toMatchObject({ all: 0, done: 0, statuses: [] });
});
