type Answer = [number, unknown?] | 'no connection';

/** What the pretended server answers, by path or by "POST /path". */
export const server = { answers: {} as Record<string, Answer>, asked: [] as { method: string; url: URL; body?: unknown }[] };

export function startServer(answers: Record<string, Answer>) {
  server.answers = answers;
  server.asked = [];
  globalThis.fetch = jest.fn(async (request: Request) => {
    const url = new URL(request.url);
    const { method } = request;
    server.asked.push({ method, url, body: method === 'POST' ? JSON.parse((await request.text()) || 'null') : undefined });
    const answer = server.answers[method === 'GET' ? url.pathname : `${method} ${url.pathname}`] ?? [500, {}];
    if (answer === 'no connection') throw new TypeError('Network request failed');
    return new Response(answer[0] === 204 ? null : JSON.stringify(answer[1] ?? {}), { status: answer[0], headers: { 'Content-Type': 'application/json' } });
  }) as jest.Mock;
}
