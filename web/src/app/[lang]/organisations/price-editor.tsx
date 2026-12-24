"use client";

import Link from "next/link";
import { startTransition, useActionState, useEffect, useId, useRef, useState } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Cost, Prices } from "@/lib/api/client";
import { draftOf, newPart, pricesOf, readNumber, type Draft, type DraftPart, type Kind } from "@/lib/price-drafts";
import { savePrices, workOutPrice } from "@/lib/price-list-actions";
import { weekdays } from "@/lib/timetables";
import { money, unitPrice } from "@/lib/units";
import { ErrorMessage, Submit } from "../form-parts";
import { buttonClass, cardClass, inputClass } from "../styles";

const KINDS: Kind[] = ["energy", "charging", "idle", "start"];
const CURRENCIES: Prices["currency"][] = ["EUR", "CHF", "CZK", "DKK", "GBP", "NOK", "PLN", "SEK", "USD"];
const small = `${inputClass} !h-10 !w-auto`;

type Props = { t: Dictionary; lang: Locale; organisation: string; list?: { id: string }; prices?: Prices; today: string; back: string };

/** New prices, with an example of what they mean. */
export function PriceEditor({ t, lang, organisation, list, prices: before, today, back }: Props) {
  const p = t.priceLists;
  const [state, action, pending] = useActionState(savePrices, {});
  const [draft, setDraft] = useState(() => draftOf(before));
  const [name, setName] = useState("");
  const [later, setLater] = useState("");
  // Nobody wants to hear what is wrong before they have finished.
  const [asked, setAsked] = useState(false);
  const next = useRef(draft.parts.length);
  const id = useId();
  const { prices, wrong } = pricesOf(draft);
  const change = (part: Partial<Draft>) => setDraft((draft) => ({ ...draft, ...part }));
  const changePart = (key: number, part: Partial<DraftPart>) =>
    change({ parts: draft.parts.map((one) => (one.key === key ? { ...one, ...part } : one)) });
  const swap = (at: number) => change({ parts: draft.parts.with(at, draft.parts[at + 1]).with(at + 1, draft.parts[at]) });
  return (
    <div className="grid items-start gap-10 lg:grid-cols-[minmax(0,1fr)_20rem]">
      <form
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          setAsked(true);
          if (!prices || (!list && !name.trim())) return;
          const validFrom = later ? new Date(later).toISOString() : null;
          startTransition(() => action({ lang, organisation, list: list?.id, name, prices, validFrom }));
        }}
        className="flex min-w-0 flex-col gap-6"
      >
        {!list && (
          <Labelled id={`${id}-name`} label={p.name} wrong={asked && !name.trim() ? t.reasons.required : state.fields?.name}>
            <input id={`${id}-name`} value={name} onChange={(event) => setName(event.target.value)} maxLength={100} autoComplete="off" className={inputClass} />
          </Labelled>
        )}
        <fieldset className="flex flex-col gap-3">
          <legend className="mb-1 font-semibold tracking-tight">{p.prices}</legend>
          <p className="text-sm text-muted">{p.order}</p>
          <ol className="flex flex-col gap-3">
            {draft.parts.map((part, at) => (
              <li key={part.key} className={`${cardClass} animate-enter p-4`}>
                <PartFields
                  {...{ t, lang, part }}
                  number={at + 1}
                  currency={draft.currency}
                  wrong={asked && wrong.has(part.key)}
                  change={(changed) => changePart(part.key, changed)}
                />
                <div className="mt-3 flex flex-wrap gap-2">
                  <button type="button" disabled={at === 0} onClick={() => swap(at - 1)} aria-label={fill(p.up, { number: String(at + 1) })} className={buttonClass("secondary", "sm")}>
                    ↑
                  </button>
                  <button
                    type="button"
                    disabled={at === draft.parts.length - 1}
                    onClick={() => swap(at)}
                    aria-label={fill(p.down, { number: String(at + 1) })}
                    className={buttonClass("secondary", "sm")}
                  >
                    ↓
                  </button>
                  <button
                    type="button"
                    onClick={() => change({ parts: draft.parts.toSpliced(at, 1) })}
                    aria-label={fill(p.removePart, { number: String(at + 1) })}
                    className={buttonClass("secondary", "sm")}
                  >
                    {p.remove}
                  </button>
                </div>
              </li>
            ))}
          </ol>
          <button type="button" onClick={() => change({ parts: [...draft.parts, newPart(next.current++)] })} className={`${buttonClass("secondary", "sm")} self-start`}>
            {p.addPart}
          </button>
        </fieldset>
        <div className="grid gap-4 sm:grid-cols-3">
          <Labelled id={`${id}-currency`} label={p.currency}>
            <select id={`${id}-currency`} value={draft.currency} onChange={(event) => change({ currency: event.target.value as Prices["currency"] })} className={inputClass}>
              {CURRENCIES.map((one) => (
                <option key={one}>{one}</option>
              ))}
            </select>
          </Labelled>
          <Labelled id={`${id}-tax`} label={p.tax} wrong={asked && wrong.has("tax") ? t.reasons.invalid : undefined}>
            <input id={`${id}-tax`} inputMode="decimal" value={draft.tax} onChange={(event) => change({ tax: event.target.value })} autoComplete="off" className={inputClass} />
          </Labelled>
          <Labelled id={`${id}-free`} label={p.idleFree} wrong={asked && wrong.has("free") ? t.reasons.invalid : undefined}>
            <input id={`${id}-free`} inputMode="numeric" value={draft.free} onChange={(event) => change({ free: event.target.value })} placeholder="0" autoComplete="off" className={inputClass} />
          </Labelled>
        </div>
        {list && (
          <Labelled id={`${id}-later`} label={p.from} hint={p.fromHint}>
            <input id={`${id}-later`} type="datetime-local" value={later} onChange={(event) => setLater(event.target.value)} className={`${inputClass} max-w-64`} />
          </Labelled>
        )}
        <ErrorMessage state={asked && wrong.size > 0 ? { error: p.wrong } : state.fields?.name ? {} : state.fields ? { error: p.wrong } : state} />
        <div className="flex flex-wrap gap-3">
          <Submit pending={pending}>{p.save}</Submit>
          <Link href={back} className={buttonClass("secondary")}>
            {t.members.cancel}
          </Link>
        </div>
      </form>
      <Example {...{ t, lang, organisation, prices, today }} />
    </div>
  );
}

function Labelled({ id, label, hint, wrong, children }: { id: string; label: string; hint?: string; wrong?: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-sm font-medium">
        {label}
      </label>
      {children}
      {hint && <p className="text-sm text-muted">{hint}</p>}
      {wrong && (
        <p role="alert" className="animate-enter text-sm text-danger">
          {wrong}
        </p>
      )}
    </div>
  );
}

function PartFields({
  t,
  lang,
  part,
  number,
  currency,
  wrong,
  change,
}: {
  t: Dictionary;
  lang: Locale;
  part: DraftPart;
  number: number;
  currency: string;
  wrong: boolean;
  change: (part: Partial<DraftPart>) => void;
}) {
  const p = t.priceLists;
  const [open, setOpen] = useState(() => Boolean(part.from || part.fromDay || part.days.includes(false)));
  const named = (label: string) => `${label}, ${fill(p.part, { number: String(number) })}`;
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-3">
        <select aria-label={named(p.kind)} value={part.kind} onChange={(event) => change({ kind: event.target.value as Kind })} className={small}>
          {KINDS.map((kind) => (
            <option key={kind} value={kind}>
              {p.kinds[kind]}
            </option>
          ))}
        </select>
        <span className="flex items-center gap-2">
          <input
            aria-label={named(p.price)}
            aria-invalid={wrong || undefined}
            inputMode="decimal"
            autoComplete="off"
            value={part.price}
            onChange={(event) => change({ price: event.target.value })}
            className={`${inputClass} !h-10 !w-24 text-right tabular-nums`}
          />
          <span className="text-sm text-muted">
            {currency}
            {p.per[part.kind]}
          </span>
        </span>
      </div>
      <label className="flex items-center gap-2 text-sm">
        <input
          type="checkbox"
          checked={open}
          onChange={() => {
            if (open) change({ from: "", until: "", fromDay: "", untilDay: "", days: part.days.map(() => true) });
            setOpen(!open);
          }}
          className="size-4 accent-primary"
        />
        {p.sometimes}
      </label>
      {open && (
        <div className="flex animate-enter flex-col gap-3 text-sm">
          <div className="flex flex-wrap items-center gap-2">
            <input type="time" step={900} aria-label={named(p.fromTime)} value={part.from} onChange={(event) => change({ from: event.target.value })} className={small} />–
            <input type="time" step={900} aria-label={named(p.untilTime)} value={part.until} onChange={(event) => change({ until: event.target.value })} className={small} />
            <span className="text-muted">{p.quarters}</span>
          </div>
          <div role="group" aria-label={named(p.days)} className="flex flex-wrap gap-1.5">
            {weekdays(lang, "short").map((name, day) => (
              <button
                key={name}
                type="button"
                aria-pressed={part.days[day]}
                onClick={() => change({ days: part.days.with(day, !part.days[day]) })}
                className="h-9 min-w-11 rounded-lg border border-line px-2 text-muted transition-colors hover:border-foreground aria-pressed:border-primary aria-pressed:bg-hover aria-pressed:font-medium aria-pressed:text-foreground"
              >
                {name}
              </button>
            ))}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <DayOfYear lang={lang} label={named(p.fromDay)} labels={p} value={part.fromDay} change={(fromDay) => change({ fromDay })} />–
            <DayOfYear lang={lang} label={named(p.untilDay)} labels={p} value={part.untilDay} change={(untilDay) => change({ untilDay })} />
          </div>
        </div>
      )}
      {wrong && (
        <p role="alert" className="animate-enter text-sm text-danger">
          {p.wrongPart}
        </p>
      )}
    </div>
  );
}

/** A day of any year, such as "4-1". Without a month there is none. */
function DayOfYear({ lang, label, labels, value, change }: { lang: Locale; label: string; labels: { day: string; anyMonth: string }; value: string; change: (value: string) => void }) {
  const [month, day] = value.split("-");
  const names = Array.from({ length: 12 }, (_, number) => new Intl.DateTimeFormat(lang, { month: "long", timeZone: "UTC" }).format(Date.UTC(2028, number, 1)));
  return (
    <span className="flex gap-1.5">
      {value && (
        <select aria-label={`${label}, ${labels.day}`} value={day} onChange={(event) => change(`${month}-${event.target.value}`)} className={small}>
          {Array.from({ length: 31 }, (_, number) => (
            <option key={number}>{number + 1}</option>
          ))}
        </select>
      )}
      <select aria-label={label} value={month} onChange={(event) => change(event.target.value && `${event.target.value}-${day ?? "1"}`)} className={small}>
        <option value="">{labels.anyMonth}</option>
        {names.map((name, number) => (
          <option key={name} value={number + 1}>
            {name}
          </option>
        ))}
      </select>
    </span>
  );
}

/** What a stop would cost with these prices, worked out by the server as they are typed. */
function Example({ t, lang, organisation, prices, today }: { t: Dictionary; lang: Locale; organisation: string; prices?: Prices; today: string }) {
  const p = t.priceLists;
  const [stop, setStop] = useState({ day: today, time: "18:00", kwh: "40", charging: "120", idle: "0" });
  const [cost, setCost] = useState<Cost>();
  const numbers = [stop.kwh, stop.charging, stop.idle].map(readNumber);
  const whole = numbers.every((one) => one !== undefined) && stop.day && stop.time && prices;
  const example = whole
    ? JSON.stringify({
        prices,
        begins_at: `${stop.day}T${stop.time}:00`,
        kwh: Math.min(numbers[0]!, 2000),
        charging_minutes: Math.min(Math.round(numbers[1]!), 10_080),
        idle_minutes: Math.min(Math.round(numbers[2]!), 10_080),
      })
    : undefined;
  useEffect(() => {
    if (!example) return;
    let over = false;
    const soon = setTimeout(async () => {
      const found = await workOutPrice(lang, organisation, JSON.parse(example));
      if (!over) setCost(found);
    }, 300);
    return () => {
      over = true;
      clearTimeout(soon);
    };
  }, [example, lang, organisation]);
  const field = (name: keyof typeof stop, label: string, type = "text") => (
    <label className="flex flex-col gap-1 text-sm">
      {label}
      <input
        type={type}
        inputMode={type === "text" ? "decimal" : undefined}
        value={stop[name]}
        onChange={(event) => setStop({ ...stop, [name]: event.target.value })}
        autoComplete="off"
        className={`${inputClass} !h-10`}
      />
    </label>
  );
  return (
    <section aria-label={p.example} className={`${cardClass} flex flex-col gap-4 p-5 lg:sticky lg:top-6`}>
      <h2 className="font-semibold tracking-tight">{p.example}</h2>
      <div className="grid grid-cols-2 gap-3">
        {field("day", p.day, "date")}
        {field("time", p.at, "time")}
        {field("kwh", p.kwh)}
        {field("charging", p.chargingMinutes)}
        {field("idle", p.idleMinutes)}
      </div>
      {cost && whole ? (
        <div className="flex flex-col gap-2 border-t border-line pt-4">
          <ul className="flex flex-col gap-1 text-sm">
            {cost.lines.map((line) => (
              <li key={line.part} className="flex justify-between gap-4">
                <span className="text-muted">
                  {p.kinds[line.kind]}
                  {line.kind !== "start" && ` · ${new Intl.NumberFormat(lang, { maximumFractionDigits: 2 }).format(line.quantity)} ${p.units[line.kind]} × ${unitPrice(lang, line.price, cost.currency)}`}
                </span>
                <span className="tabular-nums">{money(lang, line.amount, cost.currency)}</span>
              </li>
            ))}
          </ul>
          <p aria-live="polite" className="flex items-baseline justify-between gap-4">
            <span className="font-medium">{p.total}</span>
            <span className="text-2xl font-semibold tracking-tight tabular-nums">{money(lang, cost.total, cost.currency)}</span>
          </p>
          <p className="text-right text-sm text-muted">{fill(p.ofThat, { tax: money(lang, cost.tax, cost.currency) })}</p>
        </div>
      ) : (
        <p className="border-t border-line pt-4 text-sm text-muted">{p.exampleLater}</p>
      )}
    </section>
  );
}
