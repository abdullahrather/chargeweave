import type { ChargingSession, Connector, ConnectorStatus, Station } from "./api/client";

/** A charging point: it serves one car at a time, and may have several cables. */
export type Point = { evse: number; status: ConnectorStatus; connectors: Connector[]; session?: ChargingSession };

export type Tone = "free" | "active" | "busy" | "off" | "danger";

const TONES: Record<ConnectorStatus, Tone> = {
  available: "free",
  charging: "active",
  preparing: "busy",
  occupied: "busy",
  suspended_by_car: "busy",
  suspended_by_station: "busy",
  finishing: "busy",
  reserved: "busy",
  unavailable: "off",
  faulted: "danger",
};

export function toneOf(status: ConnectorStatus): Tone {
  return TONES[status];
}

/** What the station's connectors and sessions say about each charging point. Sessions come newest first. */
export function pointsOf(station: Station, sessions: ChargingSession[] = []): Point[] {
  const points = new Map<number, Point>();
  for (const connector of station.connectors) {
    const point = points.get(connector.evse);
    if (!point) {
      points.set(connector.evse, {
        evse: connector.evse,
        status: connector.status,
        connectors: [connector],
        session: sessions.find((session) => session.evse === connector.evse && !session.ended_at),
      });
    } else {
      point.connectors.push(connector);
      // The cable in use speaks for the point, and a free one before one that doesn't work.
      if (rank(connector.status) < rank(point.status)) point.status = connector.status;
    }
  }
  return [...points.values()];
}

function rank(status: ConnectorStatus): number {
  return ["active", "busy", "free", "danger", "off"].indexOf(toneOf(status));
}

/** Whether one of its charging points can't be used. */
export function hasTrouble(station: Station): boolean {
  return station.status === "faulted" || pointsOf(station).some(({ status }) => ["off", "danger"].includes(toneOf(status)));
}

/** Whether the station as a whole was taken out of service. */
export function isClosed(station: Station): boolean {
  const { connectors } = station;
  return station.status === "unavailable" || (connectors.length > 0 && connectors.every(({ status }) => status === "unavailable"));
}
