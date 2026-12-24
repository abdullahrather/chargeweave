import * as SecureStore from 'expo-secure-store';

import type { Payment, Step } from './api/client';
import { createStore } from './store';

/** A payment made with this phone. Whoever has its token can stop the car, so it stays in the phone's secure storage. */
export type Kept = {
  number: number;
  token: string;
  /** Where to pay, as long as that hasn't happened. */
  url: string;
  /** The server tells this phone about it. */
  heard?: boolean;
  /** What the server said last, for when there is no connection. */
  seen?: { at: string; payment: Payment };
};

/** The number of the last payment. Numbers aren't used again. */
const LAST = 'payments';
const key = (number: number) => `payments.${number}`;
const last = async () => Number((await SecureStore.getItemAsync(LAST)) ?? 0);

/** The payments made with this phone, the newest first. */
export const payments = createStore<Kept[]>(async () => {
  const count = await last();
  const numbers = Array.from({ length: count }, (_, i) => count - i);
  const found = await Promise.all(
    numbers.map(async (number) => {
      const [payment, seen] = await Promise.all([SecureStore.getItemAsync(key(number)), SecureStore.getItemAsync(`${key(number)}.seen`)]);
      // One that was removed or can't be read any more doesn't hide the others.
      return payment ? [{ number, ...JSON.parse(payment), ...(seen && { seen: JSON.parse(seen) }) } as Kept] : [];
    }),
  );
  return found.flat();
});

/** Remembers a payment before anybody pays, so that nothing can come in between. */
export async function keepPayment(token: string, url: string): Promise<number> {
  const others = await payments.load();
  const number = (await last()) + 1;
  await SecureStore.setItemAsync(key(number), JSON.stringify({ token, url }));
  await SecureStore.setItemAsync(LAST, String(number));
  payments.set([{ number, token, url }, ...others]);
  return number;
}

export async function sawPayment(number: number, payment: Payment): Promise<void> {
  const known = await payments.load();
  // Removed while the server was answering.
  if (!known.some((one) => one.number === number)) return;
  const seen = { at: new Date().toISOString(), payment };
  payments.set(known.map((one) => (one.number === number ? { ...one, seen } : one)));
  // Not worth a message if it fails: it is only for later, without a connection.
  await SecureStore.setItemAsync(`${key(number)}.seen`, JSON.stringify(seen)).catch(() => undefined);
}

/** Remembers that the server tells this phone about it. */
export async function heardPayment(number: number): Promise<void> {
  const known = await payments.load();
  payments.set(known.map((one) => (one.number === number ? { ...one, heard: true } : one)));
  const found = known.find((one) => one.number === number);
  if (found) await SecureStore.setItemAsync(key(number), JSON.stringify({ token: found.token, url: found.url, heard: true })).catch(() => undefined);
}

export async function removePayment(number: number): Promise<void> {
  await SecureStore.deleteItemAsync(key(number));
  await SecureStore.deleteItemAsync(`${key(number)}.seen`);
  payments.set((await payments.load()).filter((one) => one.number !== number));
}

const RUNNING: Step[] = ['paying', 'starting', 'charging', 'stopping', 'settling'];

/** Whether something still happens by itself. Nobody has looked yet: it may. */
export const goesOn = (step: Step | undefined) => step === undefined || RUNNING.includes(step);
