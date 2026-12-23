"use client";

import { useSyncExternalStore } from "react";
import type { Locale } from "@/i18n/locales";

const never = () => () => {};

/** A moment in the visitor's own time zone. The server doesn't know it and writes UTC. */
export function LocalTime({ lang, at }: { lang: Locale; at: string }) {
  const inBrowser = useSyncExternalStore(never, () => true, () => false);
  const format = new Intl.DateTimeFormat(lang === "de" ? "de-DE" : "en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    ...(!inBrowser && { timeZone: "UTC", timeZoneName: "short" }),
  });
  return <time dateTime={at}>{format.format(new Date(at))}</time>;
}
