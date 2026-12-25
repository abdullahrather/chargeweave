"use client";

import { useId } from "react";
import type { Locale } from "@/i18n/locales";
import { stepsBetween } from "@/lib/curve";
import { cardClass } from "../styles";
import { useChoice } from "./choose";

/** `written` and `name` are what the pointer brings up, and `tick` is what stands below. */
export type Bar = { value: number; written: string; name: string; tick?: string };

/** One amount for each part of a period. `first` is the bar the keyboard begins with, and the scale goes up to at least `least`. */
export function Bars({ lang, title, unit, bars, first, least = 1 }: { lang: Locale; title: string; unit?: string; bars: Bar[]; first: number; least?: number }) {
  const heading = useId();
  const width = 100 / bars.length;
  const across = bars.map((_, i) => (i + 0.5) * width);
  const { shown, slider } = useChoice(across, first);
  const values = bars.map(({ value }) => value);
  const steps = stepsBetween(Math.min(...values), Math.max(...values, least));
  const bottom = steps[0];
  const height = steps[steps.length - 1] - bottom;
  /** How far up a value is, in percent. */
  const up = (value: number) => ((value - bottom) / height) * 100;
  const spoken = bars[shown ?? first];
  return (
    <figure className={`${cardClass} flex min-w-0 flex-col gap-8 p-5`}>
      <figcaption className="flex items-baseline justify-between gap-4">
        <span id={heading} className="font-semibold tracking-tight">
          {title}
        </span>
        {unit && <span className="text-xs text-muted">{unit}</span>}
      </figcaption>
      <div className="flex gap-3 text-xs text-muted tabular-nums">
        <div aria-hidden className="relative h-56 w-10 shrink-0">
          {steps.map((step) => (
            <span key={step} className="absolute right-0 translate-y-1/2 whitespace-nowrap" style={{ bottom: `${up(step)}%` }}>
              {new Intl.NumberFormat(lang, { notation: "compact" }).format(step)}
            </span>
          ))}
        </div>
        <div className="min-w-0 flex-1">
          <div {...slider} aria-labelledby={heading} aria-valuetext={`${spoken.name}: ${spoken.written}`} className="relative h-56 touch-pan-y">
            {steps.map((step) => (
              <span key={step} className={`absolute inset-x-0 h-px ${step === 0 ? "bg-muted" : "bg-line"}`} style={{ bottom: `${up(step)}%` }} />
            ))}
            <div className="absolute inset-0 animate-draw">
              {values.map((value, i) => (
                <span
                  key={i}
                  className={`absolute bg-primary transition-opacity duration-150 ${bars.length > 31 ? "" : value < 0 ? "rounded-b" : "rounded-t"} ${shown === null || shown === i ? "" : "opacity-50"}`}
                  style={{ left: `${(i + 0.2) * width}%`, width: `${width * 0.6}%`, bottom: `${up(Math.min(0, value))}%`, height: `${(Math.abs(value) / height) * 100}%` }}
                />
              ))}
            </div>
            {shown !== null && (
              <span
                className="pointer-events-none absolute bottom-full z-10 mb-1 flex flex-col rounded-lg border border-line bg-surface px-3 py-1.5 whitespace-nowrap shadow-lg"
                // Stays within the chart: at its left end it hangs to the right, at the right end to the left.
                style={{ left: `${across[shown]}%`, transform: `translateX(-${across[shown]}%)` }}
              >
                <span className="text-sm font-semibold text-foreground">{bars[shown].written}</span>
                <span>{bars[shown].name}</span>
              </span>
            )}
          </div>
          <div aria-hidden className="relative mt-2 h-4">
            {bars.map(({ tick }, i) => tick && (
              <span key={i} className="absolute -translate-x-1/2 whitespace-nowrap" style={{ left: `${across[i]}%` }}>
                {tick}
              </span>
            ))}
          </div>
        </div>
      </div>
    </figure>
  );
}
