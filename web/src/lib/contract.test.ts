import { expect, test } from "vitest";
import { getDictionary } from "@/i18n/dictionaries";
import { contract, groups, limitsOf, typeOf } from "./contract";

test("types read like in TypeScript", () => {
  const text = { type: "string" };
  expect(typeOf({ anyOf: [{ type: "array", items: { $ref: "#/components/schemas/SiteOut" } }, { type: "null" }] })).toEqual([
    "Array<",
    { model: "SiteOut" },
    ">",
    " | ",
    "null",
  ]);
  expect(typeOf({ type: "string", format: "date-time" })).toEqual(["date-time"]);
  expect(typeOf({ type: "string", enum: ["a", "b"] })).toEqual(['"a" | "b"']);
  expect(typeOf({ type: "array", prefixItems: [text, { type: "integer" }] }).join("")).toBe("[string, integer]");
  expect(typeOf({ type: "object", additionalProperties: text }).join("")).toBe("Record<string, string>");
});

test("limits are said in words", () => {
  expect(limitsOf({ type: "string", minLength: 1, maxLength: 100 })).toEqual(["1 to 100 characters"]);
  expect(limitsOf({ anyOf: [{ type: "integer", minimum: 0, exclusiveMaximum: 24 }, { type: "null" }] })).toEqual(["at least 0", "less than 24"]);
  expect(limitsOf({ type: "array", minItems: 7, maxItems: 7 })).toEqual(["exactly 7 entries"]);
  expect(limitsOf({ type: "integer", default: 50 })).toEqual(["50 if left out"]);
});

test("nothing of the contract is missing", () => {
  const operations = groups.flatMap((group) => group.operations);
  expect(operations).toHaveLength(Object.values(contract.paths).flatMap((methods) => Object.keys(methods)).length);
  expect(new Set(groups.map(({ slug }) => slug)).size).toBe(groups.length);
  for (const { name, models, operations } of groups) {
    const known = new Set(models.map((model) => model.name));
    const types = [
      ...operations.flatMap(({ parameters, body, answers }) => [...parameters.map(({ type }) => type), body ?? [], ...answers.map(({ type }) => type ?? [])]),
      ...models.flatMap(({ fields, type }) => [...fields.map((field) => field.type), type ?? []]),
    ];
    for (const part of types.flat()) if (typeof part !== "string") expect(known, `${name} links to ${part.model}`).toContain(part.model);
  }
});

test("it says who may do something", () => {
  const who = (id: string) => groups.flatMap(({ operations }) => operations).find((one) => one.id === id)?.who;
  expect([who("listSites"), who("createOrganisation"), who("signIn")]).toEqual(["key", "person", "anyone"]);
  // Every way to sign in has a name here.
  const schemes = new Set(Object.values(contract.paths).flatMap((methods) => Object.values(methods).flatMap(({ security = [] }) => security.flatMap(Object.keys))));
  expect([...schemes].sort()).toEqual(["BatteryKey", "KeyOrSignIn", "MeterKey", "SignIn"]);
});

test("parameters come in the order of the path", () => {
  const station = groups.flatMap(({ operations }) => operations).find(({ id }) => id === "createStation");
  expect(station?.parameters.map(({ name }) => name)).toEqual(["organisation_id", "site_id"]);
});

test("every refusal is explained", () => {
  const used = new Set(groups.flatMap(({ operations }) => operations.flatMap(({ refusals }) => refusals)));
  for (const lang of ["en", "de"] as const) expect(Object.keys(getDictionary(lang).developers.refusals)).toEqual([...used].sort());
});
