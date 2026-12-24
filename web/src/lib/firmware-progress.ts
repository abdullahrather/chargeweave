import type { FirmwareCampaign, FirmwareUpdate } from "./api/client";
import type { Tone } from "./station-state";

type Status = FirmwareUpdate["status"];

/** In the order they are shown: what is to come, what is going on, how it ended. */
export const UPDATE_TONES: Record<Status, Tone> = {
  waiting: "off",
  asked: "active",
  downloading: "active",
  installing: "active",
  done: "free",
  failed: "danger",
  cancelled: "off",
};

export function updateStatus(value: string): Status | undefined {
  return Object.hasOwn(UPDATE_TONES, value) ? (value as Status) : undefined;
}

export function progressOf(counts: FirmwareCampaign["counts"]) {
  const statuses = (Object.keys(UPDATE_TONES) as Status[]).flatMap((status) => {
    const count = counts[status] ?? 0;
    return count > 0 ? [[status, count] as const] : [];
  });
  const all = statuses.reduce((sum, [, count]) => sum + count, 0);
  const { done = 0, failed = 0 } = counts;
  return { all, done, failed, statuses, words: { done: String(done), all: String(all) } };
}

export function isOver(campaign: FirmwareCampaign): boolean {
  return Boolean(campaign.finished_at || campaign.stopped_at);
}

/** Percentages as people write them, "1, 10, 50, 100", or null if they don't rise to 100. */
export function readWaves(text: string): number[] | null {
  const waves = text
    .split(/[\s,;%]+/)
    .filter(Boolean)
    .map((part) => (/^\d{1,3}$/.test(part) ? Number(part) : NaN));
  const rising = waves.every((wave, i) => wave > (waves[i - 1] ?? 0));
  return rising && waves.at(-1) === 100 && waves.length <= 10 ? waves : null;
}
