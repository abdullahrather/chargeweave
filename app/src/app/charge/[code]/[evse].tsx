import { router, useLocalSearchParams } from 'expo-router';
import * as WebBrowser from 'expo-web-browser';
import { useState } from 'react';
import { ActivityIndicator, StyleSheet, View } from 'react-native';

import { PriceList } from '@/components/prices';
import { Card, Screen, Section } from '@/components/screen';
import { Button, Dot, Field, stateColor, Text } from '@/components/ui';
import { fill, useText } from '@/i18n';
import { api, type Point } from '@/lib/api/client';
import { money } from '@/lib/format';
import { keepPayment, loadPayments } from '@/lib/payments';
import { usePoint } from '@/lib/use-sites';
import { themedStyles, useColors } from '@/theme';

/** What a charging point costs, and paying there. The QR code on it leads here. */
export default function ChargeScreen() {
  const { code, evse } = useLocalSearchParams<{ code: string; evse: string }>();
  const { t } = useText();
  const { found: point, failed, read } = usePoint(code, Number(evse));
  return (
    <Screen>
      {failed && (
        <Card alert>
          <Text>{point ? t.map.offline : t.site.failed}</Text>
          <Button label={t.site.retry} onPress={read} />
        </Card>
      )}
      {point ? (
        <About point={point} code={code} again={read} />
      ) : point === null ? (
        <Text>{t.charge.gone}</Text>
      ) : (
        !failed && <ActivityIndicator accessibilityLabel={t.site.loading} />
      )}
    </Screen>
  );
}

function About({ point, code, again }: { point: Point; code: string; again(): Promise<void> }) {
  const { t, lang } = useText();
  const colors = useColors();
  const styles = useStyles();
  const amount = point.reserve !== null && point.prices ? money(lang, point.reserve, point.prices.currency) : null;
  return (
    <>
      <View style={styles.head}>
        <View style={styles.state}>
          <Dot color={stateColor(colors, point.state)} />
          <Text size="small" weight="medium">
            {t.states[point.state]}
          </Text>
        </View>
        <Text size="title" weight="bold" accessibilityRole="header">
          {point.site}
        </Text>
        <Text tone="muted">{point.address}</Text>
        <Text weight="medium">
          {point.station} · {fill(t.site.point, { number: point.evse })}
        </Text>
      </View>
      {point.prices && (
        <Section title={t.site.prices}>
          <Card>
            <PriceList prices={point.prices} />
          </Card>
        </Section>
      )}
      {amount === null ? (
        <Card>
          <Text>{t.charge.refused}</Text>
        </Card>
      ) : point.state === 'free' ? (
        <Pay code={code} evse={point.evse} amount={amount} again={again} />
      ) : (
        <Card>
          <Text>{t.charge.wait[point.state]}</Text>
        </Card>
      )}
      <Text size="small" tone="muted">
        {fill(t.site.runBy, { name: point.organisation })}
      </Text>
    </>
  );
}

type Problem = 'guests_refused' | 'point_not_free' | 'payments_unreachable' | 'too_many_tries' | 'other';

function Pay({ code, evse, amount, again }: { code: string; evse: number; amount: string; again(): Promise<void> }) {
  const { t, lang } = useText();
  const styles = useStyles();
  const [forCompany, setForCompany] = useState(false);
  const [billTo, setBillTo] = useState('');
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<Problem>();

  const pay = async () => {
    setBusy(true);
    setProblem(undefined);
    try {
      // First of all, because a payment that can't be remembered must not begin.
      await loadPayments();
      const { data, error, response } = await api.POST('/guests/points/{code}/{evse}/payments', {
        params: { path: { code, evse } },
        body: { language: lang, bill_to: (forCompany && billTo.trim()) || null, app: true },
      });
      if (data) {
        const number = await keepPayment(data.token, data.url);
        router.replace({ pathname: '/payments/[number]', params: { number } });
        await WebBrowser.openBrowserAsync(data.url);
        return;
      }
      const reason = response.status === 429 ? 'too_many_tries' : error?.code;
      setProblem(reason && reason in t.charge.problems ? (reason as Problem) : 'other');
      void again();
    } catch {
      setProblem('other');
    } finally {
      setBusy(false);
    }
  };

  return (
    <Section title={t.charge.how}>
      <View style={styles.steps}>
        {t.charge.steps.map((step, number) => (
          <View key={number} style={styles.step}>
            <View style={styles.number}>
              <Text size="small" weight="bold">
                {number + 1}
              </Text>
            </View>
            <Text tone="muted" style={styles.grow}>
              {fill(step, { amount })}
            </Text>
          </View>
        ))}
      </View>
      {forCompany ? (
        <Field label={t.charge.billTo} hint={t.charge.billToHint} value={billTo} onChangeText={setBillTo} multiline maxLength={300} autoComplete="street-address" />
      ) : (
        <Text tone="link" weight="medium" accessibilityRole="button" onPress={() => setForCompany(true)} style={styles.company}>
          {t.charge.forCompany}
        </Text>
      )}
      {problem && (
        <Text tone="danger" accessibilityRole="alert">
          {t.charge.problems[problem]}
        </Text>
      )}
      <Button kind="primary" label={fill(t.charge.pay, { amount })} onPress={pay} disabled={busy} />
    </Section>
  );
}

const useStyles = themedStyles((c) =>
  StyleSheet.create({
    head: { gap: 4 },
    state: { flexDirection: 'row', alignItems: 'center', gap: 8 },
    steps: { gap: 12, paddingVertical: 4 },
    step: { flexDirection: 'row', gap: 12 },
    number: { width: 28, height: 28, borderRadius: 14, backgroundColor: c.pressed, alignItems: 'center', justifyContent: 'center' },
    grow: { flex: 1, paddingTop: 2 },
    company: { paddingVertical: 10 },
  }),
);
