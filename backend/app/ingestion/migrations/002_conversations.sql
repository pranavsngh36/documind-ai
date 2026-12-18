CREATE TABLE conversations (
    id uuid PRIMARY KEY,
    title text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX conversations_recent_idx ON conversations(updated_at DESC, id);
CREATE TABLE conversation_turns (
    id uuid PRIMARY KEY,
    conversation_id uuid NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    ordinal integer NOT NULL CHECK (ordinal BETWEEN 1 AND 100),
    question text NOT NULL,
    document_ids uuid[] NOT NULL,
    result jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (conversation_id, ordinal)
);
CREATE TABLE conversation_documents (
    conversation_id uuid NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    document_id uuid NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    PRIMARY KEY (conversation_id, document_id)
);
CREATE INDEX conversation_documents_doc_idx ON conversation_documents(document_id);
-- Answers and questions may contain extracted text. Remove affected conversations
-- entirely rather than leaving orphaned citations or document excerpts in history.
CREATE FUNCTION remove_document_conversations() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    DELETE FROM conversations WHERE id IN (
        SELECT conversation_id FROM conversation_documents WHERE document_id = OLD.id
    );
    RETURN OLD;
END;
$$;
CREATE TRIGGER document_conversation_cleanup BEFORE DELETE ON documents
FOR EACH ROW EXECUTE FUNCTION remove_document_conversations();
