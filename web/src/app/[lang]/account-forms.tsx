"use client";

import Link from "next/link";
import { useActionState } from "react";
import type { Locale } from "@/i18n/locales";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import { forgotPassword, resendVerification, resetPassword, signIn, signUp, verifyEmail } from "@/lib/accounts";
import { acceptInvitation } from "@/lib/organisation-actions";
import { startSso } from "@/lib/sso-actions";
import { Done, ErrorMessage, Field, Submit } from "./form-parts";
import { PasskeySignIn } from "./passkey-forms";
import { buttonClass, linkClass } from "./styles";

type Props = { t: Dictionary; lang: Locale };
const formClass = "flex flex-col gap-4";

function ResendLink({ t, lang, email }: Props & { email: string }) {
  const [state, action, pending] = useActionState(resendVerification, {});
  if (state.done) return <Done>{t.resend.done}</Done>;
  return (
    <form action={action} className="flex flex-wrap items-center gap-2 text-sm">
      <input type="hidden" name="lang" value={lang} />
      <input type="hidden" name="email" value={email} />
      <span>{t.resend.question}</span>
      <button type="submit" disabled={pending} className={linkClass}>
        {t.resend.submit}
      </button>
      <ErrorMessage state={state} />
    </form>
  );
}

export function SignUpForm({ t, lang }: Props) {
  const [state, action, pending] = useActionState(signUp, {});
  if (state.done) {
    const email = state.values?.email ?? "";
    return (
      <div className={formClass}>
        <Done>{fill(t.signUp.done, { email })}</Done>
        <ResendLink t={t} lang={lang} email={email} />
      </div>
    );
  }
  return (
    <form action={action} className={formClass} noValidate>
      <input type="hidden" name="lang" value={lang} />
      <Field name="name" label={t.fields.name} autoComplete="name" state={state} />
      <Field name="email" label={t.fields.email} type="email" autoComplete="email" state={state} />
      <Field name="password" label={t.fields.password} type="password" autoComplete="new-password" hint={t.hints.password} state={state} />
      <ErrorMessage state={state} />
      <Submit pending={pending}>{t.nav.signUp}</Submit>
      <p className="text-sm text-muted">
        {t.signUp.haveAccount}{" "}
        <Link href={`/${lang}/sign-in`} className={linkClass}>
          {t.nav.signIn}
        </Link>
      </p>
    </form>
  );
}

export function SignInForm({ t, lang, next }: Props & { next: string }) {
  const [state, action, pending] = useActionState(signIn, {});
  return (
    <div className={formClass}>
      <form action={action} className={formClass} noValidate>
        <input type="hidden" name="lang" value={lang} />
        <input type="hidden" name="next" value={next} />
        <Field name="email" label={t.fields.email} type="email" autoComplete="email" state={state} />
        <Field name="password" label={t.fields.password} type="password" autoComplete="current-password" state={state} />
        <ErrorMessage state={state} />
        <Submit pending={pending}>{t.nav.signIn}</Submit>
      </form>
      <PasskeySignIn t={t} lang={lang} next={next} />
      <Link href={`/${lang}/sign-in/sso${next && `?next=${encodeURIComponent(next)}`}`} className={buttonClass("secondary")}>
        {t.sso.signIn}
      </Link>
      {state.unverified && <ResendLink t={t} lang={lang} email={state.values?.email ?? ""} />}
      <p className="text-sm">
        <Link href={`/${lang}/forgot-password`} className={linkClass}>
          {t.signIn.forgot}
        </Link>
      </p>
      <p className="text-sm text-muted">
        {t.signIn.noAccount}{" "}
        <Link href={`/${lang}/sign-up`} className={linkClass}>
          {t.nav.signUp}
        </Link>
      </p>
    </div>
  );
}

/** For people whose organisation keeps their accounts. The provider asks for the password, not we. */
export function SsoForm({ t, lang, next, email, reason }: Props & { next: string; email: string; reason?: string }) {
  const [state, action, pending] = useActionState(startSso, reason ? { error: reason } : {});
  return (
    <div className={formClass}>
      <form action={action} className={formClass} noValidate>
        <input type="hidden" name="lang" value={lang} />
        <input type="hidden" name="next" value={next} />
        <Field name="email" label={t.sso.email} type="email" autoComplete="email" initial={email} state={state} />
        <ErrorMessage state={state} />
        <Submit pending={pending}>{t.sso.go}</Submit>
      </form>
      <p className="text-sm">
        <Link href={`/${lang}/sign-in${next && `?next=${encodeURIComponent(next)}`}`} className={linkClass}>
          {t.sso.otherWay}
        </Link>
      </p>
    </div>
  );
}

/** What comes after a finished link: a message and the way to sign in. */
function DoneSignIn({ t, lang, children }: Props & { children: string }) {
  return (
    <div className={formClass}>
      <Done>{children}</Done>
      <Link href={`/${lang}/sign-in`} className={linkClass}>
        {t.nav.signIn}
      </Link>
    </div>
  );
}

export function VerifyEmailForm({ t, lang, token }: Props & { token: string }) {
  const [state, action, pending] = useActionState(verifyEmail, {});
  if (state.done) return <DoneSignIn t={t} lang={lang}>{t.verify.done}</DoneSignIn>;
  return (
    <form action={action} className={formClass}>
      <input type="hidden" name="lang" value={lang} />
      <input type="hidden" name="token" value={token} />
      <ErrorMessage state={state} />
      <Submit pending={pending}>{t.verify.submit}</Submit>
    </form>
  );
}

export function ForgotPasswordForm({ t, lang }: Props) {
  const [state, action, pending] = useActionState(forgotPassword, {});
  if (state.done) return <Done>{fill(t.forgot.done, { email: state.values?.email ?? "" })}</Done>;
  return (
    <form action={action} className={formClass} noValidate>
      <input type="hidden" name="lang" value={lang} />
      <Field name="email" label={t.fields.email} type="email" autoComplete="email" state={state} />
      <ErrorMessage state={state} />
      <Submit pending={pending}>{t.forgot.submit}</Submit>
    </form>
  );
}

export function ResetPasswordForm({ t, lang, token }: Props & { token: string }) {
  const [state, action, pending] = useActionState(resetPassword, {});
  if (state.done) return <DoneSignIn t={t} lang={lang}>{t.reset.done}</DoneSignIn>;
  return (
    <form action={action} className={formClass} noValidate>
      <input type="hidden" name="lang" value={lang} />
      <input type="hidden" name="token" value={token} />
      <Field name="password" label={t.fields.newPassword} type="password" autoComplete="new-password" hint={t.hints.password} state={state} />
      <ErrorMessage state={state} />
      <Submit pending={pending}>{t.reset.submit}</Submit>
      {state.error && (
        <Link href={`/${lang}/forgot-password`} className={`text-sm ${linkClass}`}>
          {t.reset.again}
        </Link>
      )}
    </form>
  );
}

export function AcceptInvitationForm({ t, lang, token }: Props & { token: string }) {
  const [state, action, pending] = useActionState(acceptInvitation, {});
  return (
    <form action={action} className={formClass}>
      <input type="hidden" name="lang" value={lang} />
      <input type="hidden" name="token" value={token} />
      <ErrorMessage state={state} />
      <Submit pending={pending}>{t.invitation.submit}</Submit>
    </form>
  );
}
