import type { Metadata } from "next";
import Link from "next/link";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { groups } from "@/lib/contract";
import { localeOf } from "../locale";
import { buttonClass, cardClass, linkClass } from "../styles";
import { Code, codeClass, repository } from "./parts";

type Props = PageProps<"/[lang]/developers">;

const request = `curl https://api.example.com/organisations/$ORGANISATION/sites \\
  -H "Authorization: Bearer $CHARGEWEAVE_KEY"`;

const refusal = `{
  "code": "invalid",
  "message": "Some fields are missing or not valid.",
  "fields": { "name": "required" }
}`;

const webhook = `import { readWebhook } from "chargeweave-sdk";

// Throws a WebhookError if it isn't from Chargeweave or too old.
const message = await readWebhook({ secret, headers: request.headers, body });
if (message.type === "session.ended") {
  // Fetch it with message.data.id
}`;

const sdk = `import { chargeweave } from "chargeweave-sdk";

const api = chargeweave({ url: "https://api.example.com", key, organisationId });
const sites = await api.listSites();`;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { title, intro } = getDictionary(await localeOf(params)).developers;
  return { title, description: intro };
}

export default async function DevelopersPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const d = t.developers;
  return (
    <div className="flex flex-col gap-14">
      <div className="flex max-w-2xl flex-col gap-4">
        <h1 className="text-4xl font-semibold tracking-tighter text-balance">{d.title}</h1>
        <p className="text-lg text-muted text-pretty">{d.intro}</p>
        <div className="flex flex-wrap gap-3">
          <a href="#operations" className={buttonClass()}>
            {d.all}
          </a>
          <a href={`${repository}/blob/main/api/openapi.json`} className={buttonClass("secondary")}>
            {d.contract}
          </a>
        </div>
      </div>

      <Section title={d.start} text={d.startText}>
        <Code label={d.example}>{request}</Code>
        <p className="max-w-2xl text-muted">{d.keyText}</p>
      </Section>

      <Section title={d.errors} text={d.errorsText}>
        <Code label="422">{refusal}</Code>
        <Table head={[d.status, d.meaning]} rows={Object.entries(d.refusals)} />
      </Section>

      <Section title={d.webhooks} text={d.webhooksText}>
        <Table head={[d.event, d.when]} rows={Object.entries(t.webhooks.eventNames)} />
        <p className="max-w-2xl text-muted">{d.webhooksRest}</p>
        <Code label="TypeScript">{webhook}</Code>
      </Section>

      <Section title={d.sdk} text={d.sdkText}>
        <Code label="TypeScript">{sdk}</Code>
        <a href={`${repository}/tree/main/sdk#readme`} className={`self-start ${linkClass}`}>
          {d.sdkOpen}
        </a>
      </Section>

      <Section id="operations" title={d.all} text={d.allText}>
        <ul className="grid gap-3 sm:grid-cols-2">
          {groups.map(({ slug, name, operations }) => (
            <li key={slug}>
              <Link href={`/${lang}/developers/${slug}`} className={`${cardClass} flex h-full items-baseline justify-between gap-4 px-4 py-3 transition-colors hover:bg-hover`}>
                <span lang="en" className="font-medium">
                  {name}
                </span>
                <span className="shrink-0 text-sm text-muted tabular-nums">
                  {operations.length === 1 ? d.countOne : fill(d.count, { count: String(operations.length) })}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </Section>
    </div>
  );
}

function Section({ id, title, text, children }: { id?: string; title: string; text: string; children: React.ReactNode }) {
  return (
    <section id={id} className="flex scroll-mt-6 flex-col gap-4">
      <h2 className="text-2xl font-semibold tracking-tight">{title}</h2>
      <p className="max-w-2xl text-muted">{text}</p>
      {children}
    </section>
  );
}

function Table({ head, rows }: { head: [string, string]; rows: [string, string][] }) {
  return (
    <div className={`${cardClass} overflow-hidden`}>
      <table className="w-full text-left text-sm">
        <thead className="border-b border-line text-muted">
          <tr>
            {head.map((name) => (
              <th key={name} scope="col" className="px-4 py-2.5 font-medium">
                {name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {rows.map(([name, text]) => (
            <tr key={name}>
              <th scope="row" className="px-4 py-2.5 align-baseline font-normal">
                <code className={codeClass}>{name}</code>
              </th>
              <td className="px-4 py-2.5">{text}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
