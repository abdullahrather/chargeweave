import type { Metadata } from "next";
import Link from "next/link";
import { fill, getDictionary, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { PartnerBill, PartnerSession } from "@/lib/api/client";
import { BILLS_PAGE, listPartnerBills, listPartnerSessions } from "@/lib/elsewhere";
import { getOrganisation, organisationPath } from "@/lib/organisations";
import { duration, quantity, unitPrice } from "@/lib/units";
import { Live } from "../../../../live";
import { LocalTime } from "../../../../local-time";
import { localeOf, queryValue } from "../../../../locale";
import { buttonClass, cardClass } from "../../../../styles";
import { StopAtPartner } from "../../../partner-commands";
import { Back, State } from "../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/sessions/partners">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).elsewhere.title };
}

export default async function AtPartnersPage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const e = t.elsewhere;
  const [before, only] = await Promise.all(["before", "only"].map((name) => queryValue(searchParams, name)));
  const wrong = only === "wrong";
  const { id, permissions, roaming } = await getOrganisation(lang, (await params).organisation);
  const [sessions, bills] = await Promise.all([before || wrong ? undefined : listPartnerSessions(lang, id), listPartnerBills(lang, id, { wrong, before: before || undefined })]);
  const path = organisationPath(lang, id, "sessions/partners");
  const page = (query: Record<string, string>) => `${path}?${new URLSearchParams(query)}`;
  const reserving = permissions.includes("fleet.manage");
  const heading = "text-lg font-semibold tracking-tight";
  const empty = "rounded-xl border border-dashed border-line px-5 py-4 text-muted";
  return (
    <div className="flex flex-col gap-10">
      <Live />
      <div className="flex flex-col gap-3">
        <Back href={organisationPath(lang, id, "sessions")}>{t.sessions.title}</Back>
        <div className="flex flex-wrap items-center justify-between gap-4">
          <h1 className="text-2xl font-semibold tracking-tight">{e.title}</h1>
          {roaming && (
            <Link href={`${path}/sites`} className={buttonClass("secondary", "sm")}>
              {e.sites}
            </Link>
          )}
        </div>
        <p className="max-w-2xl text-muted">{e.intro}</p>
      </div>
      {sessions && (
        <section className="flex flex-col gap-3">
          <h2 className={heading}>{e.open}</h2>
          {sessions.length > 0 ? (
            <>
              <p className="max-w-2xl text-muted">{e.openText}</p>
              <ul className={`${cardClass} divide-y divide-line`}>
                {sessions.map((session) => (
                  <Session key={`${session.partner_id} ${session.country_code} ${session.party_id} ${session.id}`} {...{ t, lang, session }} organisation={reserving ? id : undefined} />
                ))}
              </ul>
            </>
          ) : (
            <p className={empty}>{e.noneOpen}</p>
          )}
        </section>
      )}
      <section className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <h2 className={heading}>{e.bills}</h2>
          <Link href={wrong ? path : page({ only: "wrong" })} className={buttonClass("secondary", "sm")}>
            {wrong ? e.allBills : e.onlyWrong}
          </Link>
        </div>
        <p className="max-w-2xl text-muted">{e.billsText}</p>
        {bills.length > 0 ? (
          <ul className={`${cardClass} divide-y divide-line`}>
            {bills.map((bill) => (
              <Bill key={bill.id} {...{ t, lang, bill }} />
            ))}
          </ul>
        ) : (
          <p className={empty}>{before ? t.sessions.end : wrong ? e.noneWrong : e.noBills}</p>
        )}
        <div className="flex flex-wrap gap-3">
          {before && (
            <Link href={wrong ? page({ only: "wrong" }) : path} className={buttonClass("secondary", "sm")}>
              {e.newest}
            </Link>
          )}
          {bills.length === BILLS_PAGE && (
            <Link href={page({ ...(wrong && { only: "wrong" }), before: bills[bills.length - 1].id })} className={buttonClass("secondary", "sm")}>
              {e.older}
            </Link>
          )}
        </div>
      </section>
    </div>
  );
}

const row = "flex flex-wrap items-start justify-between gap-x-6 gap-y-2 px-5 py-3.5";

/** Where it was, with which partner, and whose card. */
function Where({ t, one, place }: { t: Dictionary; one: PartnerSession | PartnerBill; place: PartnerSession["place"] }) {
  const e = t.elsewhere;
  return (
    <>
      <span className="font-medium">{place ? [place.name ?? place.address, place.city].join(", ") : e.unknownPlace}</span>
      <span className="text-sm text-muted">
        {one.partner} · {one.card?.label ?? e.unknownCard}
      </span>
    </>
  );
}

function Session({ t, lang, session, organisation }: { t: Dictionary; lang: Locale; session: PartnerSession; organisation?: string }) {
  const e = t.elsewhere;
  const { partner_id, country_code, party_id } = session;
  return (
    <li className={row}>
      <div className="flex min-w-0 flex-1 basis-64 flex-col wrap-anywhere">
        <Where t={t} one={session} place={session.place} />
        <span className="text-sm text-muted">
          <LocalTime lang={lang} at={session.started_at} />
          {session.ended_at && ` · ${duration(session.started_at, session.ended_at)}`}
        </span>
      </div>
      <div className="ml-auto flex flex-col items-end gap-1.5 text-right">
        <State tone={session.goes_on ? "active" : "off"}>{session.goes_on ? e.ongoing : e.over}</State>
        <span className="tabular-nums">{quantity(lang, Number(session.kwh), "kWh")}</span>
        {session.net !== null && <span className="text-sm text-muted tabular-nums">{fill(e.soFar, { amount: unitPrice(lang, Number(session.net), session.currency) })}</span>}
        {organisation && partner_id && session.goes_on && <StopAtPartner {...{ t, lang, organisation }} whose={{ partner_id, country_code, party_id }} session={session.id} />}
      </div>
    </li>
  );
}

function Bill({ t, lang, bill }: { t: Dictionary; lang: Locale; bill: PartnerBill }) {
  const e = t.elsewhere;
  const amount = (value: string) => unitPrice(lang, Number(value), bill.currency);
  return (
    <li className={row}>
      <div className="flex min-w-0 flex-1 basis-64 flex-col wrap-anywhere">
        <Where t={t} one={bill} place={bill.place} />
        <span className="text-sm text-muted">
          <LocalTime lang={lang} at={bill.started_at} />
          {!bill.problems.includes("time") && ` · ${duration(bill.started_at, bill.ended_at)}`} · {fill(e.number, { number: bill.number })}
        </span>
        {bill.takes_back && <span className="text-sm">{fill(e.takesBack, { number: bill.takes_back })}</span>}
        {bill.problems.map((problem) => (
          <span key={problem} className="text-sm text-danger">
            {e.problems[problem]}
            {problem === "total" && bill.expected_net !== null && ` ${fill(e.expected, { amount: amount(bill.expected_net) })}`}
          </span>
        ))}
        {bill.unchecked && <span className="text-sm text-muted">{e.unchecked[bill.unchecked]}</span>}
      </div>
      <div className="ml-auto flex flex-col items-end gap-1 text-right tabular-nums">
        {bill.taken_back && <State tone="off">{e.takenBack}</State>}
        <span className={`font-medium ${bill.taken_back ? "text-muted line-through" : ""}`}>{amount(bill.gross ?? bill.net)}</span>
        <span className="text-sm text-muted">{bill.gross === null ? e.withoutTax : fill(e.net, { price: amount(bill.net) })}</span>
        <span className="text-sm text-muted">{quantity(lang, Number(bill.kwh), "kWh")}</span>
      </div>
    </li>
  );
}
