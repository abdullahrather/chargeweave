"use client";

import { useRouter } from "next/navigation";
import { useTransition } from "react";
import type { Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import { ErrorMessage } from "../form-parts";
import { buttonClass } from "../styles";
import { Looking, Sources } from "./answer-parts";
import { useAnswer } from "./use-answer";

/** Lets the assistant find out why, and shows what it looks at meanwhile. The page shows the report. */
export function FindOut({ t, lang, base, about, again }: { t: Dictionary; lang: Locale; base: string; about: { alarm_id: string } | { ticket_id: string }; again: boolean }) {
  const router = useRouter();
  const { answer, error, asking, ask, stop } = useAnswer(t, `${base}/assistant/investigations`);
  const [arriving, startArriving] = useTransition();
  return (
    <div className="flex flex-col items-start gap-4">
      {asking || arriving ? (
        <>
          <div role="status">
            <Looking t={t} />
          </div>
          {answer && <Sources t={t} base={base} lookups={answer.lookups} />}
          <button type="button" disabled={!asking} onClick={stop} className={buttonClass("secondary", "sm")}>
            {t.assistant.stop}
          </button>
        </>
      ) : (
        <button
          type="button"
          onClick={async () => {
            if (await ask({ ...about, language: lang })) startArriving(() => router.refresh());
          }}
          className={buttonClass(again ? "secondary" : "primary", "sm")}
        >
          {again ? t.why.again : t.why.find}
        </button>
      )}
      <ErrorMessage state={{ error }} />
    </div>
  );
}
