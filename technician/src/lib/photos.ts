import { randomUUID } from 'expo-crypto';
import { File } from 'expo-file-system';
import { ImageManipulator, SaveFormat } from 'expo-image-manipulator';
import * as ImagePicker from 'expo-image-picker';

import { addChange, phone, setTaking, type Taking } from './phone';
import { folder, photoFile } from './photo-files';
import { sync } from './sync';

/** As large as the server keeps photos, so that no more than that goes over the air. */
const SIDE = 2000;

/** Which side has to become how long, or nothing if the photo is small enough. */
export function fitting(width: number, height: number): { width: number } | { height: number } | undefined {
  if (Math.max(width, height) <= SIDE) return undefined;
  return width > height ? { width: SIDE } : { height: SIDE };
}

/** Makes a photo smaller and keeps it with the other work, until the server has it. */
async function keep({ organisation, ticket, step }: Taking, uri: string) {
  const photo = randomUUID();
  let image = await ImageManipulator.manipulate(uri).renderAsync();
  const size = fitting(image.width, image.height);
  if (size) image = await ImageManipulator.manipulate(image).resize(size).renderAsync();
  const made = await image.saveAsync({ format: SaveFormat.JPEG, compress: 0.85 });
  if (!folder().exists) folder().create({ idempotent: true, intermediates: true });
  // Without a pause in between: what no change knows of gets swept away.
  new File(made.uri).moveSync(photoFile(photo));
  addChange(organisation, ticket, { kind: 'photo', photo, step, width: made.width, height: made.height });
}

async function keepAll(taking: Taking, result: ImagePicker.ImagePickerResult) {
  // One after the other: a phone has little memory for large pictures.
  for (const { uri } of result.assets ?? []) await keep(taking, uri);
  void sync();
}

/** Takes a photo with the phone's camera. False: the camera isn't allowed. */
export async function takePhoto(taking: Taking): Promise<boolean> {
  if (!(await ImagePicker.requestCameraPermissionsAsync()).granted) return false;
  // Android may close the app while the camera is open.
  setTaking(taking);
  const result = await ImagePicker.launchCameraAsync({ mediaTypes: ['images'] });
  setTaking(null);
  await keepAll(taking, result);
  return true;
}

export async function choosePhotos(taking: Taking): Promise<void> {
  setTaking(taking);
  const result = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images'], allowsMultipleSelection: true, selectionLimit: 10 });
  setTaking(null);
  await keepAll(taking, result);
}

/** Gets the photo that was taken while Android had closed the app. */
export async function rescuePhoto(): Promise<void> {
  const { taking } = phone();
  if (!taking) return;
  const result = await ImagePicker.getPendingResultAsync();
  setTaking(null);
  if (result && 'assets' in result) await keepAll(taking, result);
}
