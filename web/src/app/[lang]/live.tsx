"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";

const SECOND = 1000;
// However much happens, the page is read again at most this often.
const PAUSE = 2 * SECOND;
// Without a word from the server, and while it can't be followed.
const SELDOM = 30 * SECOND;
const OFTEN = 5 * SECOND;

/**
 * Reads the page's data again when something happens in the organisation, or only at one of its stations.
 * Nothing goes on while nobody looks at the page: browsers allow a site only a few open connections.
 */
export function Live({ station }: { station?: string }) {
  const router = useRouter();
  // /<language>/organisations/<id>
  const organisation = usePathname().split("/").slice(0, 4).join("/");
  useEffect(() => {
    let source: EventSource | undefined;
    let last = Date.now();
    let waiting: ReturnType<typeof setTimeout> | undefined;

    const read = () => {
      clearTimeout(waiting);
      waiting = undefined;
      last = Date.now();
      router.refresh();
    };
    const readSoon = () => {
      waiting ??= setTimeout(read, Math.max(0, last + PAUSE - Date.now()));
    };
    const hear = ({ data }: MessageEvent<string>) => {
      const { stations } = JSON.parse(data) as { stations: string[] };
      if (!station || stations.includes(station)) readSoon();
    };
    const follow = () => {
      source?.close();
      source = undefined;
      clearTimeout(waiting);
      waiting = undefined;
      if (document.visibilityState !== "visible") return;
      source = new EventSource(`${organisation}/changes`);
      source.addEventListener("message", hear);
      // Nobody told of what happened after the page was made and before this, or while it was away.
      source.addEventListener("open", readSoon);
    };
    const comeBack = () => {
      follow();
      if (source) read();
    };

    follow();
    const timer = setInterval(() => {
      const pause = source?.readyState === EventSource.OPEN ? SELDOM : OFTEN;
      if (source && Date.now() - last >= pause) read();
    }, SECOND);
    document.addEventListener("visibilitychange", comeBack);
    return () => {
      source?.close();
      clearInterval(timer);
      clearTimeout(waiting);
      document.removeEventListener("visibilitychange", comeBack);
    };
  }, [router, organisation, station]);
  return null;
}
