import type { CameraRef } from '@maplibre/maplibre-react-native';
import * as Location from 'expo-location';
import { router } from 'expo-router';
import { useCallback, useEffect, useRef, useState } from 'react';
import { FlatList, Pressable, ScrollView, StyleSheet, useWindowDimensions, View } from 'react-native';
import Animated, { useAnimatedStyle, useReducedMotion, withTiming } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { Running } from '@/components/running';
import { SiteMap } from '@/components/site-map';
import { Button, Chip, Dot, Logo, Text } from '@/components/ui';
import { fill, useText } from '@/i18n';
import type { Site } from '@/lib/api/client';
import { kilowatts } from '@/lib/format';
import { fits, PLUGS, POWERS, type Bounds, type Wanted } from '@/lib/map';
import { useSites } from '@/lib/use-sites';
import { contentWidth, themedStyles, useColors } from '@/theme';

/** Where guests can pay, on a map and as a list. */
export default function MapScreen() {
  const { t, lang } = useText();
  const styles = useStyles();
  const insets = useSafeAreaInsets();
  const { height } = useWindowDimensions();
  const camera = useRef<CameraRef>(null);
  const [bounds, setBounds] = useState<Bounds>();
  const { found, failed } = useSites(bounds);
  const [wanted, setWanted] = useState<Wanted>({ freeNow: false });
  const [tall, setTall] = useState(false);
  const [noMap, setNoMap] = useState(false);
  const [located, setLocated] = useState(false);
  const [unknown, setUnknown] = useState(false);
  const sites = (found?.sites ?? []).filter((site) => fits(site, wanted));

  const reduced = useReducedMotion();
  const sheet = useAnimatedStyle(() => ({ height: withTiming(height * (tall ? 0.72 : 0.34), { duration: reduced ? 0 : 220 }) }));

  const goToMe = useCallback(async () => {
    try {
      const { coords } = (await Location.getLastKnownPositionAsync({ maxAge: 60_000 })) ?? (await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced }));
      setLocated(true);
      setUnknown(false);
      camera.current?.flyTo({ center: [coords.longitude, coords.latitude], zoom: 12, duration: 900 });
    } catch {
      setUnknown(true);
    }
  }, []);

  // Whoever has allowed it before starts where they are. Nobody is asked before they want it.
  useEffect(() => {
    void Location.getForegroundPermissionsAsync().then(({ granted }) => (granted ? goToMe() : undefined));
  }, [goToMe]);

  const near = async () => {
    const { granted } = await Location.requestForegroundPermissionsAsync();
    if (granted) await goToMe();
    else setUnknown(true);
  };
  const open = (site: Site) => router.push({ pathname: '/sites/[id]', params: { id: site.id } });
  const problem = unknown ? t.map.unknown : failed ? t.map.offline : noMap ? t.map.noMap : undefined;

  return (
    <View style={styles.screen}>
      <SiteMap
        camera={camera}
        sites={sites}
        located={located}
        moved={setBounds}
        failed={setNoMap}
        open={([site, ...others]) => (others.length === 0 ? open(site) : setTall(true))}
      />
      <View style={[styles.top, { paddingTop: insets.top + 8 }]} pointerEvents="box-none">
        <ScrollView horizontal showsHorizontalScrollIndicator={false} keyboardShouldPersistTaps="handled" contentContainerStyle={styles.chips}>
          <View style={styles.logo}>
            <Logo size={24} />
          </View>
          <Chip label={t.map.near} chosen={false} onPress={near} />
          <Chip label={t.map.freeNow} chosen={wanted.freeNow} onPress={() => setWanted({ ...wanted, freeNow: !wanted.freeNow })} />
          {PLUGS.map((plug) => (
            <Chip
              key={plug}
              label={t.plugs[plug]}
              chosen={wanted.plug === plug}
              onPress={() => setWanted({ ...wanted, plug: wanted.plug === plug ? undefined : plug })}
            />
          ))}
          {POWERS.map((power) => (
            <Chip
              key={power}
              label={fill(t.map.atLeast, { power: kilowatts(lang, power) })}
              chosen={wanted.kilowatts === power}
              onPress={() => setWanted({ ...wanted, kilowatts: wanted.kilowatts === power ? undefined : power })}
            />
          ))}
        </ScrollView>
        {problem && (
          <View style={styles.problem} accessibilityRole="alert">
            <Text size="small">{problem}</Text>
          </View>
        )}
      </View>
      <View style={styles.bottom} pointerEvents="box-none">
        <View style={styles.floating} pointerEvents="box-none">
          <Running />
          <View style={styles.actions}>
            <Button label={t.yours.title} onPress={() => router.push('/yours')} />
            <Button kind="primary" label={t.scan.open} onPress={() => router.push('/scan')} />
          </View>
        </View>
        <Animated.View style={[styles.sheet, sheet]}>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={tall ? t.map.hideList : t.map.showList}
            onPress={() => setTall(!tall)}
            style={styles.handleArea}
          >
            <View style={styles.handle} />
            <Text weight="bold">{t.map.list}</Text>
          </Pressable>
          <FlatList
            data={sites}
            keyExtractor={(site) => site.id}
            contentContainerStyle={{ paddingBottom: insets.bottom + 12 }}
            renderItem={({ item }) => <Row site={item} onPress={() => open(item)} />}
            ListEmptyComponent={
              found ? (
                <Text tone="muted" style={styles.note}>
                  {t.map.nothing}
                </Text>
              ) : undefined
            }
            ListFooterComponent={
              found?.more ? (
                <Text tone="muted" size="small" style={styles.note}>
                  {t.map.more}
                </Text>
              ) : undefined
            }
          />
        </Animated.View>
      </View>
    </View>
  );
}

function Row({ site, onPress }: { site: Site; onPress(): void }) {
  const { t, lang } = useText();
  const colors = useColors();
  const styles = useStyles();
  const facts = [...site.plugs.map((plug) => t.plugs[plug]), ...(site.kilowatts === null ? [] : [fill(t.map.upTo, { power: kilowatts(lang, site.kilowatts) })])];
  return (
    <Pressable accessibilityRole="link" onPress={onPress} style={({ pressed }) => [styles.row, pressed && { backgroundColor: colors.pressed }]}>
      <Text weight="medium">{site.name}</Text>
      <Text size="small" tone="muted">
        {site.address}
      </Text>
      <View style={styles.facts}>
        <Dot color={site.free > 0 ? colors.success : colors.muted} />
        <Text size="small">{fill(t.map.free, { free: site.free, points: site.points })}</Text>
        {facts.length > 0 && (
          <Text size="small" tone="muted">
            {facts.join(' · ')}
          </Text>
        )}
      </View>
    </Pressable>
  );
}

const useStyles = themedStyles((c) =>
  StyleSheet.create({
    screen: { flex: 1, backgroundColor: c.background },
    top: { position: 'absolute', top: 0, left: 0, right: 0, gap: 8 },
    chips: { gap: 8, paddingHorizontal: 12, paddingBottom: 4 },
    logo: { width: 40, height: 40, borderRadius: 20, backgroundColor: c.surface, borderWidth: 1, borderColor: c.line, alignItems: 'center', justifyContent: 'center' },
    problem: { marginHorizontal: 12, padding: 12, borderRadius: 12, borderWidth: 1, borderColor: c.line, backgroundColor: c.surface },
    bottom: { position: 'absolute', bottom: 0, width: '100%', maxWidth: contentWidth, alignSelf: 'center' },
    floating: { paddingHorizontal: 12, paddingBottom: 12, gap: 8 },
    actions: { flexDirection: 'row', justifyContent: 'space-between', gap: 8 },
    sheet: {
      backgroundColor: c.surface,
      borderTopLeftRadius: 20,
      borderTopRightRadius: 20,
      borderWidth: 1,
      borderBottomWidth: 0,
      borderColor: c.line,
      overflow: 'hidden',
    },
    handleArea: { paddingHorizontal: 20, paddingTop: 8, paddingBottom: 10, gap: 8 },
    handle: { alignSelf: 'center', width: 36, height: 4, borderRadius: 2, backgroundColor: c.line },
    row: { paddingHorizontal: 20, paddingVertical: 12, gap: 2, borderTopWidth: 1, borderColor: c.line },
    facts: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', columnGap: 8 },
    note: { paddingHorizontal: 20, paddingVertical: 12 },
  }),
);
