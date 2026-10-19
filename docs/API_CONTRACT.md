# API contract v1

Base: `/api`. JSON unless noted. IDs are opaque strings; source IDs are server-owned page IDs, never invented page labels. Except health and local authentication, requests require `Authorization: Bearer <token>`.

## Modes, authentication and services

Storage/auth and learning AI are independent. `CICADA_STORAGE_BACKEND=local|supabase` selects persistence; `CICADA_AI_MODE=demo|real` selects generation. Defaults are `local` + `real`; Supabase is not required for real AI.

- `GET /health` (public) → `{mode,ai_mode,storage_backend,auth_mode,ai_configured,stt_configured,tts_configured,voices,parser,embedding_configured,limits}`. `mode` is the compatibility label `demo|local_real|real`; use `auth_mode: local|supabase` and `ai_mode` for independent decisions. `limits` contains `upload_mb,document_pages,audio_mb,record_seconds`. Configuration booleans do **not** mean connection verification passed.
- `POST /auth/local` → `{token,user:{id,name},mode,auth_mode:"local"}`. Creates an empty local account, with no automatically seeded courses. `/auth/demo` is a compatibility alias with the same behavior. Both return 403 with Supabase storage; that path uses a Supabase JWT verified by the server.
- `POST /examples/market-research` → `Course`. Explicit, per-user idempotent example import. In demo mode this includes authored sample output; in real mode its PDF is enqueued for real processing. Course codes never select demo behavior.
- `GET /services` → `{text:ServiceStatus,stt:ServiceStatus,tts:ServiceStatus,ocr:ServiceStatus}`. Read-only; never starts provider requests.
- `POST /services/{service}/test` → `ServiceStatus`. User-triggered probe, saved per user and current configuration. Unknown service returns 404. An unsuccessful probe normally returns 200 with `last_test.success:false`; inspect the response rather than treating HTTP success as capability success.

`ServiceStatus {configured:boolean,implemented:boolean,state:"missing_configuration"|"not_tested"|"verified"|"failed",message:string,setup_steps:string[],last_test:null|{at,success,scope,message},details?}`.

OCR `details` contains `{parser,docling_installed,vision_implemented:false,vision_state:"not_implemented"}`. OCR refers to Docling scan-text recognition; general model image/chart/formula understanding is not implemented. No endpoint exposes API keys or accepts browser-side secret storage. Configuration changes invalidate prior verification by fingerprint.

Probe scopes are narrow: text validates a Responses structured output; STT validates test-audio acceptance and response shape; TTS validates one available voice's MP3 response; OCR checks known words on a synthetic scan. None alone verifies a complete learning or live microphone workflow.

## Courses, documents and sources

| Method and path | Input | Response |
|---|---|---|
| `GET /courses` | — | `Course[]` |
| `POST /courses` | `{title,code?,description?,assignment_requirements?}` | `Course` |
| `GET /courses/{id}` | — | `Course` |
| `PATCH /courses/{id}` | `{assignment_requirements}` | `Course` |
| `POST /courses/{id}/lessons` | `{title}` | `Lesson` |
| `GET /courses/{id}/documents` | — | `Document[]` |
| `POST /courses/{id}/documents` | Multipart `file`, optional `lesson_id` | Queued `Document` |
| `POST /documents/{id}/retry` | — | Requeued `Document` |
| `DELETE /documents/{id}` | — | `{deleted:true}` |
| `GET /documents/{id}` | — | `{document,pages,cards,overview:{en,zh},terms,questions,generated_mode}` |
| `GET /documents/{id}/file` | — | Authenticated PDF blob |
| `GET /documents/{id}/pages/{page}/image` | One-based page number | Authenticated PNG |
| `GET /courses/{id}/sources` | — | `Source[]` |
| `POST /courses/{id}/ask` | `{question}` | `{en,zh,source_ids,ai_supplement,generated_mode?}` |

`Course {id,title,code,description,assignment_requirements,lessons:Lesson[],document_count,knowledge_count,example_id?}`; `Lesson {id,title,course_id}`. Assignment text is limited to 20,000 characters. Editing course requirements does not overwrite the snapshot in an existing meeting.

`Document {id,course_id,lesson_id,title,status:"queued"|"processing"|"ready"|"failed",error,page_count,is_demo,ai_status,warnings:string[],created_at,generated_mode?}`. `ai_status` is `pending|ready|needs_configuration`; it is separate from parsing/task status. A PDF can be parsed and readable while generation requires configuration. Failures expose `error`, and retry is explicit. Queued/processing documents reject retry or deletion with 409.

`Source` / `Page {id,course_id,document_id,page,section,text}`. `Card {id,title,en,zh,kind,source_ids:string[],ai_supplement?:boolean}`; `Term {en,zh,meaning,source_ids}`; `Question {en,zh,source_ids}`. Practice questions are generated from course contents, not claims about a professor's future questions.

Persisted source references are checked on document reads as well as model generation. Unknown or out-of-scope references reject the result. Insufficient retrieval evidence returns an explicit insufficient-evidence answer with an empty reference list. Demo output is never applied to an ordinary uploaded file; real provider errors never cause demo fallback.

## Bilingual phrases

- `GET /courses/{id}/phrases` → `Phrase[]`.
- `POST /courses/{id}/phrases/generate` with `{scene,level?,region?,topic?,project_context?,formality?,relationship?}` → `Phrase[]`. Scene is `classroom|kickoff|progress|discussion|clarification|closing`; region `US|UK`; level `A2|B1|B2|C1|C2`; formality `casual|neutral|formal`; relationship `new|familiar|professor`.
- `PATCH /phrases/{id}` accepts a partial `{en,zh,simple,natural,favorite,slots}` → saved `Phrase`.

`Phrase {id,course_id,scene,en,zh,simple,natural,formality,slots:string[],source_ids:string[],favorite:boolean,region,level,generation_mode?:"demo"|"real",...}`. Generation cache identity includes inputs, evidence, AI mode, provider and model; editing and favorites remain persisted.

## Meetings and reports

- `POST /meetings` accepts `{course_id,practice_kind?,goal,responsibility,progress?,task,shared_facts?,assignment_requirements?,region?,level?,roles:Role[],max_turns?,max_minutes?}` → `Meeting`. Exactly two distinct role IDs are required. Omitted/null assignment requirements use the current course value; an explicit string is saved as the meeting snapshot.
- `GET /meetings` → `Meeting[]`; `GET /meetings/{id}` → persisted `Meeting`.
- `POST /meetings/{id}/turns` accepts `{text?,action?:"respond"|"repeat"|"rephrase",hint_used?:boolean,transcript_id?:string}` → `Meeting`.
- `POST /meetings/{id}/pause`, `/resume`, `/end` → `Meeting`. End generates and saves feedback; a failed model response is returned as an error so the user can retry, not as a fixed report.
- `GET /reports` → `Feedback[]`; `GET /reports/{id}` → `Feedback`; `GET /reports/{id}/markdown` → downloadable `text/markdown`.
- `POST /reports/{id}/retry` accepts `{issue_id,text,hint_used?}` → `Feedback` with updated issue attempt and result.

`Role {id,name,responsibility,style,voice_id?,accent?,known_info?,avatar_id?:"leaf"|"gecko"|"star"|null}`. A configured voice must be available and its verified accent must match. With no voice, the server uses `accent:"unavailable"`; text meetings remain available.

`Meeting {id,course_id,practice_kind?,goal,responsibility,progress,task,shared_facts,assignment_requirements,region,level,roles,status,stage,turn_count,reply_count,max_turns,max_minutes,started_at,decisions:string[],turns:Turn[],corrections:Issue[],pending_correction?,generated_mode,feedback?:Feedback,...}`. Status is `active|paused|ended`; stage is `greeting|progress|questions|discussion|closing`. Defaults: 12 normal turns and 15 minutes; allowed ranges: 4–30 turns, 2–45 minutes. Total AI reply budget is `max_turns × 3`, including clarification and language guidance; paused time is excluded from duration.

`Turn {id,speaker,role_id?,en,zh,kind,source_ids,created_at,hint_used?,transcript_confirmed?,transcript_id?,generated_mode?}`. Ordinary replies advance roles; clarification and important correction keep the pending role/question. Exact repeat reuses the previous utterance and its generation provenance; real-mode rephrasing calls the model. English responses are expected; mainly Chinese answers receive language guidance without premature professional assessment.

`Feedback {id,meeting_id,course_id,task,completion,clear_points:string[],knowledge_issues:Issue[],language_issues:Issue[],next_steps:string[],generated_mode,meeting_mode,created_at}`.

`Issue {id,original,suggestion,explanation,source_ids,important,hint_used?,retry_success?:boolean|null,retry_text?,retry_explanation?,retry_mode?,generated_mode?,live_correction_id?}`. Real knowledge issues require nonempty valid course references; all real issue originals must be nonempty quotes from confirmed student responses. Reports preserve matching in-meeting retry history. A knowledge retry whose source was deleted is rejected instead of assessed without evidence. One successful attempt is not a mastery claim.

`practice_kind` is `discussion|retell`, defaulting to `discussion` for new and pre-existing meetings. Retelling uses the same retrieval/controller/report endpoints with concept-specific prompts; it is not a separate complete exam. Visual role IDs are independent of responsibilities/styles/accent and never select a voice. Older roles with no `avatar_id` use a frontend visual fallback without rewriting saved roles. Profile defaults are `companion_id:null` and `reduce_motion:false`; adding these optional JSON fields requires no records table migration and preserves existing data.

Shared facts and assignment snapshots are authoritative. Current next-step capture is conservative (`I will …` student statements); model replies and reports cannot add decisions not present in shared state. This is not yet a complete project-decision editing workflow.

## Speech and profile

- `POST /speech/transcribe`: multipart `audio`, `meeting_id` → saved transcript including `{id,text,needs_confirmation:true}`. Original microphone audio is not persisted.
- `PATCH /transcripts/{id}` with `{text,confirmed:true}` → confirmed transcript. Meeting submission checks transcript ownership, meeting, confirmation and exact text agreement.
- `POST /speech/synthesize` with `{text,voice_id,speed?:0.7..1.2,course_id?}` → MP3 blob; missing configuration or unverified voice returns an error. Synthesis caches are scoped by user, text, voice, model and speed.
- `GET /profile` → `{name,native_language,target_language,region,level,companion_id,reduce_motion,stats:{courses,phrases,meetings},logs:object[]}`; `PATCH /profile` accepts `{region?,level?,companion_id?:"leaf"|"gecko"|"star"|null,reduce_motion?:boolean}`. Logs include sanitized course call information and service-test results, not keys or microphone recordings.

## Errors and validation status

Error shape: `{detail:string}`. Typical statuses: 401 missing/expired auth, 404 inaccessible resources, 409 invalid current state, 413 size limit, 422 invalid input, 502 invalid model output, and 503 missing service, timeout or upstream request failure. Provider failures expose classified, sanitized messages. Model-generated results must pass schema and source validation before persistence.

Contract tests and simulated providers validate implementation boundaries. Real OpenAI, STT, ElevenLabs, Docling OCR and Supabase have not been configured and actually verified in this environment; no genuine service/effectiveness pass is implied. See [VERIFICATION.md](VERIFICATION.md) for executed checks.

## Model connections and meeting whiteboards (2026-10-18)

`GET /model-connection` returns a redacted summary: provider (`ollama|chat_completions|responses`), base_url, model, api_key_configured, supports_vision, json_mode, saved and source. It never returns a key or ciphertext. `PUT` accepts the corresponding configuration and optional api_key; an omitted key only preserves an existing credential for the exact same normalized address and protocol. `DELETE` removes the personal connection and restores server defaults. Changes apply to subsequent requests and Worker jobs. Keys are encrypted server-side. Personal connections activate real mode without altering another user's mode. `POST /local-models/check` checks the server's local Ollama installation; it does not download models or perform inference.

`GET /meetings/{id}/whiteboard` returns the saved scene or revision 0. `PUT` accepts `{revision,nodes,snapshot_png?}`. Max 80 nodes, max 600 points/stroke, fixed 1000×650 coordinate space, max 1,000,000 characters for a PNG data URL. Validated PNG is private, with maximum dimensions 1600×1200. A stale revision returns 409. Whiteboard IDs use a separate deterministic UUID namespace from meeting/profile IDs.

`POST /meetings/{id}/turns` optionally accepts `whiteboard_revision` and `whiteboard_use_image`. The submitted version must match, and its scene becomes a snapshot on the student turn. Text-only models receive up to 40 labelled nodes with bounded text, geometry and a stroke count. Sending only unlabelled freehand to a text model returns 422. A vision request additionally requires a declared image-capable connection and a saved PNG. Student boards are never valid course citation IDs. The role response, sources, pause state, turn/time limits and report endpoints remain the same.

Reports verify candidate knowledge corrections against course evidence; a correct numerical example is not an error simply because its values differ from a textbook example. Classification and generation still depend on model quality and do not establish mastery. Cloud vision, paid API services and Supabase deployment require separate live verification.
