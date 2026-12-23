import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { AuditEntry, Role } from "./api/client";

const ROLE_FIELDS: Partial<Record<AuditEntry["action"], string[]>> = {
  "member.invited": ["role"],
  "member.joined": ["role"],
  "member.role_changed": ["before", "after"],
};

/** An entry of the audit log as a sentence. Only roles and commands are translated: a name can be "owner" too. */
export function describeEntry(t: Dictionary, entry: AuditEntry): string {
  const details = { ...entry.details };
  for (const field of ROLE_FIELDS[entry.action] ?? []) {
    details[field] = t.roles[details[field] as Role]?.name ?? details[field];
  }
  if (entry.action === "station.commanded" || entry.action === "stations.commanded") {
    details.command = t.history.commands[details.command as keyof typeof t.history.commands] ?? details.command;
  }
  return fill(t.history.actions[entry.action], { ...details, actor: entry.actor ?? t.history.someone });
}
