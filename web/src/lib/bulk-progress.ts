import type { Dictionary } from "@/i18n/dictionaries";
import type { BulkOrder, CommandStatus } from "./api/client";
import type { Tone } from "./station-state";

/** In the order they are shown: what is to come, what went well, what didn't. */
export const STATUS_TONES: Record<CommandStatus, Tone> = {
  queued: "off",
  waiting: "active",
  sent: "active",
  accepted: "free",
  scheduled: "free",
  rejected: "danger",
  not_supported: "danger",
  unanswered: "danger",
  offline: "off",
  cancelled: "off",
};

export function progressOf(counts: Partial<Record<CommandStatus, number>>) {
  // Whether it is on its way to the station or has got there makes no difference to people.
  const { waiting = 0, sent = 0, ...others } = counts;
  const shown = { ...others, sent: waiting + sent };
  const statuses = (Object.keys(STATUS_TONES) as CommandStatus[]).flatMap((status) => {
    const count = shown[status as keyof typeof shown] ?? 0;
    return count > 0 ? [[status, count] as const] : [];
  });
  const all = statuses.reduce((sum, [, count]) => sum + count, 0);
  const queued = shown.queued ?? 0;
  const done = all - queued - shown.sent;
  return { all, done, queued, statuses, words: { done: String(done), all: String(all) } };
}

/** What a status on the page stands for. */
export function behind(status: string): CommandStatus[] | undefined {
  if (status === "sent") return ["waiting", "sent"];
  return Object.hasOwn(STATUS_TONES, status) ? [status as CommandStatus] : undefined;
}

export function describeOrder(t: Dictionary, order: BulkOrder): string {
  if (order.kind === "restart") return order.at_once ? t.bulk.restartAtOnce : t.commands.restart;
  return order.available ? t.commands.reopen : t.commands.close;
}
