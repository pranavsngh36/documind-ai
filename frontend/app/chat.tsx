"use client";

import { useState } from "react";

type ReadyDocument = { id: string; name: string; embedding_model: string };
type Citation = { number: number; document_id: string; document_name: string; page: number; start_offset: number; end_offset: number; quote: string };
type Answer = { answer: string; claims: { text: string; citation_numbers: number[] }[]; citations: Citation[]; abstained: boolean; reason: string | null; embedding_model: string; answer_provider: string };

export default function Chat({ documents }: { documents: ReadyDocument[] }) {
  const [selected, setSelected] = useState<string[]>([]);
  const [question, setQuestion] = useState("");
  const [asked, setAsked] = useState("");
  const [result, setResult] = useState<Answer | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [source, setSource] = useState<{ citation: Citation; text: string } | null>(null);
  const [sourceBusy, setSourceBusy] = useState(false);
  const [sourceError, setSourceError] = useState("");
  const actual = documents.filter(d => selected.includes(d.id));
  const mixed = new Set(actual.map(d => d.embedding_model)).size > 1;

  async function ask(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!actual.length || mixed || !question.trim()) return;
    setBusy(true); setError(""); setResult(null); setSource(null); setSourceError("");
    setAsked(question.trim());
    try {
      const response = await fetch("/api/chat", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: question.trim(), document_ids: actual.map(d => d.id), top_k: 5 }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail.replaceAll("_", " ") : "Question could not be processed");
      setResult(data);
    } catch (err) { setError(err instanceof Error ? err.message : "Answer service unavailable"); }
    finally { setBusy(false); }
  }

  async function openSource(citation: Citation) {
    setSource(null); setSourceError(""); setSourceBusy(true);
    try {
      const response = await fetch(`/api/documents/${citation.document_id}/pages/${citation.page}`, { cache: "no-store" });
      if (!response.ok) throw new Error("Source page unavailable");
      const page = await response.json();
      setSource({ citation, text: page.text });
    } catch { setSourceError("The source page is unavailable. The document may have been deleted."); }
    finally { setSourceBusy(false); }
  }

  return <section className="workspace question-workspace" aria-labelledby="question-heading">
    <div className="workspace-heading"><div><h2 id="question-heading">Ask your documents</h2><p>Choose indexed documents to search. Every answer includes verifiable source excerpts.</p></div></div>
    <form onSubmit={ask}>
      <fieldset className="scope"><legend>Search scope</legend>
        {!documents.length && <p className="empty">Upload a document and wait until its status is ready.</p>}
        {documents.map(doc => <label className="scope-option" key={doc.id}>
          <input type="checkbox" checked={selected.includes(doc.id)} disabled={busy || (!selected.includes(doc.id) && actual.length >= 20)}
            onChange={e => setSelected(old => e.target.checked ? [...old, doc.id] : old.filter(id => id !== doc.id))}/>
          <span>{doc.name}<small>{doc.embedding_model}</small></span>
        </label>)}
      </fieldset>
      {mixed && <p className="error" role="alert">Select documents using the same embedding model.</p>}
      <label className="question-label" htmlFor="question">Question</label>
      <textarea id="question" value={question} onChange={e => setQuestion(e.target.value)} maxLength={1200} rows={3}
        placeholder="What does the selected document say about…?" required disabled={busy}/>
      <button type="submit" disabled={busy || !actual.length || mixed || !question.trim()}>{busy ? "Searching evidence…" : "Ask question"}</button>
    </form>
    {error && <p role="alert" className="error">{error}</p>}
    {result && <div className="answer-box" aria-live="polite">
      <p className="asked">{asked}</p>
      <h3>{result.abstained ? "Insufficient evidence" : "Answer"}</h3>
      {result.abstained ? <p>{result.answer}</p> : result.claims.map((claim, i) => <p key={i}>
        {claim.text} {claim.citation_numbers.map(n => <button type="button" className="citation-button" key={n}
          disabled={sourceBusy} onClick={() => { const citation = result.citations.find(c => c.number === n); if (citation) void openSource(citation); }} aria-label={`View source ${n}`}>[{n}]</button>)}
      </p>)}
      <p className="local-note">{result.answer_provider === "extractive" ? "Extractive mode · exact source sentences" : "Model-assisted excerpt selection · verify relevance against the cited page"} · {result.embedding_model}</p>
      {result.citations.length > 0 && <div className="sources"><h3>Sources</h3>{result.citations.map(c => <article key={c.number} className="source-card">
        <button type="button" className="source-link" disabled={sourceBusy} onClick={() => void openSource(c)}>[{c.number}] {c.document_name} · Page {c.page}</button>
        <blockquote>{c.quote}</blockquote>
      </article>)}</div>}
      {sourceBusy && <p role="status">Loading source page…</p>}
      {sourceError && <p className="error" role="alert">{sourceError}</p>}
      {source && <div className="page-preview"><div className="workspace-heading"><h3>{source.citation.document_name} · Page {source.citation.page}</h3><button type="button" className="secondary" onClick={() => setSource(null)}>Close</button></div>
        <p className="page-text">{Array.from(source.text).slice(0, source.citation.start_offset).join("")}<mark>{Array.from(source.text).slice(source.citation.start_offset, source.citation.end_offset).join("")}</mark>{Array.from(source.text).slice(source.citation.end_offset).join("")}</p>
      </div>}
    </div>}
  </section>;
}
