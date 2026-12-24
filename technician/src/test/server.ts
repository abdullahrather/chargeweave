type Answer = [number, unknown?] | 'no connection';

/** What the pretended server answers, by path or by "POST /path". */
export const server = { answers: {} as Record<string, Answer>, asked: [] as { method: string; url: URL; body?: unknown }[] };

export function startServer(answers: Record<string, Answer>) {
  server.answers = answers;
  server.asked = [];
  globalThis.fetch = jest.fn(async (request: Request) => {
    const url = new URL(request.url);
    const { method } = request;
    const text = method === 'GET' ? '' : await request.text();
    // Photos are sent as they are.
    const isJson = request.headers.get('Content-Type') !== 'image/jpeg';
    server.asked.push({ method, url, body: method === 'GET' ? undefined : isJson ? JSON.parse(text || 'null') : text });
    const answer = server.answers[method === 'GET' ? url.pathname : `${method} ${url.pathname}`] ?? [500, {}];
    if (answer === 'no connection') throw new TypeError('Network request failed');
    return new Response(answer[0] === 204 ? null : JSON.stringify(answer[1] ?? {}), { status: answer[0], headers: { 'Content-Type': 'application/json' } });
  }) as jest.Mock;
}
