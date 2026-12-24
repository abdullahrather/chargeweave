"use client";

import { useId } from "react";
import type { Locale } from "@/i18n/locales";
import { stepsBetween } from "@/lib/curve";
import { money } from "@/lib/units";
import { cardClass } from "../styles";
import { useChoice } from "./choose";

/** An amount in hundredths for each month of a year. `last` is the one the keyboard begins with. */
export function MonthBars({ lang, title, currency, amounts, last }: { lang: Locale; title: string; currency: string; amounts: number[]; last: number }) {
  const heading = useId();
  const width = 100 / amounts.length;
  const across = amounts.map((_, i) => (i + 0.5) * width);
  const { shown, slider } = useChoice(across, last);
  const steps = stepsBetween(Math.min(...amounts) / 100, Math.max(...amounts, 100) / 100);
  const bottom = steps[0];
  const height = steps[steps.length - 1] - bottom;
  /** How far up an amount is, in percent. */
  const up = (amount: number) => ((amount - bottom) / height) * 100;
  const month = (i: number, length: "long" | "narrow") => new Intl.DateTimeFormat(lang, { month: length, timeZone: "UTC" }).format(Date.UTC(2027, i));
  const spoken = shown ?? last;
  return (
    <figure className={`${cardClass} flex min-w-0 flex-col gap-8 p-5`}>
      <figcaption className="flex items-baseline justify-between gap-4">
        <span id={heading} className="font-semibold tracking-tight">
          {title}
        </span>
        <span className="text-xs text-muted">{currency}</span>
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
          <div
            {...slider}
            aria-labelledby={heading}
            aria-valuetext={`${month(spoken, "long")}: ${money(lang, amounts[spoken], currency)}`}
            className="relative h-56 touch-pan-y"
          >
            {steps.map((step) => (
              <span key={step} className={`absolute inset-x-0 h-px ${step === 0 ? "bg-muted" : "bg-line"}`} style={{ bottom: `${up(step)}%` }} />
            ))}
            <div className="absolute inset-0 animate-draw">
              {amounts.map((hundredths, i) => {
                const amount = hundredths / 100;
                return (
                  <span
                    key={i}
                    className={`absolute bg-primary transition-opacity duration-150 ${amount < 0 ? "rounded-b" : "rounded-t"} ${shown === null || shown === i ? "" : "opacity-50"}`}
                    style={{ left: `${(i + 0.2) * width}%`, width: `${width * 0.6}%`, bottom: `${up(Math.min(0, amount))}%`, height: `${(Math.abs(amount) / height) * 100}%` }}
                  />
                );
              })}
            </div>
            {shown !== null && (
              <span
                className="pointer-events-none absolute bottom-full z-10 mb-1 flex flex-col rounded-lg border border-line bg-surface px-3 py-1.5 whitespace-nowrap shadow-lg"
                // Stays within the chart: at its left end it hangs to the right, at the right end to the left.
                style={{ left: `${across[shown]}%`, transform: `translateX(-${across[shown]}%)` }}
              >
                <span className="text-sm font-semibold text-foreground">{money(lang, amounts[shown], currency)}</span>
                <span>{month(shown, "long")}</span>
              </span>
            )}
          </div>
          <div aria-hidden className="mt-2 flex">
            {amounts.map((_, i) => (
              <span key={i} className="flex-1 text-center">
                {month(i, "narrow")}
              </span>
            ))}
          </div>
        </div>
      </div>
    </figure>
  );
}
