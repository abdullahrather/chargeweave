import * as Linking from 'expo-linking';
import { router, useLocalSearchParams } from 'expo-router';
import * as WebBrowser from 'expo-web-browser';
import type { ReactNode } from 'react';
import { ActivityIndicator, Platform, Pressable, ScrollView, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { Button, Dot, stateColor, Text } from '@/components/ui';
import { fill, useText } from '@/i18n';
import { webUrl, type Prices, type SiteDetails, type Station } from '@/lib/api/client';
import { describeTimes, kilowatts, money, unitPrice } from '@/lib/format';
import { useSite } from '@/lib/use-sites';
import { contentWidth, themedStyles, useColors } from '@/theme';

/** A site where guests can pay: prices, charging points and the way there. */
export default function SiteScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t } = useText();
  const styles = useStyles();
  const { site, failed, read } = useSite(id);
  return (
    <SafeAreaView style={styles.screen}>
      <ScrollView contentContainerStyle={styles.content}>
        <Pressable accessibilityRole="button" onPress={() => (router.canGoBack() ? router.back() : router.replace('/'))} hitSlop={12} style={styles.back}>
          <Text weight="medium" tone="link">
            ‹ {t.site.back}
          </Text>
        </Pressable>
        {failed && (
          <View style={styles.card} accessibilityRole="alert">
            <Text>{site ? t.map.offline : t.site.failed}</Text>
            <Button label={t.site.retry} onPress={read} />
          </View>
        )}
        {site ? <About site={site} /> : site === null ? <Text>{t.site.gone}</Text> : !failed && <ActivityIndicator accessibilityLabel={t.site.loading} />}
      </ScrollView>
    </SafeAreaView>
  );
}

function About({ site }: { site: SiteDetails }) {
  const { t, lang } = useText();
  const styles = useStyles();
  const { position } = site;
  // Said once if they are the same everywhere, as they mostly are.
  const same = new Set(site.stations.map(({ prices }) => JSON.stringify(prices))).size === 1;
  const { prices: common } = site.stations[0];
  const reserve = (prices: Prices) => fill(t.site.reserve, { amount: money(lang, site.reserve, prices.currency) });
  return (
    <>
      <View style={styles.head}>
        <Text size="title" weight="bold" accessibilityRole="header">
          {site.name}
        </Text>
        <Text tone="muted">{site.address}</Text>
      </View>
      {position && <Button label={t.site.directions} onPress={() => Linking.openURL(directionsTo(position))} />}
      {same && (
        <Section title={t.site.prices}>
          <View style={styles.card}>
            <PriceList prices={common} />
            <Text size="small" tone="muted">
              {reserve(common)}
            </Text>
          </View>
        </Section>
      )}
      <Section title={t.site.points}>
        {site.stations.map((station) => (
          <View key={station.code} style={styles.card}>
            <View style={styles.between}>
              <Text weight="bold" style={styles.grow}>
                {station.name}
              </Text>
              {station.plug && station.kilowatts !== null && (
                <Text size="small" tone="muted">
                  {t.plugs[station.plug]} · {kilowatts(lang, station.kilowatts)}
                </Text>
              )}
            </View>
            {!same && (
              <>
                <PriceList prices={station.prices} />
                <Text size="small" tone="muted">
                  {reserve(station.prices)}
                </Text>
              </>
            )}
            <Points station={station} />
          </View>
        ))}
      </Section>
      <Text size="small" tone="muted">
        {fill(t.site.runBy, { name: site.organisation })}
      </Text>
    </>
  );
}

function Points({ station }: { station: Station }) {
  const { t, lang } = useText();
  const colors = useColors();
  const styles = useStyles();
  return station.points.map(({ evse, state }) => (
    <Pressable
      key={evse}
      accessibilityRole="link"
      onPress={() => WebBrowser.openBrowserAsync(`${webUrl}/${lang}/charge/${station.code}/${evse}`)}
      style={({ pressed }) => [styles.point, pressed && { backgroundColor: colors.pressed }]}
    >
      <Text weight="medium" style={styles.grow}>
        {fill(t.site.point, { number: evse })}
      </Text>
      <Dot color={stateColor(colors, state)} />
      <Text size="small">{t.states[state]}</Text>
    </Pressable>
  ));
}

function PriceList({ prices }: { prices: Prices }) {
  const { t, lang } = useText();
  const styles = useStyles();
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

function Section({ title, children }: { title: string; children: ReactNode }) {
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

/** Opens in the phone's own app for maps. */
function directionsTo({ latitude, longitude }: { latitude: number; longitude: number }): string {
  const place = `${latitude},${longitude}`;
  return Platform.OS === 'ios' ? `https://maps.apple.com/?daddr=${place}` : `geo:${place}?q=${place}`;
}

const useStyles = themedStyles((c) =>
  StyleSheet.create({
    screen: { flex: 1, backgroundColor: c.background },
    content: { padding: 20, gap: 20, width: '100%', maxWidth: contentWidth, alignSelf: 'center' },
    back: { alignSelf: 'flex-start' },
    head: { gap: 4 },
    section: { gap: 10 },
    card: { gap: 10, padding: 16, borderRadius: 16, borderWidth: 1, borderColor: c.line, backgroundColor: c.surface },
    between: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'baseline', gap: 12 },
    grow: { flex: 1 },
    point: {
      minHeight: 48,
      flexDirection: 'row',
      alignItems: 'center',
      gap: 8,
      paddingHorizontal: 14,
      borderRadius: 12,
      borderWidth: 1,
      borderColor: c.line,
    },
  }),
);
