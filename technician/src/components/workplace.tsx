import { StyleSheet, View } from 'react-native';

import { Card } from '@/components/screen';
import { Chip, Text } from '@/components/ui';
import { useText } from '@/i18n';
import { saveAccount, type Account } from '@/lib/phone';
import { sync } from '@/lib/sync';

/** Which organisation the tickets are of, for people who work for several. */
export function Workplace({ account }: { account: Account }) {
  const { t } = useText();
  if (account.organisations.length === 0) {
    return (
      <Card>
        <Text>{t.account.none}</Text>
      </Card>
    );
  }
  return (
    <View style={styles.choices}>
      {account.organisations.map(({ id, name }) => (
        <Chip
          key={id}
          label={name}
          chosen={id === account.organisation}
          onPress={() => {
            saveAccount({ ...account, organisation: id });
            void sync();
          }}
        />
      ))}
    </View>
  );
}

const styles = StyleSheet.create({ choices: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 } });
