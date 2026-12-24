import { CameraView, useCameraPermissions } from 'expo-camera';
import * as Linking from 'expo-linking';
import { router } from 'expo-router';
import { useRef, useState } from 'react';
import { StyleSheet, View } from 'react-native';

import { Card, Screen } from '@/components/screen';
import { Button, Text } from '@/components/ui';
import { useText } from '@/i18n';
import { pointOf } from '@/lib/code';

/** Reads the code on a charging point. */
export default function ScanScreen() {
  const { t } = useText();
  const [permission, ask] = useCameraPermissions();
  const [foreign, setForeign] = useState(false);
  // The camera reports the same code many times a second.
  const done = useRef(false);
  const read = ({ data }: { data: string }) => {
    if (done.current) return;
    const point = pointOf(data);
    setForeign(!point);
    if (!point) return;
    done.current = true;
    router.replace({ pathname: '/charge/[code]/[evse]', params: point });
  };
  return (
    <Screen>
      <Text size="title" weight="bold" accessibilityRole="header">
        {t.scan.title}
      </Text>
      {permission?.granted ? (
        <>
          <View style={styles.camera}>
            <CameraView style={StyleSheet.absoluteFill} barcodeScannerSettings={{ barcodeTypes: ['qr'] }} onBarcodeScanned={read} />
          </View>
          {foreign ? <Text accessibilityRole="alert">{t.scan.foreign}</Text> : <Text tone="muted">{t.scan.hint}</Text>}
        </>
      ) : (
        permission && (
          <Card>
            <Text>{t.scan.why}</Text>
            {permission.canAskAgain ? (
              <Button kind="primary" label={t.scan.allow} onPress={() => void ask()} />
            ) : (
              <Button label={t.scan.settings} onPress={() => void Linking.openSettings()} />
            )}
            <Text size="small" tone="muted">
              {t.scan.otherwise}
            </Text>
          </Card>
        )
      )}
    </Screen>
  );
}

const styles = StyleSheet.create({
  camera: { aspectRatio: 1, borderRadius: 24, overflow: 'hidden' },
});
