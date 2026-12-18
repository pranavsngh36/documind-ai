import { cookies } from "next/headers";

export const cookieName = "documind_session";
export const backend = process.env.API_BASE_URL ?? "http://127.0.0.1:8000";

export function originAllowed(request: Request): boolean {
  const origin = request.headers.get("origin");
  const allowed = process.env.APP_ORIGIN
    ? [process.env.APP_ORIGIN]
    : ["http://localhost:3000", "http://127.0.0.1:3000"];
  // Browser mutations must come from the configured origin. Non-browser clients
  // without Origin may use bearer authentication directly on the backend.
  if (!origin) return !request.headers.has("cookie");
  return allowed.includes(origin);
}

export async function authHeaders(extra: Record<string, string> = {}) {
  const token = (await cookies()).get(cookieName)?.value;
  return { ...extra, ...(token ? { Authorization: "Bearer " + token } : {}) };
}

export async function boundedBody(request: Request, max: number): Promise<ArrayBuffer> {
  const reader = request.body?.getReader();
  if (!reader) throw new Error("empty body");
  const chunks: Uint8Array[] = [];
  let size = 0;
  try {
    while (true) {
      const item = await reader.read();
      if (item.done) break;
      size += item.value.byteLength;
      if (size > max) { await reader.cancel(); throw new Error("too large"); }
      chunks.push(item.value);
    }
  } finally { reader.releaseLock(); }
  const result = new Uint8Array(size);
  let offset = 0;
  for (const chunk of chunks) { result.set(chunk, offset); offset += chunk.byteLength; }
  return result.buffer;
}

export function upstreamHeaders(upstream: Response) {
  const headers = new Headers({ "Content-Type": "application/json", "Cache-Control": "no-store" });
  for (const key of ["Retry-After", "X-Request-ID"]) {
    const value = upstream.headers.get(key);
    if (value) headers.set(key, value);
  }
  return headers;
}
