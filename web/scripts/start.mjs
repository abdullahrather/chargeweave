// Starts the website in its container. Pages were made before anybody knew where they will be, and
// pictures for shared links need the whole address. So it is written into them once, here.
import { readdir, readFile, writeFile } from "node:fs/promises";
import { join } from "node:path";

const UNKNOWN = "https://address.invalid";
const address = new URL(process.env.WEB_URL ?? "http://localhost:3000").origin;

for (const entry of await readdir(".next", { recursive: true, withFileTypes: true })) {
  if (!entry.isFile() || !/\.(html|rsc|meta|json|js|body)$/.test(entry.name)) continue;
  const path = join(entry.parentPath, entry.name);
  const text = await readFile(path, "utf8");
  const known = text.replaceAll(UNKNOWN, address);
  if (known !== text) await writeFile(path, known);
}

await import("./server.js");
