import { useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';

import { FinishSso } from '@/components/finish-sso';
import { Card, Screen } from '@/components/screen';
import { SignOut } from '@/components/sign-out';
import { Button, Field, Logo, Text } from '@/components/ui';
import { fill, useText } from '@/i18n';
import { usePhone } from '@/lib/phone';
import { signIn, startSso, useNeedsSso, type SignInProblem } from '@/lib/session';

export default function SignInScreen() {
  const { state, code } = useLocalSearchParams<{ state?: string; code?: string }>();
  return state ? <FinishSso key={state} state={state} code={code} /> : <SignIn />;
}

function SignIn() {
  const { t, lang } = useText();
  const needsSso = useNeedsSso();
  const { account } = usePhone();
  const [email, setEmail] = useState(account?.user.email ?? '');
  const [password, setPassword] = useState('');
  const [problem, setProblem] = useState<SignInProblem>();
  const [busy, setBusy] = useState(false);
  const ready = email.trim() !== '' && password !== '' && !busy;
  const submit = async () => {
    setBusy(true);
    setProblem(undefined);
    // If it works, this screen is over.
    setProblem(await signIn(email.trim(), password));
    setBusy(false);
  };
  const withOrganisation = async () => {
    setBusy(true);
    setProblem(await startSso(email.trim(), lang));
    setBusy(false);
  };
  const shown = problem ?? (needsSso ? 'ssoRequired' : undefined);
  return (
    <Screen start={!account}>
      <View style={styles.head}>
        <Logo size={48} />
        <Text size="title" weight="bold" accessibilityRole="header">
          {t.signIn.title}
        </Text>
        <Text tone="muted">{account ? t.signIn.again : t.signIn.intro}</Text>
      </View>
      <Field
        label={t.signIn.email}
        value={email}
        onChangeText={setEmail}
        autoCapitalize="none"
        autoComplete="email"
        autoCorrect={false}
        inputMode="email"
      />
      <Field
        label={t.signIn.password}
        value={password}
        onChangeText={setPassword}
        maxLength={128}
        autoCapitalize="none"
        autoComplete="current-password"
        secureTextEntry
        onSubmitEditing={() => ready && void submit()}
      />
      {shown && (
        <Card alert>
          <Text tone="danger">{fill(t.signIn.problems[shown], { name: account?.user.name ?? '' })}</Text>
        </Card>
      )}
      <Button kind="primary" label={busy ? t.signIn.busy : t.signIn.submit} onPress={() => void submit()} disabled={!ready} />
      <Button label={t.signIn.organisation} onPress={() => void withOrganisation()} disabled={email.trim() === '' || busy} />
      <Text tone="muted" size="small">
        {t.signIn.organisationText}
      </Text>
      {account && <SignOut label={t.signIn.leave} />}
    </Screen>
  );
}

const styles = StyleSheet.create({ head: { gap: 10, marginTop: 12 } });
