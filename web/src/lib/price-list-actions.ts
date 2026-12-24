"use server";

import { refresh } from "next/cache";
import { redirect } from "next/navigation";
import type { Locale } from "@/i18n/locales";
import { api, type Cost, type Prices } from "./api/client";
import { localeOfForm, text, type FormState } from "./form-state";
import { organisationPath } from "./organisations";
import { send } from "./send";

const page = (lang: Locale, organisation: string, list?: string) =>
  organisationPath(lang, organisation, list ? `price-lists/${encodeURIComponent(list)}` : "price-lists");

/** Adds a price list, or gives the one there is new prices. */
export async function savePrices(
  _: FormState,
  { lang, organisation, list, name, prices, validFrom }: { lang: Locale; organisation: string; list?: string; name: string; prices: Prices; validFrom: string | null },
): Promise<FormState> {
  const { data, refused } = await send(lang, page(lang, organisation, list), (headers) =>
    list
      ? api.POST("/organisations/{organisation_id}/price-lists/{price_list_id}/versions", {
          headers,
          params: { path: { organisation_id: organisation, price_list_id: list } },
          body: { prices, valid_from: validFrom },
        })
      : api.POST("/organisations/{organisation_id}/price-lists", {
          headers,
          params: { path: { organisation_id: organisation } },
          body: { name, prices },
        }),
  );
  if (refused) return refused;
  redirect(page(lang, organisation, data?.id));
}

/** What a stop would cost. Nothing if the API can't say. */
export async function workOutPrice(
  lang: Locale,
  organisation: string,
  example: { prices: Prices; begins_at: string; kwh: number; charging_minutes: number; idle_minutes: number },
): Promise<Cost | undefined> {
  const { data } = await send(lang, page(lang, organisation), (headers) =>
    api.POST("/organisations/{organisation_id}/price-example", { headers, params: { path: { organisation_id: organisation } }, body: example }),
  );
  return data;
}

export async function renamePriceList(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const [organisation, list, name] = ["organisation", "list", "name"].map((field) => text(form, field));
  const { refused } = await send(
    lang,
    page(lang, organisation, list),
    (headers) =>
      api.PUT("/organisations/{organisation_id}/price-lists/{price_list_id}", {
        headers,
        params: { path: { organisation_id: organisation, price_list_id: list } },
        body: { name },
      }),
    { name },
  );
  if (refused) return refused;
  refresh();
  return { done: true, values: { name } };
}

export async function deletePriceList(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const [organisation, list] = ["organisation", "list"].map((field) => text(form, field));
  const { refused } = await send(lang, page(lang, organisation), (headers) =>
    api.DELETE("/organisations/{organisation_id}/price-lists/{price_list_id}", {
      headers,
      params: { path: { organisation_id: organisation, price_list_id: list } },
    }),
  );
  if (refused) return refused;
  redirect(page(lang, organisation));
}

export async function withdrawPrices(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const [organisation, list, version] = ["organisation", "list", "version"].map((field) => text(form, field));
  const { refused } = await send(lang, page(lang, organisation, list), (headers) =>
    api.DELETE("/organisations/{organisation_id}/price-lists/{price_list_id}/versions/{version_id}", {
      headers,
      params: { path: { organisation_id: organisation, price_list_id: list, version_id: version } },
    }),
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}

/** Where it counts: "usual", or a site or station such as "site 01a2…". With `none` not any more. */
export async function choosePriceList(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const [organisation, list, where, none] = ["organisation", "list", "where", "none"].map((field) => text(form, field));
  const [kind, id] = where.split(" ");
  const path = { organisation_id: organisation };
  const body = { price_list_id: none ? null : list };
  const { refused } = await send(lang, page(lang, organisation, list), (headers) => {
    if (kind === "site") return api.PUT("/organisations/{organisation_id}/sites/{site_id}/price-list", { headers, params: { path: { ...path, site_id: id } }, body });
    if (kind === "station") return api.PUT("/organisations/{organisation_id}/stations/{station_id}/price-list", { headers, params: { path: { ...path, station_id: id } }, body });
    return api.PUT("/organisations/{organisation_id}/usual-price-list", { headers, params: { path }, body: { price_list_id: list } });
  });
  if (refused) return refused;
  refresh();
  return { done: true };
}
