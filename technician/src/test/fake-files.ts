/** The phone's files, by address. */
export const files = new Map<string, string>();

export const Paths = { document: 'file:///document' };

export class File {
  uri: string;
  constructor(...parts: (string | { uri: string })[]) {
    this.uri = parts.map((part) => (typeof part === 'string' ? part : part.uri)).join('/');
  }
  get name() {
    return this.uri.split('/').at(-1)!;
  }
  get exists() {
    return files.has(this.uri);
  }
  async bytes() {
    return new TextEncoder().encode(files.get(this.uri));
  }
  moveSync(to: File) {
    files.set(to.uri, files.get(this.uri)!);
    files.delete(this.uri);
  }
  delete() {
    files.delete(this.uri);
  }
}

export class Directory {
  uri: string;
  exists = true;
  constructor(...parts: string[]) {
    this.uri = parts.join('/');
  }
  create() {}
  list() {
    return [...files.keys()].filter((uri) => uri.startsWith(`${this.uri}/`)).map((uri) => new File(uri));
  }
}
