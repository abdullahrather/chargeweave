import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { getDictionary } from "@/i18n/dictionaries";

const jar = new Map<string, { value: string; options?: Record<string, unknown> }>();
vi.mock("server-only", () => ({}));
vi.mock("next/headers", () => ({
  headers: async () => new Headers(),
  cookies: async () => ({
    get: (name: string) => jar.get(name),
    set: (name: string, value: string, options?: Record<string, unknown>) => jar.set(name, { value, options }),
    delete: ({ name }: { name: string }) => jar.delete(name),
  }),
}));
vi.mock("next/navigation", () => ({ unstable_rethrow: () => {}, redirect: vi.fn() }));

const { finishSignIn, keepStart, whyAgain } = await import("./sso");

let requests: Request[];
function apiAnswers(status: number, body: unknown) {
  vi.stubGlobal("fetch", async (request: Request) => {
    requests.push(request);
    return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
  });
}

const session = { token: "session-token", expires_at: "2027-01-13T10:00:00Z", user: { id: "1", email: "lena@nordlicht.example", name: "Lena", locale: "de" } };
const back = new URLSearchParams({ state: "s", code: "c" });

beforeEach(() => {
  jar.clear();
  requests = [];
});
afterEach(() => vi.unstubAllGlobals());

it("signs in with the browser's own token and goes on where the person wanted to", async () => {
  await keepStart({ browser: "of this browser", lang: "de", next: "/de/organisations/1/alarms" });
  expect(jar.get("chargeweave_sso")?.options).toMatchObject({ httpOnly: true, sameSite: "lax", path: "/sso" });
  apiAnswers(200, session);
  expect(await finishSignIn(back)).toBe("/de/organisations/1/alarms");
  expect(await requests[0].json()).toEqual({ state: "s", code: "c", browser_token: "of this browser", device_name: "Web" });
  expect(jar.get("chargeweave_session")?.value).toBe("session-token");
  expect(jar.has("chargeweave_sso")).toBe(false);
});

it("never leads to another website", async () => {
  await keepStart({ browser: "x", lang: "de", next: "https://evil.example/de/" });
  apiAnswers(200, session);
  expect(await finishSignIn(back)).toBe("/de/organisations");
});

it("asks nobody when another browser comes back, or nothing was started", async () => {
  apiAnswers(200, session);
  expect(await finishSignIn(back)).toBe("/en/sign-in/sso?reason=sso_failed");
  jar.set("chargeweave_sso", { value: "{}" });
  expect(await finishSignIn(back)).toBe("/en/sign-in/sso?reason=sso_failed");
  expect(requests).toEqual([]);
  expect(jar.has("chargeweave_session")).toBe(false);
});

it("says why it didn't work, and remembers where the person wanted to go", async () => {
  await keepStart({ browser: "x", lang: "de", next: "/de/account" });
  apiAnswers(403, { code: "sso_not_member", message: "…" });
  expect(await finishSignIn(back)).toBe("/de/sign-in/sso?next=%2Fde%2Faccount&reason=sso_not_member");
  const t = getDictionary("de");
  expect(whyAgain(t, "sso_not_member")).toBe(t.sso.reasons.sso_not_member);
  // The address can say anything.
  expect(whyAgain(t, "constructor")).toBe(t.errors.generic);
  expect(whyAgain(t, "")).toBeUndefined();
});

it("leaves what the app began to the app", async () => {
  apiAnswers(200, session);
  expect(await finishSignIn(new URLSearchParams({ state: "s.app", code: "c" }))).toBe("/sign-in/app?state=s.app&code=c");
  expect(requests).toEqual([]);
});
