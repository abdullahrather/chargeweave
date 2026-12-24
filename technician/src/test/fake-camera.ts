// The camera, the library and what makes pictures smaller.
import { files } from './fake-files';

type Result = { canceled: boolean; assets: { uri: string }[] | null };

export const camera = {
  granted: true,
  /** The size of what it takes. */
  width: 4000,
  height: 3000,
  /** Android closed the app while the camera was open. Then the photo is only there afterwards. */
  closesApp: false,
  pending: null as Result | null,
};

export const requestCameraPermissionsAsync = async () => ({ granted: camera.granted });
export async function launchCameraAsync(): Promise<Result> {
  const result = { canceled: false, assets: [{ uri: 'file:///cache/taken.jpg' }] };
  if (!camera.closesApp) return result;
  camera.pending = result;
  return new Promise(() => undefined);
}
export const launchImageLibraryAsync = async (): Promise<Result> => ({ canceled: false, assets: [{ uri: 'file:///library/1.jpg' }, { uri: 'file:///library/2.jpg' }] });
export async function getPendingResultAsync() {
  const { pending } = camera;
  camera.pending = null;
  return pending;
}

export const SaveFormat = { JPEG: 'jpeg' };
export const ImageManipulator = {
  manipulate(from: string | { width: number; height: number }) {
    let { width, height } = typeof from === 'string' ? camera : from;
    const context = {
      resize(size: { width?: number; height?: number }) {
        const scale = size.width ? size.width / width : size.height! / height;
        width = Math.round(width * scale);
        height = Math.round(height * scale);
        return context;
      },
      renderAsync: async () => ({
        width,
        height,
        async saveAsync() {
          const uri = `file:///cache/${files.size}-made.jpg`;
          files.set(uri, `${width}x${height}`);
          return { uri, width, height };
        },
      }),
    };
    return context;
  },
};
