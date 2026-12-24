import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Ticket } from "./api/client";
import { day } from "./units";

export const KINDS = ["repair", "maintenance", "installation"] as const satisfies Ticket["kind"][];
export const PRIORITIES = ["urgent", "high", "normal", "low"] as const satisfies Ticket["priority"][];
export const STATES = ["open", "in_progress", "waiting", "done"] as const satisfies Ticket["state"][];

/** What an entry changed, one sentence for each thing. */
export function describeChanges(t: Dictionary, lang: Locale, changes: Record<string, (string | null)[]>): string[] {
  const words = t.tickets;
  return Object.entries(changes).flatMap(([name, [before, after]]) => {
    // Names of states and the like, in the visitor's language.
    const changed = (what: string, names: Record<string, string>) =>
      fill(words.changed, { what, before: names[before ?? ""] ?? "", after: names[after ?? ""] ?? "" });
    switch (name) {
      case "state":
        return changed(words.state, words.states);
      case "priority":
        return changed(words.priority, words.priorities);
      case "kind":
        return changed(words.kind, words.kinds);
      case "assigned_to":
        return after ? fill(words.given, { name: after }) : fill(words.taken, { name: before ?? "" });
      case "due_on":
        return after ? fill(words.dueOn, { day: day(lang, after) }) : words.dueGone;
      case "checklist":
        return after ? fill(words.listed, { name: after }) : fill(words.unlisted, { name: before ?? "" });
      case "title":
        return fill(words.renamed, { title: after ?? "" });
      case "description":
        return words.described;
      default:
        return [];
    }
  });
}

/** Whether it should have been done before `today`, a day such as "2027-01-08". */
export function isLate({ due_on, state }: Pick<Ticket, "due_on" | "state">, today: string): boolean {
  return state !== "done" && due_on !== null && due_on < today;
}
