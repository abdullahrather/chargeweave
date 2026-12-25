import { describe, expect, it } from "vitest";
import type { AnswerEvent } from "./api/client";
import { hear, NOTHING_YET, readEvents } from "./answers";

const lookup = { operation: "getUsage", arguments: {} };

describe("an answer as it comes", () => {
  it("grows, and begins again when that wasn't the answer", () => {
    const events: AnswerEvent[] = [
      { kind: "text", text: "Let me " },
      { kind: "text", text: "look." },
      { kind: "again" },
      { kind: "lookup", lookup },
      { kind: "text", text: "21 kWh" },
      { kind: "done", conversation_id: "c" },
    ];
    expect(events.reduce(hear, NOTHING_YET)).toEqual({ text: "21 kWh", lookups: [lookup], done: true, conversation: "c" });
  });

  it("shows no half answer after a failure", () => {
    const events: AnswerEvent[] = [{ kind: "text", text: "It is" }, { kind: "failed", reason: "busy" }];
    expect(events.reduce(hear, NOTHING_YET)).toEqual({ text: "", lookups: [], failed: "busy" });
  });
});

describe("a stream of events", () => {
  const heard = async (...chunks: Uint8Array[]) => {
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        for (const chunk of chunks) controller.enqueue(chunk);
        controller.close();
      },
    });
    return Array.fromAsync(readEvents(body));
  };
  const bytes = (text: string) => new TextEncoder().encode(text);

  it("is read however it is cut", async () => {
    const whole = bytes(': still here\n\ndata: {"kind":"text","text":"Süd"}\n\ndata: {"kind":"done"}\n\n');
    for (let at = 1; at < whole.length; at++) {
      expect(await heard(whole.slice(0, at), whole.slice(at))).toEqual([{ kind: "text", text: "Süd" }, { kind: "done" }]);
    }
  });

  it("has failed if it ends too early", async () => {
    expect(await heard(bytes('data: {"kind":"text","text":"It"}\n\ndata: {"kind":"te'))).toEqual([
      { kind: "text", text: "It" },
      { kind: "failed", reason: "unreachable" },
    ]);
  });
});
