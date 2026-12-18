import SignIn from "./sign-in";
import { authHeaders, backend } from "../lib/security";
import Workspace from "./workspace";

export const dynamic = "force-dynamic";

async function getReadiness(): Promise<boolean> {
  try {
    const response = await fetch(
      `${process.env.API_BASE_URL ?? "http://127.0.0.1:8000"}/api/v1/ready`,
      { cache: "no-store", signal: AbortSignal.timeout(4500) },
    );
    return response.ok && (await response.json()).status === "ready";
  } catch { return false; }
}

export default async function Home() {
  const ready = await getReadiness();
  try {
    const session = await fetch(backend + "/api/v1/session", {headers: await authHeaders(),
      cache: "no-store", signal: AbortSignal.timeout(5000)});
    if (session.status === 401 || session.status === 429) return <SignIn/>;
    if (!session.ok) return <main className="sign-in"><div className="notice">Workspace unavailable. Try again shortly.</div></main>;
    const data = await session.json();
    return <Workspace ready={ready} authenticated={data.mode === "token"} />;
  } catch { return <main className="sign-in"><div className="notice">Backend unavailable. Try again shortly.</div></main>; }
}
