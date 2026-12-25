"use client";

import { useId, useState, type KeyboardEvent, type PointerEvent } from "react";
import type { Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { BusyHour } from "@/lib/api/client";
import { cardClass } from "../styles";

const DAYS = 7;
const HOURS = 24;

const clock = (hour: number) => `${String(hour).padStart(2, "0")}:00`;

/** How many cars were there in each hour of the week. */
export function BusyHours({ t, lang, hours }: { t: Dictionary; lang: Locale; hours: BusyHour[] }) {
  const a = t.analytics;
  const heading = useId();
  const [chosen, setChosen] = useState<number | null>(null);
  // Hours that the period didn't reach aren't there.
  const cars = Array<number | undefined>(DAYS * HOURS).fill(undefined);
  for (const one of hours) cars[(one.weekday - 1) * HOURS + one.hour] = one.cars;
  const most = Math.max(...hours.map((one) => one.cars));
  const busiest = cars.indexOf(most);
  const shown = chosen ?? busiest;
  // The first of January 2029 is a Monday.
  const weekday = (day: number, length: "long" | "short") => new Intl.DateTimeFormat(lang, { weekday: length, timeZone: "UTC" }).format(Date.UTC(2029, 0, 1 + day));
  const count = (value: number) => new Intl.NumberFormat(lang, { maximumFractionDigits: 1 }).format(value);
  const name = `${weekday(Math.floor(shown / HOURS), "long")}, ${clock(shown % HOURS)}–${clock((shown % HOURS) + 1)}`;
  const value = cars[shown];
  const written = value === undefined ? a.notReached : a.cars.replace("{count}", count(value));

  function point({ clientX, clientY, currentTarget }: PointerEvent<HTMLElement>) {
    const { left, top, width, height } = currentTarget.getBoundingClientRect();
    const at = (position: number, size: number, parts: number) => Math.min(parts - 1, Math.max(0, Math.floor((position / size) * parts)));
    setChosen(at(clientY - top, height, DAYS) * HOURS + at(clientX - left, width, HOURS));
  }

  function move(event: KeyboardEvent) {
    const by = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -HOURS, ArrowDown: HOURS }[event.key];
    if (event.key === "Escape") setChosen(null);
    if (by === undefined) return;
    event.preventDefault();
    if (shown + by >= 0 && shown + by < cars.length) setChosen(shown + by);
  }

  return (
    <figure className={`${cardClass} flex min-w-0 flex-col gap-5 p-5`}>
      <figcaption className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
        <span id={heading} className="font-semibold tracking-tight">
          {a.busyHours}
        </span>
        <span className="text-sm text-muted">
          {chosen === null && `${a.busiest} `}
          {name}: <span className="font-semibold text-foreground">{written}</span>
        </span>
      </figcaption>
      <div className="flex gap-3 text-xs text-muted tabular-nums">
        <div aria-hidden className="flex w-6 shrink-0 flex-col">
          {Array.from({ length: DAYS }, (_, day) => (
            <span key={day} className="flex h-7 items-center">
              {weekday(day, "short")}
            </span>
          ))}
        </div>
        <div className="min-w-0 flex-1">
          <div
            role="slider"
            tabIndex={0}
            aria-labelledby={heading}
            aria-valuemin={0}
            aria-valuemax={cars.length - 1}
            aria-valuenow={shown}
            aria-valuetext={`${name}: ${written}`}
            onPointerMove={point}
            onPointerDown={point}
            onPointerLeave={() => setChosen(null)}
            onBlur={() => setChosen(null)}
            onKeyDown={move}
            className="grid touch-pan-y"
            style={{ gridTemplateColumns: `repeat(${HOURS}, minmax(0, 1fr))` }}
          >
            {cars.map((value, i) => (
              <span key={i} className="h-7 p-px">
                <span className={`relative block size-full overflow-hidden rounded-xs ${value === undefined ? "border border-line" : "bg-hover"} ${i === shown ? "ring-2 ring-foreground" : ""}`}>
                  {value !== undefined && value > 0 && <span className="absolute inset-0 bg-primary" style={{ opacity: 0.12 + 0.88 * (value / most) }} />}
                </span>
              </span>
            ))}
          </div>
          <div aria-hidden className="relative mt-2 h-4">
            {[0, 6, 12, 18].map((hour) => (
              <span key={hour} className="absolute" style={{ left: `${(hour / HOURS) * 100}%` }}>
                {clock(hour)}
              </span>
            ))}
          </div>
        </div>
      </div>
      <div aria-hidden className="flex items-center gap-2 text-xs text-muted tabular-nums">
        0
        <span className="h-2 w-24 rounded-xs bg-linear-to-r from-hover to-primary" />
        {a.cars.replace("{count}", count(most))}
      </div>
    </figure>
  );
}
