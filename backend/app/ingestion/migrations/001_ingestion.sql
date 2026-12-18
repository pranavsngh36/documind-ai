CREATE TABLE IF NOT EXISTS documents (
    id uuid PRIMARY KEY,
    name text NOT NULL,
    mime text NOT NULL CHECK (mime IN ('application/pdf', 'text/plain')),
    sha256 char(64) NOT NULL UNIQUE,
    content bytea NOT NULL,
    size_bytes integer NOT NULL CHECK (size_bytes > 0),
    status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'processing', 'ready', 'failed')),
    page_count integer NOT NULL DEFAULT 0,
    chunk_count integer NOT NULL DEFAULT 0,
    chunk_size integer NOT NULL CHECK (chunk_size > 0),
    chunk_overlap integer NOT NULL CHECK (chunk_overlap >= 0 AND chunk_overlap < chunk_size),
    embedding_model text NOT NULL,
    attempts integer NOT NULL DEFAULT 0,
    max_attempts integer NOT NULL CHECK (max_attempts > 0),
    error_code text,
    claim_id uuid,
    lease_until timestamptz,
    available_at timestamptz NOT NULL DEFAULT now(),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS documents_jobs_idx ON documents(status, available_at, created_at);
CREATE TABLE IF NOT EXISTS document_pages (
    document_id uuid NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    page integer NOT NULL CHECK (page > 0),
    text_content text NOT NULL,
    PRIMARY KEY (document_id, page)
);
CREATE TABLE IF NOT EXISTS document_chunks (
    document_id uuid NOT NULL,
    ordinal integer NOT NULL CHECK (ordinal >= 0),
    page integer NOT NULL,
    start_offset integer NOT NULL CHECK (start_offset >= 0),
    end_offset integer NOT NULL CHECK (end_offset > start_offset),
    text_content text NOT NULL,
    embedding vector(1536) NOT NULL,
    PRIMARY KEY (document_id, ordinal),
    FOREIGN KEY (document_id, page) REFERENCES document_pages(document_id, page) ON DELETE CASCADE
);
