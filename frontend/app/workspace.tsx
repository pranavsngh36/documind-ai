"use client";

import { useCallback, useEffect, useRef, useState } from "react";

type ChunkStrategy = "fixed" | "sentence" | "semantic";
type RetrievalMode = "vector" | "keyword" | "hybrid";
type Reranker = "none" | "lexical";
type Doc = { id: string; name: string; status: "queued" | "processing" | "ready" | "failed"; page_count: number; chunk_count: number; size_bytes: number; embedding_model: string; chunk_strategy: ChunkStrategy; error_code: string | null };
type Citation = { number: number; document_id: string; document_name: string; page: number; start_offset: number; end_offset: number; quote: string };
type Answer = { answer: string; claims: { text: string; citation_numbers: number[] }[]; citations: Citation[]; abstained: boolean; embedding_model: string; answer_provider: string; retrieval_mode: RetrievalMode; reranker: Reranker };
type Turn = { id: string; question: string; document_ids: string[]; result: Answer; created_at: string };
type Summary = { id: string; title: string; updated_at: string };
type Conversation = Summary & { turns: Turn[] };
type Preview = { citation: Citation; text: string };

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch("/api/" + path, { cache: "no-store", ...init });
  if (response.status === 401) { window.location.replace("/"); throw new Error("Sign-in required"); }
  if (response.status === 204) return undefined as T;
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail.replaceAll("_", " ") : "Request could not be processed");
  return data as T;
}
async function listAll<T>(path: string): Promise<T[]> {
  const all: T[] = [];
  for (let offset = 0; ; offset += 100) {
    const batch = await api<T[]>(path + "?limit=100&offset=" + offset);
    all.push(...batch);
    if (batch.length < 100) return [...new Map(all.map((item) => [(item as {id: string}).id, item])).values()];
  }
}
const message = (error: unknown) => error instanceof Error ? error.message : "Something went wrong";
const date = (value: string) => new Date(value).toLocaleDateString(undefined, {month: "short", day: "numeric"});

export default function Workspace({ready, authenticated}: {ready: boolean; authenticated: boolean}) {
  const [docs, setDocs] = useState<Doc[]>([]);
  const [history, setHistory] = useState<Summary[]>([]);
  const [conversation, setConversation] = useState<Conversation | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [chunkStrategy, setChunkStrategy] = useState<ChunkStrategy | "">("");
  const [retrievalMode, setRetrievalMode] = useState<RetrievalMode>("vector");
  const [reranker, setReranker] = useState<Reranker>("none");
  const [question, setQuestion] = useState("");
  const [filter, setFilter] = useState("");
  const [status, setStatus] = useState("all");
  const [busy, setBusy] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [storageError, setStorageError] = useState("");
  const [preview, setPreview] = useState<Preview | null>(null);
  const [sourceStatus, setSourceStatus] = useState("");
  const [sourceOpen, setSourceOpen] = useState(false);
  const [mobileNav, setMobileNav] = useState(false);
  const file = useRef<HTMLInputElement>(null);
  const sourceRequest = useRef(0);
  const documentRequest = useRef(0);
  const historyRequest = useRef(0);
  const mark = useRef<HTMLElement>(null);
  const sourcePanel = useRef<HTMLElement>(null);
  const actual = docs.filter(d => d.status === "ready" && selected.includes(d.id));
  const mixed = new Set(actual.map(d => d.embedding_model)).size > 1;
  const filtered = docs.filter(d => d.name.toLowerCase().includes(filter.toLowerCase()) && (status === "all" || d.status === status));
  const refreshDocs = useCallback(async () => {
    const seq = ++documentRequest.current;
    try {
      const items = await listAll<Doc>("documents");
      if (seq === documentRequest.current) { setDocs(items); setStorageError(""); }
    } catch (e) { if (seq === documentRequest.current) setStorageError(message(e)); }
  }, []);
  const refreshHistory = useCallback(async () => {
    const seq = ++historyRequest.current;
    try { const items = await listAll<Summary>("conversations"); if (seq === historyRequest.current) setHistory(items); }
    catch (e) { if (seq === historyRequest.current) setError(message(e)); }
  }, []);
  useEffect(() => {
    void refreshDocs(); void refreshHistory();
    const timer = window.setInterval(() => void refreshDocs(), 3000);
    return () => window.clearInterval(timer);
  }, [refreshDocs, refreshHistory]);
  useEffect(() => { if (preview) mark.current?.scrollIntoView({block: "nearest"}); }, [preview]);

  function closeSource() { ++sourceRequest.current; setPreview(null); setSourceStatus(""); setSourceOpen(false); }
  function newChat() { setConversation(null); setQuestion(""); setError(""); closeSource(); setMobileNav(false); }
  async function openChat(id: string) {
    setLoading(true); setError(""); closeSource();
    try {
      const data = await api<Conversation>("conversations/" + id);
      setConversation(data); setSelected(data.turns.at(-1)?.document_ids ?? []); setRetrievalMode(data.turns.at(-1)?.result.retrieval_mode ?? "vector"); setReranker(data.turns.at(-1)?.result.reranker ?? "none"); setQuestion(""); setMobileNav(false);
    } catch (e) { setError(message(e)); await refreshHistory(); }
    finally { setLoading(false); }
  }
  async function deleteChat(id: string) {
    if (!window.confirm("Permanently delete this conversation?")) return;
    setLoading(true); setError("");
    try { await api("conversations/" + id, {method: "DELETE"}); if (conversation?.id === id) newChat(); await refreshHistory(); setNotice("Conversation deleted."); }
    catch (e) { setError(message(e)); } finally { setLoading(false); }
  }
  async function upload(files: FileList | null) {
    if (!files?.length || uploading) return;
    setUploading(true); setNotice(""); setError("");
    const outcomes: string[] = [];
    for (const item of Array.from(files)) {
      if (item.size > 25 * 1024 * 1024 || !/\.(pdf|txt)$/i.test(item.name)) { outcomes.push(item.name + ": choose a PDF or TXT under 25 MiB."); continue; }
      const body = new FormData(); body.append("file", item);
      try {
        const data = await api<{document: Doc; duplicate: boolean}>("documents" + (chunkStrategy ? "?chunk_strategy=" + chunkStrategy : ""), {method: "POST", body});
        outcomes.push(item.name + (data.duplicate ? ": already indexed or queued." : ": queued."));
      } catch (e) { outcomes.push(item.name + ": " + message(e)); }
    }
    setNotice(outcomes.join(" ")); if (file.current) file.current.value = "";
    await refreshDocs(); setUploading(false);
  }
  async function removeDoc(doc: Doc) {
    if (!window.confirm(`Delete ${doc.name}, its indexed content, and every saved conversation that used it?`)) return;
    setLoading(true); setError("");
    try {
      await api("documents/" + doc.id, {method: "DELETE"});
      setSelected(old => old.filter(id => id !== doc.id));
      if (conversation?.turns.some(t => t.document_ids.includes(doc.id))) newChat();
      closeSource(); await refreshDocs(); await refreshHistory(); setNotice("Document and related conversations deleted.");
    } catch (e) { setError(message(e)); } finally { setLoading(false); }
  }
  async function ask(event: React.FormEvent) {
    event.preventDefault();
    if (busy || loading || mixed || !actual.length || !question.trim()) return;
    setBusy(true); setError("");
    try {
      const data = await api<Conversation>(conversation ? "conversations/" + conversation.id + "/turns" : "conversations", {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({question: question.trim(), document_ids: actual.map(d => d.id), top_k: 5, retrieval_mode: retrievalMode, reranker}),
      });
      setConversation(data); setQuestion(""); await refreshHistory();
    } catch (e) { setError(message(e)); } finally { setBusy(false); }
  }
  async function view(citation: Citation) {
    const seq = ++sourceRequest.current;
    setSourceOpen(true); setPreview(null); setSourceStatus("Loading extracted page…");
    sourcePanel.current?.focus();
    try {
      const data = await api<{text: string}>("documents/" + citation.document_id + "/pages/" + citation.page);
      if (seq !== sourceRequest.current) return;
      if (Array.from(data.text).slice(citation.start_offset, citation.end_offset).join("") !== citation.quote) throw new Error("Source no longer matches this citation.");
      setPreview({citation, text: data.text}); setSourceStatus("");
    } catch (e) { if (seq === sourceRequest.current) setSourceStatus(message(e)); }
  }
  const locked = busy || loading;
  return <main className="app">
    <header className="topbar">
      <button className="mobile-toggle secondary" onClick={() => setMobileNav(!mobileNav)} aria-expanded={mobileNav} aria-controls="library">Library</button>
      <div className="brand"><span className="brand-mark" aria-hidden="true">D<span>·</span></span><div><strong>DocuMind</strong><small>RESEARCH WORKSPACE</small></div></div>
      <div className="top-meta"><span className={"connection " + (ready ? "online" : "")}><i/>{ready ? "Backend ready" : "Backend unavailable"}</span><span className="version">v1.0</span>{authenticated && <button className="secondary small" onClick={async () => { const res = await fetch("/api/session", {method:"DELETE"}); if (res.ok) window.location.replace("/"); else setError("Sign-out failed"); }}>Sign out</button>}</div>
    </header>
    <div className="workspace-grid">
      <aside id="library" className={"library " + (mobileNav ? "mobile-open" : "")} aria-label="Document library and history">
        <div className="sidebar-section">
          <div className="section-heading"><h2>Documents</h2><span>{docs.length}</span></div>
          <div className="upload-zone" onDragOver={e => e.preventDefault()} onDrop={e => {e.preventDefault(); if (!locked) void upload(e.dataTransfer.files);}}>
            <input ref={file} type="file" accept=".pdf,.txt" multiple id="files" className="visually-hidden" onChange={e => void upload(e.target.files)} disabled={uploading || locked}/>
            <button className="upload-button" onClick={() => file.current?.click()} disabled={uploading || locked}>{uploading ? "Uploading…" : "+ Upload documents"}</button>
            <small>PDF or TXT · up to 25 MiB each</small>
            <label className="tiny" htmlFor="chunk-strategy">Chunking for new uploads</label><select id="chunk-strategy" value={chunkStrategy} disabled={uploading || locked} onChange={e => setChunkStrategy(e.target.value as ChunkStrategy | "")}><option value="">Server default</option><option value="fixed">Fixed size</option><option value="sentence">Sentence-aware</option><option value="semantic">Embedding boundaries</option></select>
          </div>
          <label className="visually-hidden" htmlFor="filter">Search documents</label><input id="filter" className="search" placeholder="Search documents…" value={filter} onChange={e => setFilter(e.target.value)}/>
          <label className="visually-hidden" htmlFor="status-filter">Filter by status</label><select id="status-filter" value={status} onChange={e => setStatus(e.target.value)}><option value="all">All statuses</option><option value="ready">Ready</option><option value="queued">Queued</option><option value="processing">Processing</option><option value="failed">Failed</option></select>
          {storageError && <p role="alert" className="error">{storageError}</p>}
          <p className="muted tiny">Select sources to search.</p>
          <div className="doc-list">{filtered.map(doc => <div className={"doc " + (selected.includes(doc.id) ? "selected" : "")} key={doc.id}>
            <input type="checkbox" aria-label={"Select " + doc.name} checked={selected.includes(doc.id) && doc.status === "ready"} disabled={locked || doc.status !== "ready" || (!selected.includes(doc.id) && actual.length >= 20)} onChange={e => setSelected(old => e.target.checked ? [...old, doc.id] : old.filter(id => id !== doc.id))}/>
            <div className="doc-info"><strong title={doc.name}>{doc.name}</strong><small><span className={"state " + doc.status}>{doc.status}</span> · {doc.status === "ready" ? doc.page_count + " pages" : Math.ceil(doc.size_bytes / 1024) + " KB"} · {doc.chunk_strategy ?? "fixed"}</small>{doc.error_code && <small className="error">{doc.error_code.replaceAll("_", " ")}</small>}</div>
            <button className="icon-button" aria-label={"Delete " + doc.name} disabled={locked || uploading} onClick={() => void removeDoc(doc)}>×</button>
          </div>)}</div>
          {!filtered.length && <p className="muted tiny">{docs.length ? "No matching documents." : "Your library is empty."}</p>}
        </div>
        <div className="sidebar-section history">
          <div className="section-heading"><h2>Conversations</h2><button className="secondary small" disabled={locked} onClick={newChat}>+ New</button></div>
          {!history.length && <p className="muted tiny">Saved research appears here after your first answer.</p>}
          {history.map(item => <div key={item.id} className={"history-row " + (conversation?.id === item.id ? "active" : "")}>
            <button className="history-link" aria-label={"Open conversation " + item.title} disabled={locked} onClick={() => void openChat(item.id)} aria-current={conversation?.id === item.id ? "true" : undefined}><span>{item.title}</span><small>{date(item.updated_at)}</small></button>
            <button className="icon-button" aria-label={"Delete conversation " + item.title} disabled={locked} onClick={() => void deleteChat(item.id)}>×</button>
          </div>)}
        </div>
        <div className="sidebar-footer">Local workspace · no authentication</div>
      </aside>
      <section className="research" aria-label="Research conversation">
        <div className="research-head"><div><span className="muted tiny">Research</span><h1>{conversation?.title ?? "New conversation"}</h1></div><button className="secondary" disabled={locked} onClick={newChat}>New chat</button></div>
        <div className="transcript">
          {notice && <p className="notice" role="status">{notice}</p>}
          {error && <p className="error notice" role="alert">{error}</p>}
          {!conversation && <div className="welcome"><div className="welcome-mark" aria-hidden="true">D·</div><h2>Find answers in your documents.</h2><p>Upload a file, select indexed sources, and ask a question. Follow the citations to read the original evidence.</p><div className="steps"><span><b>1</b> Add documents</span><span><b>2</b> Select sources</span><span><b>3</b> Ask & verify</span></div></div>}
          {conversation?.turns.map(turn => <article className="turn" key={turn.id}>
            <div className="user-question"><small>You · {date(turn.created_at)}</small><p>{turn.question}</p></div>
            <div className="answer"><div className="answer-heading"><span className="mini-mark" aria-hidden="true">D</span><strong>DocuMind</strong><span className={turn.result.abstained ? "answer-state abstained" : "answer-state"}>{turn.result.abstained ? "Insufficient evidence" : "Cited answer"}</span></div>
              {turn.result.abstained ? <p>{turn.result.answer}</p> : turn.result.claims.map((claim, i) => <p key={i}>{claim.text} {claim.citation_numbers.map(n => <button key={n} className="citation" aria-label={"View source " + n} onClick={() => {const c = turn.result.citations.find(c => c.number === n); if (c) void view(c);}}>{n}</button>)}</p>)}
              {turn.result.citations.length > 0 && <div className="evidence-list">{turn.result.citations.map(c => <button className="evidence" key={c.number} onClick={() => void view(c)}><span className="evidence-title"><b>{c.number}</b> {c.document_name} · Page {c.page}</span><span>{c.quote}</span></button>)}</div>}
              <small className="muted">{turn.result.answer_provider === "extractive" ? "Exact excerpts" : "Model-selected excerpts"} · {turn.result.embedding_model} · {turn.document_ids.length} selected source(s) · {turn.result.retrieval_mode ?? "vector"}{turn.result.reranker === "lexical" ? " + lexical rerank" : ""}</small>
            </div>
          </article>)}
          {busy && <p className="notice" role="status">Searching selected documents and validating evidence…</p>}
        </div>
        <form className="composer" onSubmit={ask}>
          <div className="scope-line"><strong>{actual.length} source{actual.length !== 1 ? "s" : ""} selected</strong><button type="button" className="text-button mobile-toggle" onClick={() => setMobileNav(true)}>Choose sources</button><button type="button" className="text-button" disabled={locked || !selected.length} onClick={() => setSelected([])}>Clear</button></div>
          {actual.length > 0 && <div className="scope-chips">{actual.map(d => <span key={d.id}>{d.name}</span>)}</div>}
          <div className="retrieval-options"><label>Retrieval<select aria-label="Retrieval mode" value={retrievalMode} disabled={locked} onChange={e => setRetrievalMode(e.target.value as RetrievalMode)}><option value="vector">Vector (baseline)</option><option value="keyword">Keyword</option><option value="hybrid">Hybrid (RRF)</option></select></label><label>Reranker<select aria-label="Reranker" value={reranker} disabled={locked} onChange={e => setReranker(e.target.value as Reranker)}><option value="none">None</option><option value="lexical">Lexical relevance</option></select></label></div>
          {mixed && <p className="error">Choose sources with the same embedding model.</p>}
          <label htmlFor="question" className="visually-hidden">Question</label><textarea id="question" placeholder="Ask a question about your selected documents…" rows={2} maxLength={1200} value={question} onChange={e => setQuestion(e.target.value)} disabled={locked}/>
          <div className="composer-bottom"><small className="muted">Questions are independent. History is saved locally.</small><button type="submit" className="primary" disabled={locked || mixed || !actual.length || !question.trim() || (conversation?.turns.length ?? 0) >= 100}>{busy ? "Searching…" : "Ask question ↑"}</button></div>
          {(conversation?.turns.length ?? 0) >= 100 && <p className="error">Conversation limit reached. Start a new chat.</p>}
        </form>
      </section>
      <aside ref={sourcePanel} tabIndex={-1} aria-label="Citation viewer" className={"viewer " + (sourceOpen ? "source-open" : "")}>
        <div className="section-heading"><h2>Source viewer</h2>{sourceOpen && <button className="secondary small" onClick={closeSource}>Close</button>}</div>
        {sourceStatus && <p role="status" className="notice">{sourceStatus}</p>}
        {preview ? <div className="preview"><div className="page-header"><span className="page-icon">TXT</span><div><strong>{preview.citation.document_name}</strong><small>Physical page {preview.citation.page} · extracted text</small></div></div><blockquote>{preview.citation.quote}</blockquote>
          <div className="page-text" tabIndex={0} aria-label="Extracted source page">{Array.from(preview.text).slice(0, preview.citation.start_offset).join("")}<mark ref={mark}>{Array.from(preview.text).slice(preview.citation.start_offset, preview.citation.end_offset).join("")}</mark>{Array.from(preview.text).slice(preview.citation.end_offset).join("")}</div>
        </div> : !sourceStatus && <div className="viewer-empty"><span aria-hidden="true">§</span><h3>Inspect the evidence</h3><p>Select a numbered citation to view its source page and highlighted excerpt.</p></div>}
      </aside>
    </div>
  </main>;
}
