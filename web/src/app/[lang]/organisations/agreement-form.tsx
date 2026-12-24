"use client";

import { useActionState } from "react";
import type { Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import { deleteAgreement, setAgreement } from "@/lib/agreement-actions";
import type { components } from "@/lib/api/schema";
import { writeCents } from "@/lib/cents";
import { Confirm } from "../confirm";
import { Done, ErrorMessage, Field, Hidden, Submit } from "../form-parts";

type Props = { t: Dictionary; lang: Locale; organisation: string; site: string; agreement: components["schemas"]["AgreementOut"] | null };

export function AgreementForm({ t, lang, organisation, site, agreement }: Props) {
  const [state, action, pending] = useActionState(setAgreement, {});
  const [removed, remove, removing] = useActionState(deleteAgreement, {});
  const s = t.settlements;
  const where = <Hidden lang={lang} organisation={organisation} site={site} />;
  return (
    <div className="flex flex-col gap-4">
      {/* What was removed is gone from the fields, too. */}
      <form key={String(agreement === null)} action={action} className="flex flex-col gap-4" noValidate>
        {where}
        <Field name="name" label={s.name} initial={agreement?.name} state={state} />
        <Field name="address" label={s.address} lines={3} initial={agreement?.address} state={state} />
        <Field name="percent" label={s.percent} hint={s.percentHint} inputMode="decimal" initial={writeCents(lang, agreement?.percent ?? 0)} state={state} />
        <Field name="per_kwh" label={s.perKwh} hint={s.perKwhHint} inputMode="decimal" initial={writeCents(lang, agreement?.per_kwh ?? 0)} state={state} />
        <ErrorMessage state={state} />
        <Submit pending={pending} variant="secondary">
          {s.save}
        </Submit>
        {state.done && !pending && agreement && <Done>{t.sites.saved}</Done>}
      </form>
      {agreement && (
        <Confirm button={s.remove} title={s.removeTitle} text={s.removeText} cancel={s.keep} state={removed}>
          <form action={remove}>
            {where}
            <Submit pending={removing} variant="danger">
              {s.remove}
            </Submit>
          </form>
        </Confirm>
      )}
    </div>
  );
}
