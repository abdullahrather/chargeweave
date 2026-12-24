"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import type { Dictionary } from "@/i18n/dictionaries";
import type { CommandStatus } from "@/lib/api/client";
import { commandResult, type Target, type Told } from "@/lib/station-actions";

type Result = { text: string; failed?: boolean };
type Answered = Exclude<CommandStatus, "waiting" | "sent" | "queued" | "cancelled" | "offline">;

const pause = (milliseconds: number) => new Promise((resolve) => setTimeout(resolve, milliseconds));
const isOpen = (status: CommandStatus) => status === "waiting" || status === "sent";

/** Tells a station something and waits for what it says to that. It is asked for with `again`, or as a command to the target. */
export function useTelling(t: Dictionary, target: Target | ((id: string) => Promise<Told>)) {
  const router = useRouter();
  const [pending, start] = useTransition();
  const [result, setResult] = useState<Result>();
  const again = typeof target === "function" ? target : (id: string) => commandResult(target, id);

  const tell = (send: () => Promise<Told>, texts: { agreed?: string; refused?: Record<string, string>; unanswered?: string } = {}) =>
    start(async () => {
      setResult({ text: t.commands.waiting });
      let told = await send();
      while ("id" in told && isOpen(told.status)) {
        await pause(500);
        told = await again(told.id);
      }
      if ("error" in told) setResult({ text: told.error, failed: true });
      else {
        const status = told.status as Answered;
        const own = status === "accepted" ? texts.agreed : status === "rejected" ? texts.refused?.[told.answer ?? ""] : status === "unanswered" ? texts.unanswered : undefined;
        setResult({ text: [own ?? t.commands[status], told.message].filter(Boolean).join(" "), failed: status !== "accepted" && status !== "scheduled" });
      }
      router.refresh();
    });

  return { pending, result, tell };
}

export function Answer({ result }: { result?: Result }) {
  return (
    <p role="status" className={`animate-enter text-sm empty:hidden ${result?.failed ? "text-danger" : "text-muted"}`}>
      {result?.text}
    </p>
  );
}
