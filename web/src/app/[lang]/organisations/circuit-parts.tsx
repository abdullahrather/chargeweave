import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Circuit, CircuitPower, PointPower } from "@/lib/api/client";
import type { Tone } from "@/lib/station-state";
import { amps } from "@/lib/units";
import { State } from "./state";

const PHASES = ["L1", "L2", "L3"];

/** What each phase of a circuit carries, and what it could carry if every car took all it may. */
export function Phases({ t, lang, circuit, power }: { t: Dictionary; lang: Locale; circuit: Circuit; power: CircuitPower }) {
  const share = (value: number) => `${Math.min(100, Math.max(0, (100 * value) / circuit.amps))}%`;
  return (
    <ul className="flex flex-col gap-2 text-sm">
      {PHASES.map((phase, index) => {
        const [used, given] = [power.used[index], power.given[index]];
        const tooMuch = used > circuit.amps;
        return (
          <li key={phase} className="grid grid-cols-[1.5rem_minmax(0,1fr)_4.5rem] items-center gap-3">
            <span className="text-muted">{phase}</span>
            <span aria-hidden className="relative h-2.5 overflow-hidden rounded-full bg-hover">
              <span className="absolute inset-y-0 start-0 rounded-full bg-primary/30 transition-[width] duration-700 motion-reduce:transition-none" style={{ width: share(given) }} />
              <span
                className={`absolute inset-y-0 start-0 rounded-full transition-[width] duration-700 motion-reduce:transition-none ${tooMuch ? "bg-danger" : "bg-primary"}`}
                style={{ width: share(used) }}
              />
            </span>
            <span className={`text-end font-medium tabular-nums ${tooMuch ? "text-danger" : ""}`}>
              {amps(lang, used)}
              <span className="sr-only">, {fill(t.circuits.couldUse, { amps: amps(lang, given) })}</span>
            </span>
          </li>
        );
      })}
    </ul>
  );
}

export function Legend({ t }: { t: Dictionary }) {
  return (
    <ul aria-hidden className="flex flex-wrap gap-x-5 gap-y-1 text-sm text-muted">
      {(
        [
          ["bg-primary", t.circuits.used],
          ["bg-primary/30", t.circuits.given],
          ["bg-hover", t.circuits.free],
        ] as const
      ).map(([colour, label]) => (
        <li key={label} className="flex items-center gap-2">
          <span className={`h-2.5 w-5 rounded-full ${colour}`} />
          {label}
        </li>
      ))}
    </ul>
  );
}

const tones: Record<Exclude<PointPower["state"], "follows">, Tone> = {
  asked: "off",
  waits: "busy",
  saves: "busy",
  offline: "off",
  refuses: "danger",
  ignores: "danger",
};

/** What a charging point takes of what it may, and whether something is wrong with that. */
export function PointLimit({ t, lang, point, several }: { t: Dictionary; lang: Locale; point: PointPower; several: boolean }) {
  const c = t.circuits;
  const taken = point.amps && Math.max(...point.amps);
  return (
    <li className="flex flex-wrap items-center justify-end gap-x-3 gap-y-1">
      {several && <span className="text-muted">{fill(t.stations.point, { number: String(point.evse) })}</span>}
      {point.state !== "follows" && <State tone={tones[point.state]}>{c.states[point.state]}</State>}
      {point.state === "follows" && !point.in_use && <span className="text-muted">{c.noCar}</span>}
      {point.in_use && point.limit !== null && point.state !== "waits" && point.state !== "saves" && (
        <span className="tabular-nums">
          {taken === null ? fill(c.may, { limit: amps(lang, point.limit) }) : fill(c.takes, { amps: amps(lang, taken), limit: amps(lang, point.limit) })}
        </span>
      )}
    </li>
  );
}
