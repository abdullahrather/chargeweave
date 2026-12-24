import { useCallback, useState } from 'react';

import { api } from './api/client';
import { goesOn, sawPayment, usePayments } from './payments';
import { useAgain } from './use-again';

/** Milliseconds between two looks. The station reports every few seconds at best. */
const CHARGING = 5_000;
const WAITING = 2_000;

/** One of the payments made with this phone. `null`: there is none with that number. */
export function usePayment(number: number) {
  const payments = usePayments();
  const [failed, setFailed] = useState(false);
  const [gone, setGone] = useState(false);
  const kept = payments && (payments.find((one) => one.number === number) ?? null);
  const token = kept?.token;
  const step = kept?.seen?.payment.step;
  const read = useCallback(async () => {
    if (token === undefined) return;
    try {
      const { data, response } = await api.GET('/guests/payments/{token}', { params: { path: { token } } });
      if (data) await sawPayment(number, data);
      else if (response.status !== 404) throw new Error(`The API answered ${response.status}`);
      setGone(!data);
      setFailed(false);
    } catch {
      setFailed(true);
    }
  }, [token, number]);
  useAgain(read, gone || !goesOn(step) ? null : step === 'charging' ? CHARGING : WAITING);
  return { kept, failed, gone };
}
