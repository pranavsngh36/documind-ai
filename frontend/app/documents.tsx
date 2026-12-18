"use client";

import Chat from "./chat";
import { useCallback, useEffect, useRef, useState } from "react";

type Document = {
  id: string; name: string; status: "queued" | "processing" | "ready" | "failed";
  page_count: number; chunk_count: number; size_bytes: number;
  embedding_model: string; error_code: string | null; attempts: number;
};

export default function Documents() {
  const [docs, setDocs] = useState<Document[]>([]);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [loaded, setLoaded] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const refresh = useCallback(async () => {
    try {
      const res = await fetch("/api/documents", { cache: "no-store", signal: AbortSignal.timeout(8000) });
      if (!res.ok) throw new Error("Unable to load documents");
      setDocs(await res.json()); setError(""); setLoaded(true);
    } catch { setError("Cannot reach document storage. Start the local stack and try again."); }
  }, []);
  useEffect(() => {
    void refresh();
    const interval = window.setInterval(() => void refresh(), 3000);
    return () => window.clearInterval(interval);
  }, [refresh]);

  async function upload(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const file = fileInput.current?.files?.[0];
    if (!file) return;
    if (file.size > 25 * 1024 * 1024) { setNotice("Choose a file no larger than 25 MB."); return; }
    setBusy(true); setNotice("");
    try {
      const body = new FormData(); body.append("file", file);
      const response = await fetch("/api/documents", { method: "POST", body });
      const result = await response.json();
      if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : "Upload failed");
      setNotice(result.duplicate ? "This document already exists." : "Document queued for processing.");
      if (fileInput.current) fileInput.current.value = "";
      await refresh();
    } catch (err) { setNotice(err instanceof Error ? err.message : "Upload failed"); }
    finally { setBusy(false); }
  }

  async function remove(doc: Document) {
    if (!window.confirm(`Delete ${doc.name} and its indexed content?`)) return;
    try {
      const res = await fetch(`/api/documents/${doc.id}`, { method: "DELETE" });
      if (!res.ok) throw new Error("Delete failed");
      setNotice("Document deleted."); await refresh();
    } catch { setNotice("Unable to delete document."); }
  }

  return <> <div className="workspace">
    <div className="workspace-heading"><div><h2>Documents</h2><p>Upload text-based PDF or UTF-8 TXT files, up to 25 MB.</p></div>
      <span className="count">{docs.length} shown</span></div>
    <form onSubmit={upload} className="upload-form">
      <label htmlFor="document-file">Choose a document</label>
      <input ref={fileInput} id="document-file" type="file" accept=".pdf,.txt" required disabled={busy}/>
      <button type="submit" disabled={busy}>{busy ? "Uploading…" : "Upload document"}</button>
    </form>
    <p className="feedback" role="status">{notice}</p>
    {error && <p className="error" role="alert">{error}</p>}
    {!docs.length && loaded && !error && <p className="empty">No documents yet. Add a PDF or text file to start indexing.</p>}
    <div className="document-list">{docs.map(doc => <article key={doc.id} className="document">
      <div className="document-main"><h3>{doc.name}</h3><p>{Math.ceil(doc.size_bytes / 1024)} KB · {doc.embedding_model}</p>
        {doc.error_code && <p className="error">{doc.error_code.replaceAll("_", " ")}</p>}</div>
      <div><span className={"state " + doc.status}>{doc.status}</span>
        <p>{doc.status === "ready" ? `${doc.page_count} pages · ${doc.chunk_count} chunks` : `Attempts: ${doc.attempts}`}</p></div>
      <button className="secondary" onClick={() => void remove(doc)} aria-label={`Delete ${doc.name}`}>Delete</button>
    </article>)}</div>
    <p className="local-note">Local workspace only. Authentication and public deployment are not available yet.</p>
  </div><Chat documents={docs.filter(doc => doc.status === "ready")}/></>;
}
