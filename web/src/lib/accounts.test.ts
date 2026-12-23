import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

// The parts of Next.js that only work inside a request, as plain objects.
const jar = new Map<string, { value: string; options?: Record<string, unknown> }>();
vi.mock("server-only", () => ({}));
vi.mock("next/headers", () => ({
  headers: async () => new Headers({ "x-forwarded-for": "203.0.113.7" }),
  cookies: async () => ({
    get: (name: string) => jar.get(name),
    set: (name: string, value: string, options?: Record<string, unknown>) => jar.set(name, { value, options }),
    delete: (name: string) => jar.delete(name),
  }),
}));
class Redirect extends Error {}
vi.mock("next/navigation", () => ({
  unstable_rethrow: () => {},
  redirect: (url: string) => {
    throw new Redirect(url);
  },
}));

const { signIn, signOut, signUp } = await import("./accounts");

let requests: Request[];
function apiAnswers(status: number, body?: unknown) {
  vi.stubGlobal("fetch", async (request: Request) => {
    requests.push(request);
    return new Response(body === undefined ? null : JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json" },
    });
  });
}

function form(fields: Record<string, string>) {
  const data = new FormData();
  for (const [name, value] of Object.entries(fields)) data.set(name, value);
  return data;
}

beforeEach(() => {
  jar.clear();
  requests = [];
});
afterEach(() => vi.unstubAllGlobals());

const session = {
  token: "session-token",
  expires_at: "2027-01-13T10:00:00Z",
  user: { id: "1", email: "mira@example.com", name: "Mira", locale: "en" },
};
const details = { lang: "en", email: "mira@example.com", password: "long enough pw" };

describe("signIn", () => {
  it("keeps the token in a cookie that scripts can't read and names the visitor to the API", async () => {
    apiAnswers(200, session);
    await expect(signIn({}, form(details))).rejects.toThrow(new Redirect("/en/organisations"));
    expect(jar.get("chargeweave_session")).toEqual({
      value: "session-token",
      options: { httpOnly: true, secure: false, sameSite: "lax", path: "/", expires: new Date(session.expires_at) },
    });
    expect(requests[0].headers.get("x-forwarded-for")).toBe("203.0.113.7");
  });

  it("goes back to the page that asked, but never off the website", async () => {
    apiAnswers(200, session);
    const back = "/de/invitation?token=abc";
    await expect(signIn({}, form({ ...details, next: back }))).rejects.toThrow(new Redirect(back));
    await expect(signIn({}, form({ ...details, next: "//evil.example/en/x" }))).rejects.toThrow(new Redirect("/en/organisations"));
  });

  it("offers a new link when the address isn't confirmed", async () => {
    apiAnswers(403, { code: "email_not_verified", message: "…" });
    expect((await signIn({}, form(details))).unverified).toBe(true);
    expect(jar.size).toBe(0);
  });
});

it("never sends the password back to the page", async () => {
  apiAnswers(422, { code: "invalid", message: "…", fields: { password: "too_short" } });
  const state = await signUp({}, form({ lang: "en", name: "Mira", email: "mira@example.com", password: "short" }));
  expect(state.values).toEqual({ name: "Mira", email: "mira@example.com" });
});

it("says so when the API can't be reached", async () => {
  vi.stubGlobal("fetch", async () => Promise.reject(new TypeError("fetch failed")));
  vi.spyOn(console, "error").mockImplementation(() => {});
  expect((await signIn({}, form(details))).error).toBe("Something went wrong. Please try again.");
});

it("signing out ends the session in the API and forgets it here", async () => {
  jar.set("chargeweave_session", { value: "session-token" });
  apiAnswers(204);
  await expect(signOut(form({ lang: "de" }))).rejects.toThrow(new Redirect("/de"));
  expect(requests[0].headers.get("authorization")).toBe("Bearer session-token");
  expect(jar.size).toBe(0);
});
