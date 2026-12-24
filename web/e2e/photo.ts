import { crc32, deflateSync } from "node:zlib";

/** A photo of a sky above the ground, as PNG. */
export function photo(width: number, height: number): Buffer {
  const chunk = (kind: string, data: Buffer) => {
    const body = Buffer.concat([Buffer.from(kind), data]);
    const [length, check] = [Buffer.alloc(4), Buffer.alloc(4)];
    length.writeUInt32BE(data.length);
    check.writeUInt32BE(crc32(body));
    return Buffer.concat([length, body, check]);
  };
  const head = Buffer.alloc(13);
  head.writeUInt32BE(width, 0);
  head.writeUInt32BE(height, 4);
  head.set([8, 2], 8);
  const row = (color: number[]) => Buffer.concat([Buffer.from([0]), ...Array<Buffer>(width).fill(Buffer.from(color))]);
  const [sky, ground] = [row([120, 180, 235]), row([90, 110, 80])];
  const rows = Buffer.concat(Array.from({ length: height }, (_, y) => (y < height * 0.6 ? sky : ground)));
  return Buffer.concat([Buffer.from("\x89PNG\r\n\x1a\n", "latin1"), chunk("IHDR", head), chunk("IDAT", deflateSync(rows)), chunk("IEND", Buffer.alloc(0))]);
}
