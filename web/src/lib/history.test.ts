import { expect, it } from "vitest";
import { getDictionary } from "@/i18n/dictionaries";
import type { AuditEntry } from "./api/client";
import { describeEntry } from "./history";

const entry = (action: AuditEntry["action"], details: Record<string, string>, actor: string | null = "Mira") =>
  ({ id: "1", at: "2027-01-01T10:00:00Z", actor, by_key: false, action, details }) satisfies AuditEntry;

it("writes the entry as a sentence, with the roles in the visitor's language", () => {
  const change = entry("member.role_changed", { email: "jonas@example.com", before: "viewer", after: "operator" });
  expect(describeEntry(getDictionary("en"), change)).toBe("Mira changed the role of jonas@example.com from Viewer to Operator");
  expect(describeEntry(getDictionary("de"), change)).toBe("Mira hat die Rolle von jonas@example.com von Einsicht in Betrieb geändert");
});

it("names the organisation's own roles as they are, and what they allow", () => {
  const change = entry("member.role_changed", { email: "jonas@example.com", before: "own", own_before: "owner", after: "viewer" });
  expect(describeEntry(getDictionary("en"), change)).toBe("Mira changed the role of jonas@example.com from owner to Viewer");
  const role = entry("role.changed", { name: "Yard", before: "", after: "audit.see, tickets.work" });
  expect(describeEntry(getDictionary("en"), role)).toBe("Mira changed what the role Yard allows. Before: Sees the network, nothing more. Now: History, Tickets and alarms");
});

it("says that a program did it", () => {
  const added = { ...entry("site.deleted", { name: "Kai" }, "Import"), by_key: true };
  expect(describeEntry(getDictionary("en"), added)).toMatch(/^Import \(API key\) /);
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

it("says why the server gave a webhook up", () => {
  const given = entry("webhook.given_up", { host: "erp.example", why: "gone" }, null);
  expect(describeEntry(getDictionary("en"), given)).toBe("Webhook to erp.example: The address said that it is gone (410), so nothing is sent there any more.");
});

it("says who gets in with single sign-on", () => {
  const issuer = "https://login.example";
  const invited = entry("sso.changed", { issuer, role: "none" });
  expect(describeEntry(getDictionary("en"), invited)).toBe("Mira set up single sign-on with https://login.example. New people: only with an invitation");
  const everybody = entry("sso.changed", { issuer, role: "viewer" });
  expect(describeEntry(getDictionary("de"), everybody)).toMatch(/Neue Personen: (?!viewer)/);
});

it("doesn't know the address of a deleted account", () => {
  expect(describeEntry(getDictionary("en"), entry("member.removed", {}))).toBe("Mira removed somebody whose account is deleted");
});
