import Documents from "./documents";

export const dynamic = "force-dynamic";

async function getReadiness(): Promise<boolean> {
  try {
    const response = await fetch(
      `${process.env.API_BASE_URL ?? "http://127.0.0.1:8000"}/api/v1/ready`,
      { cache: "no-store", signal: AbortSignal.timeout(4500) },
    );
    return response.ok && (await response.json()).status === "ready";
  } catch {
    return false;
  }
}

export default async function Home() {
  const ready = await getReadiness();
  return (
    <main>
      <header><span className="mark">D</span><strong>DocuMind AI</strong><span className="version">v0.2.0</span></header>
      <section>
        <p className="eyebrow">DEVELOPMENT WORKSPACE</p>
        <h1>Document intelligence,<br/>grounded in evidence.</h1>
        <p className="description">Prepare documents for evidence-backed search with page-aware extraction, overlapping chunks and background indexing.</p>
        <div className="status" role="status">
          <span className={ready ? "dot online" : "dot"} />
          <div><strong>{ready ? "Backend ready" : "Backend not ready"}</strong><p>{ready ? "PostgreSQL with pgvector and Redis are responding." : "Start the local development stack, then refresh this page."}</p></div>
        </div>
        <Documents />
      </section>
      <footer>DocuMind AI · Engineering preview</footer>
    </main>
  );
}
