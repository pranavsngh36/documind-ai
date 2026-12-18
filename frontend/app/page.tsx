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
  return <Workspace ready={await getReadiness()} />;
}
