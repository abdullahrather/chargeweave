import * as Linking from 'expo-linking';
import { router, useLocalSearchParams } from 'expo-router';
import { ActivityIndicator, Platform, Pressable, StyleSheet, View } from 'react-native';

import { PriceList } from '@/components/prices';
import { Card, Screen, Section } from '@/components/screen';
import { Button, Dot, stateColor, Text } from '@/components/ui';
import { fill, useText } from '@/i18n';
import type { Prices, SiteDetails, Station } from '@/lib/api/client';
import { kilowatts, money } from '@/lib/format';
import { useSite } from '@/lib/use-sites';
import { themedStyles, useColors } from '@/theme';

/** A site where guests can pay: prices, charging points and the way there. */
export default function SiteScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t } = useText();
  const { found: site, failed, read } = useSite(id);
  return (
    <Screen>
      {failed && (
        <Card alert>
          <Text>{site ? t.map.offline : t.site.failed}</Text>
          <Button label={t.site.retry} onPress={read} />
        </Card>
      )}
      {site ? <About site={site} /> : site === null ? <Text>{t.site.gone}</Text> : !failed && <ActivityIndicator accessibilityLabel={t.site.loading} />}
    </Screen>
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
          <Card>
            <PriceList prices={common} />
            <Text size="small" tone="muted">
              {reserve(common)}
            </Text>
          </Card>
        </Section>
      )}
      <Section title={t.site.points}>
        {site.stations.map((station) => (
          <Card key={station.code}>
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
          </Card>
        ))}
      </Section>
      <Text size="small" tone="muted">
        {fill(t.site.runBy, { name: site.organisation })}
      </Text>
    </>
  );
}

function Points({ station }: { station: Station }) {
  const { t } = useText();
  const colors = useColors();
  const styles = useStyles();
  return station.points.map(({ evse, state }) => (
    <Pressable
      key={evse}
      accessibilityRole="link"
      onPress={() => router.push({ pathname: '/charge/[code]/[evse]', params: { code: station.code, evse } })}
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

/** Opens in the phone's own app for maps. */
function directionsTo({ latitude, longitude }: { latitude: number; longitude: number }): string {
  const place = `${latitude},${longitude}`;
  return Platform.OS === 'ios' ? `https://maps.apple.com/?daddr=${place}` : `geo:${place}?q=${place}`;
}

const useStyles = themedStyles((c) =>
  StyleSheet.create({
    head: { gap: 4 },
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
