import type { Dictionary } from "@/i18n/dictionaries";
import type { Webhook } from "@/lib/api/client";
import { State } from "./state";

export function WebhookState({ t, webhook }: { t: Dictionary; webhook: Webhook }) {
  const { states } = t.webhooks;
  if (webhook.paused === "person") return <State tone="off">{states.paused}</State>;
  if (webhook.paused) return <State tone="danger">{states.givenUp}</State>;
  return webhook.failing_since ? <State tone="danger">{states.failing}</State> : <State tone="free">{states.on}</State>;
}
