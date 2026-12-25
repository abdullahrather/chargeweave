"use client";

import { useEffect, useRef, useState } from "react";
import type { Dictionary } from "@/i18n/dictionaries";
import { hear, NOTHING_YET, readEvents, type Answer } from "@/lib/answers";

/** Asks the assistant, and follows the answer as it comes. Whoever leaves the page stops it. */
export function useAnswer(t: Dictionary, path: string) {
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [error, setError] = useState<string>();
  const [asking, setAsking] = useState(false);
  const running = useRef<AbortController>(null);
  useEffect(() => () => running.current?.abort(), []);

  function stop() {
    running.current?.abort();
    setAnswer(null);
    setAsking(false);
  }

  /** The whole answer, or nothing if there is none. */
  async function ask(body: Record<string, unknown>): Promise<Answer | undefined> {
    const mine = new AbortController();
    running.current = mine;
    setAnswer(NOTHING_YET);
    setError(undefined);
    setAsking(true);
    let so_far = NOTHING_YET;
    let wrong: string | undefined;
    try {
      const response = await fetch(path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
        signal: mine.signal,
      });
      if (!response.ok || !response.body) {
        const { code } = (await response.json().catch(() => ({}))) as { code?: string };
        const conflicts: Record<string, string> = t.conflicts;
        wrong = response.status === 429 ? t.assistant.limit : (conflicts[code ?? ""] ?? t.errors.generic);
      } else {
        for await (const event of readEvents(response.body)) {
          so_far = hear(so_far, event);
          if (!mine.signal.aborted) setAnswer(so_far);
        }
        wrong = so_far.failed && t.assistant.failures[so_far.failed];
      }
    } catch {
      wrong = t.assistant.failures.unreachable;
    }
    if (mine.signal.aborted) return undefined;
    setError(wrong);
    setAsking(false);
    return wrong ? undefined : so_far;
  }

  return { answer, error, asking, ask, stop };
}
