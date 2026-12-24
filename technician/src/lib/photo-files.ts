import { Directory, File, Paths } from 'expo-file-system';

import { phone } from './phone';

export const folder = () => new Directory(Paths.document, 'photos');
/** A photo that the server doesn't have yet. */
export const photoFile = (photo: string) => new File(folder(), `${photo}.jpg`);

/** Deletes the photos that the server has, and those that were discarded. */
export function sweepPhotos() {
  if (!folder().exists) return;
  const waiting = new Set(phone().changes.flatMap(({ work }) => (work.kind === 'photo' ? [`${work.photo}.jpg`] : [])));
  for (const file of folder().list()) if (!waiting.has(file.name)) file.delete();
}
