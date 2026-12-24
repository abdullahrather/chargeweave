import { router, useLocalSearchParams } from 'expo-router';
import { File, Paths } from 'expo-file-system';
import * as Sharing from 'expo-sharing';
import * as WebBrowser from 'expo-web-browser';
import { useEffect, useState } from 'react';
import { ActivityIndicator, Alert, Platform, StyleSheet, View } from 'react-native';
import Animated, { useAnimatedStyle, useReducedMotion, withTiming } from 'react-native-reanimated';

import { Card, goBack, Screen, Section } from '@/components/screen';
import { Button, Dot, Field, Text } from '@/components/ui';
import { fill, useText } from '@/i18n';
import { api, invoiceUrl, webUrl, type Cost, type Payment } from '@/lib/api/client';
import { clock, dayAndTime, duration, energy, money, percent, power, quantity, unitPrice } from '@/lib/format';
import { goesOn, heardPayment, removePayment, sawPayment, type Kept } from '@/lib/payments';
import { canHear, hearAbout } from '@/lib/push';
import { stepColor } from '@/lib/steps';
import { usePayment } from '@/lib/use-payment';
import { themedStyles, useColors } from '@/theme';

/** From paying until the car is unplugged, and the receipt after that. */
export default function PaymentScreen() {
  const number = Number(useLocalSearchParams<{ number: string }>().number);
  const { t, lang } = useText();
  const { kept, failed, gone } = usePayment(number);
  const seen = kept?.seen;
  const paying = seen?.payment.step === 'paying';

  // Android closes the page by itself when the app comes to the front.
  useEffect(() => {
    if (Platform.OS === 'ios' && seen && !paying) void WebBrowser.dismissBrowser();
  }, [seen, paying]);

  return (
    <Screen>
      {failed && (
        <Card alert>
          <Text>{seen ? fill(t.payment.offline, { time: clock(lang, seen.at) }) : t.payment.neverSeen}</Text>
          {seen?.payment.step === 'charging' && <Text>{t.payment.withoutApp}</Text>}
        </Card>
      )}
      {kept === null || (gone && !seen) ? (
        <Text>{t.payment.gone}</Text>
      ) : kept && seen ? (
        <>
          <Head payment={seen.payment} />
          {paying && <Button kind="primary" label={t.payment.toPaying} onPress={() => void WebBrowser.openBrowserAsync(kept.url)} />}
          <Live payment={seen.payment} />
          {canHear() && seen.payment.can_tell_phone && !paying && <Tell kept={kept} />}
          <Receipt payment={seen.payment} />
          <Invoices payment={seen.payment} token={kept.token} />
          <Next payment={seen.payment} token={kept.token} number={number} />
          {!goesOn(seen.payment.step) && <Remove number={number} />}
        </>
      ) : (
        !failed && <ActivityIndicator accessibilityLabel={t.site.loading} />
      )}
    </Screen>
  );
}

function Head({ payment }: { payment: Payment }) {
  const { t, lang } = useText();
  const colors = useColors();
  const styles = useStyles();
  const { step, reserved, captured, currency } = payment;
  const text = fill(t.payment.texts[step], { amount: money(lang, step === 'paid' ? reserved - captured : reserved, currency) });
  return (
    <View style={styles.head}>
      <View style={styles.state}>
        <Dot color={stepColor(colors, step)} />
        <Text size="small" weight="medium">
          {t.payment.steps[step]}
        </Text>
      </View>
      <Text size="title" weight="bold" accessibilityRole="header" accessibilityLiveRegion="polite">
        {t.payment.headlines[step]}
      </Text>
      <Text tone="muted">
        {payment.site} · {payment.station} · {fill(t.site.point, { number: payment.evse })}
      </Text>
      {text !== '' && <Text>{text}</Text>}
    </View>
  );
}

/** What happens right now: the station waits for the car, or gives it energy. */
function Live({ payment: { step, session, currency, reserved, plug_in_until } }: { payment: Payment }) {
  const { t, lang } = useText();
  const styles = useStyles();
  if (step === 'starting' && plug_in_until) {
    return (
      <Card>
        <Fact label={t.payment.waits}>{clock(lang, plug_in_until)}</Fact>
      </Card>
    );
  }
  if (!session || !['charging', 'stopping', 'settling'].includes(step)) return null;
  const { cost } = session;
  return (
    <Card>
      <View style={styles.between}>
        <View>
          <Text size="small" tone="muted">
            {t.payment.energy}
          </Text>
          <Text size="title" weight="bold" style={styles.figures}>
            {energy(lang, session.kwh)}
          </Text>
        </View>
        {cost && (
          <View style={styles.right}>
            <Text size="small" tone="muted">
              {t.payment.soFar}
            </Text>
            <Text size="title" weight="bold" style={styles.figures}>
              {money(lang, cost.total, currency)}
            </Text>
          </View>
        )}
      </View>
      {cost && (
        <>
          <Used share={Math.min(1, cost.total / reserved)} />
          <Text size="small" tone="muted">
            {fill(t.payment.ofReserved, { amount: money(lang, reserved, currency) })}
          </Text>
        </>
      )}
      <View style={styles.between}>
        {session.power_w !== null && <Fact label={t.payment.power}>{power(lang, session.power_w)}</Fact>}
        {session.soc !== null && <Fact label={t.payment.battery}>{percent(lang, session.soc)}</Fact>}
        <Fact label={t.payment.since}>{clock(lang, session.started_at)}</Fact>
      </View>
    </Card>
  );
}

/** Whoever wants may leave: the phone says when it is time to come back. */
function Tell({ kept: { number, token, heard } }: { kept: Kept }) {
  const { t } = useText();
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<'tellForbidden' | 'tellFailed'>();
  if (heard) return <Text tone="muted">{t.payment.telling}</Text>;
  const tell = async () => {
    setBusy(true);
    const result = await hearAbout(token, t.payment.channel);
    if (result === 'on') await heardPayment(number);
    setProblem(result === 'on' ? undefined : result === 'forbidden' ? 'tellForbidden' : 'tellFailed');
    setBusy(false);
  };
  return (
    <>
      <Button label={t.payment.tell} onPress={tell} disabled={busy} />
      {problem && <Text accessibilityRole="alert">{t.payment[problem]}</Text>}
    </>
  );
}

function Used({ share }: { share: number }) {
  const { t } = useText();
  const styles = useStyles();
  const reduced = useReducedMotion();
  const bar = useAnimatedStyle(() => ({ width: withTiming(`${share * 100}%`, { duration: reduced ? 0 : 700 }) }));
  return (
    <View
      accessible
      accessibilityRole="progressbar"
      accessibilityLabel={t.payment.used}
      accessibilityValue={{ min: 0, max: 100, now: Math.round(share * 100) }}
      style={styles.track}
    >
      <Animated.View style={[styles.bar, bar]} />
    </View>
  );
}

function Fact({ label, children }: { label: string; children: string }) {
  const styles = useStyles();
  return (
    <View>
      <Text size="small" tone="muted">
        {label}
      </Text>
      <Text weight="medium" style={styles.figures}>
        {children}
      </Text>
    </View>
  );
}

function Receipt({ payment: { step, session, currency, captured, refunded } }: { payment: Payment }) {
  const { t, lang } = useText();
  const styles = useStyles();
  if (!session?.cost || (step !== 'paid' && step !== 'not_charged')) return null;
  const took = session.ended_at ? ` · ${duration(session.started_at, session.ended_at)}` : '';
  return (
    <Section title={t.payment.receipt}>
      <Card>
        <Text size="small" tone="muted">
          {dayAndTime(lang, session.started_at)} · {energy(lang, session.kwh)}
          {took}
        </Text>
        <Bill cost={session.cost} />
        {step === 'paid' && (
          <View style={[styles.between, styles.total]}>
            <Text weight="bold">{t.payment.paidByCard}</Text>
            <Text weight="bold" style={styles.figures}>
              {money(lang, captured - refunded, currency)}
            </Text>
          </View>
        )}
        {refunded > 0 && (
          <Text size="small" tone="muted">
            {fill(t.payment.refunded, { amount: money(lang, refunded, currency) })}
          </Text>
        )}
      </Card>
    </Section>
  );
}

function Bill({ cost }: { cost: Cost }) {
  const { t, lang } = useText();
  const styles = useStyles();
  return cost.lines.map(({ part, kind, price, quantity: amount, amount: hundredths }) => (
    <View key={part} style={styles.between}>
      <View style={styles.grow}>
        <Text>{t.prices.kinds[kind]}</Text>
        {kind !== 'start' && (
          <Text size="small" tone="muted" style={styles.figures}>
            {quantity(lang, amount, t.prices.units[kind])} × {unitPrice(lang, price, cost.currency)}
          </Text>
        )}
      </View>
      <Text style={styles.figures}>{money(lang, hundredths, cost.currency)}</Text>
    </View>
  ));
}

function Invoices({ payment: { invoices }, token }: { payment: Payment; token: string }) {
  const { t, lang } = useText();
  const [email, setEmail] = useState('');
  const [busy, setBusy] = useState(false);
  const [notShared, setNotShared] = useState(false);
  const [result, setResult] = useState<'sent' | 'wrongEmail' | 'notSent'>();
  if (invoices.length === 0) return null;
  const send = async () => {
    setBusy(true);
    try {
      const { response } = await api.POST('/guests/payments/{token}/invoices/email', { params: { path: { token } }, body: { email: email.trim() } });
      setResult(response.ok ? 'sent' : response.status === 422 ? 'wrongEmail' : 'notSent');
    } catch {
      setResult('notSent');
    } finally {
      setBusy(false);
    }
  };
  const share = async ({ id, number }: Payment['invoices'][number]) => {
    setNotShared(false);
    try {
      const file = new File(Paths.cache, `${number.replace(/[^\w.-]/g, '_')}.pdf`);
      await File.downloadFileAsync(invoiceUrl(token, id), file, { idempotent: true });
      await Sharing.shareAsync(file.uri, { mimeType: 'application/pdf', UTI: 'com.adobe.pdf' });
    } catch {
      setNotShared(true);
    }
  };
  const newest = invoices[invoices.length - 1];
  return (
    <Section title={t.payment.invoices}>
      <Card>
        {invoices.map(({ id, number, cancels }) => (
          <Button
            key={id}
            label={fill(cancels === null ? t.payment.invoice : t.payment.cancellation, { number })}
            onPress={() => void WebBrowser.openBrowserAsync(`${webUrl}/${lang}/guest/${token}/invoices/${id}`)}
          />
        ))}
        <Button label={t.payment.share} onPress={() => void share(newest)} />
        {notShared && (
          <Text tone="danger" accessibilityRole="alert">
            {t.payment.notShared}
          </Text>
        )}
        <Field
          label={t.payment.email}
          hint={t.payment.emailHint}
          problem={result === 'wrongEmail' || result === 'notSent' ? t.payment[result] : undefined}
          value={email}
          onChangeText={setEmail}
          keyboardType="email-address"
          autoComplete="email"
          autoCapitalize="none"
        />
        <Button label={t.payment.send} onPress={send} disabled={busy || email.trim() === ''} />
        {result === 'sent' && <Text accessibilityRole="alert">{t.payment.sent}</Text>}
      </Card>
    </Section>
  );
}

/** What the guest can do now. */
function Next({ payment: { step, code, evse }, token, number }: { payment: Payment; token: string; number: number }) {
  const { t } = useText();
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const begun = step === 'charging';

  const stop = async () => {
    setBusy(true);
    setFailed(false);
    try {
      const { data, response } = await api.POST('/guests/payments/{token}/stop', { params: { path: { token } } });
      if (data) await sawPayment(number, data);
      // 409: it stopped by itself in the meantime, which the next look says.
      else if (response.status !== 409) throw new Error(`The API answered ${response.status}`);
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  };
  const ask = () =>
    Alert.alert(begun ? t.payment.stopTitle : t.payment.cancelTitle, begun ? t.payment.stopText : t.payment.cancelText, [
      { text: t.payment.goOn, style: 'cancel' },
      { text: begun ? t.payment.stop : t.payment.cancel, style: 'destructive', onPress: () => void stop() },
    ]);

  if (begun || step === 'starting') {
    return (
      <>
        {failed && (
          <Text tone="danger" accessibilityRole="alert">
            {t.payment.notStopped}
          </Text>
        )}
        <Button kind="danger" label={begun ? t.payment.stop : t.payment.cancel} onPress={ask} disabled={busy} />
      </>
    );
  }
  if (code && (step === 'expired' || step === 'not_charged')) {
    return <Button label={t.payment.again} onPress={() => router.replace({ pathname: '/charge/[code]/[evse]', params: { code, evse } })} />;
  }
  return null;
}

function Remove({ number }: { number: number }) {
  const { t } = useText();
  const remove = async () => {
    await removePayment(number);
    goBack();
  };
  const ask = () =>
    Alert.alert(t.payment.removeTitle, t.payment.removeText, [
      { text: t.payment.keepIt, style: 'cancel' },
      { text: t.payment.remove, style: 'destructive', onPress: () => void remove() },
    ]);
  return <Button label={t.payment.remove} onPress={ask} />;
}

const useStyles = themedStyles((c) =>
  StyleSheet.create({
    head: { gap: 6 },
    state: { flexDirection: 'row', alignItems: 'center', gap: 8 },
    between: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'baseline', gap: 12 },
    right: { alignItems: 'flex-end' },
    grow: { flex: 1 },
    figures: { fontVariant: ['tabular-nums'] },
    total: { paddingTop: 10, borderTopWidth: 1, borderColor: c.line },
    track: { height: 8, borderRadius: 4, backgroundColor: c.pressed, overflow: 'hidden' },
    bar: { height: 8, borderRadius: 4, backgroundColor: c.primary },
  }),
);
