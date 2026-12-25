// Writes what the SDK knows about the API, from its contract: the types, and where each operation is.
import { readFile, writeFile } from "node:fs/promises";
import openapiTS, { astToString } from "openapi-typescript";

const contract = new URL("../../api/openapi.json", import.meta.url);
const { paths } = JSON.parse(await readFile(contract, "utf8"));
const addresses = Object.entries(paths)
  .flatMap(([path, methods]) => Object.entries(methods).map(([method, { operationId }]) => [operationId, `${method.toUpperCase()} ${path}`]))
  .sort(([one], [other]) => (one < other ? -1 : 1));
const note = "// Made by `npm run generate` from ../api/openapi.json. Don't change it by hand.\n";
const list = addresses.map(([name, address]) => `  ${name}: ${JSON.stringify(address)},\n`).join("");
await writeFile(new URL("../src/addresses.ts", import.meta.url), `${note}export const addresses = {\n${list}} as const;\n`);
await writeFile(new URL("../src/schema.ts", import.meta.url), note + astToString(await openapiTS(contract)));
