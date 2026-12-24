import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { getDictionary } from "@/i18n/dictionaries";
import { getOrganisation, listWebhooks, organisationPath } from "@/lib/organisations";
import { localeOf } from "../../../../locale";
import { cardClass, linkClass } from "../../../../styles";
import { Back } from "../../../station-parts";
import { WebhookState } from "../../../webhook-state";
import { AddWebhookForm } from "../../../webhook-forms";

type Props = PageProps<"/[lang]/organisations/[organisation]/settings/webhooks">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).webhooks.title };
}

const EXAMPLE = `{
  "type": "session.ended",
  "timestamp": "2027-01-04T07:12:09.301442Z",
  "data": {
    "organisation_id": "…",
    "id": "…",
    "station_id": "…"
  }
}`;

export default async function WebhooksPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const w = t.webhooks;
  const { id, permissions } = await getOrganisation(lang, (await params).organisation);
  if (!permissions.includes("integrations.manage")) notFound();
  const webhooks = await listWebhooks(lang, id);
  return (
    <div className="flex flex-col gap-10">
      <div className="flex flex-col gap-3">
        <Back href={organisationPath(lang, id, "settings")}>{t.settings.title}</Back>
        <h1 className="text-2xl font-semibold tracking-tight">{w.title}</h1>
        <p className="max-w-2xl text-muted">{w.intro}</p>
      </div>
      <div className="grid items-start gap-10 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="flex min-w-0 flex-col gap-10">
          {webhooks.length > 0 ? (
            <ul className={`${cardClass} divide-y divide-line`}>
              {webhooks.map((webhook) => (
                <li key={webhook.id} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 px-5 py-4">
                  <div className="flex min-w-0 flex-1 basis-56 flex-col gap-0.5">
                    <Link href={organisationPath(lang, id, `settings/webhooks/${webhook.id}`)} className={`${linkClass} wrap-anywhere`}>
                      {webhook.url}
                    </Link>
                    <span className="text-sm text-muted">{webhook.events.map((event) => w.eventNames[event]).join(", ")}</span>
                  </div>
                  <WebhookState t={t} webhook={webhook} />
                </li>
              ))}
            </ul>
          ) : (
            <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{w.none}</p>
          )}
          <section className="flex flex-col gap-4">
            <h2 className="text-lg font-semibold tracking-tight">{w.use}</h2>
            <p className="text-muted">{w.useText}</p>
            <pre tabIndex={0} aria-label={w.example} className="overflow-x-auto rounded-lg bg-hover px-4 py-3 text-sm">
              {EXAMPLE}
            </pre>
            <p className="text-muted">
              {w.check}{" "}
              <a href="https://www.standardwebhooks.com" className={linkClass}>
                Standard Webhooks
              </a>
              . {w.twice}
            </p>
          </section>
        </div>
        <section className="flex flex-col gap-4">
          <h2 className="text-lg font-semibold tracking-tight">{w.new}</h2>
          <AddWebhookForm t={t} lang={lang} organisation={id} />
        </section>
      </div>
    </div>
  );
}
