"use client";

import { useActionState, useId, useState } from "react";
import type { Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import { deleteLogo, setColour, setLogo } from "@/lib/branding-actions";
import type { FormState } from "@/lib/form-state";
import { logoToSend } from "@/lib/shrink";
import { Done, ErrorMessage, Field, Hidden, Submit } from "../form-parts";
import { buttonClass, inputClass } from "../styles";

type Props = { t: Dictionary; lang: Locale; organisation: string };

export function ColourForm({ t, lang, organisation, colour }: Props & { colour: string | null }) {
  const b = t.branding;
  const [state, action, pending] = useActionState(setColour, {});
  const [value, setValue] = useState(colour ?? "");
  return (
    <form action={action} className="flex flex-col gap-4" noValidate>
      <Hidden lang={lang} organisation={organisation} />
      <div className="flex items-start gap-3">
        <div className="min-w-0 flex-1">
          <Field name="colour" label={b.colour} hint={b.colourHint} state={state} value={value} onChange={setValue} />
        </div>
        <input
          type="color"
          aria-label={b.pick}
          value={/^#[0-9a-f]{6}$/i.test(value) ? value.toLowerCase() : "#2350f0"}
          onChange={(event) => setValue(event.target.value)}
          className="mt-6.5 h-11 w-14 shrink-0 cursor-pointer rounded-lg border border-input bg-surface p-1"
        />
      </div>
      <ErrorMessage state={state} />
      <div className="flex flex-wrap gap-3">
        <Submit pending={pending}>{t.settings.save}</Submit>
        {colour && (
          <button type="submit" name="usual" value="yes" disabled={pending} onClick={() => setValue("")} className={buttonClass("secondary")}>
            {b.usual}
          </button>
        )}
      </div>
      {state.done && !pending && <Done>{t.settings.saved}</Done>}
    </form>
  );
}

export function LogoForm({ t, lang, organisation, there }: Props & { there: boolean }) {
  const b = t.branding;
  const id = useId();
  const [state, action, pending] = useActionState(async (before: FormState, form: FormData): Promise<FormState> => {
    if (form.has("remove")) return deleteLogo(before, form);
    const logo = await logoToSend(form.get("logo"));
    if (!logo) return { error: b.problems.no_logo };
    form.set("logo", logo);
    return setLogo(before, form);
  }, {});
  return (
    <form action={action} className="flex flex-col gap-4" noValidate>
      <Hidden lang={lang} organisation={organisation} />
      <div className="flex flex-col gap-1.5">
        <label htmlFor={id} className="text-sm font-medium">
          {b.logo}
        </label>
        <input id={id} name="logo" type="file" accept="image/png,image/jpeg,image/webp" aria-describedby={`${id}-hint`} className={`${inputClass} h-auto py-2 text-sm`} />
        <p id={`${id}-hint`} className="text-sm text-muted">
          {b.logoHint}
        </p>
      </div>
      <ErrorMessage state={state} />
      <div className="flex flex-wrap gap-3">
        <Submit pending={pending}>{b.upload}</Submit>
        {there && (
          <button type="submit" name="remove" value="yes" disabled={pending} className={buttonClass("secondary")}>
            {b.remove}
          </button>
        )}
      </div>
      {state.done && !pending && <Done>{t.settings.saved}</Done>}
    </form>
  );
}
