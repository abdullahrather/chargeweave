"use client";

import { startTransition, useActionState, useId, useState } from "react";
import type { Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Timetable } from "@/lib/api/client";
import { clock, draftOf, timetableOf, weekdays, type Draft } from "@/lib/timetables";
import { day } from "@/lib/units";
import { setTimetable } from "@/lib/vehicle-actions";
import { Done, ErrorMessage, Submit } from "../form-parts";
import { buttonClass, cardClass, inputClass } from "../styles";

/** The week at a glance, and the days that are different. */
export function Week({ t, lang, timetable }: { t: Dictionary; lang: Locale; timetable: Timetable }) {
  const names = weekdays(lang, "short");
  return (
    <div className={`${cardClass} flex flex-col gap-3 p-4`}>
      <ol className="grid grid-cols-4 gap-2 text-center sm:grid-cols-7">
        {timetable.leaves_at.map((time, number) => (
          <li key={number} className={`rounded-lg px-1 py-2 ${time ? "bg-hover" : "border border-dashed border-line"}`}>
            <span className="block text-xs text-muted">{names[number]}</span>
            <span className={`text-sm tabular-nums ${time ? "font-semibold" : "text-muted"}`}>{clock(time) || t.timetable.stays}</span>
          </li>
        ))}
      </ol>
      {timetable.exceptions.length > 0 && (
        <ul className="flex flex-wrap gap-x-5 gap-y-1 text-sm">
          {timetable.exceptions.map(({ day: date, leaves_at }) => (
            <li key={date}>
              <span className="text-muted">{day(lang, `${date}T12:00:00Z`)}:</span> {clock(leaves_at) || t.timetable.stays}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

type Props = { t: Dictionary; lang: Locale; organisation: string; vehicle: string; timetable: Timetable | null };

export function TimetableForm({ t, lang, organisation, vehicle, timetable }: Props) {
  const [state, action, pending] = useActionState(setTimetable, {});
  const [draft, setDraft] = useState(() => draftOf(timetable));
  const id = useId();
  const w = t.timetable;
  const change = (part: Partial<Draft>) => setDraft((draft) => ({ ...draft, ...part }));
  const changeException = (at: number, part: Partial<Draft["exceptions"][number]>) =>
    change({ exceptions: draft.exceptions.map((one, number) => (number === at ? { ...one, ...part } : one)) });
  const save = (whole: Timetable | null) =>
    startTransition(() => action({ lang, organisation, vehicle, timetable: whole }));
  const wrong = state.fields?.percent ?? state.fields?.kwh;
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        save(timetableOf(draft));
      }}
      className="flex flex-col gap-5"
      noValidate
    >
      <fieldset className="flex flex-col gap-3">
        <legend className="mb-1 text-sm font-medium">{w.week}</legend>
        <p className="text-sm text-muted">{w.weekHint}</p>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {weekdays(lang, "long").map((name, number) => (
            <label key={name} className="flex flex-col gap-1.5 text-sm">
              {name}
              <input
                type="time"
                value={draft.times[number]}
                onChange={(event) => change({ times: draft.times.with(number, event.target.value) })}
                className={inputClass}
              />
            </label>
          ))}
        </div>
        <button type="button" disabled={!draft.times[0]} onClick={() => change({ times: draft.times.map((time, number) => (number < 5 ? draft.times[0] : time)) })} className={`${buttonClass("secondary", "sm")} self-start`}>
          {w.copy}
        </button>
      </fieldset>
      <div className="flex flex-col gap-1.5">
        <label htmlFor={`${id}-need`} className="text-sm font-medium">
          {w.need}
        </label>
        <div className="flex max-w-sm gap-3">
          <input
            id={`${id}-need`}
            inputMode="numeric"
            autoComplete="off"
            value={draft.need}
            onChange={(event) => change({ need: event.target.value })}
            aria-invalid={wrong ? true : undefined}
            aria-describedby={`${id}-hint${wrong ? ` ${id}-wrong` : ""}`}
            className={inputClass}
          />
          <select aria-label={w.unit} value={draft.unit} onChange={(event) => change({ unit: event.target.value as Draft["unit"] })} className={`${inputClass} !w-auto`}>
            <option value="percent">{w.percent}</option>
            <option value="kwh">{w.kwh}</option>
          </select>
        </div>
        <p id={`${id}-hint`} className="text-sm text-muted">
          {draft.unit === "percent" ? w.percentHint : w.kwhHint}
        </p>
        {wrong && (
          <p id={`${id}-wrong`} className="animate-enter text-sm text-danger">
            {wrong}
          </p>
        )}
      </div>
      <fieldset className="flex flex-col gap-3">
        <legend className="mb-1 text-sm font-medium">{w.exceptions}</legend>
        <p className="text-sm text-muted">{w.exceptionsHint}</p>
        {draft.exceptions.map((one, number) => (
          <div key={number} className="flex flex-wrap items-center gap-3">
            <input type="date" aria-label={w.day} value={one.day} onChange={(event) => changeException(number, { day: event.target.value })} className={`${inputClass} !w-auto`} />
            <input type="time" aria-label={w.time} value={one.time} onChange={(event) => changeException(number, { time: event.target.value })} className={`${inputClass} !w-auto`} />
            <button type="button" aria-label={`${w.removeDay} ${one.day}`} onClick={() => change({ exceptions: draft.exceptions.toSpliced(number, 1) })} className={buttonClass("secondary", "sm")}>
              {w.removeDay}
            </button>
          </div>
        ))}
        <button type="button" onClick={() => change({ exceptions: [...draft.exceptions, { day: "", time: "" }] })} className={`${buttonClass("secondary", "sm")} self-start`}>
          {w.addDay}
        </button>
      </fieldset>
      <ErrorMessage state={state.fields && !wrong ? { error: w.wrong } : state} />
      <div className="flex flex-wrap gap-3">
        <Submit pending={pending}>{w.save}</Submit>
        {timetable && (
          <button
            type="button"
            disabled={pending}
            onClick={() => {
              setDraft(draftOf(null));
              save(null);
            }}
            className={buttonClass("secondary")}
          >
            {w.remove}
          </button>
        )}
      </div>
      {state.done && !pending && <Done>{w.saved}</Done>}
    </form>
  );
}
