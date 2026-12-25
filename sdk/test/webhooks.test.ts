import assert from "node:assert/strict";
import { mock, test } from "node:test";
import { readWebhook, WebhookError } from "../src/index.ts";

// The example of https://github.com/standard-webhooks/standard-webhooks, as in the server's tests.
const secret = "whsec_MfKQ9r8GKYqrTwjUPD8ILPZIo2LaLaSw";
const body = '{"test": 2432232314}';
const headers = {
  "Webhook-Id": "msg_p5jXN8AQM9LWM0D4loKWxJek",
  "webhook-timestamp": "1614265330",
  "webhook-signature": "v1,g0hM9SsE+OTPJTGt/tmIKtSyZlE3uFJELVlNIOLJ1OE=",
};

mock.timers.enable({ apis: ["Date"], now: 1614265330_000 });

test("reads a message that is signed right", async () => {
  assert.deepEqual(await readWebhook({ secret, headers, body }), { test: 2432232314 });
  assert.ok(await readWebhook({ secret, headers: new Headers(headers), body: new TextEncoder().encode(body) }));
  // While a secret is being replaced there can be several.
  const several = `v1,AAAA v2,x ${headers["webhook-signature"]}`;
  assert.ok(await readWebhook({ secret, headers: { ...headers, "webhook-signature": several }, body }));
});

test("refuses everything else", async () => {
  for (const wrong of [
    { body: `${body} ` },
    { secret: "whsec_AAAA" },
    { headers: { ...headers, "Webhook-Id": "another" } },
    { headers: { ...headers, "webhook-signature": "v1,nonsense" } },
    { headers: { ...headers, "webhook-signature": undefined } },
    { headers: { ...headers, "webhook-timestamp": "1614265331" } },
    { headers: { ...headers, "webhook-timestamp": "x" } },
    { headers: {} },
  ]) {
    await assert.rejects(readWebhook({ secret, headers, body, ...wrong }), WebhookError, JSON.stringify(wrong));
  }
  for (const none of ["whsec_*", "whsec_", ""]) await assert.rejects(readWebhook({ secret: none, headers, body }), TypeError);
});

test("refuses a message that is too old", async () => {
  mock.timers.setTime((1614265330 + 301) * 1000);
  await assert.rejects(readWebhook({ secret, headers, body }), WebhookError);
  assert.ok(await readWebhook({ secret, headers, body, tolerance: 600 }));
});
