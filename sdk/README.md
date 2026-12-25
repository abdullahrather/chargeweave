# Chargeweave SDK

The API of a Chargeweave server from TypeScript and JavaScript: a method for each operation, with the types of what goes in and what comes back. It needs nothing but `fetch` and Web Crypto, so it runs in Node.js 22 and newer and other current runtimes.

It isn't on npm. Build it once and add the folder to your project:

```sh
(cd chargeweave/sdk && npm ci && npm run build)
npm install ./chargeweave/sdk
```

## Asking and telling

```ts
import { chargeweave, ChargeweaveError } from "chargeweave-sdk";

const api = chargeweave({
  url: "https://api.example.com",
  key: process.env.CHARGEWEAVE_KEY, // made on the page "API keys" of your organisation
  organisationId: "…",
});

const sites = await api.listSites();
const site = await api.createSite({ body: { name: "Harbour", address: "Kai 4, Kiel" } });

try {
  await api.deleteSite({ path: { site_id: site.id } });
} catch (error) {
  if (error instanceof ChargeweaveError && error.code === "forbidden") {
    // The key's role may not do that.
  }
}
```

What an operation needs goes into `path`, `query` and `body`, by the names of the API. The website lists all operations under `/en/developers`. `signal` takes an `AbortSignal`, for example `AbortSignal.timeout(10_000)`.

- A refusal is thrown as a `ChargeweaveError` with `status`, `code` and, if it is about fields, `fields`. The code stays the same, the message may change.
- Nothing is tried again by itself: whether that is safe depends on the operation. `429` means too often; wait a moment.
- Files such as invoices arrive as a `Blob`. `followChanges` and `askQuestion` give the `Response` as it is, to read its stream.

A key can do whatever its role may. Keep it on your server, never in a page or an app.

## Webhooks

`readWebhook` makes sure that a message comes from Chargeweave, is recent and wasn't changed, and gives its content.

```ts
import { createServer } from "node:http";
import { readWebhook, WebhookError } from "chargeweave-sdk";

createServer(async (request, response) => {
  const chunks = [];
  for await (const chunk of request) chunks.push(chunk);
  try {
    const message = await readWebhook({
      secret: process.env.CHARGEWEAVE_WEBHOOK_SECRET,
      headers: request.headers,
      body: Buffer.concat(chunks), // as it arrived, not read as JSON before
    });
    console.log(message.type);
    response.writeHead(204).end();
  } catch (error) {
    response.writeHead(error instanceof WebhookError ? 400 : 500).end();
  }
}).listen(8080);
```

Answer first and do longer work afterwards. The same message can arrive twice: remember its header `webhook-id`. The signatures follow [Standard Webhooks](https://www.standardwebhooks.com), so its libraries for other languages work too.

## Working on it

`npm run generate` writes `src/addresses.ts` and `src/schema.ts` from the [contract](../api/openapi.json), `npm test` builds the package and tests it. [`interop/sdk.test.ts`](../interop/sdk.test.ts) uses it with a real server.

## Licence

[Apache-2.0](LICENSE), unlike the platform, so that programs of any licence can use it.
