import { Geist_400Regular } from '@expo-google-fonts/geist/400Regular';
import { Geist_500Medium } from '@expo-google-fonts/geist/500Medium';
import { Geist_600SemiBold } from '@expo-google-fonts/geist/600SemiBold';
import { useFonts } from 'expo-font';
import { Stack } from 'expo-router';
import { useColorScheme } from 'react-native';

import { Messages } from '@/components/messages';
import { canHear } from '@/lib/push';
import { useColors } from '@/theme';

export default function RootLayout() {
  // The splash screen stays until there is something to show.
  const [loaded, failed] = useFonts({ Geist_400Regular, Geist_500Medium, Geist_600SemiBold });
  const colors = useColors();
  const dark = useColorScheme() === 'dark';
  if (!loaded && !failed) return null;
  return (
    <>
      <Stack
        screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.background }, statusBarStyle: dark ? 'light' : 'dark' }}
      />
      {canHear() && <Messages />}
    </>
  );
}
