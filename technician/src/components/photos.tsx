import * as Linking from 'expo-linking';
import { useState } from 'react';
import { Image, Modal, Pressable, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { Button, Text } from '@/components/ui';
import { fill, useText } from '@/i18n';
import { photoUrl, type Photo, type Step } from '@/lib/api/client';
import { dropChange, usePhone } from '@/lib/phone';
import { photoFile } from '@/lib/photo-files';
import { choosePhotos, takePhoto } from '@/lib/photos';
import { authorized, useToken } from '@/lib/session';
import { work } from '@/lib/sync';
import { themedStyles } from '@/theme';

/** Photos of a ticket or of one of its steps, with the way to add more. */
export function Photos({ organisation, ticket, step, photos, closed }: { organisation: string; ticket: string; step?: Step; photos: Photo[]; closed: boolean }) {
  const { t } = useText();
  const styles = useStyles();
  const { changes } = usePhone();
  const token = useToken();
  const [problem, setProblem] = useState<'notAllowed' | 'failed'>();
  const [open, setOpen] = useState<string>();
  const taking = { organisation, ticket, step: step?.id ?? null };
  const shown = photos.filter(({ step_id }) => step_id === taking.step);
  const waiting = (photo: string) => changes.find((change) => change.work.kind === 'photo' && change.work.photo === photo);
  const source = (photo: string, small: boolean) =>
    waiting(photo) ? { uri: photoFile(photo).uri } : { uri: photoUrl(organisation, ticket, photo, small), headers: token ? authorized(token) : undefined };
  const named = (action: string) => (step ? fill(t.photos.ofStep, { action, step: step.text }) : action);
  const add = async (get: () => Promise<boolean | void>) => {
    setProblem(undefined);
    try {
      if ((await get()) === false) setProblem('notAllowed');
    } catch {
      setProblem('failed');
    }
  };
  const remove = (photo: string) => {
    setOpen(undefined);
    const change = waiting(photo);
    // What the server never got doesn't have to be deleted there.
    if (change) dropChange(change.id);
    else work(organisation, ticket, { kind: 'unphoto', photo });
  };
  return (
    <View style={styles.all}>
      {shown.length > 0 && (
        <View style={styles.row}>
          {shown.map(({ id }, index) => (
            <Pressable key={id} accessibilityRole="imagebutton" accessibilityLabel={named(fill(t.photos.open, { number: index + 1 }))} onPress={() => setOpen(id)}>
              <Image source={source(id, true)} style={styles.small} />
            </Pressable>
          ))}
        </View>
      )}
      {!closed && (
        <View style={styles.row}>
          <Button label={t.photos.take} name={named(t.photos.take)} onPress={() => void add(() => takePhoto(taking))} />
          <Button label={t.photos.choose} name={named(t.photos.choose)} onPress={() => void add(() => choosePhotos(taking))} />
        </View>
      )}
      {problem && (
        <Text tone="danger" accessibilityRole="alert">
          {t.photos[problem]}
        </Text>
      )}
      {problem === 'notAllowed' && <Button label={t.photos.settings} onPress={() => void Linking.openSettings()} />}
      <Modal visible={open !== undefined} animationType="fade" onRequestClose={() => setOpen(undefined)}>
        <SafeAreaView style={styles.large}>
          {open && <Image source={source(open, false)} style={styles.picture} resizeMode="contain" accessibilityLabel={step?.text ?? t.photos.title} />}
          <View style={styles.row}>
            <Button label={t.photos.close} onPress={() => setOpen(undefined)} />
            {!closed && open && <Button kind="danger" label={t.photos.delete} onPress={() => remove(open)} />}
          </View>
        </SafeAreaView>
      </Modal>
    </View>
  );
}

const useStyles = themedStyles((c) =>
  StyleSheet.create({
    all: { gap: 10 },
    row: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
    small: { width: 96, height: 96, borderRadius: 12, backgroundColor: c.pressed },
    large: { flex: 1, padding: 16, gap: 16, backgroundColor: c.background },
    picture: { flex: 1 },
  }),
);
