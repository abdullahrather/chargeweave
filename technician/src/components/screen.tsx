import { router } from 'expo-router';
import type { ReactElement, ReactNode } from 'react';
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, View, type RefreshControlProps } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { Text } from '@/components/ui';
import { useText } from '@/i18n';
import { contentWidth, themedStyles } from '@/theme';

/** A page that scrolls, with the way back on top unless it is the start. */
export function Screen({ children, start, refresh }: { children: ReactNode; start?: boolean; refresh?: ReactElement<RefreshControlProps> }) {
  const { t } = useText();
  const styles = useStyles();
  return (
    <SafeAreaView style={styles.screen}>
      <KeyboardAvoidingView style={styles.screen} behavior={Platform.OS === 'ios' ? 'padding' : 'height'}>
        <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled" refreshControl={refresh}>
          {!start && (
            <Pressable accessibilityRole="button" onPress={goBack} hitSlop={12} style={styles.back}>
              <Text weight="medium" tone="link">
                ‹ {t.back}
              </Text>
            </Pressable>
          )}
          {children}
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

/** Whoever came by a link has nothing behind them but the list. */
export const goBack = () => (router.canGoBack() ? router.back() : router.replace('/'));

export function Card({ children, alert }: { children: ReactNode; alert?: boolean }) {
  const styles = useStyles();
  return (
    <View style={styles.card} accessibilityRole={alert ? 'alert' : undefined}>
      {children}
    </View>
  );
}

export function Section({ title, children }: { title: string; children: ReactNode }) {
  const styles = useStyles();
  return (
    <View style={styles.section}>
      <Text size="heading" weight="bold" accessibilityRole="header">
        {title}
      </Text>
      {children}
    </View>
  );
}

const useStyles = themedStyles((c) =>
  StyleSheet.create({
    screen: { flex: 1, backgroundColor: c.background },
    content: { padding: 20, gap: 20, width: '100%', maxWidth: contentWidth, alignSelf: 'center' },
    back: { alignSelf: 'flex-start' },
    section: { gap: 10 },
    card: { gap: 10, padding: 16, borderRadius: 16, borderWidth: 1, borderColor: c.line, backgroundColor: c.surface },
  }),
);
