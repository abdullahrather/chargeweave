const gateway = process.env.GATEWAY_URL ?? "ws://localhost:8401";

type Handler = (action: string, payload: Record<string, unknown>) => object;

/** A small charging station that speaks OCPP 1.6. */
export class Charger {
  private waiting = new Map<string, (payload: Record<string, unknown>) => void>();
  private messages = 0;
  /** What it answers to the gateway's requests. */
  answer: Handler = () => ({ status: "Accepted" });

  private socket: WebSocket;

  private constructor(socket: WebSocket) {
    this.socket = socket;
    socket.addEventListener("message", ({ data }) => {
      const [type, id, ...rest] = JSON.parse(String(data));
      if (type === 2) this.socket.send(JSON.stringify([3, id, this.answer(rest[0], rest[1])]));
      const answered = type === 3 && this.waiting.get(id);
      if (typeof answered === "function") answered(rest[0]);
    });
  }

  static async connect(organisation: string, identity: string, password: string): Promise<Charger> {
    const options = {
      protocols: ["ocpp1.6"],
      headers: { Authorization: `Basic ${Buffer.from(`${identity}:${password}`).toString("base64")}` },
    };
    // Node's WebSocket takes headers, which the browsers' one doesn't.
    const socket = new WebSocket(`${gateway}/ocpp/${organisation}/${identity}`, options as unknown as string[]);
    await new Promise((resolve, reject) => {
      socket.addEventListener("open", resolve);
      socket.addEventListener("error", () => reject(new Error("the gateway refused the charger")));
    });
    const charger = new Charger(socket);
    await charger.call("BootNotification", {
      chargePointVendor: "Voltavia",
      chargePointModel: "Duo 22",
      chargePointSerialNumber: "VD22-0815",
      firmwareVersion: "2.4.1",
    });
    return charger;
  }

  async call(action: string, payload: object): Promise<Record<string, unknown>> {
    const id = String(++this.messages);
    const answer = new Promise<Record<string, unknown>>((resolve, reject) => {
      this.waiting.set(id, resolve);
      setTimeout(() => reject(new Error(`no answer to ${action}`)), 10_000).unref();
    });
    this.socket.send(JSON.stringify([2, id, action, payload]));
    return answer;
  }

  async status(connectorId: number, status: string, errorCode = "NoError") {
    await this.call("StatusNotification", { connectorId, status, errorCode, timestamp: new Date().toISOString() });
  }

  /** A car charges from the time given. Returns the transaction's number. */
  async charge(connectorId: number, { since = new Date(), wattHours = 0, watts = 0, soc = 0 } = {}): Promise<number> {
    const { transactionId } = await this.call("StartTransaction", {
      connectorId,
      idTag: "04A1B2C3",
      meterStart: 1000,
      timestamp: since.toISOString(),
    });
    await this.status(connectorId, "Charging");
    await this.measure(connectorId, transactionId as number, { wattHours, watts, soc });
    return transactionId as number;
  }

  async measure(connectorId: number, transactionId: number, { at = new Date(), wattHours = 0, watts = 0, soc = 0, returned = undefined as { wattHours: number; watts: number } | undefined }) {
    await this.call("MeterValues", {
      connectorId,
      transactionId,
      meterValue: [
        {
          timestamp: at.toISOString(),
          sampledValue: [
            { value: String(1000 + wattHours), measurand: "Energy.Active.Import.Register", unit: "Wh" },
            { value: String(watts), measurand: "Power.Active.Import", unit: "W" },
            { value: String(soc), measurand: "SoC", unit: "Percent" },
            ...(returned
              ? [
                  { value: String(returned.wattHours), measurand: "Energy.Active.Export.Register", unit: "Wh" },
                  { value: String(returned.watts), measurand: "Power.Active.Export", unit: "W" },
                ]
              : []),
          ],
        },
      ],
    });
  }

  async stop(transactionId: number, wattHours: number, at = new Date()) {
    await this.call("StopTransaction", { transactionId, meterStop: 1000 + wattHours, timestamp: at.toISOString(), reason: "Remote" });
  }

  close() {
    this.socket.close();
  }
}
