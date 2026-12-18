const base = process.env.API_BASE_URL ?? "http://127.0.0.1:8000";

export async function DELETE(request: Request, context: { params: Promise<{ id: string }> }) {
  const origin = request.headers.get("origin");
  if (origin && origin !== new URL(request.url).origin &&
      !["http://localhost:3000", "http://127.0.0.1:3000"].includes(origin)) {
    return Response.json({ detail: "Origin not allowed" }, { status: 403 });
  }
  const { id } = await context.params;
  if (!/^[0-9a-f-]{36}$/i.test(id)) return Response.json({ detail: "Invalid ID" }, { status: 400 });
  try {
    const upstream = await fetch(`${base}/api/v1/documents/${id}`, {
      method: "DELETE", signal: AbortSignal.timeout(10000),
    });
    return new Response(upstream.status === 204 ? null : upstream.body, { status: upstream.status });
  } catch {
    return Response.json({ detail: "Backend unavailable" }, { status: 503 });
  }
}
