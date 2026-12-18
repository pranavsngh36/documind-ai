-- Existing local data belongs only to the explicitly designated legacy workspace.
ALTER TABLE documents ADD COLUMN workspace_id uuid NOT NULL DEFAULT '00000000-0000-0000-0000-000000000001';
ALTER TABLE conversations ADD COLUMN workspace_id uuid NOT NULL DEFAULT '00000000-0000-0000-0000-000000000001';
ALTER TABLE documents ALTER COLUMN workspace_id DROP DEFAULT;
ALTER TABLE conversations ALTER COLUMN workspace_id DROP DEFAULT;
ALTER TABLE documents DROP CONSTRAINT documents_sha256_key;
ALTER TABLE documents ADD CONSTRAINT documents_workspace_sha256_key UNIQUE(workspace_id, sha256);
CREATE INDEX documents_workspace_recent_idx ON documents(workspace_id, created_at DESC, id);
CREATE INDEX conversations_workspace_recent_idx ON conversations(workspace_id, updated_at DESC, id);
