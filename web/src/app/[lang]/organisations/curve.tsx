"use client";

import { useId, useState, type KeyboardEvent, type PointerEvent } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import { nearest, timeSteps, valueSteps } from "@/lib/curve";
import { duration, energy, percent, power } from "@/lib/units";
import { LocalTime } from "../local-time";
import { cardClass } from "../styles";

const writers = {
  power: { write: power, unit: 1000 },
  energy: { write: energy, unit: 1000 },
  battery: { write: percent, unit: 1 },
};

type Reading = { at: string; value: number };

/** One measure over the time of a session. `from` and `to` are the same for all of its curves. */
export function Curve({
  t,
  lang,
  title,
  kind,
  readings,
  from,
  to,
  tall = false,
}: {
  t: Dictionary;
  lang: Locale;
  title: string;
  kind: keyof typeof writers;
  readings: Reading[];
  from: string;
  to: string;
  tall?: boolean;
}) {
  const heading = useId();
  const [chosen, setChosen] = useState<number | null>(null);
  const { write, unit } = writers[kind];
  const start = Date.parse(from);
  const length = Date.parse(to) - start;
  const highest = Math.max(...readings.map(({ value }) => value));
  const steps = kind === "battery" ? [0, 25, 50, 75, 100] : valueSteps(highest / unit);
  const top = steps[steps.length - 1] * unit;
  const across = readings.map(({ at }) => ((Date.parse(at) - start) / length) * 100);
  const down = readings.map(({ value }) => 100 - (Math.max(0, value) / top) * 100);
  const line = across.map((x, i) => `${i ? "L" : "M"}${x.toFixed(3)} ${down[i].toFixed(3)}`).join("");
  const last = readings.length - 1;
  // The page reads its data again, and there may be fewer readings than before.
  const shown = chosen === null ? null : Math.min(chosen, last);
  const since = (at: string) => duration(from, at);

  function point({ clientX, currentTarget }: PointerEvent<HTMLElement>) {
    const { left, width } = currentTarget.getBoundingClientRect();
    setChosen(nearest(across, ((clientX - left) / width) * 100));
  }

  function move(event: KeyboardEvent) {
    const now = shown ?? last;
    const next = { ArrowLeft: now - 1, ArrowDown: now - 1, ArrowRight: now + 1, ArrowUp: now + 1, Home: 0, End: last }[event.key];
    if (event.key === "Escape") setChosen(null);
    if (next === undefined) return;
    event.preventDefault();
    setChosen(Math.min(last, Math.max(0, next)));
  }

  const spoken = readings[shown ?? last];
  return (
    <figure className={`${cardClass} flex min-w-0 flex-col gap-4 p-5`}>
      <figcaption id={heading} className="font-semibold tracking-tight">
        {title}
      </figcaption>
      <div className="flex gap-3 text-xs text-muted tabular-nums">
        <div aria-hidden className={`relative w-9 shrink-0 ${tall ? "h-56" : "h-36"}`}>
          {steps.map((step) => (
            <span key={step} className="absolute right-0 translate-y-1/2 whitespace-nowrap" style={{ bottom: `${((step * unit) / top) * 100}%` }}>
              {kind === "battery" ? write(lang, step) : new Intl.NumberFormat(lang).format(step)}
            </span>
          ))}
        </div>
        <div className="min-w-0 flex-1">
          <div
            role="slider"
            tabIndex={0}
            aria-labelledby={heading}
            aria-valuemin={0}
            aria-valuemax={last}
            aria-valuenow={shown ?? last}
            aria-valuetext={fill(t.sessions.valueAfter, { value: write(lang, spoken.value), time: since(spoken.at) })}
            className={`relative touch-pan-y ${tall ? "h-56" : "h-36"}`}
            onPointerMove={point}
            onPointerDown={point}
            onPointerLeave={() => setChosen(null)}
            onFocus={(event) => event.currentTarget.matches(":focus-visible") && setChosen(last)}
            onBlur={() => setChosen(null)}
            onKeyDown={move}
          >
            {steps.map((step) => (
              <span key={step} className="absolute inset-x-0 h-px bg-line" style={{ bottom: `${((step * unit) / top) * 100}%` }} />
            ))}
            <svg aria-hidden viewBox="0 0 100 100" preserveAspectRatio="none" className="absolute inset-0 size-full animate-draw overflow-visible">
              <path d={`${line}V100H${across[0].toFixed(3)}Z`} className="fill-primary opacity-10" />
              <path d={line} fill="none" className="stroke-primary" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
            </svg>
            {shown !== null && (
              <>
                <span className="absolute inset-y-0 w-px bg-muted" style={{ left: `${across[shown]}%` }} />
                <span
                  className="absolute size-3 -translate-1/2 rounded-full border-2 border-surface bg-primary"
                  style={{ left: `${across[shown]}%`, top: `${down[shown]}%` }}
                />
                <span
                  className="pointer-events-none absolute bottom-full z-10 mb-1 flex flex-col rounded-lg border border-line bg-surface px-3 py-1.5 whitespace-nowrap shadow-lg"
                  // Stays within the curve: at its left end it hangs to the right, at the right end to the left.
                  style={{ left: `${across[shown]}%`, transform: `translateX(-${across[shown]}%)` }}
                >
                  <span className="text-sm font-semibold text-foreground">{write(lang, readings[shown].value)}</span>
                  <LocalTime lang={lang} at={readings[shown].at} />
                </span>
              </>
            )}
          </div>
          <div aria-hidden className="relative mt-2 h-4">
            {timeSteps(length).map((at) => {
              const x = (at / length) * 100;
              // The last one would stick out.
              if (x > 94) return null;
              return (
                <span key={at} className={`absolute whitespace-nowrap ${at ? "-translate-x-1/2" : ""}`} style={{ left: `${x}%` }}>
                  {at ? duration(from, new Date(start + at).toISOString()) : 0}
                </span>
              );
            })}
          </div>
        </div>
      </div>
    </figure>
  );
}
