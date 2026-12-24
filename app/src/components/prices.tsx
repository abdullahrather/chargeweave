import { StyleSheet, View } from 'react-native';

import { Text } from '@/components/ui';
import { fill, useText } from '@/i18n';
import type { Prices } from '@/lib/api/client';
import { describeTimes, unitPrice } from '@/lib/format';

export function PriceList({ prices }: { prices: Prices }) {
  const { t, lang } = useText();
  if (prices.parts.length === 0) return <Text>{t.prices.free}</Text>;
  return (
    <>
      {prices.parts.map(({ kind, price, times }, number) => {
        const when = describeTimes(lang, times);
        return (
          <View key={number} style={styles.between}>
            <View style={styles.grow}>
              <Text>{t.prices.kinds[kind]}</Text>
              {when !== '' && (
                <Text size="small" tone="muted">
                  {when}
                </Text>
              )}
            </View>
            <Text weight="bold">
              {unitPrice(lang, Number(price), prices.currency)}
              <Text tone="muted">{t.prices.per[kind]}</Text>
            </Text>
          </View>
        );
      })}
      <Text size="small" tone="muted">
        {fill(t.prices.taxIn, { percent: Number(prices.tax_percent) })}
        {prices.idle_free_minutes ? ` ${fill(t.prices.freeIdle, { minutes: prices.idle_free_minutes })}` : ''}
      </Text>
    </>
  );
}

const styles = StyleSheet.create({
  between: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'baseline', gap: 12 },
  grow: { flex: 1 },
});
