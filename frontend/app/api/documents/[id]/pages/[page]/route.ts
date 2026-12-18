import { authHeaders, upstreamHeaders } from "../../../../../../lib/security";
const base = process.env.API_BASE_URL ?? "http://127.0.0.1:8000";

export async function GET(_request: Request, context: { params: Promise<{ id: string; page: string }> }) {
  const { id, page } = await context.params;
  if (!/^[0-9a-f-]{36}$/i.test(id) || !/^\d{1,3}$/.test(page)) {
    return Response.json({ detail: "Invalid source" }, { status: 400 });
  }
  try {
    const upstream = await fetch(`${base}/api/v1/documents/${id}/pages/${page}`, {
      headers: await authHeaders(), cache: "no-store", signal: AbortSignal.timeout(10000),
    });
    return new Response(upstream.body, { status: upstream.status, headers: upstreamHeaders(upstream) });
  } catch {
    return Response.json({ detail: "Source unavailable" }, { status: 503 });
  }
}
