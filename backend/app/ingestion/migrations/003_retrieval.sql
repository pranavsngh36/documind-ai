ALTER TABLE documents ADD COLUMN chunk_strategy text NOT NULL DEFAULT 'fixed'
  CHECK (chunk_strategy IN ('fixed', 'sentence', 'semantic'));
ALTER TABLE documents ADD COLUMN semantic_threshold double precision NOT NULL DEFAULT 0.35
  CHECK (semantic_threshold BETWEEN 0 AND 1);
CREATE INDEX document_chunks_english_fts_idx
  ON document_chunks USING gin (to_tsvector('english'::regconfig, text_content));
