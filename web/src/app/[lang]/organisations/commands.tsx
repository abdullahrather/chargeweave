"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Command, CommandStatus } from "@/lib/api/client";
import type { FormState } from "@/lib/form-state";
import { commandResult, tellStation, type Target } from "@/lib/station-actions";
import { Confirm } from "../confirm";
import { buttonClass } from "../styles";

export type CommandButton = { label: string; command: Command; main?: boolean };

const pause = (milliseconds: number) => new Promise((resolve) => setTimeout(resolve, milliseconds));
const isOpen = (status: CommandStatus) => status === "waiting" || status === "sent";

/** Buttons that tell a station what to do, and what it said to that. */
export function Commands({ t, target, buttons, restart }: { t: Dictionary; target: Target; buttons: CommandButton[]; restart?: { station: string } }) {
  const router = useRouter();
  const [pending, start] = useTransition();
  const [result, setResult] = useState<{ text: string; failed?: boolean }>();
  const [restarting, setRestarting] = useState<FormState>({});

  const tell = (command: Command) =>
    start(async () => {
      setResult({ text: t.commands.waiting });
      let told = await tellStation(target, command);
      while ("id" in told && isOpen(told.status)) {
        await pause(500);
        told = await commandResult(target, told.id);
      }
      if ("error" in told) setResult({ text: told.error, failed: true });
      else if (!isOpen(told.status)) {
        const status = told.status as Exclude<CommandStatus, "waiting" | "sent" | "queued" | "cancelled" | "offline">;
        setResult({ text: t.commands[status], failed: status !== "accepted" && status !== "scheduled" });
      }
      router.refresh();
    });

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap gap-2">
        {buttons.map(({ label, command, main }) => (
          <button key={label} type="button" disabled={pending} onClick={() => tell(command)} className={buttonClass(main ? "primary" : "secondary", "sm")}>
            {label}
          </button>
        ))}
        {restart && (
          <Confirm
            button={t.commands.restart}
            title={fill(t.commands.restartTitle, { name: restart.station })}
            text={t.commands.restartText}
            cancel={t.members.cancel}
            state={restarting}
            variant="secondary"
          >
            <form
              action={(form) => {
                setRestarting({ done: true });
                tell({ kind: "restart", at_once: form.get("at_once") === "on" });
              }}
              className="flex w-full flex-wrap items-center justify-between gap-4 sm:order-first"
            >
              <label className="flex cursor-pointer items-start gap-3">
                <input type="checkbox" name="at_once" className="mt-1 accent-primary" />
                {t.commands.restartAtOnce}
              </label>
              <button type="submit" disabled={pending} className={buttonClass()}>
                {t.commands.restart}
              </button>
            </form>
          </Confirm>
        )}
      </div>
      <p role="status" className={`animate-enter text-sm empty:hidden ${result?.failed ? "text-danger" : "text-muted"}`}>
        {result?.text}
      </p>
    </div>
  );
}
