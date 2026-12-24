/** The phone's files, by address. */
export const files = new Map<string, string>();
/** What was loaded from where. An address that isn't in here can't be loaded. */
export const remote = new Map<string, string>();

export const Paths = { document: 'document', cache: 'cache' };

export class File {
  uri: string;
  constructor(folder: string, name: string) {
    this.uri = `file:///${folder}/${name}`;
  }
  async text() {
    const text = files.get(this.uri);
    if (text === undefined) throw new Error('There is no such file');
    return text;
  }
  write(text: string) {
    files.set(this.uri, text);
  }
  static async downloadFileAsync(url: string, file: File) {
    const text = remote.get(url);
    if (text === undefined) throw new Error('Unable to download');
    file.write(text);
    return file;
  }
}
