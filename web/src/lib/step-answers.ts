import type { TicketStep } from "./api/client";

/** What was typed as the API takes it. Null takes an answer back, undefined can't be sent. */
export function readAnswer(kind: TicketStep["answer"], typed: string): TicketStep["value"] | undefined {
  // The answer to that is the photo itself.
  if (kind === "photo") return undefined;
  const text = typed.trim();
  if (!text) return null;
  if (kind === "text") return text;
  if (kind === "check") return text === "true" ? true : text === "false" ? false : undefined;
  const number = text.replace(",", ".").replace("−", "-");
  return /^-?\d+(\.\d+)?$/.test(number) ? Number(number) : undefined;
}

/** How far a checklist is, and how many checks found something wrong. */
export function progressOf(steps: Pick<TicketStep, "value" | "required">[]) {
  return {
    all: steps.length,
    answered: steps.filter(({ value }) => value !== null).length,
    wrong: steps.filter(({ value }) => value === false).length,
    missing: steps.filter(({ value, required }) => required && value === null).length,
  };
}
