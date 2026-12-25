import type { components } from "./schema.ts";

export type WebhookMessage = components["schemas"]["WebhookMessage"] | components["schemas"]["WebhookTest"];

/** The message isn't from Chargeweave, was changed on the way, or is too old. Answer with 400. */
export class WebhookError extends Error {
  override name = "WebhookError";
}

export type Received = {
  /** The one that was shown when the webhook was added (`whsec_…`). */
  secret: string;
  headers: Headers | Record<string, string | string[] | undefined>;
  /** Exactly as it arrived. Read as JSON and written again, it wouldn't fit the signature. */
  body: string | Uint8Array<ArrayBuffer>;
  /** So old may it be, in seconds. */
  tolerance?: number;
};

/**
 * Gives the message, once it is certain who sent it. The same one can arrive twice: compare the
 * header `webhook-id`.
 */
export async function readWebhook({ secret, headers, body, tolerance = 300 }: Received): Promise<WebhookMessage> {
  const [id, timestamp, signatures] = ["webhook-id", "webhook-timestamp", "webhook-signature"].map((name) => header(headers, name));
  if (!id || !timestamp || !signatures) throw new WebhookError("A header is missing.");
  const sent = Number(timestamp);
  if (!Number.isInteger(sent) || Math.abs(Date.now() / 1000 - sent) > tolerance) throw new WebhookError("The message is too old, or a clock is wrong.");

  const bytes = typeof body === "string" ? new TextEncoder().encode(body) : body;
  const before = new TextEncoder().encode(`${id}.${timestamp}.`);
  const signed = new Uint8Array(before.length + bytes.length);
  signed.set(before);
  signed.set(bytes, before.length);
  const raw = fromBase64(secret.replace(/^whsec_/, ""));
  if (!raw?.length) throw new TypeError("This isn't the secret of a webhook.");
  const key = await crypto.subtle.importKey("raw", raw, { name: "HMAC", hash: "SHA-256" }, false, ["verify"]);
  for (const one of signatures.split(" ")) {
    const signature = one.startsWith("v1,") && fromBase64(one.slice(3));
    if (signature && (await crypto.subtle.verify("HMAC", key, signature, signed))) return JSON.parse(new TextDecoder().decode(bytes)) as WebhookMessage;
  }
  throw new WebhookError("The signature is wrong.");
}

function header(headers: Received["headers"], name: string): string | undefined {
  if (headers instanceof Headers) return headers.get(name) ?? undefined;
  const value = Object.entries(headers).find(([one]) => one.toLowerCase() === name)?.[1];
  return Array.isArray(value) ? value[0] : value;
}

function fromBase64(text: string): Uint8Array<ArrayBuffer> | null {
  try {
    return Uint8Array.from(atob(text), (one) => one.charCodeAt(0));
  } catch {
    return null;
  }
}
