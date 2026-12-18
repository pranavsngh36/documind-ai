const base = process.env.API_BASE_URL ?? "http://127.0.0.1:8000";
const maxBody = 25 * 1024 * 1024 + 65536;

function error(status: number, detail: string) {
  return Response.json({ detail }, { status });
}

async function proxy(init?: RequestInit, query = "") {
  try {
    const upstream = await fetch(`${base}/api/v1/documents${query}`, {
      ...init, cache: "no-store", signal: AbortSignal.timeout(15000),
    });
    return new Response(upstream.body, {
      status: upstream.status, headers: { "Content-Type": "application/json" },
    });
  } catch {
    return error(503, "Backend unavailable");
  }
}

export async function GET(request: Request) {
  return proxy(undefined, new URL(request.url).search);
}

export async function POST(request: Request) {
  const origin = request.headers.get("origin");
  if (origin && origin !== new URL(request.url).origin &&
      !["http://localhost:3000", "http://127.0.0.1:3000"].includes(origin)) {
    return error(403, "Origin not allowed");
  }
  const size = Number(request.headers.get("content-length") ?? NaN);
  if (!Number.isFinite(size) || size <= 0) return error(411, "Content length required");
  if (size > maxBody) return error(413, "File exceeds upload limit");
  const type = request.headers.get("content-type") ?? "";
  if (!type.startsWith("multipart/form-data")) return error(415, "Multipart upload required");
  const body = await request.arrayBuffer();
  if (body.byteLength > maxBody) return error(413, "File exceeds upload limit");
  return proxy({ method: "POST", headers: { "Content-Type": type }, body }, new URL(request.url).search);
}
