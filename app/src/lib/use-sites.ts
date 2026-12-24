import { useCallback, useEffect, useRef, useState } from 'react';

import { api, type Point, type SiteDetails, type Sites } from './api/client';
import { sectionOf, type Bounds } from './map';
import { useAgain } from './use-again';

/** Milliseconds between two looks, because what is free changes all the time. */
const AGAIN = 20_000;

/** The sites in a section of the map. What was found last stays while there is no connection. */
export function useSites(bounds: Bounds | undefined) {
  const [found, setFound] = useState<Sites>();
  const [failed, setFailed] = useState(false);
  const asked = useRef<AbortController>(undefined);
  const [west, south, east, north] = bounds ?? [];
  const read = useCallback(async () => {
    if (west === undefined || south === undefined || east === undefined || north === undefined) return;
    asked.current?.abort();
    const { signal } = (asked.current = new AbortController());
    try {
      const { data, response } = await api.GET('/guests/sites', { params: { query: sectionOf([west, south, east, north]) }, signal });
      if (signal.aborted) return;
      if (!data) throw new Error(`The API answered ${response.status}`);
      setFound(data);
      setFailed(false);
    } catch {
      if (!signal.aborted) setFailed(true);
    }
  }, [west, south, east, north]);
  useAgain(read, AGAIN);
  useEffect(() => () => asked.current?.abort(), []);
  return { found, failed };
}

type Answer<T> = { data?: T; response: Response };

/** What the server says about one thing. `null`: there is no such thing for guests. */
function useOne<T>(ask: () => Promise<Answer<T>>) {
  const [found, setFound] = useState<T | null>();
  const [failed, setFailed] = useState(false);
  const read = useCallback(async () => {
    try {
      const { data, response } = await ask();
      if (!data && response.status !== 404 && response.status !== 422) throw new Error(`The API answered ${response.status}`);
      setFound(data ?? null);
      setFailed(false);
    } catch {
      setFailed(true);
    }
  }, [ask]);
  useAgain(read, AGAIN);
  return { found, failed, read };
}

/** One site with its prices and points. */
export function useSite(id: string) {
  return useOne<SiteDetails>(useCallback(() => api.GET('/guests/sites/{site_id}', { params: { path: { site_id: id } } }), [id]));
}

/** One charging point, by what its QR code says. */
export function usePoint(code: string, evse: number) {
  return useOne<Point>(useCallback(() => api.GET('/guests/points/{code}/{evse}', { params: { path: { code, evse } } }), [code, evse]));
}
