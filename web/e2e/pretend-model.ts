import { createServer } from "node:http";

// Stands in for an AI model behind the interface of OpenAI. It says the same each time, so that
// browser checks can rely on it. What it does depends on a word in the question.

type Call = { name: string; arguments: unknown };
type Said = { role: string; content: string; tool_calls?: unknown[] };
type Asked = { messages: Said[]; tools: { function: { name: string } }[] };

const ANSWER = `**One site** has stations.

| Site | Stations |
| --- | ---: |
| Hafen | 1 |

Read [more here](https://elsewhere.invalid/?q=secret) ![](https://elsewhere.invalid/picture.png)`;

function reply({ messages, tools }: Asked): { text?: string; calls?: Call[]; ended?: string } {
  const question = messages.findLast(({ role }) => role === "user")!.content;
  const last = messages.at(-1)!;
  if (tools.some((tool) => tool.function.name === "report")) return investigate(question, messages);
  if (question.includes("forbidden")) return { ended: "content_filter" };
  if (last.role === "tool") return { text: ANSWER };
  return { calls: [{ name: "listSites", arguments: {} }] };
}

function investigate(question: string, messages: Said[]) {
  const station = /"station_id":"([^"]+)"/.exec(question)![1];
  const last = messages.at(-1)!;
  if (last.role !== "tool") return { calls: [{ name: "listMessages", arguments: { station_id: station, action: "StatusNotification" } }] };
  const shown = [...last.content.matchAll(/"id":"([\da-f-]{36})"/g)].map(([, id]) => id);
  const german = messages[0].content.includes("German") || question.includes("in German");
  const report = {
    summary: german ? "Der Stecker wurde zu heiß." : "The plug became too hot.",
    findings: [{ text: "The station reported a fault by itself.", message_ids: shown.slice(0, 1) }],
    unknown: ["Whether the cable is worn. Look at the contacts."],
    ticket: { title: "Check the plug for heat damage", description: "Take a spare cable along.", kind: "repair", priority: "high" },
  };
  return { calls: [{ name: "report", arguments: report }] };
}

createServer(async (request, response) => {
  let body = "";
  try {
    for await (const chunk of request) body += chunk;
  } catch {
    return; // whoever asked has gone
  }
  const asked = JSON.parse(body) as Asked;
  const { text, calls, ended } = reply(asked);
  response.writeHead(200, { "Content-Type": "text/event-stream" });
  const send = (delta: unknown, finish_reason: string | null = null) => response.write(`data: ${JSON.stringify({ choices: [{ delta, finish_reason }] })}\n\n`);
  for (const piece of text?.match(/[^]{1,20}/g) ?? []) send({ content: piece });
  // Never comes to an end, for the check that a question can be stopped.
  if (text && asked.messages.findLast(({ role }) => role === "user")!.content.includes("endless")) return;
  calls?.forEach((call, index) => send({ tool_calls: [{ index, id: `call_${asked.messages.length}_${index}`, function: { name: call.name, arguments: JSON.stringify(call.arguments) } }] }));
  send({}, ended ?? (calls ? "tool_calls" : "stop"));
  response.end("data: [DONE]\n\n");
}).listen(8411);
