import { StyleSheet, View } from 'react-native';

import { Section } from '@/components/screen';
import { Text } from '@/components/ui';
import { fill, useText, type Dictionary, type Locale } from '@/i18n';
import type { Entry } from '@/lib/api/client';
import { day, dayAndTime } from '@/lib/format';

function change(t: Dictionary, lang: Locale, what: string, [before = null, after = null]: Entry['changes'][string]): string {
  const name = t.tickets.what[what] ?? what;
  // The old and the new details are too long to show.
  if (what === 'description') return name;
  const words: Record<string, Record<string, string>> = { state: t.tickets.states, kind: t.tickets.kinds, priority: t.tickets.priorities };
  const say = (value: string | null) =>
    value === null ? (what === 'assigned_to' ? t.tickets.nobody : '–') : what === 'due_on' ? day(lang, value) : (words[what]?.[value] ?? value);
  return fill(t.tickets.changed, { what: name, before: say(before), after: say(after) });
}

/** What has happened to a ticket so far, the newest first. */
export function Story({ entries }: { entries: Entry[] }) {
  const { t, lang } = useText();
  return (
    <Section title={t.tickets.story}>
      {entries
        .map((entry, index) => (
          <View key={entry.id} style={styles.entry}>
            <Text size="small" tone="muted">
              {fill(t.steps.by, { name: entry.by ?? t.tickets.somebody, time: dayAndTime(lang, entry.at) })}
            </Text>
            {index === 0 && <Text>{fill(t.tickets.made, { name: entry.by ?? t.tickets.somebody })}</Text>}
            {Object.entries(entry.changes).map(([what, values]) => (
              <Text key={what}>{change(t, lang, what, values)}</Text>
            ))}
            {entry.note && <Text>{entry.note}</Text>}
          </View>
        ))
        .reverse()}
    </Section>
  );
}

const styles = StyleSheet.create({ entry: { gap: 2, paddingBottom: 8 } });
