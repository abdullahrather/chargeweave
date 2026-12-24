import { router } from 'expo-router';
import { Pressable, StyleSheet, View } from 'react-native';

import { Dot, Text } from '@/components/ui';
import { useText } from '@/i18n';
import { energy, money } from '@/lib/format';
import { goesOn, payments } from '@/lib/payments';
import { stepColor } from '@/lib/steps';
import { usePayment } from '@/lib/use-payment';
import { themedStyles, useColors } from '@/theme';

/** Leads from the map back to whatever was paid for and isn't over. */
export function Running() {
  const numbers = (payments.useValue() ?? []).filter(({ seen }) => goesOn(seen?.payment.step)).map(({ number }) => number);
  return numbers.map((number) => <One key={number} number={number} />);
}

function One({ number }: { number: number }) {
  const { t, lang } = useText();
  const colors = useColors();
  const styles = useStyles();
  const { kept, gone } = usePayment(number);
  const payment = kept?.seen?.payment;
  if (!payment || gone) return null;
  const { step, session, currency } = payment;
  return (
    <Pressable
      accessibilityRole="link"
      onPress={() => router.push({ pathname: '/payments/[number]', params: { number } })}
      style={({ pressed }) => [styles.card, pressed && { backgroundColor: colors.pressed }]}
    >
      <Dot color={stepColor(colors, step)} />
      <View style={styles.grow}>
        <Text weight="bold">{t.payment.headlines[step]}</Text>
        <Text size="small" tone="muted" numberOfLines={1}>
          {session ? [energy(lang, session.kwh), session.cost && money(lang, session.cost.total, currency)].filter(Boolean).join(' · ') : payment.site}
        </Text>
      </View>
      <Text tone="link" weight="medium" importantForAccessibility="no">
        ›
      </Text>
    </Pressable>
  );
}

const useStyles = themedStyles((c) =>
  StyleSheet.create({
    card: {
      minHeight: 56,
      flexDirection: 'row',
      alignItems: 'center',
      gap: 12,
      paddingHorizontal: 16,
      paddingVertical: 10,
      borderRadius: 16,
      borderWidth: 1,
      borderColor: c.line,
      backgroundColor: c.surface,
      elevation: 3,
    },
    grow: { flex: 1 },
  }),
);
