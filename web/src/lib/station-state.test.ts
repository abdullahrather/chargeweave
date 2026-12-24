import { expect, it } from "vitest";
import type { ChargingSession, ConnectorStatus, Station } from "./api/client";
import { hasTrouble, isClosed, pointsOf } from "./station-state";

function station(connectors: [evse: number, connector: number, status: ConnectorStatus][], online = true): Station {
  return {
    id: "1",
    site_id: "1",
    name: "Gate",
    identity: "CW-1",
    online,
    last_seen_at: null,
    ocpp_version: null,
    vendor: null,
    model: null,
    serial_number: null,
    firmware_version: null,
    status: null,
    error: null,
    keeps_cards: false,
    wiring: null,
    spot: null,
    outlet: null,
    guest_code: "a1b2c3d4e5",
    connectors: connectors.map(([evse, connector, status]) => ({ evse, connector, status, error: null, updated_at: "2027-01-01T10:00:00Z" })),
  };
}

const session = (id: string, evse: number, ended_at: string | null) => ({ id, evse, ended_at }) as ChargingSession;

it("lets the cable in use speak for the charging point", () => {
  const points = pointsOf(station([[1, 1, "available"], [1, 2, "charging"], [2, 1, "faulted"], [2, 2, "available"]]));
  expect(points.map(({ evse, status, connectors }) => [evse, status, connectors.length])).toEqual([
    [1, "charging", 2],
    [2, "available", 2],
  ]);
});

it("gives a charging point its newest session that goes on", () => {
  const points = pointsOf(station([[1, 1, "charging"], [2, 1, "available"]]), [
    session("c", 1, "2027-01-01T11:00:00Z"),
    session("b", 1, null),
    session("a", 1, null),
  ]);
  expect(points.map((point) => point.session?.id)).toEqual(["b", undefined]);
});

it("sees trouble at a charging point without another cable that works", () => {
  expect(hasTrouble(station([[1, 1, "faulted"], [1, 2, "available"]]))).toBe(false);
  expect(hasTrouble(station([[1, 1, "available"], [2, 1, "unavailable"]]))).toBe(true);
  expect(hasTrouble({ ...station([]), status: "faulted" })).toBe(true);
});

it("knows a closed station from its own state or all of its connectors", () => {
  expect(isClosed(station([]))).toBe(false);
  expect(isClosed({ ...station([]), status: "unavailable" })).toBe(true);
  expect(isClosed(station([[1, 1, "unavailable"], [2, 1, "unavailable"]]))).toBe(true);
  expect(isClosed(station([[1, 1, "unavailable"], [2, 1, "available"]]))).toBe(false);
});
