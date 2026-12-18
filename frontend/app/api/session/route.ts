import { NextResponse } from "next/server";
import { backend, boundedBody, cookieName, originAllowed } from "../../../lib/security";

export async function POST(request: Request) {
  if (!originAllowed(request) || !request.headers.get("origin")) {
    return Response.json({detail: "Origin not allowed"}, {status: 403});
  }
  if (!request.headers.get("content-type")?.startsWith("application/json")) {
    return Response.json({detail: "JSON required"}, {status: 415});
  }
  let token: unknown;
  try { token = JSON.parse(new TextDecoder().decode(await boundedBody(request, 1024))).token; }
  catch { return Response.json({detail: "Invalid credentials"}, {status: 400}); }
  if (typeof token !== "string" || !/^[A-Za-z0-9_-]{43,128}$/.test(token)) {
    return Response.json({detail: "Invalid credentials"}, {status: 400});
  }
  try {
    const upstream = await fetch(backend + "/api/v1/session", {
      headers: {Authorization: "Bearer " + token}, cache: "no-store", signal: AbortSignal.timeout(5000),
    });
    if (!upstream.ok) return Response.json({detail: "Sign-in unavailable or invalid credentials"}, {status: upstream.status});
    if ((await upstream.json()).mode !== "token") return Response.json({detail: "Authentication not enabled"}, {status: 409});
    const response = NextResponse.json({ok: true});
    response.cookies.set(cookieName, token, {httpOnly: true, sameSite: "strict",
      secure: (process.env.APP_ORIGIN ?? "").startsWith("https://"), path: "/", maxAge: 8 * 3600});
    response.headers.set("Cache-Control", "no-store");
    return response;
  } catch { return Response.json({detail: "Sign-in service unavailable"}, {status: 503}); }
}

export async function DELETE(request: Request) {
  if (!originAllowed(request) || !request.headers.get("origin")) {
    return Response.json({detail: "Origin not allowed"}, {status: 403});
  }
  const response = new NextResponse(null, {status: 204});
  response.cookies.set(cookieName, "", {httpOnly: true, sameSite: "strict",
    secure: (process.env.APP_ORIGIN ?? "").startsWith("https://"), path: "/", maxAge: 0});
  response.headers.set("Cache-Control", "no-store");
  return response;
}
