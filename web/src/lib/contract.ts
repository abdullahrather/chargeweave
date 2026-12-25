import { readFileSync } from "node:fs";
import { join } from "node:path";

/** The API contract, prepared for the pages about it. Its own texts are in English only. */

type Schema = {
  $ref?: string;
  type?: string;
  format?: string;
  const?: unknown;
  enum?: unknown[];
  anyOf?: Schema[];
  oneOf?: Schema[];
  items?: Schema;
  prefixItems?: Schema[];
  additionalProperties?: Schema | boolean;
  properties?: Record<string, Schema>;
  required?: string[];
  description?: string;
  default?: unknown;
} & Partial<Record<"minimum" | "maximum" | "exclusiveMinimum" | "exclusiveMaximum" | "minLength" | "maxLength" | "minItems" | "maxItems", number>>;
type Content = Record<string, { schema?: Schema }>;
type Parameter = { name: string; in: string; required?: boolean; description?: string; schema: Schema };
type RawOperation = {
  tags: string[];
  operationId: string;
  summary: string;
  description?: string;
  security?: Record<string, unknown>[];
  parameters?: Parameter[];
  requestBody?: { required?: boolean; content: Content };
  responses: Record<string, { description: string; content?: Content }>;
};
export type Contract = {
  paths: Record<string, Record<string, RawOperation>>;
  components: { schemas: Record<string, Schema> };
};

/** A type in the way of TypeScript: text, and names of models to link to. */
export type TypePart = string | { model: string };
export type Field = { name: string; type: TypePart[]; required: boolean; text?: string; limits: string[] };
export type Who = "key" | "person" | "anyone" | "device";
export type Operation = {
  id: string;
  method: string;
  path: string;
  title: string;
  text?: string;
  who: Who;
  parameters: Field[];
  body?: TypePart[];
  answers: { status: string; type?: TypePart[] }[];
  refusals: string[];
};
export type Model = { name: string; text?: string; fields: Field[]; type?: TypePart[] };
export type Group = { slug: string; name: string; operations: Operation[]; models: Model[] };

const who: Record<string, Who> = { KeyOrSignIn: "key", SignIn: "person", MeterKey: "device", BatteryKey: "device" };

const modelOf = (ref: string) => ref.slice(ref.lastIndexOf("/") + 1);

export function typeOf(schema: Schema): TypePart[] {
  if (schema.$ref) return [{ model: modelOf(schema.$ref) }];
  if (schema.const !== undefined) return [JSON.stringify(schema.const)];
  if (schema.enum) return [schema.enum.map((one) => JSON.stringify(one)).join(" | ")];
  const choices = schema.anyOf ?? schema.oneOf;
  if (choices) return choices.flatMap((one, index) => [...(index ? [" | "] : []), ...typeOf(one)]);
  if (schema.prefixItems) return ["[", ...schema.prefixItems.flatMap((one, index) => [...(index ? [", "] : []), ...typeOf(one)]), "]"];
  if (schema.type === "array") return ["Array<", ...typeOf(schema.items ?? {}), ">"];
  if (typeof schema.additionalProperties === "object") return ["Record<string, ", ...typeOf(schema.additionalProperties), ">"];
  return [schema.format ?? schema.type ?? "any"];
}

function range(from: number | undefined, until: number | undefined, unit = ""): string[] {
  if (from === undefined && until === undefined) return [];
  if (from === undefined || (from === 0 && unit)) return until === undefined ? [] : [`at most ${until}${unit}`];
  if (until === undefined) return [`at least ${from}${unit}`];
  return [from === until ? `exactly ${from}${unit}` : `${from} to ${until}${unit}`];
}

export function limitsOf(schema: Schema): string[] {
  const own = [
    ...range(schema.minimum, schema.maximum),
    ...(schema.exclusiveMinimum === undefined ? [] : [`more than ${schema.exclusiveMinimum}`]),
    ...(schema.exclusiveMaximum === undefined ? [] : [`less than ${schema.exclusiveMaximum}`]),
    ...range(schema.minLength, schema.maxLength, " characters"),
    ...range(schema.minItems, schema.maxItems, " entries"),
  ];
  const nested = (schema.anyOf ?? []).flatMap(limitsOf);
  const usual = schema.default === undefined || schema.default === null ? [] : [`${JSON.stringify(schema.default)} if left out`];
  return [...own, ...nested, ...usual];
}

const fieldOf = (name: string, schema: Schema, required: boolean, text = schema.description): Field => ({
  name,
  type: typeOf(schema),
  required,
  text,
  limits: limitsOf(schema),
});

/** JSON as its type, everything else as what it is, such as `application/pdf`. */
function contentOf(content: Content | undefined): TypePart[] | undefined {
  if (!content) return undefined;
  const json = content["application/json"]?.schema;
  return json ? typeOf(json) : [Object.keys(content).join(" | ")];
}

const place = (path: string, { name, in: where }: Parameter) => (where === "path" ? path.indexOf(`{${name}}`) : path.length);

function operationOf(method: string, path: string, raw: RawOperation): Operation {
  const statuses = Object.entries(raw.responses);
  const [scheme] = Object.keys(raw.security?.[0] ?? {});
  return {
    id: raw.operationId,
    method: method.toUpperCase(),
    path,
    title: raw.summary,
    text: raw.description,
    // A way to sign in that is new here must not look like none.
    who: scheme === undefined ? "anyone" : (who[scheme] ?? "device"),
    // Those in the path first, in its order.
    parameters: [...(raw.parameters ?? [])].sort((one, other) => place(path, one) - place(path, other)).map((one) => fieldOf(one.name, one.schema, one.required ?? false, one.description)),
    body: contentOf(raw.requestBody?.content),
    answers: statuses.filter(([status]) => status.startsWith("2")).map(([status, { content }]) => ({ status, type: contentOf(content) })),
    refusals: statuses.map(([status]) => status).filter((status) => !status.startsWith("2")),
  };
}

function modelFor(name: string, schema: Schema): Model {
  const fields = Object.entries(schema.properties ?? {}).map(([field, one]) => fieldOf(field, one, schema.required?.includes(field) ?? false));
  return { name, text: schema.description, fields, type: schema.properties ? undefined : typeOf(schema) };
}

const namesIn = (parts: TypePart[]) => parts.flatMap((part) => (typeof part === "string" ? [] : [part.model]));

/** The models that these operations use, and those that they are made of. */
function modelsFor(operations: Operation[], schemas: Record<string, Schema>): Model[] {
  const found = new Map<string, Model>();
  const look = (names: string[]) => {
    for (const name of names) {
      const schema = schemas[name];
      if (found.has(name) || !schema) continue;
      const model = modelFor(name, schema);
      found.set(name, model);
      look([...model.fields.flatMap(({ type }) => namesIn(type)), ...namesIn(model.type ?? [])]);
    }
  };
  for (const { parameters, body, answers } of operations) {
    look([...parameters.flatMap(({ type }) => namesIn(type)), ...namesIn(body ?? []), ...answers.flatMap(({ type }) => namesIn(type ?? []))]);
  }
  return [...found.values()].sort((one, other) => one.name.localeCompare(other.name, "en"));
}

export function groupsOf({ paths, components }: Contract): Group[] {
  const groups = new Map<string, Operation[]>();
  for (const [path, methods] of Object.entries(paths)) {
    for (const [method, raw] of Object.entries(methods)) {
      const [name = "Other"] = raw.tags;
      groups.set(name, [...(groups.get(name) ?? []), operationOf(method, path, raw)]);
    }
  }
  return [...groups]
    .map(([name, operations]) => ({ slug: name.toLowerCase().replaceAll(" ", "-"), name, operations, models: modelsFor(operations, components.schemas) }))
    .sort((one, other) => one.name.localeCompare(other.name, "en"));
}

// Read once, when the pages are built.
export const contract = JSON.parse(readFileSync(join(process.cwd(), "../api/openapi.json"), "utf8")) as Contract;
export const groups = groupsOf(contract);
