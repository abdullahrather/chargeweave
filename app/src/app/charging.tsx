import { useRouter } from 'expo-router';
import { useEffect } from 'react';

import { loadPayments } from '@/lib/payments';

/** Where the website sends a guest who came from the app to pay: back to the newest payment. */
export default function ChargingScreen() {
  const router = useRouter();
  useEffect(() => {
    void (async () => {
      const [newest] = await loadPayments().catch(() => []);
      // Back to the screen that is still open below, if there is one.
      if (newest) router.dismissTo({ pathname: '/payments/[number]', params: { number: newest.number } });
      else router.replace('/');
    })();
  }, [router]);
  return null;
}
