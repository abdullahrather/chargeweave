import { useLocalSearchParams } from 'expo-router';
import { StyleSheet, View } from 'react-native';

import { ChecklistCard } from '@/components/checklist';
import { UsedParts } from '@/components/parts';
import { Photos } from '@/components/photos';
import { Card, Screen, Section } from '@/components/screen';
import { Story } from '@/components/story';
import { SyncLine } from '@/components/sync-line';
import { Button, Chip, Field, Text } from '@/components/ui';
import { Unsent } from '@/components/unsent';
import { fill, plural, useText } from '@/i18n';
import type { TicketState } from '@/lib/api/client';
import { day } from '@/lib/format';
import { saveDraft, usePhone } from '@/lib/phone';
import { work } from '@/lib/sync';
import { isLate, progressOf, withChanges } from '@/lib/tickets';

const STATES: TicketState[] = ['open', 'in_progress', 'waiting', 'done'];

export default function TicketScreen() {
  const { t, lang } = useText();
  const { id } = useLocalSearchParams<{ id: string }>();
  const { account, copies, changes, drafts } = usePhone();
  const copy = copies.find(({ ticket }) => ticket.id === id);
  if (!account || !copy) {
    return (
      <Screen>
        <Text>{t.tickets.gone}</Text>
      </Screen>
    );
  }
  const { organisation } = copy;
  const ticket = withChanges(copy.ticket, changes, account.user.name);
  const mine = changes.filter((change) => change.ticket === id);
  const { missing } = progressOf(ticket.checklists.flatMap(({ steps }) => steps));
  const pictures = { organisation, ticket: id, photos: ticket.photos, closed: ticket.state === 'done' };
  const late = isLate(ticket);
  const note = drafts[id] ?? '';
  return (
    <Screen>
      <View style={styles.head}>
        <Text tone="muted">
          {fill(t.tickets.one, { number: ticket.number })} · {t.tickets.kinds[ticket.kind]} · {t.tickets.priorities[ticket.priority]}
        </Text>
        <Text size="title" weight="bold" accessibilityRole="header">
          {ticket.title}
        </Text>
        <Text>
          {ticket.site} · {ticket.station ?? t.tickets.wholeSite}
        </Text>
        {ticket.due_on && (
          <Text weight="medium" tone={late ? 'danger' : 'text'}>
            {fill(late ? t.tickets.late : t.tickets.due, { day: day(lang, ticket.due_on) })}
          </Text>
        )}
      </View>
      <SyncLine />
      <Unsent changes={mine} ticket={ticket} />
      {ticket.alarm && (
        <Card>
          <Text weight="medium">{fill(t.tickets.alarm, { kind: t.tickets.alarms[ticket.alarm.kind] })}</Text>
          {ticket.alarm.detail && <Text tone="muted">{ticket.alarm.detail}</Text>}
          {ticket.alarm.closed_at && <Text tone="muted">{t.tickets.alarmOver}</Text>}
        </Card>
      )}
      {ticket.description && <Text>{ticket.description}</Text>}
      <Section title={t.tickets.state}>
        <View style={styles.choices}>
          {STATES.map((state) => (
            <Chip
              key={state}
              label={t.tickets.states[state]}
              chosen={state === ticket.state}
              disabled={state === 'done' && missing > 0 && ticket.state !== 'done'}
              onPress={() => state !== ticket.state && work(organisation, id, { kind: 'change', state })}
            />
          ))}
        </View>
        {missing > 0 && ticket.state !== 'done' && (
          <Text size="small" tone="muted">
            {plural(t.tickets.missing, missing)}
          </Text>
        )}
      </Section>
      {ticket.checklists.map((checklist) => (
        <ChecklistCard
          key={checklist.id}
          checklist={checklist}
          closed={ticket.state === 'done'}
          photosOf={(step) => <Photos {...pictures} step={step} />}
          answer={(step, value) => work(organisation, id, { kind: 'answer', step, value }, step)}
        />
      ))}
      <UsedParts organisation={organisation} ticket={ticket} />
      <View style={styles.note}>
        <Field label={t.tickets.note} hint={t.tickets.noteHint} value={note} onChangeText={(text) => saveDraft(id, text)} maxLength={4000} multiline />
        <Button label={t.tickets.addNote} disabled={!note.trim()} onPress={() => work(organisation, id, { kind: 'change', note: note.trim() }, id)} />
      </View>
      <Section title={t.photos.title}>
        <Photos {...pictures} />
      </Section>
      <Story entries={ticket.entries} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  head: { gap: 6 },
  choices: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  note: { gap: 12 },
});
