const base = process.env.API_BASE_URL ?? "http://127.0.0.1:8000";
type Context = { params: Promise<{ path?: string[] }> };

async function proxy(request: Request, context: Context) {
  const path = (await context.params).path ?? [];
  const method = request.method;
  const validId = /^[0-9a-f-]{36}$/i.test(path[0] ?? "");
  if (!(path.length === 0 && ["GET", "POST"].includes(method)) &&
      !(validId && path.length === 1 && ["GET", "DELETE"].includes(method)) &&
      !(validId && path.length === 2 && path[1] === "turns" && method === "POST")) {
    return Response.json({detail: "Invalid conversation route"}, {status: 404});
  }
  const origin = request.headers.get("origin");
  if (method !== "GET" && origin && !["http://localhost:3000", "http://127.0.0.1:3000"].includes(origin)) {
    return Response.json({detail: "Origin not allowed"}, {status: 403});
  }
  let body: ArrayBuffer | undefined;
  if (method === "POST") {
    const size = Number(request.headers.get("content-length") ?? NaN);
    if (!Number.isFinite(size) || size <= 0) return Response.json({detail: "Content length required"}, {status: 411});
    if (size > 16384) return Response.json({detail: "Request too large"}, {status: 413});
    if (!request.headers.get("content-type")?.startsWith("application/json")) return Response.json({detail: "JSON required"}, {status: 415});
    body = await request.arrayBuffer();
    if (body.byteLength > 16384) return Response.json({detail: "Request too large"}, {status: 413});
  }
  const query = method === "GET" && !path.length ? new URL(request.url).search : "";
  try {
    const result = await fetch(base + "/api/v1/conversations" + (path.length ? "/" + path.join("/") : "") + query, {
      method, body, headers: body ? {"Content-Type":"application/json"} : {}, cache: "no-store", signal: AbortSignal.timeout(75000),
    });
    return new Response(result.status === 204 ? null : result.body, {status: result.status, headers: {"Content-Type":"application/json"}});
  } catch {
    return Response.json({detail: "Conversation service unavailable"}, {status: 503});
  }
}
export const GET = proxy;
export const POST = proxy;
export const DELETE = proxy;
