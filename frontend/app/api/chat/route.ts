import { authHeaders, originAllowed, boundedBody, upstreamHeaders } from "../../../lib/security";
const base = process.env.API_BASE_URL ?? "http://127.0.0.1:8000";

export async function POST(request: Request) {
  if (!originAllowed(request)) {
    return Response.json({detail:"Origin not allowed"}, {status:403});
  }
  const size = Number(request.headers.get("content-length") ?? NaN);
  if (!Number.isFinite(size) || size <= 0) return Response.json({ detail: "Content length required" }, { status: 411 });
  if (size > 16384) return Response.json({ detail: "Request too large" }, { status: 413 });
  if (!request.headers.get("content-type")?.startsWith("application/json")) {
    return Response.json({ detail: "JSON required" }, { status: 415 });
  }
  let body: ArrayBuffer;
  try { body = await boundedBody(request, 16384); } catch { return Response.json({detail:"Request too large"}, {status:413}); }
  if (body.byteLength > 16384) return Response.json({ detail: "Request too large" }, { status: 413 });
  try {
    const upstream = await fetch(`${base}/api/v1/chat`, {
      method: "POST", body, headers: await authHeaders({ "Content-Type": "application/json" }),
      cache: "no-store", signal: AbortSignal.timeout(75000),
    });
    return new Response(upstream.body, { status: upstream.status, headers: upstreamHeaders(upstream) });
  } catch {
    return Response.json({ detail: "Answer service unavailable" }, { status: 503 });
  }
}
