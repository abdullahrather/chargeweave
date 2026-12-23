import { expect, it } from "vitest";
import { getDictionary } from "@/i18n/dictionaries";
import type { AuditEntry } from "./api/client";
import { describeEntry } from "./history";

const entry = (action: AuditEntry["action"], details: Record<string, string>, actor: string | null = "Mira") =>
  ({ id: "1", at: "2027-01-01T10:00:00Z", actor, action, details }) satisfies AuditEntry;

it("writes the entry as a sentence, with the roles in the visitor's language", () => {
  const change = entry("member.role_changed", { email: "jonas@example.com", before: "viewer", after: "operator" });
  expect(describeEntry(getDictionary("en"), change)).toBe("Mira changed the role of jonas@example.com from Viewer to Operator");
  expect(describeEntry(getDictionary("de"), change)).toBe("Mira hat die Rolle von jonas@example.com von Einsicht in Betrieb geändert");
});

it("says which command a station was given", () => {
  const told = entry("station.commanded", { name: "start", command: "start" });
  expect(describeEntry(getDictionary("en"), told)).toBe("Mira told the station start: start charging");
  expect(describeEntry(getDictionary("de"), told)).toBe("Mira hat der Ladestation start einen Befehl gegeben: Laden starten");
});

it("leaves names alone, even when they look like a role or a placeholder", () => {
  const renamed = entry("organisation.renamed", { before: "owner", after: "{actor}" }, null);
  expect(describeEntry(getDictionary("en"), renamed)).toBe("A deleted account renamed the organisation from owner to {actor}");
});
