import "server-only";
import { getDictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Problem } from "./api/client";
import { failed, reach, type FormState } from "./form-state";
import { authorization, signInFirst } from "./session";
import { signInWithSsoFirst } from "./sso";

type Answer<T> = { data?: T; error?: Problem; response: Response };

/** Sends a change to the API as the signed-in person. Gives the data, or what the form shows. */
export async function send<T>(
  lang: Locale,
  back: string,
  call: (headers: { Authorization: string }) => Promise<Answer<T>>,
  values?: Record<string, string>,
): Promise<{ data?: T; refused?: FormState }> {
  const t = getDictionary(lang);
  const headers = await authorization(lang, back);
  const answer = await reach(() => call(headers));
  if (!answer) return { refused: { error: t.errors.generic, values } };
  const { data, error, response } = answer;
  if (response.ok) return { data };
  if (response.status === 401) signInFirst(lang, back);
  if (error?.code === "sso_required") signInWithSsoFirst(lang, back);
  if (response.status === 409 || response.status === 503) {
    const conflicts: Record<string, string> = t.conflicts;
    return { refused: { error: conflicts[error?.code ?? ""] ?? (response.status === 503 ? t.errors.generic : t.errors.gone), values } };
  }
  // Someone else removed it, or changed what this person may do.
  if (response.status === 403 || response.status === 404) return { refused: { error: t.errors.gone, values } };
  return { refused: failed(t, response.status, error, values) };
}
