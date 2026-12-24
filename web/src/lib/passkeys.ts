/** Talks to the browser about passkeys. Only for use in the browser. */

type Json = Record<string, unknown>;

/** Whether this browser can do it. Those since the beginning of 2025 can. */
export const knowsPasskeys = () => typeof PublicKeyCredential !== "undefined" && "parseRequestOptionsFromJSON" in PublicKeyCredential;

const toJson = (credential: Credential | null) => (credential as PublicKeyCredential).toJSON() as unknown as Json;

export async function makePasskey(options: Json): Promise<Json> {
  const publicKey = PublicKeyCredential.parseCreationOptionsFromJSON(options as unknown as PublicKeyCredentialCreationOptionsJSON);
  return toJson(await navigator.credentials.create({ publicKey }));
}

export async function signWithPasskey(options: Json): Promise<Json> {
  const publicKey = PublicKeyCredential.parseRequestOptionsFromJSON(options as unknown as PublicKeyCredentialRequestOptionsJSON);
  return toJson(await navigator.credentials.get({ publicKey }));
}

/** What went wrong, as the name of a text. Browsers don't say whether a person said no or there was no passkey. */
export function whyNot(error: unknown): "stopped" | "known" | "unusable" {
  const name = error instanceof DOMException ? error.name : "";
  return name === "NotAllowedError" || name === "AbortError" ? "stopped" : name === "InvalidStateError" ? "known" : "unusable";
}
