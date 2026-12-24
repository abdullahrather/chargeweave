import { useEffect, useSyncExternalStore } from 'react';

/** Something that the phone keeps: read once, then shared by all screens. */
export function createStore<T>(read: () => Promise<T>) {
  let value: T | undefined;
  let reading: Promise<T> | undefined;
  const listeners = new Set<() => void>();
  const set = (next: T) => {
    value = next;
    listeners.forEach((listener) => listener());
    return next;
  };
  const load = async (): Promise<T> => {
    if (value !== undefined) return value;
    reading ??= read()
      .then(set)
      .finally(() => (reading = undefined));
    return reading;
  };
  const subscribe = (listener: () => void) => {
    listeners.add(listener);
    return () => listeners.delete(listener);
  };
  return {
    set,
    load,
    /** `undefined` until it is read. */
    useValue(): T | undefined {
      useEffect(() => void load().catch(() => undefined), []);
      return useSyncExternalStore(subscribe, () => value);
    },
    /** Only for tests: as if the app had been closed. */
    forget() {
      value = undefined;
    },
  };
}
