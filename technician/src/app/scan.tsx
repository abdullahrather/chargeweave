import { CameraView, useCameraPermissions } from 'expo-camera';
import * as Linking from 'expo-linking';
import { router } from 'expo-router';
import { useRef, useState } from 'react';
import { StyleSheet, View } from 'react-native';

import { Card, Screen } from '@/components/screen';
import { Button, Field, Text } from '@/components/ui';
import { useText } from '@/i18n';
import { codeIn } from '@/lib/code';

/** Finds a station by the code on its sign. */
export default function ScanScreen() {
  const { t } = useText();
  const [permission, ask] = useCameraPermissions();
  const [foreign, setForeign] = useState(false);
  const [typed, setTyped] = useState('');
  // The camera reports the same code many times a second.
  const done = useRef(false);
  const show = (code: string) => router.replace({ pathname: '/stations/[code]', params: { code } });
  const read = ({ data }: { data: string }) => {
    if (done.current) return;
    const code = codeIn(data);
    setForeign(!code);
    if (!code) return;
    done.current = true;
    show(code);
  };
  // Signs have small letters only.
  const code = typed.trim().toLowerCase();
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
              <Button label={t.photos.settings} onPress={() => void Linking.openSettings()} />
            )}
          </Card>
        )
      )}
      <Field
        label={t.scan.code}
        hint={t.scan.codeHint}
        value={typed}
        onChangeText={setTyped}
        autoCapitalize="none"
        autoCorrect={false}
        maxLength={20}
        onSubmitEditing={() => code && show(code)}
      />
      <Button label={t.scan.find} disabled={!code} onPress={() => show(code)} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  camera: { aspectRatio: 1, borderRadius: 24, overflow: 'hidden' },
});
