import * as Notifications from 'expo-notifications';
import { useRouter } from 'expo-router';
import { useEffect } from 'react';

/** Shows messages about the car also while the app is open, and leads to it when somebody taps one. */
export function Messages() {
  const router = useRouter();
  const tapped = Notifications.useLastNotificationResponse()?.notification.request.identifier;
  useEffect(() => {
    Notifications.setNotificationHandler({
      handleNotification: async () => ({ shouldShowBanner: true, shouldShowList: true, shouldPlaySound: true, shouldSetBadge: false }),
    });
  }, []);
  useEffect(() => {
    if (tapped) router.push('/charging');
  }, [tapped, router]);
  return null;
}
