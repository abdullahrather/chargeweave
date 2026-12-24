import { router } from 'expo-router';
import { StyleSheet, View } from 'react-native';

import { Card } from '@/components/screen';
import { Button, Dot, Text } from '@/components/ui';
import { fill, plural, useText } from '@/i18n';
import { dayAndTime } from '@/lib/format';
import { usePhone } from '@/lib/phone';
import { useToken } from '@/lib/session';
import { sync, useReach } from '@/lib/sync';
import { useColors } from '@/theme';

/** Whether the phone and the server know the same, and since when. */
export function SyncLine() {
  const { t, lang } = useText();
  const { changes, checkedAt } = usePhone();
  const reach = useReach();
  const token = useToken();
  const colors = useColors();
  const time = checkedAt ? dayAndTime(lang, checkedAt) : '';
  const refused = changes.filter((change) => change.refused !== null).length;
  const waiting = changes.length - refused;
  if (token === null) {
    return (
      <Card alert>
        <Text>{t.signIn.again}</Text>
        <Button kind="primary" label={t.signIn.submit} onPress={() => router.push('/sign-in')} />
      </Card>
    );
  }
  const offline = reach === 'offline';
  const said = offline ? (time ? fill(t.sync.offline, { time }) : t.sync.never) : time && reach !== 'busy' ? fill(t.sync.reached, { time }) : t.sync.busy;
  return (
    <View style={styles.lines} accessibilityLiveRegion="polite">
      <View style={styles.line}>
        <Dot color={offline ? colors.danger : colors.success} />
        <Text size="small" tone="muted" style={styles.grow}>
          {said}
        </Text>
      </View>
      {waiting > 0 && (
        <Text size="small" weight="medium">
          {plural(t.sync.waiting, waiting)}
        </Text>
      )}
      {refused > 0 && (
        <Text size="small" weight="medium" tone="danger">
          {plural(t.sync.refused, refused)}
        </Text>
      )}
      {offline && <Button label={t.sync.again} onPress={() => void sync()} />}
    </View>
  );
}

const styles = StyleSheet.create({
  lines: { gap: 6 },
  line: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  grow: { flexShrink: 1 },
});
