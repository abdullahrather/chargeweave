type Json = typeof JSON & { rawJSON(text: string): unknown };
type Context = { source?: string };

/** JSON with one value per line, or the text itself if it is something else. Numbers stay as they were written. */
export function pretty(text: string): string {
  const asWritten = (_: string, value: unknown, context?: Context) =>
    typeof value === "number" && context?.source ? (JSON as Json).rawJSON(context.source) : value;
  try {
    return JSON.stringify(JSON.parse(text, asWritten), null, 2);
  } catch {
    return text;
  }
}
