import { randomInt } from "node:crypto";

const api = process.env.API_URL ?? "http://localhost:8400";
const mailpit = process.env.MAILPIT_URL ?? "http://localhost:8027";

/** Another one for each call, because the server allows only so many tries from one address. */
const visitor = () => `10.${randomInt(256)}.${randomInt(256)}.${randomInt(1, 255)}`;

export const password = "a long pass phrase";

/** An address nobody has used, so that tests don't get in each other's way. */
export function newAddress(name: string): string {
  return `${name}-${Date.now().toString(36)}${randomInt(1e6)}@example.com`;
}

/** With a whole address instead of a path, it asks another server. */
export async function call<T>(method: string, path: string, body?: unknown, token?: string): Promise<T> {
  const response = await fetch(new URL(path, api), {
    method,
    headers: {
      "Content-Type": body instanceof Buffer ? "image/png" : "application/json",
      "X-Forwarded-For": visitor(),
      ...(token && { Authorization: `Bearer ${token}` }),
    },
    body: body === undefined ? undefined : body instanceof Buffer ? new Uint8Array(body) : JSON.stringify(body),
  });
  const text = await response.text();
  if (!response.ok) throw new Error(`${method} ${path}: ${response.status} ${text}`);
  return (text ? JSON.parse(text) : undefined) as T;
}

/** The newest link to the page in an email to the address, as a path on the website. */
export async function linkFromMail(address: string, page: string): Promise<string> {
  for (let tries = 0; tries < 50; tries++) {
    const query = encodeURIComponent(`to:${address}`);
    const found = await (await fetch(`${mailpit}/api/v1/search?query=${query}`)).json();
    for (const { ID } of found.messages) {
      const message = await (await fetch(`${mailpit}/api/v1/message/${ID}`)).json();
      const link = new RegExp(`https?://\\S+/${page}(?:\\?\\S+)?(?=\\s)`).exec(message.Text)?.[0];
      if (link) return link.replace(/^https?:\/\/[^/]+/, "");
    }
    await new Promise((resolve) => setTimeout(resolve, 200));
  }
  throw new Error(`no email to ${address} with a link to ${page}`);
}

/** Without them guests can't pay. */
export const invoiceDetails = { name: "Nordlicht Laden GmbH", address: "Kai 4\n24103 Kiel", tax_number: "DE123456789", prefix: "NL-" };

/** Pays at a charging point like someone who has scanned its code. Gives the path of the page that follows. */
export async function payAsGuest(code: string, evse: number, language: "en" | "de"): Promise<string> {
  const { url } = await call<{ url: string }>("POST", `/guests/points/${code}/${evse}/payments`, { language });
  const answer = await fetch(url, { method: "POST", body: new URLSearchParams({ card: "works" }), redirect: "manual" });
  return new URL(answer.headers.get("location")!).pathname;
}

/** Makes a confirmed account through the API and gives its session token. */
export async function newPerson(name: string, email: string, server = api): Promise<string> {
  await call("POST", `${server}/auth/sign-up`, { name, email, password, locale: "en" });
  const link = await linkFromMail(email, "verify-email");
  await call("POST", `${server}/auth/verify-email`, { token: new URL(link, "http://web").searchParams.get("token") });
  return (await call<{ token: string }>("POST", `${server}/auth/sign-in`, { email, password })).token;
}

/** A conversation with the assistant that has one question. The organisation has to have turned it on. */
export async function newConversation(organisation: string, question: string, token: string): Promise<string> {
  const response = await fetch(`${api}/organisations/${organisation}/questions`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Forwarded-For": visitor(), Authorization: `Bearer ${token}` },
    body: JSON.stringify({ question }),
  });
  const id = /"conversation_id":"([^"]+)"/.exec(await response.text())?.[1];
  if (!id) throw new Error("the assistant gave no answer");
  return id;
}
