import { StyleSheet, View } from 'react-native';

import { Card } from '@/components/screen';
import { Button, Text } from '@/components/ui';
import { fill, useText, type Dictionary, type Locale } from '@/i18n';
import type { Ticket } from '@/lib/api/client';
import { typed } from '@/lib/format';
import type { Change, Work } from '@/lib/phone';
import { giveUp, reopenAndSend, tryAgain } from '@/lib/sync';

/** What a change was, in words. */
function describe(t: Dictionary, lang: Locale, work: Work, ticket: Ticket): string {
  if (work.kind === 'change') {
    return [work.state && fill(t.unsent.state, { state: t.tickets.states[work.state] }), work.note && fill(t.unsent.note, { note: work.note })]
      .filter(Boolean)
      .join(' · ');
  }
  if (work.kind === 'photo') return t.unsent.photo;
  if (work.kind === 'unphoto') return t.unsent.unphoto;
  if (work.kind === 'part') return fill(t.unsent.part, { name: work.name, count: work.count, place: work.from });
  if (work.kind === 'unpart') return fill(t.unsent.unpart, { name: work.name });
  const step = ticket.checklists.flatMap(({ steps }) => steps).find(({ id }) => id === work.step);
  const { value } = work;
  const said =
    value === null ? t.unsent.nothing : typeof value === 'boolean' ? (value ? t.steps.fine : t.steps.notFine) : typeof value === 'number' ? typed(lang, value) : value;
  return fill(t.unsent.step, { step: step?.text ?? '?', value: [said, step?.unit].filter(Boolean).join(' ') });
}

/** What the server doesn't have yet, and what it didn't take. */
export function Unsent({ changes, ticket }: { changes: Change[]; ticket: Ticket }) {
  const { t, lang } = useText();
  const refused = changes.filter((change) => change.refused !== null);
  const waiting = changes.filter((change) => change.refused === null);
  return (
    <>
      {refused.map((change) => {
        const code = change.refused!;
        return (
          <Card key={change.id} alert>
            <Text weight="medium" tone="danger">
              {t.unsent.refusedTitle}
            </Text>
            <Text>{describe(t, lang, change.work, ticket)}</Text>
            <Text tone="muted">{fill(t.unsent.reasons[code] ?? t.unsent.reasons.other, { code })}</Text>
            {waiting.length > 0 && <Text tone="muted">{t.unsent.refusedText}</Text>}
            {code === 'ticket_done' ? (
              <Button kind="primary" label={t.unsent.reopen} onPress={() => reopenAndSend(change)} />
            ) : (
              <Button kind="primary" label={t.unsent.again} onPress={() => tryAgain(change)} />
            )}
            <Button kind="danger" label={t.unsent.drop} onPress={() => giveUp(change)} />
          </Card>
        );
      })}
      {waiting.length > 0 && (
        <Card>
          <Text weight="medium">{t.unsent.title}</Text>
          <View style={styles.list}>
            {waiting.map(({ id, work }) => (
              <Text key={id} size="small" tone="muted">
                {describe(t, lang, work, ticket)}
              </Text>
            ))}
          </View>
        </Card>
      )}
    </>
  );
}

const styles = StyleSheet.create({ list: { gap: 6 } });
