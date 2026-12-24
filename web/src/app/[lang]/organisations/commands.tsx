"use client";

import { useState } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Command } from "@/lib/api/client";
import type { FormState } from "@/lib/form-state";
import { tellStation, type Target } from "@/lib/station-actions";
import { Confirm } from "../confirm";
import { buttonClass } from "../styles";
import { Answer, useTelling } from "./telling";

export type CommandButton = { label: string; command: Command; main?: boolean };

/** Buttons that tell a station what to do, and what it said to that. */
export function Commands({ t, target, buttons, restart }: { t: Dictionary; target: Target; buttons: CommandButton[]; restart?: { station: string } }) {
  const { pending, result, tell } = useTelling(t, target);
  const [restarting, setRestarting] = useState<FormState>({});

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap gap-2">
        {buttons.map(({ label, command, main }) => (
          <button key={label} type="button" disabled={pending} onClick={() => tell(() => tellStation(target, command))} className={buttonClass(main ? "primary" : "secondary", "sm")}>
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
                const at_once = form.get("at_once") === "on";
                tell(() => tellStation(target, { kind: "restart", at_once }));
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
      <Answer result={result} />
    </div>
  );
}
