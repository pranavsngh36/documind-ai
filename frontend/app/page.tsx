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
      <header><span className="mark">D</span><strong>DocuMind AI</strong><span className="version">v0.1.0</span></header>
      <section>
        <p className="eyebrow">DEVELOPMENT WORKSPACE</p>
        <h1>Document intelligence,<br/>grounded in evidence.</h1>
        <p className="description">The foundation for a document research platform with traceable citations and measurable retrieval quality.</p>
        <div className="status" role="status">
          <span className={ready ? "dot online" : "dot"} />
          <div><strong>{ready ? "Backend ready" : "Backend not ready"}</strong><p>{ready ? "PostgreSQL with pgvector and Redis are responding." : "Start the local development stack, then refresh this page."}</p></div>
        </div>
        <div className="next"><h2>Next: Document ingestion</h2><p>Upload, extraction, chunking and embeddings will arrive in Phase 2. No document data is processed in this release.</p></div>
      </section>
      <footer>DocuMind AI · Engineering preview</footer>
    </main>
  );
}
