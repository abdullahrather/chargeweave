import { Geist_400Regular } from '@expo-google-fonts/geist/400Regular';
import { Geist_500Medium } from '@expo-google-fonts/geist/500Medium';
import { Geist_600SemiBold } from '@expo-google-fonts/geist/600SemiBold';
import { useFonts } from 'expo-font';
import { Stack } from 'expo-router';
import { useEffect } from 'react';
import { useColorScheme } from 'react-native';

import { usePhone } from '@/lib/phone';
import { rescuePhoto } from '@/lib/photos';
import { loadSession, useToken } from '@/lib/session';
import { useSync } from '@/lib/use-sync';
import { useColors } from '@/theme';

export default function RootLayout() {
  // The splash screen stays until there is something to show.
  const [loaded, failed] = useFonts({ Geist_400Regular, Geist_500Medium, Geist_600SemiBold });
  const token = useToken();
  const { account } = usePhone();
  const colors = useColors();
  const dark = useColorScheme() === 'dark';
  useEffect(() => {
    void loadSession();
    void rescuePhoto().catch(() => undefined);
  }, []);
  useSync(Boolean(token));
  if ((!loaded && !failed) || token === undefined) return null;
  return (
    <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.background }, statusBarStyle: dark ? 'light' : 'dark' }}>
      {/* Whose sign-in has run out can still work with what is on the phone. */}
      <Stack.Protected guard={account !== null}>
        <Stack.Screen name="index" />
        <Stack.Screen name="account" />
        <Stack.Screen name="tickets/[id]" />
        <Stack.Screen name="parts/[ticket]" />
        <Stack.Screen name="scan" />
        <Stack.Screen name="stations/[code]" />
      </Stack.Protected>
      <Stack.Protected guard={!account || !token}>
        <Stack.Screen name="sign-in" />
      </Stack.Protected>
    </Stack>
  );
}
