import type { StationSetting } from "./api/client";

export type SettingState = "right" | "restart" | "asked" | "later" | "refused" | "still" | "different" | "missing" | "untold" | "unread";

/** What there is to say about a setting of a station. */
export function settingState({ known, same, asked_at, answer }: Pick<StationSetting, "known" | "same" | "asked_at" | "answer">, online: boolean): SettingState {
  if (known === null) return "unread";
  if (!known) return "missing";
  if (answer === "RebootRequired") return "restart";
  if (same === null) return "untold";
  if (same) return "right";
  if (!asked_at) return "different";
  if (answer === null) return online ? "asked" : "later";
  return answer === "Accepted" ? "still" : "refused";
}

/** Settings that most stations have, by version of OCPP, to choose from. */
const COMMON: Record<string, string[]> = {
  "1.6": [
    "AuthorizeRemoteTxRequests",
    "ClockAlignedDataInterval",
    "ConnectionTimeOut",
    "HeartbeatInterval",
    "LocalPreAuthorize",
    "MeterValueSampleInterval",
    "MeterValuesSampledData",
    "StopTransactionOnEVSideDisconnect",
    "StopTransactionOnInvalidId",
    "TransactionMessageAttempts",
    "TransactionMessageRetryInterval",
    "UnlockConnectorOnEVSideDisconnect",
    "WebSocketPingInterval",
  ],
  "2.0.1": [
    "AlignedDataCtrlr.Interval",
    "AuthCtrlr.AuthorizeRemoteStart",
    "AuthCtrlr.LocalPreAuthorize",
    "OCPPCommCtrlr.HeartbeatInterval",
    "OCPPCommCtrlr.OfflineThreshold",
    "OCPPCommCtrlr.WebSocketPingInterval",
    "SampledDataCtrlr.TxUpdatedInterval",
    "SampledDataCtrlr.TxUpdatedMeasurands",
    "TxCtrlr.EVConnectionTimeOut",
    "TxCtrlr.StopTxOnEVSideDisconnect",
    "TxCtrlr.StopTxOnInvalidId",
  ],
};

export const commonSettings = (versions: string[]) => versions.flatMap((version) => COMMON[version] ?? []);
