"use client";

import { useActionState } from "react";
import type { Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import { deleteConversation, setAssistant } from "@/lib/assistant-actions";
import { Confirm } from "../confirm";
import { ErrorMessage, Hidden, Submit } from "../form-parts";

type Props = { t: Dictionary; lang: Locale; organisation: string };

export function AssistantForm({ t, lang, organisation, on }: Props & { on: boolean }) {
  const [state, action, pending] = useActionState(setAssistant, {});
  return (
    <form action={action} className="flex flex-col items-start gap-3">
      <Hidden lang={lang} organisation={organisation} on={on ? "" : "yes"} />
      <Submit pending={pending} variant="secondary">
        {on ? t.assistant.turnOff : t.assistant.turnOn}
      </Submit>
      <ErrorMessage state={state} />
    </form>
  );
}

export function DeleteConversationForm({ t, lang, organisation, conversation }: Props & { conversation: string }) {
  const [state, action, pending] = useActionState(deleteConversation, {});
  const a = t.assistant;
  return (
    <Confirm button={a.remove} title={a.removeTitle} text={a.removeText} cancel={t.members.cancel} state={state}>
      <form action={action}>
        <Hidden lang={lang} organisation={organisation} conversation={conversation} />
        <Submit pending={pending} variant="danger">
          {a.remove}
        </Submit>
      </form>
    </Confirm>
  );
}
