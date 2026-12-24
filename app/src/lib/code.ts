import { webUrl } from './api/client';

export type PointCode = { code: string; evse: string };

/** Which charging point a QR code means. Nothing if it isn't one of this network's codes. */
export function pointOf(scanned: string): PointCode | undefined {
  if (!scanned.startsWith(`${webUrl}/`)) return undefined;
  const [, code, evse] = /^(?:\/(?:en|de))?\/charge\/([\w-]{1,20})\/(\d{1,4})\/?$/.exec(scanned.slice(webUrl.length)) ?? [];
  return code && evse ? { code, evse } : undefined;
}
