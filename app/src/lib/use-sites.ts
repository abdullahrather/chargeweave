import { useCallback, useEffect, useRef, useState } from 'react';
import { AppState } from 'react-native';

import { api, type SiteDetails, type Sites } from './api/client';
import { sectionOf, type Bounds } from './map';

/** Milliseconds between two looks, because what is free changes all the time. */
const AGAIN = 20_000;

/** Runs at once, every so often while the app is in front, and when somebody comes back to it. */
function useAgain(read: () => void) {
  useEffect(() => {
    read();
    const timer = setInterval(() => {
      if (AppState.currentState === 'active') read();
    }, AGAIN);
    const listener = AppState.addEventListener('change', (state) => {
      if (state === 'active') read();
    });
    return () => {
      clearInterval(timer);
      listener.remove();
    };
  }, [read]);
}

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
  useAgain(read);
  useEffect(() => () => asked.current?.abort(), []);
  return { found, failed };
}

/** One site with its prices and points. `null`: guests can't pay there. */
export function useSite(id: string) {
  const [site, setSite] = useState<SiteDetails | null>();
  const [failed, setFailed] = useState(false);
  const read = useCallback(async () => {
    try {
      const { data, response } = await api.GET('/guests/sites/{site_id}', { params: { path: { site_id: id } } });
      if (!data && response.status !== 404 && response.status !== 422) throw new Error(`The API answered ${response.status}`);
      setSite(data ?? null);
      setFailed(false);
    } catch {
      setFailed(true);
    }
  }, [id]);
  useAgain(read);
  return { site, failed, read };
}
