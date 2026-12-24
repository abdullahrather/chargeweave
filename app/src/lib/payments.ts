import * as SecureStore from 'expo-secure-store';
import { useEffect, useSyncExternalStore } from 'react';

import type { Payment, Step } from './api/client';

/** A payment made with this phone. Whoever has its token can stop the car, so it stays in the phone's secure storage. */
export type Kept = {
  number: number;
  token: string;
  /** Where to pay, as long as that hasn't happened. */
  url: string;
  /** What the server said last, for when there is no connection. */
  seen?: { at: string; payment: Payment };
};

const COUNT = 'payments';
const key = (number: number) => `payments.${number}`;

let kept: Kept[] | undefined;
let reading: Promise<Kept[]> | undefined;
const listeners = new Set<() => void>();

function set(payments: Kept[]) {
  kept = payments;
  listeners.forEach((listener) => listener());
}

async function read(): Promise<Kept[]> {
  const count = Number((await SecureStore.getItemAsync(COUNT)) ?? 0);
  const numbers = Array.from({ length: count }, (_, i) => count - i);
  const found = await Promise.all(
    numbers.map(async (number) => {
      const [payment, seen] = await Promise.all([SecureStore.getItemAsync(key(number)), SecureStore.getItemAsync(`${key(number)}.seen`)]);
      // One that can't be read any more doesn't hide the others.
      return payment ? [{ number, ...JSON.parse(payment), ...(seen && { seen: JSON.parse(seen) }) } as Kept] : [];
    }),
  );
  set(found.flat());
  return kept!;
}

/** The payments made with this phone, the newest first. */
export async function loadPayments(): Promise<Kept[]> {
  if (kept) return kept;
  reading ??= read().finally(() => (reading = undefined));
  return reading;
}

/** Remembers a payment before anybody pays, so that nothing can come in between. */
export async function keepPayment(token: string, url: string): Promise<number> {
  const payments = await loadPayments();
  const number = Number((await SecureStore.getItemAsync(COUNT)) ?? 0) + 1;
  await SecureStore.setItemAsync(key(number), JSON.stringify({ token, url }));
  await SecureStore.setItemAsync(COUNT, String(number));
  set([{ number, token, url }, ...payments]);
  return number;
}

export async function sawPayment(number: number, payment: Payment): Promise<void> {
  const seen = { at: new Date().toISOString(), payment };
  set((kept ?? []).map((one) => (one.number === number ? { ...one, seen } : one)));
  // Not worth a message if it fails: it is only for later, without a connection.
  await SecureStore.setItemAsync(`${key(number)}.seen`, JSON.stringify(seen)).catch(() => undefined);
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/** `undefined` until they are read. */
export function usePayments(): Kept[] | undefined {
  useEffect(() => void loadPayments().catch(() => undefined), []);
  return useSyncExternalStore(subscribe, () => kept);
}

const RUNNING: Step[] = ['paying', 'starting', 'charging', 'stopping', 'settling'];

/** Whether something still happens by itself. Nobody has looked yet: it may. */
export const goesOn = (step: Step | undefined) => step === undefined || RUNNING.includes(step);

/** Only for tests: as if the app had been closed. */
export function forgetPayments() {
  kept = undefined;
}
