"use client";

import { useRouter } from "next/navigation";
import { useId, useRef, useState, useTransition, type KeyboardEvent, type ReactNode } from "react";
import type { Dictionary } from "@/i18n/dictionaries";
import { Exchange, Looking, Sources } from "./answer-parts";
import { ErrorMessage } from "../form-parts";
import { buttonClass, cardClass } from "../styles";
import { useAnswer } from "./use-answer";
import { Written } from "./written";

/** The questions so far, the one being answered, and a place for the next. */
export function Chat({ t, base, conversation, count = 0, children }: { t: Dictionary; base: string; conversation?: string; count?: number; children?: ReactNode }) {
  const a = t.assistant;
  const router = useRouter();
  const { answer, error, asking, ask, stop } = useAnswer(t, `${base}/assistant/questions`);
  const [typed, setTyped] = useState("");
  // The question, and how many were there before it: once there is one more, the page itself shows it.
  const [asked, setAsked] = useState<{ question: string; before: number }>();
  const [arriving, startArriving] = useTransition();
  const field = useRef<HTMLTextAreaElement>(null);
  const id = useId();
  const busy = asking || arriving;
  const current = asked?.before === count && answer ? asked.question : undefined;

  async function send(question: string) {
    if (!question || busy) return;
    setAsked({ question, before: count });
    setTyped("");
    const whole = await ask({ question, ...(conversation && { conversation_id: conversation }) });
    if (!whole) return;
    startArriving(() => {
      if (conversation) router.refresh();
      else router.replace(`${base}/assistant/${whole.conversation}`);
    });
  }

  function takeBack() {
    stop();
    setTyped(asked?.question ?? "");
    field.current?.focus();
  }

  function onKeyDown(event: KeyboardEvent) {
    // Not while a word is being put together, as in Japanese.
    if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
    event.preventDefault();
    void send(typed.trim());
  }

  return (
    <div className="flex min-w-0 flex-col gap-8">
      {(count > 0 || current !== undefined) && (
        <ol className="flex flex-col gap-10">
          {children}
          {current !== undefined && answer && (
            <Exchange question={current}>
              <div aria-live="polite" aria-busy={asking} className="flex min-w-0 flex-col gap-4">
                {answer.text && <Written text={answer.text} />}
                {asking && !answer.text && <Looking t={t} />}
                <Sources t={t} base={base} lookups={answer.lookups} />
              </div>
            </Exchange>
          )}
        </ol>
      )}
      <ErrorMessage state={{ error }} />
      {count === 0 && current === undefined && (
        <section className="flex flex-col items-start gap-3">
          <h2 className="text-sm text-muted">{a.examples}</h2>
          {a.questions.map((question) => (
            <button key={question} type="button" onClick={() => send(question)} className={`${cardClass} px-4 py-2.5 text-left transition-colors hover:bg-hover`}>
              {question}
            </button>
          ))}
        </section>
      )}
      <form
        onSubmit={(event) => {
          event.preventDefault();
          void send(typed.trim());
        }}
        className={`${cardClass} flex flex-col gap-2 p-3 focus-within:border-foreground`}
      >
        <label htmlFor={id} className="px-1 text-sm font-medium">
          {a.question}
        </label>
        <textarea
          ref={field}
          id={id}
          value={typed}
          onChange={(event) => setTyped(event.target.value)}
          onKeyDown={onKeyDown}
          rows={2}
          maxLength={4000}
          className="field-sizing-content max-h-60 min-h-16 w-full resize-none rounded-md bg-transparent px-1 py-1"
        />
        <div className="flex justify-end">
          {/* The keys keep them apart: a click on one that becomes the other would send the form. */}
          {asking ? (
            <button key="stop" type="button" onClick={takeBack} className={buttonClass("secondary", "sm")}>
              {a.stop}
            </button>
          ) : (
            <button key="ask" type="submit" disabled={busy} className={buttonClass("primary", "sm")}>
              {a.ask}
            </button>
          )}
        </div>
      </form>
    </div>
  );
}
