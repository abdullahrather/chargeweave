import { router } from 'expo-router';
import { useEffect } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import { Running } from '@/components/running';
import { Card, Screen, Section } from '@/components/screen';
import { Dot, Text } from '@/components/ui';
import { fill, useText } from '@/i18n';
import type { SiteDetails } from '@/lib/api/client';
import { addFavourite, favourites } from '@/lib/favourites';
import { dayAndTime, energy, money } from '@/lib/format';
import { payments, type Kept } from '@/lib/payments';
import { useSite } from '@/lib/use-sites';
import { themedStyles, useColors } from '@/theme';

/** What this phone remembers: favourite sites, and where somebody has charged. */
export default function YoursScreen() {
  const { t } = useText();
  const sites = favourites.useValue();
  const receipts = payments.useValue()?.filter(({ seen }) => seen?.payment.step === 'paid' || seen?.payment.step === 'not_charged');
  return (
    <Screen>
      <Text size="title" weight="bold" accessibilityRole="header">
        {t.yours.title}
      </Text>
      <Running />
      {sites && (
        <Section title={t.yours.favourites}>
          {sites.length === 0 ? (
            <Text tone="muted">{t.yours.noFavourites}</Text>
          ) : (
            <Card>
              {sites.map((site) => (
                <Favourite key={site.id} site={site} />
              ))}
            </Card>
          )}
        </Section>
      )}
      {receipts && (
        <Section title={t.yours.sessions}>
          {receipts.length === 0 ? (
            <Text tone="muted">{t.yours.noSessions}</Text>
          ) : (
            <Card>
              {receipts.map((receipt) => (
                <Receipt key={receipt.number} receipt={receipt} />
              ))}
            </Card>
          )}
        </Section>
      )}
      <Text size="small" tone="muted">
        {t.yours.onlyHere}
      </Text>
    </Screen>
  );
}

function Favourite({ site }: { site: SiteDetails }) {
  const { t } = useText();
  const colors = useColors();
  const styles = useStyles();
  const { found, failed } = useSite(site.id);
  useEffect(() => {
    if (found) void addFavourite(found);
  }, [found]);
  const points = failed || !found ? [] : found.stations.flatMap((station) => station.points);
  const free = points.filter(({ state }) => state === 'free').length;
  return (
    <Pressable
      accessibilityRole="link"
      onPress={() => router.push({ pathname: '/sites/[id]', params: { id: site.id } })}
      style={({ pressed }) => [styles.row, pressed && { backgroundColor: colors.pressed }]}
    >
      <View style={styles.grow}>
        <Text weight="medium">{site.name}</Text>
        <Text size="small" tone="muted">
          {found === null ? t.site.gone : site.address}
        </Text>
      </View>
      {points.length > 0 && (
        <View style={styles.free}>
          <Dot color={free > 0 ? colors.success : colors.muted} />
          <Text size="small">{fill(t.map.free, { free, points: points.length })}</Text>
        </View>
      )}
    </Pressable>
  );
}

function Receipt({ receipt: { number, seen } }: { receipt: Kept }) {
  const { lang } = useText();
  const colors = useColors();
  const styles = useStyles();
  if (!seen) return null;
  const { site, session, created_at, captured, refunded, currency } = seen.payment;
  return (
    <Pressable
      accessibilityRole="link"
      onPress={() => router.push({ pathname: '/payments/[number]', params: { number } })}
      style={({ pressed }) => [styles.row, pressed && { backgroundColor: colors.pressed }]}
    >
      <View style={styles.grow}>
        <Text weight="medium">{site}</Text>
        <Text size="small" tone="muted">
          {[dayAndTime(lang, session?.started_at ?? created_at), session && energy(lang, session.kwh)].filter(Boolean).join(' · ')}
        </Text>
      </View>
      <Text weight="medium" style={styles.figures}>
        {money(lang, captured - refunded, currency)}
      </Text>
    </Pressable>
  );
}

const useStyles = themedStyles(() =>
  StyleSheet.create({
    row: { minHeight: 48, flexDirection: 'row', alignItems: 'center', gap: 12, marginHorizontal: -8, paddingHorizontal: 8, paddingVertical: 4, borderRadius: 10 },
    grow: { flex: 1 },
    free: { flexDirection: 'row', alignItems: 'center', gap: 8 },
    figures: { fontVariant: ['tabular-nums'] },
  }),
);
