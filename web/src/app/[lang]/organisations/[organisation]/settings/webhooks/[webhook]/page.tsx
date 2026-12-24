import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { fill, getDictionary, type Dictionary } from "@/i18n/dictionaries";
import type { Delivery } from "@/lib/api/client";
import { DELIVERY_PAGE, getOrganisation, listDeliveries, listWebhooks, organisationPath } from "@/lib/organisations";
import { day } from "@/lib/units";
import { Again } from "../../../../../again";
import { LocalTime } from "../../../../../local-time";
import { localeOf, queryValue } from "../../../../../locale";
import { buttonClass, cardClass, chipClass } from "../../../../../styles";
import { State } from "../../../../state";
import { Back } from "../../../../station-parts";
import { ChangeWebhookForm, SendAgainButton, WebhookButtons } from "../../../../webhook-forms";
import { WebhookState } from "../../../../webhook-state";

type Props = PageProps<"/[lang]/organisations/[organisation]/settings/webhooks/[webhook]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).webhooks.one };
}

const TONES = { waiting: "busy", delivered: "free", failed: "danger" } as const;
const STATES = ["waiting", "delivered", "failed"] as const;

export default async function WebhookPage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const w = t.webhooks;
  const { organisation: id, webhook: webhookId } = await params;
  const { permissions } = await getOrganisation(lang, id);
  if (!permissions.includes("integrations.manage")) notFound();
  const webhook = (await listWebhooks(lang, id)).find((one) => one.id === webhookId);
  if (!webhook) notFound();
  const [wanted, before] = await Promise.all([queryValue(searchParams, "state"), queryValue(searchParams, "before")]);
  const state = STATES.find((one) => one === wanted);
  const deliveries = await listDeliveries(lang, id, webhook.id, state, before || undefined);
  const path = organisationPath(lang, id, `settings/webhooks/${webhook.id}`);
  const filtered = state ? `${path}?state=${state}` : path;
  const common = { t, lang, organisation: id };
  return (
    <div className="flex flex-col gap-10">
      <Again seconds={5} />
      <div className="flex flex-col gap-3">
        <Back href={organisationPath(lang, id, "settings/webhooks")}>{w.title}</Back>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <h1 className="text-2xl font-semibold tracking-tight wrap-anywhere">{new URL(webhook.url).hostname}</h1>
          <WebhookState t={t} webhook={webhook} />
        </div>
        <p className="text-sm text-muted wrap-anywhere">{fill(w.by, { name: webhook.created_by ?? t.history.someone, day: day(lang, webhook.created_at) })}</p>
        {(webhook.paused || webhook.failing_since) && (
          <p className="max-w-2xl">
            {webhook.paused ? w.why[webhook.paused] : w.failing}{" "}
            {!webhook.paused && webhook.failing_since && (
              <>
                {w.since} <LocalTime lang={lang} at={webhook.failing_since} />.
              </>
            )}
          </p>
        )}
        <WebhookButtons {...common} webhook={webhook} />
      </div>
      <div className="grid items-start gap-10 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <section className="flex min-w-0 flex-col gap-4">
          <div className="flex flex-col gap-1">
            <h2 className="text-lg font-semibold tracking-tight">{w.deliveries}</h2>
            <p className="text-sm text-muted">{w.deliveriesText}</p>
          </div>
          <ul className="flex flex-wrap gap-2">
            <li>
              <Link href={path} aria-current={!state || undefined} className={`${chipClass} border border-line px-2.5 py-0.5 text-sm`}>
                {w.all}
              </Link>
            </li>
            {STATES.map((one) => (
              <li key={one}>
                <Link href={`${path}?state=${one}`} aria-current={one === state || undefined} className={chipClass}>
                  <State tone={TONES[one]}>{w.deliveryStates[one]}</State>
                </Link>
              </li>
            ))}
          </ul>
          {deliveries.length > 0 ? (
            <ol className={`${cardClass} divide-y divide-line`}>
              {deliveries.map((delivery) => {
                const what = delivery.type === "webhook.test" ? w.testName : w.eventNames[delivery.type];
                return (
                  <li key={delivery.id} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 px-5 py-4">
                    <div className="flex min-w-0 flex-1 basis-56 flex-col gap-0.5">
                      <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
                        <span className="font-medium">{what}</span>
                        <State tone={TONES[delivery.state]}>{w.deliveryStates[delivery.state]}</State>
                      </span>
                      <span className="text-sm text-muted">
                        <LocalTime lang={lang} at={delivery.created_at} />
                        {delivery.tried_at && ` · ${outcome(t, delivery)}`}
                        {delivery.tries > 0 && ` · ${fill(delivery.tries === 1 ? w.oneTry : w.tries, { count: String(delivery.tries) })}`}
                      </span>
                      {delivery.next_at && delivery.tries > 0 && !webhook.paused && (
                        <span className="text-sm text-muted">
                          {w.next} <LocalTime lang={lang} at={delivery.next_at} />
                        </span>
                      )}
                      <code className="text-xs text-muted wrap-anywhere">{delivery.id}</code>
                    </div>
                    {!webhook.paused && <SendAgainButton {...common} webhook={webhook.id} delivery={delivery.id} what={what} />}
                  </li>
                );
              })}
            </ol>
          ) : (
            <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{before ? t.history.end : w.noDeliveries}</p>
          )}
          <div className="flex flex-wrap gap-3">
            {before && (
              <Link href={filtered} className={buttonClass("secondary", "sm")}>
                {t.history.newest}
              </Link>
            )}
            {deliveries.length === DELIVERY_PAGE && (
              <Link href={`${path}?${new URLSearchParams({ ...(state && { state }), before: deliveries[deliveries.length - 1].id })}`} className={buttonClass("secondary", "sm")}>
                {t.history.older}
              </Link>
            )}
          </div>
        </section>
        <section className="flex flex-col gap-4">
          <h2 className="text-lg font-semibold tracking-tight">{w.change}</h2>
          <ChangeWebhookForm {...common} webhook={webhook} />
        </section>
      </div>
    </div>
  );
}

const outcome = (t: Dictionary, { status, problem }: Delivery) =>
  problem ? t.webhooks.problems[problem] : status ? fill(t.webhooks.answered, { status: String(status) }) : t.webhooks.underWay;
