import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { fill, getDictionary, type Dictionary } from "@/i18n/dictionaries";
import { groups, type Model, type Operation, type TypePart } from "@/lib/contract";
import { localeOf } from "../../locale";
import { cardClass, linkClass } from "../../styles";
import { Badge } from "../../ui";
import { codeClass, ContractText, Fields, Type } from "../parts";

type Props = PageProps<"/[lang]/developers/[group]">;

export function generateStaticParams() {
  return groups.map(({ slug }) => ({ group: slug }));
}

async function groupOf(params: Props["params"]) {
  const { group: slug } = await params;
  return groups.find((group) => group.slug === slug) ?? notFound();
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { name } = await groupOf(params);
  return { title: fill(getDictionary(await localeOf(params)).developers.group, { name }) };
}

export default async function GroupPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const d = t.developers;
  const { name, operations, models } = await groupOf(params);
  return (
    <div className="flex flex-col gap-12">
      <div className="flex flex-col gap-4">
        <a href={`/${lang}/developers`} className={`self-start text-sm lg:hidden ${linkClass}`}>
          {d.title}
        </a>
        <h1 lang="en" className="text-3xl font-semibold tracking-tight text-balance">
          {name}
        </h1>
        {d.english && <p className="text-muted">{d.english}</p>}
        <nav aria-label={d.operations}>
          <ul lang="en" className="flex flex-col gap-1.5">
            {operations.map(({ id, title }) => (
              <li key={id}>
                <a href={`#${id}`} className={linkClass}>
                  {title}
                </a>
              </li>
            ))}
          </ul>
        </nav>
      </div>
      {operations.map((operation) => (
        <OperationPart key={operation.id} t={t} operation={operation} />
      ))}
      {models.length > 0 && (
        <section className="flex flex-col gap-8 border-t border-line pt-10">
          <h2 className="text-2xl font-semibold tracking-tight">{d.models}</h2>
          {models.map((model) => (
            <ModelPart key={model.name} t={t} model={model} />
          ))}
        </section>
      )}
    </div>
  );
}

function OperationPart({ t, operation }: { t: Dictionary; operation: Operation }) {
  const d = t.developers;
  const { id, method, path, title, text, who, parameters, body, answers, refusals } = operation;
  return (
    <section id={id} aria-labelledby={`${id}-title`} className="flex scroll-mt-6 flex-col gap-4 border-t border-line pt-10">
      <h2 id={`${id}-title`} lang="en" className="text-xl font-semibold tracking-tight text-balance">
        {title}
      </h2>
      <div className={`${cardClass} flex flex-wrap items-baseline gap-x-3 gap-y-1 px-4 py-3`}>
        <span className="text-sm font-semibold text-link">{method}</span>
        <code className="min-w-0 text-sm wrap-anywhere">{path}</code>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <Badge>{d.who[who]}</Badge>
        <code className={codeClass}>{id}</code>
      </div>
      {text && (
        <p lang="en" className="max-w-2xl wrap-anywhere">
          <ContractText>{text}</ContractText>
        </p>
      )}
      {parameters.length > 0 && (
        <div className="flex flex-col gap-2">
          <h3 className="text-sm font-semibold">{d.parameters}</h3>
          <Fields t={t} label={d.parameters} fields={parameters} />
        </div>
      )}
      <dl className="grid items-baseline gap-x-6 gap-y-2 sm:grid-cols-[max-content_minmax(0,1fr)]">
        {body && <Row name={d.body} type={body} />}
        {answers.map(({ status, type }) => (
          <Row key={status} name={`${d.answer} ${status}`} type={type} />
        ))}
        {refusals.length > 0 && (
          <>
            <dt className="text-sm text-muted">{d.refused}</dt>
            <dd className="text-sm">{refusals.join(", ")}</dd>
          </>
        )}
      </dl>
    </section>
  );
}

function Row({ name, type }: { name: string; type?: TypePart[] }) {
  return (
    <>
      <dt className="text-sm text-muted">{name}</dt>
      <dd>{type ? <Type parts={type} /> : "–"}</dd>
    </>
  );
}

function ModelPart({ t, model: { name, text, fields, type } }: { t: Dictionary; model: Model }) {
  return (
    <section id={`type-${name}`} aria-labelledby={`type-${name}-title`} className="flex scroll-mt-6 flex-col gap-3">
      <h3 id={`type-${name}-title`} className="font-semibold wrap-anywhere">
        <code>{name}</code>
      </h3>
      {text && (
        <p lang="en" className="max-w-2xl text-muted">
          <ContractText>{text}</ContractText>
        </p>
      )}
      {type && <Type parts={type} />}
      {fields.length > 0 && <Fields t={t} label={`${t.developers.fields}: ${name}`} fields={fields} />}
    </section>
  );
}
