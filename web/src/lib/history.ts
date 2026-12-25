import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { AuditEntry, Permission } from "./api/client";

const ROLE_FIELDS: Partial<Record<AuditEntry["action"], string[]>> = {
  "member.invited": ["role"],
  "member.joined": ["role"],
  "member.role_changed": ["before", "after"],
  "sso.changed": ["role"],
};

/** An entry of the audit log as a sentence. Only roles and commands are translated: a name can be "owner" too. */
export function describeEntry(t: Dictionary, entry: AuditEntry): string {
  const details: Record<string, string> = { email: t.history.somebody, ...entry.details };
  for (const field of ROLE_FIELDS[entry.action] ?? []) {
    details[field] = details[`own_${field}`] ?? t.roles[details[field] as keyof typeof t.roles]?.name ?? details[field];
  }
  if (entry.action === "role.added" || entry.action === "role.changed") {
    for (const field of ["permissions", "before", "after"]) {
      if (field in details) details[field] = permissionNames(t, details[field]);
    }
  }
  if (entry.action === "station.commanded" || entry.action === "stations.commanded") {
    details.command = t.history.commands[details.command as keyof typeof t.history.commands] ?? details.command;
  }
  if (entry.action === "sso.changed" && details.role === "none") details.role = t.history.uninvited;
  if (entry.action === "webhook.given_up") details.why = t.webhooks.why[details.why as keyof typeof t.webhooks.why] ?? details.why;
  return fill(t.history.actions[entry.action], { ...details, actor: entry.by_key ? fill(t.history.key, { name: entry.actor ?? "" }) : (entry.actor ?? t.history.someone) });
}

const permissionNames = (t: Dictionary, list: string) =>
  list
    .split(", ")
    .map((permission) => t.permissions[permission as Permission]?.name ?? permission)
    .join(", ") || t.ownRoles.nothing;
