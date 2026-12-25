import "server-only";
import { headers } from "next/headers";
import { unstable_rethrow } from "next/navigation";
import createClient from "openapi-fetch";
import type { components, paths } from "./schema";

/** The Chargeweave API, called only from the website's server. */
export const api = createClient<paths>({
  baseUrl: process.env.API_URL ?? "http://localhost:8400",
  // Looked up on each call, so tests can replace fetch.
  fetch: async (request) => {
    const visitor = await visitorAddress();
    if (visitor) request.headers.set("X-Forwarded-For", visitor);
    return fetch(request);
  },
});

/**
 * Who the website is asking for, so the API's rate limits count each visitor and not the website.
 * The API believes it only from the addresses in FORWARDED_ALLOW_IPS.
 */
async function visitorAddress(): Promise<string | undefined> {
  try {
    return (await headers()).get("x-forwarded-for") ?? undefined;
  } catch (error) {
    // Next's own signals go on up; outside a request there is no visitor.
    unstable_rethrow(error);
    return undefined;
  }
}

type Schemas = components["schemas"];
export type Brand = components["schemas"]["Brand"];
export type Me = Schemas["Me"];
export type Problem = Schemas["ProblemBody"];
export type Role = Schemas["Role"];
export type Webhook = Schemas["WebhookOut"];
export type StationCertificate = Schemas["StationCertificateOut"];
export type Sso = Schemas["SsoOut"];
export type SsoDomain = Schemas["DomainOut"];
export type EventType = Schemas["EventType"];
export type Delivery = Schemas["DeliveryOut"];
export type RoleOut = Schemas["RoleOut"];
export type Permission = Schemas["Permission"];
export type Organisation = Schemas["OrganisationOut"];
export type Site = Schemas["SiteOut"];
export type Battery = Schemas["BatteryOut"];
export type Circuit = Schemas["CircuitOut"];
export type CircuitPower = Schemas["CircuitPower"];
export type PointPower = Schemas["PointPower"];
export type SiteWithCounts = Schemas["SiteWithCounts"];
export type Counts = Schemas["Points"];
export type GuestSite = Schemas["GuestSite"];
export type GuestSites = Schemas["GuestSites"];
export type GuestStation = Schemas["GuestStation"];
export type GuestPointState = Schemas["PointInList"]["state"];
export type Plug = Schemas["GuestSite"]["plugs"][number];
export type Station = Schemas["StationOut"];
export type Connector = Schemas["ConnectorOut"];
export type ConnectorStatus = Schemas["Status"];
export type ChargingSession = Schemas["ChargingSessionOut"];
export type Message = Schemas["MessageOut"];
export type Wish = Schemas["WishOut"];
export type Reading = Schemas["ReadingOut"];
export type PowerReason = Schemas["PowerReasonOut"];
export type WhatIfResult = Schemas["WhatIfResult"];
export type Price = Schemas["Price"];
export type Timetable = Schemas["Timetable"];
export type Readiness = Schemas["ReadinessOut"];
export type PriceList = Schemas["PriceListOut"];
export type Prices = Schemas["Prices-Output"];
export type Cost = Schemas["CostOut"];
export type SessionCosts = Schemas["SessionCosts"];
export type Revenue = Schemas["Revenue"];
export type Vehicle = Schemas["VehicleOut"];
export type Card = Schemas["CardOut"];
export type Contract = Schemas["ContractOut"];
export type Command = paths["/organisations/{organisation_id}/stations/{station_id}/commands"]["post"]["requestBody"]["content"]["application/json"];
export type Reservation = Schemas["ReservationOut"];
export type CommandStatus = Schemas["CommandStatus"];
export type BulkOrder = Schemas["ForMany"];
export type Alarm = Schemas["AlarmOut"];
export type AnswerEvent = Schemas["AnswerEvent"];
export type Lookup = Schemas["Lookup"];
export type Conversation = Schemas["ConversationOut"];
export type Investigation = Schemas["InvestigationOut"];
export type Ticket = Schemas["TicketOut"];
export type Checklist = Schemas["ChecklistOut"];
export type ChecklistStep = Checklist["steps"][number];
export type TicketChecklist = Schemas["TicketChecklistOut"];
export type TicketPhoto = Schemas["TicketPhotoOut"];
export type Part = Schemas["PartOut"];
export type Partner = Schemas["PartnerOut"];
export type PartnerSite = Schemas["PartnerSite"];
export type PartnerSiteDetails = Schemas["PartnerSiteDetails"];
export type PartnerTariff = Schemas["PartnerTariff"];
export type PartnerSession = Schemas["PartnerSessionOut"];
export type PartnerBill = Schemas["PartnerBillOut"];
export type PartnerCommand = paths["/organisations/{organisation_id}/partner-commands"]["post"]["requestBody"]["content"]["application/json"];
export type PartnerCommandStatus = Schemas["PartnerCommandStatus"];
export type Usage = Schemas["Usage"];
export type Report = Schemas["UsageOut"];
export type BusyHour = Schemas["BusyHour"];
export type UsageStep = NonNullable<NonNullable<paths["/organisations/{organisation_id}/usage"]["get"]["parameters"]["query"]>["step"]>;
export type Uptime = Pick<Schemas["SiteUptime"], "percent" | "down_seconds" | "maintenance_seconds">;
export type Downtime = Schemas["Downtime"];
export type Maintenance = Schemas["MaintenanceOut"];
export type ModelSetting = Schemas["ModelSettingOut"];
export type StationSetting = Schemas["StationSettingOut"];
export type FirmwareModel = Schemas["ModelOut"];
export type FirmwareCampaign = Schemas["CampaignOut"];
export type FirmwareUpdate = Schemas["UpdateOut"];
export type PartPlace = Schemas["PlaceOut"];
export type PartMovement = Schemas["MovementOut"];
export type TicketPart = Schemas["TicketPartOut"];
export type TicketStep = Schemas["TicketStepOut"];
export type AlarmSettings = Schemas["AlarmSettings"];
export type AuditEntry = Schemas["AuditEntryOut"];
