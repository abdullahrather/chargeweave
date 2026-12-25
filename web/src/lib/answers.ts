import type { AnswerEvent, Lookup } from "./api/client";

export type Failure = NonNullable<AnswerEvent["reason"]>;

/** What has come of an answer so far. */
export type Answer = { text: string; lookups: Lookup[]; done?: boolean; conversation?: string; failed?: Failure };

export const NOTHING_YET: Answer = { text: "", lookups: [] };

/** The answer after one more event. */
export function hear(answer: Answer, event: AnswerEvent): Answer {
  switch (event.kind) {
    case "text":
      return { ...answer, text: answer.text + (event.text ?? "") };
    case "again":
      return { ...answer, text: "" };
    case "lookup":
      return event.lookup ? { ...answer, lookups: [...answer.lookups, event.lookup] } : answer;
    case "done":
      return { ...answer, done: true, conversation: event.conversation_id ?? undefined };
    case "failed":
      return { ...answer, text: "", failed: event.reason ?? "failed" };
  }
}

/** The events of a stream, until one says that it is over. A stream that breaks off before has failed. */
export async function* readEvents(body: ReadableStream<Uint8Array>): AsyncGenerator<AnswerEvent> {
  const reader = body.pipeThrough(new TextDecoderStream() as TransformStream<Uint8Array, string>).getReader();
  let rest = "";
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      const parts = (rest + value).split("\n\n");
      rest = parts.pop()!;
      for (const part of parts) {
        // Others only say that the connection still works.
        if (!part.startsWith("data: ")) continue;
        const event = JSON.parse(part.slice(6)) as AnswerEvent;
        yield event;
        if (event.kind === "done" || event.kind === "failed") return;
      }
    }
  } finally {
    await reader.cancel().catch(() => {});
  }
  yield { kind: "failed", reason: "unreachable" };
}
