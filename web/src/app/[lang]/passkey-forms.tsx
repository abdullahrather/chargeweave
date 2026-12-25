"use client";

import { useActionState, useId, useState, useSyncExternalStore, useTransition } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import { addPasskey, askForNewPasskey, askForPasskey, askToConfirm, confirmWithPasskey, confirmWithPassword, deleteAccount, deleteOrganisation, deletePasskey, signInWithPasskey, type PasskeyState } from "@/lib/passkey-actions";
import { knowsPasskeys, makePasskey, signWithPasskey, whyNot } from "@/lib/passkeys";
import { Confirm } from "./confirm";
import { Done, ErrorMessage, Field, Hidden, Submit } from "./form-parts";
import { buttonClass } from "./styles";

type Props = { t: Dictionary; lang: Locale };

const never = () => () => {};
const useKnowsPasskeys = () => useSyncExternalStore(never, knowsPasskeys, () => false);

export function PasskeySignIn({ t, lang, next }: Props & { next: string }) {
  const known = useKnowsPasskeys();
  const [error, setError] = useState("");
  const [pending, start] = useTransition();
  if (!known) return null;
  const signIn = async () => {
    setError("");
    const { options, error } = await askForPasskey(lang);
    if (!options) return setError(error ?? t.errors.generic);
    let credential;
    try {
      credential = await signWithPasskey(options);
    } catch (reason) {
      return setError(t.passkeys[whyNot(reason)]);
    }
    const refused = await signInWithPasskey(lang, next, credential);
    if (refused?.error) setError(refused.error);
  };
  return (
    <div className="flex flex-col gap-3">
      <button type="button" disabled={pending} onClick={() => start(signIn)} className={buttonClass("secondary")}>
        {t.passkeys.signIn}
      </button>
      <ErrorMessage state={{ error }} />
    </div>
  );
}

/** Asks again who is there, before anything about signing in is changed. */
function SayWhoYouAre({ t, lang, hasPasskey, done }: Props & { hasPasskey: boolean; done: () => void }) {
  const p = t.passkeys;
  const known = useKnowsPasskeys();
  const [state, action, pending] = useActionState(async (before: PasskeyState, form: FormData) => {
    const after = await confirmWithPassword(before, form);
    if (after.done) done();
    return after;
  }, {});
  const [error, setError] = useState("");
  const [signing, start] = useTransition();
  const sign = async () => {
    setError("");
    const { options, error } = await askToConfirm(lang);
    if (!options) return setError(error ?? t.errors.generic);
    let credential;
    try {
      credential = await signWithPasskey(options);
    } catch (reason) {
      return setError(p[whyNot(reason)]);
    }
    const after = await confirmWithPasskey(lang, credential);
    if (after.done) done();
    else setError(after.error ?? t.errors.generic);
  };
  return (
    <section aria-labelledby="who" className="flex animate-enter flex-col gap-4 rounded-xl border border-line bg-surface p-5">
      <div className="flex flex-col gap-1">
        <h2 id="who" className="text-lg font-semibold tracking-tight">
          {p.who}
        </h2>
        <p className="text-sm text-muted">{p.whoText}</p>
      </div>
      <form action={action} className="flex flex-col gap-4" noValidate>
        <Hidden lang={lang} />
        <Field name="password" label={t.fields.password} type="password" autoComplete="current-password" state={state} />
        <ErrorMessage state={state.error ? state : { error }} />
        <div className="flex flex-wrap gap-3">
          <Submit pending={pending}>{p.confirm}</Submit>
          {hasPasskey && known && (
            <button type="button" disabled={signing} onClick={() => start(sign)} className={buttonClass("secondary")}>
              {p.confirmWithPasskey}
            </button>
          )}
        </div>
      </form>
    </section>
  );
}

type Shown = { id: string; name: string; text: string };

export function Passkeys({ t, lang, passkeys }: Props & { passkeys: Shown[] }) {
  const p = t.passkeys;
  const [asking, setAsking] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const askWho = () => {
    setConfirmed(false);
    setAsking(true);
  };
  return (
    <div className="flex flex-col gap-6">
      {passkeys.length > 0 ? (
        <ul className="divide-y divide-line rounded-xl border border-line bg-surface shadow-xs">
          {passkeys.map((passkey) => (
            <li key={passkey.id} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 px-5 py-4">
              <div className="flex min-w-0 flex-1 basis-56 flex-col gap-0.5">
                <span className="font-medium wrap-anywhere">{passkey.name}</span>
                <span className="text-sm text-muted">{passkey.text}</span>
              </div>
              <DeletePasskey t={t} lang={lang} passkey={passkey} askWho={askWho} />
            </li>
          ))}
        </ul>
      ) : (
        <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{p.none}</p>
      )}
      {asking && (
        <SayWhoYouAre
          t={t}
          lang={lang}
          hasPasskey={passkeys.length > 0}
          done={() => {
            setAsking(false);
            setConfirmed(true);
          }}
        />
      )}
      {confirmed && <Done>{p.confirmed}</Done>}
      <AddPasskey t={t} lang={lang} askWho={askWho} />
    </div>
  );
}

function AddPasskey({ t, lang, askWho }: Props & { askWho: () => void }) {
  const p = t.passkeys;
  const known = useKnowsPasskeys();
  const [state, action, pending] = useActionState(async (_: PasskeyState, form: FormData): Promise<PasskeyState> => {
    const name = String(form.get("name") ?? "").trim();
    const values = { name };
    if (!name) return { fields: { name: t.reasons.required }, values };
    const { options, error, confirmFirst } = await askForNewPasskey(lang);
    if (confirmFirst) askWho();
    if (!options) return { error, values };
    let credential;
    try {
      credential = await makePasskey(options);
    } catch (reason) {
      return { error: p[whyNot(reason)], values };
    }
    const added = await addPasskey(lang, name, credential);
    if (added.confirmFirst) askWho();
    return added;
  }, {});
  if (!known) return <p className="text-muted">{p.unsupported}</p>;
  return (
    <form action={action} className="flex max-w-sm flex-col gap-4" noValidate>
      <h2 className="text-lg font-semibold tracking-tight">{p.new}</h2>
      <Field name="name" label={p.name} hint={p.nameHint} state={state} />
      <ErrorMessage state={state} />
      <Submit pending={pending}>{p.add}</Submit>
      {state.done && !pending && <Done>{p.added}</Done>}
    </form>
  );
}

function DeletePasskey({ t, lang, passkey, askWho }: Props & { passkey: Shown; askWho: () => void }) {
  const p = t.passkeys;
  const [state, action, pending] = useActionState(async (before: PasskeyState, form: FormData): Promise<PasskeyState> => {
    const after = await deletePasskey(before, form);
    if (!after.confirmFirst) return after;
    askWho();
    return { done: true }; // closes the dialog
  }, {});
  return (
    <Confirm button={p.remove} label={`${p.remove}: ${passkey.name}`} title={fill(p.removeTitle, { name: passkey.name })} text={p.removeText} cancel={t.members.cancel} state={state}>
      <form action={action}>
        <Hidden lang={lang} passkey={passkey.id} />
        <Submit pending={pending} variant="danger">
          {p.remove}
        </Submit>
      </form>
    </Confirm>
  );
}

export function DeleteAccount({ t, lang, hasPasskey }: Props & { hasPasskey: boolean }) {
  const y = t.yourData;
  const [who, setWho] = useState<"unasked" | "asking" | "confirmed">("unasked");
  const [state, action, pending] = useActionState(async (before: PasskeyState, form: FormData): Promise<PasskeyState> => {
    const after = await deleteAccount(before, form);
    if (!after?.confirmFirst) return after;
    setWho("asking");
    return { done: true }; // closes the dialog
  }, {});
  return (
    <>
      <Confirm button={y.remove} title={y.removeTitle} text={y.removeText} cancel={t.members.cancel} state={state} size="md">
        <form action={action}>
          <Hidden lang={lang} />
          <Submit pending={pending} variant="danger">
            {y.remove}
          </Submit>
        </form>
      </Confirm>
      {who === "asking" && (
        <div className="basis-full">
          <SayWhoYouAre t={t} lang={lang} hasPasskey={hasPasskey} done={() => setWho("confirmed")} />
        </div>
      )}
      {who === "confirmed" && <Done>{t.passkeys.confirmed}</Done>}
    </>
  );
}

export function DeleteOrganisation({ t, lang, organisation, name, hasPasskey }: Props & { organisation: string; name: string; hasPasskey: boolean }) {
  const d = t.organisationData;
  const id = useId();
  const [who, setWho] = useState<"unasked" | "asking" | "confirmed">("unasked");
  const [state, action, pending] = useActionState(async (before: PasskeyState, form: FormData): Promise<PasskeyState> => {
    const typed = String(form.get("name") ?? "").trim();
    if (typed !== name) return { fields: { name: typed ? d.otherName : t.reasons.required }, values: { name: typed } };
    const after = await deleteOrganisation(before, form);
    if (!after?.confirmFirst) return after;
    setWho("asking");
    return { ...after, done: true }; // closes the dialog
  }, {});
  return (
    <>
      <Confirm
        button={d.remove}
        title={fill(d.removeTitle, { name })}
        text={d.removeText}
        cancel={t.members.cancel}
        state={state}
        size="md"
        fields={
          <form id={id} action={action} noValidate>
            <Hidden lang={lang} organisation={organisation} />
            <Field name="name" label={d.name} hint={fill(d.nameHint, { name })} state={state} />
          </form>
        }
      >
        <Submit form={id} pending={pending} variant="danger">
          {d.remove}
        </Submit>
      </Confirm>
      {who === "asking" && (
        <div className="basis-full">
          <SayWhoYouAre t={t} lang={lang} hasPasskey={hasPasskey} done={() => setWho("confirmed")} />
        </div>
      )}
      {who === "confirmed" && <Done>{t.passkeys.confirmed}</Done>}
    </>
  );
}
