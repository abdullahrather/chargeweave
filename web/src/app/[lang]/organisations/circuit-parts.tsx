import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Battery, Circuit, CircuitPower, PointPower } from "@/lib/api/client";
import type { Tone } from "@/lib/station-state";
import { amps, percent, power } from "@/lib/units";
import { LocalTime } from "../local-time";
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

/** How full a battery is and what it does. */
export function BatteryLine({ t, lang, battery }: { t: Dictionary; lang: Locale; battery: Battery }) {
  const b = t.battery;
  const watts = battery.watts ?? 0;
  const does = watts === 0 ? b.rests : fill(watts > 0 ? b.takes : b.gives, { power: power(lang, Math.abs(watts)) });
  return (
    <div className="flex flex-col gap-1.5 text-sm">
      <p className="flex flex-wrap items-baseline justify-between gap-x-4">
        <span>{fill(b.size, { kwh: String(battery.kwh) })}</span>
        <span className="text-muted tabular-nums">
          {battery.reported_at && battery.percent !== null ? (
            <>
              {fill(b.full, { percent: percent(lang, battery.percent) })}, {does}, <LocalTime lang={lang} at={battery.reported_at} />
            </>
          ) : (
            b.silent
          )}
        </span>
      </p>
      {battery.percent !== null && (
        <span aria-hidden className="h-1.5 overflow-hidden rounded-full bg-hover">
          <span className="block h-full rounded-full bg-primary transition-[width] duration-700 motion-reduce:transition-none" style={{ width: `${battery.percent}%` }} />
        </span>
      )}
    </div>
  );
}

const tones: Record<Exclude<PointPower["state"], "follows">, Tone> = {
  asked: "off",
  waits: "busy",
  saves: "busy",
  gives: "active",
  offline: "off",
  refuses: "danger",
  ignores: "danger",
};

/** What a charging point takes of what it may, and whether something is wrong with that. */
export function PointLimit({ t, lang, point, several }: { t: Dictionary; lang: Locale; point: PointPower; several: boolean }) {
  const c = t.circuits;
  const taken = point.amps && Math.max(...point.amps);
  const given = point.amps && -Math.min(...point.amps);
  return (
    <li className="flex flex-wrap items-center justify-end gap-x-3 gap-y-1">
      {several && <span className="text-muted">{fill(t.stations.point, { number: String(point.evse) })}</span>}
      {point.state !== "follows" && <State tone={tones[point.state]}>{c.states[point.state]}</State>}
      {point.state === "follows" && !point.in_use && <span className="text-muted">{c.noCar}</span>}
      {point.state === "gives" && given && <span className="tabular-nums">{amps(lang, given)}</span>}
      {point.in_use && point.limit !== null && !["waits", "saves", "gives"].includes(point.state) && (
        <span className="tabular-nums">
          {taken === null ? fill(c.may, { limit: amps(lang, point.limit) }) : fill(c.takes, { amps: amps(lang, taken), limit: amps(lang, point.limit) })}
        </span>
      )}
    </li>
  );
}
