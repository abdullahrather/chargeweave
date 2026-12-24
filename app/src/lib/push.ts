import Constants from 'expo-constants';
import { AndroidImportance, getDevicePushTokenAsync, requestPermissionsAsync, setNotificationChannelAsync } from 'expo-notifications';
import { Platform } from 'react-native';

import { api } from './api/client';

/** The name that the server uses, too (push.py). */
const CHANNEL = 'charging';

/** Whether this app was built with a Firebase project. So far only for Android. */
export const canHear = () => Platform.OS === 'android' && Constants.expoConfig?.extra?.push === true;

/** Has the server tell this phone what becomes of the car. Asks for permission first. */
export async function hearAbout(token: string, channel: string): Promise<'on' | 'forbidden' | 'failed'> {
  try {
    // Android asks for permission only once there is a channel.
    await setNotificationChannelAsync(CHANNEL, { name: channel, importance: AndroidImportance.HIGH });
    const { granted } = await requestPermissionsAsync();
    if (!granted) return 'forbidden';
    const { data: phone } = await getDevicePushTokenAsync();
    const { response } = await api.PUT('/guests/payments/{token}/phone', { params: { path: { token } }, body: { phone } });
    return response.ok ? 'on' : 'failed';
  } catch {
    return 'failed';
  }
}
