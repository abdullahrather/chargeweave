import { useState, type ReactNode } from 'react';
import { StyleSheet, View } from 'react-native';

import { Card, Section } from '@/components/screen';
import { Button, Chip, Field, Text } from '@/components/ui';
import { fill, useText } from '@/i18n';
import type { Checklist, Step } from '@/lib/api/client';
import { dayAndTime, typed } from '@/lib/format';
import { dropDraft, saveDraft, usePhone } from '@/lib/phone';
import { progressOf, readAnswer } from '@/lib/tickets';

type Answer = (step: string, value: Step['value']) => void;

export function ChecklistCard({ checklist, closed, answer, photosOf }: { checklist: Checklist; closed: boolean; answer: Answer; photosOf(step: Step): ReactNode }) {
  const { t } = useText();
  const { all, answered, wrong } = progressOf(checklist.steps);
  return (
    <Section title={checklist.name}>
      <Text size="small" tone="muted">
        {fill(t.steps.progress, { answered, all })}
        {wrong > 0 && ` · ${fill(t.steps.wrong, { count: wrong })}`}
      </Text>
      {checklist.steps.map((step) => (
        <StepCard key={step.id} step={step} closed={closed} answer={answer} photos={photosOf(step)} />
      ))}
    </Section>
  );
}

function StepCard({ step, closed, answer, photos }: { step: Step; closed: boolean; answer: Answer; photos: ReactNode }) {
  const { t, lang } = useText();
  return (
    <Card>
      <Text weight="medium">
        {step.text}
        {!step.required && <Text tone="muted"> ({t.steps.optional})</Text>}
      </Text>
      {step.answer === 'check' && (
        <View style={styles.choices}>
          {([true, false] as const).map((value) => {
            const label = value ? t.steps.fine : t.steps.notFine;
            return (
              <Chip
                key={label}
                label={label}
                name={`${step.text}: ${label}`}
                chosen={step.value === value}
                disabled={closed}
                // Once more takes the answer back.
                onPress={() => answer(step.id, step.value === value ? null : value)}
              />
            );
          })}
        </View>
      )}
      {(step.answer === 'number' || step.answer === 'text') && <Written step={step} kind={step.answer} closed={closed} answer={answer} />}
      {step.answer === 'photo' && photos}
      {step.answered_at && (
        <Text size="small" tone="muted">
          {fill(t.steps.by, { name: step.answered_by ?? t.tickets.somebody, time: dayAndTime(lang, step.answered_at) })}
        </Text>
      )}
    </Card>
  );
}

/** A number or text. What is typed is kept at once, and counts once it is saved. */
function Written({ step, kind, closed, answer }: { step: Step; kind: 'number' | 'text'; closed: boolean; answer: Answer }) {
  const { t, lang } = useText();
  const draft = usePhone().drafts[step.id];
  const [tried, setTried] = useState(false);
  const saved = typeof step.value === 'number' ? typed(lang, step.value) : typeof step.value === 'string' ? step.value : '';
  const text = draft ?? saved;
  const value = readAnswer(kind, text);
  const changed = draft !== undefined && value !== step.value;
  const save = () => {
    setTried(true);
    if (changed && value !== undefined) answer(step.id, value);
    else if (draft !== undefined && !changed) dropDraft(step.id);
  };
  return (
    <View style={styles.written}>
      <Field
        label={step.unit ?? (kind === 'number' ? t.steps.number : t.steps.text)}
        accessibilityLabel={step.text}
        value={text}
        editable={!closed}
        onChangeText={(next) => {
          setTried(false);
          saveDraft(step.id, next);
        }}
        onEndEditing={save}
        inputMode={kind === 'number' ? 'decimal' : 'text'}
        multiline={kind === 'text'}
        maxLength={kind === 'number' ? 20 : 2000}
        problem={tried && value === undefined ? t.steps.invalid : undefined}
      />
      {changed && !closed && <Button label={t.steps.save} onPress={save} />}
    </View>
  );
}

const styles = StyleSheet.create({
  choices: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  written: { gap: 10 },
});
