"use client";

import Link from "next/link";
import { startTransition, useActionState, useId, useRef, useState } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import { saveModelSettings, setSettingsBack } from "@/lib/setting-actions";
import { Confirm } from "../confirm";
import { ErrorMessage, Hidden, Submit } from "../form-parts";
import { buttonClass, inputClass } from "../styles";

const MOST = 50;

type Props = { t: Dictionary; lang: Locale; organisation: string; vendor: string; model: string };
type Draft = { key: number; name: string; value: string };

export function SettingsEditor({ t, lang, organisation, vendor, model, settings, common, back }: Props & { settings: { name: string; value: string }[]; common: string[]; back: string }) {
  const s = t.stationSettings;
  const [state, action, pending] = useActionState(saveModelSettings, {});
  const [rows, setRows] = useState<Draft[]>(() => (settings.length ? settings : [{ name: "", value: "" }]).map(({ name, value }, key) => ({ key, name, value })));
  // Nobody wants to hear what is missing before they have finished.
  const [asked, setAsked] = useState(false);
  const next = useRef(rows.length);
  const first = Math.max(settings.length, 1);
  const id = useId();
  const change = (key: number, part: Partial<Draft>) => setRows((rows) => rows.map((row) => (row.key === key ? { ...row, ...part } : row)));
  // A row that nothing was written into isn't meant.
  const meant = rows.filter(({ name, value }) => name.trim() || value.trim());
  const nameless = (row: Draft) => !row.name.trim() && Boolean(row.value.trim());
  const incomplete = meant.some(nameless);
  return (
    <form
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        setAsked(true);
        if (incomplete) return;
        const sent = meant.map(({ name, value }) => ({ name: name.trim(), value: value.trim() }));
        startTransition(() => action({ lang, organisation, vendor, model, settings: sent }));
      }}
      className="flex flex-col gap-6"
    >
      <datalist id={`${id}-common`}>
        {common.map((name) => (
          <option key={name} value={name} />
        ))}
      </datalist>
      <ul className="flex flex-col gap-4">
        {rows.map((row, at) => {
          const named = (label: string) => fill(s.ofRow, { label, number: String(at + 1) });
          return (
            <li key={row.key} className="grid animate-enter grid-cols-[minmax(0,1fr)_auto] gap-2 sm:grid-cols-[minmax(0,3fr)_minmax(0,2fr)_auto]">
              <input
                aria-label={named(s.name)}
                aria-invalid={(asked && nameless(row)) || undefined}
                list={`${id}-common`}
                value={row.name}
                onChange={(event) => change(row.key, { name: event.target.value })}
                // A row that was just added is what is typed next.
                autoFocus={row.key >= first}
                placeholder={s.name}
                maxLength={101}
                autoComplete="off"
                autoCapitalize="off"
                spellCheck={false}
                className={`${inputClass} col-span-2 sm:col-span-1`}
              />
              <input
                aria-label={named(s.value)}
                value={row.value}
                onChange={(event) => change(row.key, { value: event.target.value })}
                placeholder={s.value}
                maxLength={500}
                autoComplete="off"
                autoCapitalize="off"
                spellCheck={false}
                className={inputClass}
              />
              <button type="button" onClick={() => setRows(rows.toSpliced(at, 1))} aria-label={named(s.remove)} className={buttonClass("secondary")}>
                {s.remove}
              </button>
            </li>
          );
        })}
      </ul>
      {rows.length < MOST && (
        <button type="button" onClick={() => setRows([...rows, { key: next.current++, name: "", value: "" }])} className={`${buttonClass("secondary", "sm")} self-start`}>
          {s.addRow}
        </button>
      )}
      <ErrorMessage state={asked && incomplete ? { error: s.nameless } : state.fields ? { error: s.invalid } : state} />
      <div className="flex flex-wrap gap-3">
        <Submit pending={pending}>{s.save}</Submit>
        <Link href={back} className={buttonClass("secondary")}>
          {t.members.cancel}
        </Link>
      </div>
    </form>
  );
}

export function SetBackButton({ t, lang, organisation, vendor, model, station, name }: Props & { station: string; name: string }) {
  const [state, action, pending] = useActionState(setSettingsBack, {});
  const s = t.stationSettings;
  return (
    <form action={action} className="flex flex-wrap items-center gap-2">
      <Hidden lang={lang} organisation={organisation} vendor={vendor} model={model} station={station} />
      <Submit pending={pending} variant="secondary" size="sm" label={`${s.setBack}: ${name}`}>
        {s.setBack}
      </Submit>
      <ErrorMessage state={state} />
    </form>
  );
}

export function SetAllBackButton({ t, lang, organisation, vendor, model }: Props) {
  const [state, action, pending] = useActionState(setSettingsBack, {});
  const s = t.stationSettings;
  return (
    <Confirm variant="secondary" button={s.setAllBack} title={s.setAllBackTitle} text={s.setAllBackText} cancel={t.members.cancel} state={state}>
      <form action={action}>
        <Hidden lang={lang} organisation={organisation} vendor={vendor} model={model} />
        <Submit pending={pending}>{s.setAllBack}</Submit>
      </form>
    </Confirm>
  );
}
