import { Camera, Map, Marker, NativeUserLocation, type CameraRef, type MapRef } from '@maplibre/maplibre-react-native';
import { useMemo, useRef, useState, type RefObject } from 'react';
import { Pressable, StyleSheet, useColorScheme, View } from 'react-native';
import Svg, { Circle, Path } from 'react-native-svg';

import { fill, useText } from '@/i18n';
import { mapUrl, type Site } from '@/lib/api/client';
import { boundsOf, CLOSEST, EUROPE, groupSites, type Bounds, type Group } from '@/lib/map';
import { themedStyles, useColors } from '@/theme';

import { Text } from './ui';

const FLIGHT = 900;

type Props = {
  camera: RefObject<CameraRef | null>;
  sites: Site[];
  /** Whether to show where the phone is. */
  located: boolean;
  /** Called whenever the map shows another section. */
  moved(bounds: Bounds): void;
  failed(failed: boolean): void;
  open(sites: Site[]): void;
};

/** Sites as rings that show how many of their points are free. */
export function SiteMap({ camera, sites, located, moved, failed, open }: Props) {
  const dark = useColorScheme() === 'dark';
  const map = useRef<MapRef>(null);
  const [zoom, setZoom] = useState(3);
  const groups = useMemo(() => groupSites(sites, zoom), [sites, zoom]);

  const look = (bounds: Bounds, zoom: number) => {
    setZoom(zoom);
    moved(bounds);
  };
  const choose = ({ sites }: Group) => {
    // Sites at the same address stay together however close one looks.
    if (sites.length === 1 || groupSites(sites, CLOSEST).length === 1) return open(sites);
    camera.current?.fitBounds(boundsOf(sites), { padding: { top: 180, right: 72, bottom: 300, left: 72 }, duration: FLIGHT });
  };

  return (
    <Map
      ref={map}
      style={StyleSheet.absoluteFill}
      mapStyle={`${mapUrl}/styles/${dark ? 'dark' : 'positron'}`}
      touchRotate={false}
      touchPitch={false}
      compass={false}
      logo={false}
      // Below the filters: who made the map has to be readable.
      attributionPosition={{ top: 60, right: 12 }}
      onDidFinishLoadingStyle={() => failed(false)}
      onDidFailLoadingMap={() => failed(true)}
      onDidFinishLoadingMap={async () => {
        const view = await map.current?.getViewState();
        if (view) look(view.bounds, view.zoom);
      }}
      onRegionDidChange={({ nativeEvent }) => look(nativeEvent.bounds, nativeEvent.zoom)}
    >
      <Camera
        ref={camera}
        initialViewState={{ bounds: EUROPE }}
        maxZoom={CLOSEST}
      />
      {located && <NativeUserLocation />}
      {groups.map((group) => (
        <Marker key={group.sites[0].id} id={group.sites[0].id} lngLat={[group.position.longitude, group.position.latitude]}>
          <Pin group={group} onPress={() => choose(group)} />
        </Marker>
      ))}
    </Map>
  );
}

function Pin({ group: { sites }, onPress }: { group: Group; onPress(): void }) {
  const { t } = useText();
  const colors = useColors();
  const styles = useStyles();
  const points = sites.reduce((sum, site) => sum + site.points, 0);
  const free = sites.reduce((sum, site) => sum + site.free, 0);
  const name = sites.length === 1 ? sites[0].name : fill(t.map.group, { count: sites.length });
  const share = points > 0 ? free / points : 0;
  const around = 2 * Math.PI * 19;
  return (
    <Pressable accessibilityRole="button" accessibilityLabel={`${name}, ${fill(t.map.free, { free, points })}`} onPress={onPress} hitSlop={2}>
      <View style={styles.pin}>
        <Svg width={44} height={44} viewBox="0 0 44 44" style={StyleSheet.absoluteFill}>
          <Circle cx={22} cy={22} r={19} fill="none" strokeWidth={4} stroke={colors.primary} />
          {share > 0 && (
            <Circle
              cx={22}
              cy={22}
              r={19}
              fill="none"
              strokeWidth={4}
              stroke={colors.success}
              strokeDasharray={[share * around, around]}
              transform="rotate(-90 22 22)"
            />
          )}
        </Svg>
        {sites.length > 1 ? (
          <Text size="small" weight="bold">
            {sites.length}
          </Text>
        ) : (
          <Svg width={16} height={16} viewBox="0 0 20 20">
            <Path d="M11.5 1.5 4 11.5h5l-1 7 7.5-10h-5z" fill={colors.text} />
          </Svg>
        )}
      </View>
    </Pressable>
  );
}

const useStyles = themedStyles((c) =>
  StyleSheet.create({
    pin: { width: 44, height: 44, borderRadius: 22, backgroundColor: c.surface, alignItems: 'center', justifyContent: 'center', elevation: 3 },
  }),
);
