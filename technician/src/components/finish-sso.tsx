import { router } from 'expo-router';
import { dismissBrowser } from 'expo-web-browser';
import { useEffect, useRef, useState } from 'react';
import { Platform } from 'react-native';

import { Card, Screen } from '@/components/screen';
import { Button, Text } from '@/components/ui';
import { fill, useText } from '@/i18n';
import { usePhone } from '@/lib/phone';
import { finishSso, type SignInProblem } from '@/lib/session';

/** The browser has led back here after the organisation has signed somebody in. */
export function FinishSso({ state, code }: { state: string; code?: string }) {
  const { t } = useText();
  const { account } = usePhone();
  const [problem, setProblem] = useState<SignInProblem>();
  const asked = useRef(false);
  useEffect(() => {
    // Each code is good once.
    if (asked.current) return;
    asked.current = true;
    if (Platform.OS === 'ios') void dismissBrowser();
    // If it works, this screen is over.
    void finishSso(state, code).then(setProblem);
  }, [state, code]);
  return (
    <Screen start>
      {problem ? (
        <>
          <Card alert>
            <Text tone="danger">{fill(t.signIn.problems[problem], { name: account?.user.name ?? '' })}</Text>
          </Card>
          <Button kind="primary" label={t.signIn.back} onPress={() => router.replace('/sign-in')} />
        </>
      ) : (
        <Text>{t.signIn.finishing}</Text>
      )}
    </Screen>
  );
}
