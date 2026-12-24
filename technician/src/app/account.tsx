import { Card, Screen, Section } from '@/components/screen';
import { SignOut } from '@/components/sign-out';
import { Text } from '@/components/ui';
import { Workplace } from '@/components/workplace';
import { useText } from '@/i18n';
import { usePhone } from '@/lib/phone';

export default function AccountScreen() {
  const { t } = useText();
  const { account } = usePhone();
  if (!account) return null;
  const chosen = account.organisations.find(({ id }) => id === account.organisation);
  return (
    <Screen>
      <Text size="title" weight="bold" accessibilityRole="header">
        {t.account.title}
      </Text>
      <Card>
        <Text weight="medium">{account.user.name}</Text>
        <Text tone="muted">{account.user.email}</Text>
        {chosen && <Text tone="muted">{chosen.role === 'own' ? chosen.roleName : t.account.roles[chosen.role]}</Text>}
      </Card>
      <Section title={t.account.organisation}>
        <Workplace account={account} />
      </Section>
      <SignOut label={t.account.signOut} />
    </Screen>
  );
}
