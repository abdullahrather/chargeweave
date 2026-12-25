import { addresses } from "./addresses.ts";
import type { components, operations } from "./schema.ts";

type Problem = components["schemas"]["ProblemBody"];
type Name = keyof typeof addresses;
type Simplify<T> = { [Key in keyof T]: T[Key] };

/** With `organisationId` among the options, it can be left out of every call. */
type Path<P> = P extends { organisation_id: string } ? Omit<P, "organisation_id"> & { organisation_id?: string } : P;
type Part<Key extends string, T> = [T] extends [never] ? unknown : undefined extends T ? unknown : { [K in Key]: T } extends infer Whole ? (Record<never, never> extends T ? Partial<Whole> : Whole) : never;
type Query<P> = P extends { query: infer Q } ? Part<"query", Q> : P extends { query?: infer Q } ? ([Exclude<Q, undefined>] extends [never] ? unknown : { query?: Exclude<Q, undefined> }) : unknown;
type Body<Op> = Op extends { requestBody: { content: infer Content } }
  ? { body: Content extends { "application/json": infer Json } ? Json : Blob }
  : Op extends { requestBody?: { content: { "application/json": infer Json } } }
    ? { body?: Json }
    : unknown;

/** What an operation needs, by its name. */
export type Input<N extends Name> = Simplify<
  (operations[N]["parameters"] extends { path: infer P } ? Part<"path", Path<P>> : unknown) &
    Query<operations[N]["parameters"]> &
    Body<operations[N]> & { signal?: AbortSignal }
>;

type Good<R> = { [Status in keyof R]: Status extends 200 | 201 | 202 | 204 ? R[Status] : never }[keyof R];
type Read<Answer> = Answer extends { content: infer Content }
  ? Content extends { "application/json": infer Json }
    ? Json
    : Content extends { "text/event-stream": unknown }
      ? Response
      : Blob
  : undefined;

/** What an operation answers, by its name. */
export type Output<N extends Name> = Read<Good<operations[N]["responses"]>>;

export type Chargeweave = {
  [N in Name]: (...input: Record<never, never> extends Input<N> ? [input?: Input<N>] : [input: Input<N>]) => Promise<Output<N>>;
};

export type Options = {
  /** Where the server is, such as `https://api.example.com`. */
  url: string;
  /** An API key (`cwk_…`) or the token from signing in. */
  key?: string;
  /** Saves saying it with every call. */
  organisationId?: string;
  /** Instead of the global one, for example to log requests. */
  fetch?: typeof fetch;
};

/** The API said no. */
export class ChargeweaveError extends Error {
  override name = "ChargeweaveError";
  readonly status: number;
  /** Such as `not_found`. Stays the same, unlike the message. */
  readonly code: string;
  /** What is wrong with which field, if it is about fields. */
  readonly fields: NonNullable<Problem["fields"]>;

  constructor(status: number, problem: Partial<Problem>) {
    super(problem.message ?? `The API answered ${status}.`);
    this.status = status;
    this.code = problem.code ?? "unknown";
    this.fields = problem.fields ?? {};
  }
}

type AnyInput = { path?: Record<string, unknown>; query?: Record<string, unknown>; body?: unknown; signal?: AbortSignal };

/** The API, with a method for each operation. The website lists them under `/en/developers`. */
export function chargeweave(options: Options): Chargeweave {
  const call = (address: string) => async (input: AnyInput = {}) => {
    const [method = "GET", path = ""] = address.split(" ");
    const given = { organisation_id: options.organisationId, ...input.path };
    const url = new URL(options.url.replace(/\/$/, "") + fill(path, given));
    for (const [name, value] of Object.entries(input.query ?? {})) {
      for (const one of Array.isArray(value) ? value : [value]) if (one !== undefined && one !== null) url.searchParams.append(name, String(one));
    }
    const headers = new Headers();
    if (options.key) headers.set("Authorization", `Bearer ${options.key}`);
    const request: RequestInit = { method, headers };
    if (input.signal) request.signal = input.signal;
    if (input.body instanceof Blob) {
      headers.set("Content-Type", input.body.type);
      request.body = input.body;
    } else if (input.body !== undefined) {
      headers.set("Content-Type", "application/json");
      request.body = JSON.stringify(input.body);
    }
    return read(await (options.fetch ?? fetch)(url, request));
  };
  return Object.fromEntries(Object.entries(addresses).map(([name, address]) => [name, call(address)])) as unknown as Chargeweave;
}

function fill(path: string, given: Record<string, unknown>): string {
  return path.replace(/\{(\w+)\}/g, (_, name: string) => {
    const value = given[name];
    if (value === undefined || value === null || value === "") throw new TypeError(`${name} is missing`);
    return encodeURIComponent(String(value));
  });
}

async function read(answer: Response): Promise<unknown> {
  const kind = answer.headers.get("Content-Type") ?? "";
  if (!answer.ok) {
    // Something in between can have answered, which knows nothing of our problems.
    const problem = kind.startsWith("application/json") ? await answer.json().catch(() => null) : null;
    throw new ChargeweaveError(answer.status, problem ?? {});
  }
  if (kind.startsWith("application/json")) return answer.json();
  if (kind.startsWith("text/event-stream")) return answer;
  return answer.status === 200 ? answer.blob() : undefined;
}
