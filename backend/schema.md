# Backend persistence contract

The real adapter uses `cicada_records` and `cicada_chunks`, not per-domain tables.

- `cicada_records`: `id text` UUID canonical, `user_id uuid`, `kind text`, `payload jsonb`, `created_at timestamptz`.
- Kinds: course, lesson, document, page, content, phrase, meeting, transcript, report, profile, log.
- Parent IDs are in payload. Database trigger must enforce parent existence + same owner: lesson/document/phrase/meeting -> course; page/content -> document; transcript/report -> meeting. Profile unique by owner (id=user_id). Records RLS user_id=auth.uid().
- `cicada_chunks`: `id text` matches page source id, `user_id uuid`, `course_id text`, `document_id text`, `page int`, `section text`, `content text`, `embedding vector(1536)`. Owner/FK checks + same-user RLS.
- RPC `match_cicada_chunks(query_embedding vector(1536), p_course_id text, match_count int)` security invoker, `auth.uid()` scoped.
- Queue `cicada_documents`, RPC authenticated `enqueue_cicada_document(p_document_id text)` verifies document kind and owner, message payload `{user_id,document_id}`. RPC `read_cicada_document(p_visibility_seconds int)` service-role-only returns pgmq rows msg_id/read_ct/message. `archive_cicada_document(p_message_id bigint)` service-role-only.
- Private bucket `cicada-private`, object path `{user_id}/{document_id}.pdf`. Same owner storage policies.

SQLite locally persists equivalent records, sessions, document jobs. Every service read uses the authenticated user id; worker owner comes from stored queue job. Retry deletes and recreates source rows with stable UUID source IDs derived from document UUID and page number. Deleting a document removes its pages/content/generated phrases/chunks, and removes affected references from saved meeting/report fields.
