const base = process.env.API_BASE_URL ?? "http://127.0.0.1:8000";

export async function POST(request: Request) {
  const origin = request.headers.get("origin");
  if (origin && !["http://localhost:3000", "http://127.0.0.1:3000"].includes(origin)) {
    return Response.json({ detail: "Origin not allowed" }, { status: 403 });
  }
  const size = Number(request.headers.get("content-length") ?? NaN);
  if (!Number.isFinite(size) || size <= 0) return Response.json({ detail: "Content length required" }, { status: 411 });
  if (size > 16384) return Response.json({ detail: "Request too large" }, { status: 413 });
  if (!request.headers.get("content-type")?.startsWith("application/json")) {
    return Response.json({ detail: "JSON required" }, { status: 415 });
  }
  const body = await request.arrayBuffer();
  if (body.byteLength > 16384) return Response.json({ detail: "Request too large" }, { status: 413 });
  try {
    const upstream = await fetch(`${base}/api/v1/chat`, {
      method: "POST", body, headers: { "Content-Type": "application/json" },
      cache: "no-store", signal: AbortSignal.timeout(75000),
    });
    return new Response(upstream.body, { status: upstream.status, headers: { "Content-Type": "application/json" } });
  } catch {
    return Response.json({ detail: "Answer service unavailable" }, { status: 503 });
  }
}
