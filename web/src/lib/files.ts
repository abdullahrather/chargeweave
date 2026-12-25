import "server-only";

/** Whether a request has more in it than anybody needs, or doesn't say how much. Reading it would fill the memory. */
export function isTooLarge(request: Request, most: number): boolean {
  const said = request.headers.get("content-length");
  return !said || !(Number(said) <= most);
}

/** Passes a file of the API on. The browser can't ask the API itself: it doesn't know the session. */
export function passOn(response: Response): Response {
  if (!response.ok) return new Response(null, { status: response.status });
  const headers = new Headers({ "Cache-Control": "private, no-store" });
  for (const name of ["Content-Type", "Content-Disposition"]) {
    const value = response.headers.get(name);
    if (value) headers.set(name, value);
  }
  return new Response(response.body, { headers });
}
