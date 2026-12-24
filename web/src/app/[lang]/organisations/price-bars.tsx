"use client";

import { useId } from "react";
import type { Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Price } from "@/lib/api/client";
import { QUARTER, timeOf } from "@/lib/price-days";
import { price } from "@/lib/units";
import { cardClass } from "../styles";
import { useChoice } from "./choose";

/** The prices of a day. `steps` are the lines across, in cents, and `now` the quarter that is going on. */
export function PriceBars({ t, lang, title, prices, steps, now }: { t: Dictionary; lang: Locale; title: string; prices: Price[]; steps: number[]; now?: string }) {
  const heading = useId();
  const width = 100 / prices.length;
  const across = prices.map((_, i) => (i + 0.5) * width);
  const going = Math.max(0, prices.findIndex(({ starts_at }) => starts_at === now));
  const { shown, slider } = useChoice(across, going);
  const bottom = steps[0];
  const height = steps[steps.length - 1] - bottom;
  /** How far up a price is, in percent. */
  const up = (cents: number) => ((cents - bottom) / height) * 100;
  const span = (i: number) => {
    const starts = Date.parse(prices[i].starts_at);
    return `${timeOf(starts)}–${timeOf(starts + QUARTER)}`;
  };
  const spoken = shown ?? going;
  return (
    <figure className={`${cardClass} flex min-w-0 flex-col gap-8 p-5`}>
      <figcaption className="flex items-baseline justify-between gap-4">
        <span id={heading} className="font-semibold tracking-tight">
          {title}
        </span>
        <span className="text-xs text-muted">{t.prices.unit}</span>
      </figcaption>
      <div className="flex gap-3 text-xs text-muted tabular-nums">
        <div aria-hidden className="relative h-56 w-7 shrink-0">
          {steps.map((step) => (
            <span key={step} className="absolute right-0 translate-y-1/2 whitespace-nowrap" style={{ bottom: `${up(step)}%` }}>
              {new Intl.NumberFormat(lang).format(step)}
            </span>
          ))}
        </div>
        <div className="min-w-0 flex-1">
          <div
            {...slider}
            aria-labelledby={heading}
            aria-valuetext={`${span(spoken)}: ${price(lang, prices[spoken].euros_per_mwh)}`}
            className="relative h-56 touch-pan-y"
          >
            {steps.map((step) => (
              <span key={step} className={`absolute inset-x-0 h-px ${step === 0 ? "bg-muted" : "bg-line"}`} style={{ bottom: `${up(step)}%` }} />
            ))}
            <div className="absolute inset-0 animate-draw">
              {prices.map(({ starts_at, euros_per_mwh }, i) => {
                const cents = euros_per_mwh / 10;
                const over = now !== undefined && i < going;
                return (
                  <span
                    key={starts_at}
                    className={`absolute bg-primary transition-opacity duration-150 ${cents < 0 ? "rounded-b-[1px]" : "rounded-t-[1px]"} ${shown === i ? "" : over ? "opacity-30" : "opacity-75"}`}
                    style={{ left: `${i * width}%`, width: `${width * 0.8}%`, bottom: `${up(Math.min(0, cents))}%`, height: `${(Math.abs(cents) / height) * 100}%` }}
                  />
                );
              })}
            </div>
            {now !== undefined && shown === null && (
              <span aria-hidden className="absolute inset-y-0 w-px bg-foreground" style={{ left: `${across[going]}%` }}>
                <span
                  className="absolute bottom-full mb-1 rounded bg-foreground px-1.5 font-medium text-background"
                  style={{ transform: `translateX(-${across[going]}%)` }}
                >
                  {t.prices.now}
                </span>
              </span>
            )}
            {shown !== null && (
              <span
                className="pointer-events-none absolute bottom-full z-10 mb-1 flex flex-col rounded-lg border border-line bg-surface px-3 py-1.5 whitespace-nowrap shadow-lg"
                // Stays within the chart: at its left end it hangs to the right, at the right end to the left.
                style={{ left: `${across[shown]}%`, transform: `translateX(-${across[shown]}%)` }}
              >
                <span className="text-sm font-semibold text-foreground">{price(lang, prices[shown].euros_per_mwh)}</span>
                <span>{span(shown)}</span>
              </span>
            )}
          </div>
          <div aria-hidden className="relative mt-2 h-4">
            {prices.map(({ starts_at }, i) => {
              const time = timeOf(Date.parse(starts_at));
              if (!/^(00|06|12|18):00$/.test(time)) return null;
              return (
                <span key={starts_at} className={`absolute ${i ? "-translate-x-1/2" : ""}`} style={{ left: `${i * width}%` }}>
                  {time}
                </span>
              );
            })}
          </div>
        </div>
      </div>
    </figure>
  );
}
