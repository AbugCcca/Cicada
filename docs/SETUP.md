# Setup and troubleshooting

**English** · [简体中文](SETUP.zh-CN.md) · [Back to README](../README.md)

For installation and a first session, start with the [quick start](../README.md#quick-start). All paths below are relative to the repository root unless stated otherwise. The shell commands target macOS / Linux.

## Storage and AI are separate choices

| Setting | Values | Default |
| --- | --- | --- |
| `CICADA_STORAGE_BACKEND` | `local`: SQLite, private files and local accounts; `supabase`: cloud Auth, PostgreSQL, Storage and Queues | `local` |
| `CICADA_AI_MODE` | `real`: configured model service; `demo`: labelled demonstration content | `real` |

Real AI works with local storage; it does not require Supabase. Without model credentials, you can still create courses, add requirements, upload and locally parse text PDFs, and read saved records. New AI generation requires a configured service.

Demo mode starts with an empty account. Choose **试试可选示例** on the home screen to add the sample course. Personal uploads are parsed, but do not receive the sample course's knowledge cards. In real mode, adding the example sends its PDF through the normal worker and AI generation flow.

The legacy `CICADA_MODE` remains supported: `demo` means local/demo, `local_real` means local/real, and `real` means Supabase/real. Each explicit new setting takes precedence over its legacy equivalent. Switching modes does not delete saved data or relabel past demo results as real-model output.

## Services and local processes

The API and worker read the root `.env`. The launcher forwards the relevant public and proxy settings to Next.js. Restart after changing configuration.

| Local address | Purpose |
| --- | --- |
| `http://127.0.0.1:3000` | Web app |
| `http://127.0.0.1:8000/docs` | Interactive API documentation |
| `http://127.0.0.1:8000/api/health` | Runtime configuration overview |

`./scripts/dev.sh` starts all three processes and checks for occupied ports. To run them separately, use three terminals:

```bash
# Terminal 1: from backend/
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```bash
# Terminal 2: from backend/
.venv/bin/python -m app.worker
```

```bash
# Terminal 3: from frontend/
npm run dev
```

When starting the frontend separately, place any required `NEXT_PUBLIC_*` and proxy settings in `frontend/.env.local`. With the launcher, use the root `.env`. If changing ports, keep `CICADA_WEB_PORT`, `CICADA_API_PORT`, `API_INTERNAL_URL` and `CORS_ORIGINS` consistent.

## Check a configured service

Open **服务配置与测试** in the app. Text generation, speech input, speech output and OCR have separate status and test controls. Reading the status does not make a provider call; running a test does and may incur charges.

- **Missing configuration:** required settings or dependencies are absent.
- **Configured, untested:** the server read the settings, but no successful request has been recorded.
- **Passed / failed:** a test ran, with its time and scope saved. Changing relevant credentials, model or voice invalidates the previous result.
- **Not implemented:** an unavailable capability, such as general chart/formula understanding.

A text test checks strict structured generation. An STT test checks acceptance of short test audio and response structure. A TTS test synthesises an MP3 for one verified voice. An OCR test checks known text on a generated scan. These probes do not establish course-answer quality, transcription accuracy for your voice, every voice's accent, or reliability on complex pages.

## Optional speech

For recorded responses, set `OPENAI_STT_MODEL` alongside `OPENAI_API_KEY`. The flow is **record → stop → review or correct the transcript → send**. Raw microphone audio is not persisted by Cicada. Defaults are 60 seconds and 20 MB, configurable through `MAX_RECORD_SECONDS` and `MAX_AUDIO_MB`.

For character voices:

1. Set `ELEVENLABS_API_KEY` and `ELEVENLABS_MODEL_ID`.
2. Copy `voices.example.json` to `voices.json` and enter voice IDs you can access.
3. Listen to each voice to confirm its accent, then set `verified=true` and `verified_at`.
4. Restart the API and worker, test speech output and try playback in the app.

Unconfigured or unverified voices are unavailable. Browser speech is not substituted for a verified regional voice. Synthesised audio is cached privately by user, text, model, voice and speed; `TTS_CACHE_TTL_SECONDS` defaults to seven days (`604800`), and `0` disables caching. Expiry is checked when cached audio is requested.

## PDF parsing and optional OCR

The default `DOCUMENT_PARSER=pypdf` extracts selectable text, retains the original PDF and renders page previews. PowerPoint files must be converted to PDF before uploading. Default upload limits are 25 MB and 200 pages; see `MAX_UPLOAD_MB` and `MAX_DOCUMENT_PAGES`.

To enable the optional Docling parser:

```bash
backend/.venv/bin/python -m pip install -r backend/requirements-docling.txt
```

Set `DOCUMENT_PARSER=docling` in `.env`, then restart. First use may download models. Run the OCR test and inspect your own scanned pages. Parsing failures and local-extraction fallbacks retain warnings. General semantic understanding of charts and formulas is not implemented.

## Optional Supabase

Only follow this section if you want cloud accounts and storage.

1. Create a Supabase project, enable email/password Auth and create test accounts.
2. Apply [`supabase/migrations/202610030001_cicada.sql`](../supabase/migrations/202610030001_cicada.sql). It defines tables, same-user relationships, RLS, a private bucket, vector support and queue functions.
3. Set `CICADA_STORAGE_BACKEND=supabase`, `SUPABASE_URL`, `SUPABASE_ANON_KEY` and `SUPABASE_SERVICE_ROLE_KEY` in the root `.env`. The worker uses the service role; ordinary HTTP data access uses the verified user's JWT.
4. Set `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_ANON_KEY` for the frontend. Never expose the service-role key through a `NEXT_PUBLIC_*` variable.
5. Verify documents, citations, retrieval, sessions and private storage with two separate users before relying on the cloud setup.

Optional vector retrieval uses `OPENAI_EMBEDDING_MODEL`. The default `OPENAI_EMBEDDING_DIMENSIONS=1536` matches the migration; changing it also requires changes to the vector column, RPC and index. Without embeddings, retrieval uses permission-scoped keyword matching. Live Supabase validation has not yet been recorded.

## Data and deployment

- Local records: `data/cicada.sqlite3`. Uploaded files and page assets: `data/files/`. Back up both together.
- API keys remain in the Python services. Do not commit `.env`, `voices.json` or learning data. The repository's ignore rules exclude them.
- Real AI sends relevant course text and practice content to the configured model endpoint. Speech input sends audio for transcription; speech output sends text for synthesis. Keeping the database local does not make those requests offline.
- Source IDs are validated against accessible course pages. This checks that a source exists and is allowed; you should still compare the generated claim with the actual page.
- Local accounts use a private token stored in the browser and are intended for personal local use. The current meeting lock works within a single API process. Multiple API instances need database-level concurrency control.

Docker Compose configuration is included: create `.env` before running `docker compose up --build`. Container execution and public deployment have not been validated in the recorded checks. Public hosting also needs appropriate HTTPS, proxy, backup and load validation. A production frontend can use `npm run build` followed by `npm run start` from `frontend/`, with API and worker processes managed separately.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| A generation button asks for configuration | Confirm `CICADA_AI_MODE`, `OPENAI_API_KEY` and `OPENAI_MODEL`; restart and run the text-model test. Real mode does not fall back to demo answers. |
| The workspace has no courses | This is expected for new accounts. Create a course or explicitly add the optional example. |
| A PDF stays queued | Ensure the separate worker is running and reads the same `.env` as the API. Check the document's error details before retrying. |
| A scan has little or no extracted text | Try the optional Docling parser and inspect its OCR result. Page previews alone do not imply OCR succeeded. |
| Voice controls are unavailable | Check STT settings or ElevenLabs credentials, model and manually verified voice entries. Text practice remains available. |
| The launcher reports an occupied port | Stop the earlier service or change the port and related proxy/CORS settings together. |
| A request fails after configuration changes | Restart the services and run a new test; old successful checks do not validate new settings. |

## Verification

Run backend tests, type checking and a production build using the commands in the [README](../README.md#development). For browser acceptance, start the web app first. The runner launches an isolated API and worker with temporary storage, using ports 8028 and 9018 rather than personal learning data.

```bash
# Companion flow with explicit demo content
backend/.venv/bin/python scripts/run_ui_acceptance.py --provider demo

# Two-subject integration with a simulated provider
backend/.venv/bin/python scripts/run_ui_acceptance.py --provider simulated --browser browser-generic.mjs

# Missing-configuration errors and retries
backend/.venv/bin/python scripts/run_ui_acceptance.py --provider unconfigured --browser browser-companion-errors.mjs

# Original optional-example flow
backend/.venv/bin/python scripts/run_ui_acceptance.py --provider demo --browser browser-smoke.mjs
```

Chrome is required, or set `CICADA_BROWSER_EXECUTABLE`. Set `CICADA_TEST_WEB` for a different frontend address. Demo and simulated tests check application behaviour, not live-model quality or actual voice performance.

With real services configured and the API and worker running, this command makes paid provider requests for two subjects:

```bash
backend/.venv/bin/python scripts/verify_real_ai.py
```

Results default to `data/verification/real-ai.json`. Set `CICADA_TEST_API` for a different API address or `CICADA_TEST_TOKEN` for a Supabase test user's JWT. Local mode creates a separate test account. Manually review whether citations support claims, questions follow the student's response and feedback is accurate. `--simulated` is only for an explicitly simulated test environment.

The [verification record](VERIFICATION.md) documents historical checks and outstanding live-service work. The [architecture guide](ARCHITECTURE.md), [API contract](API_CONTRACT.md) and [source packaging guide](GITHUB_UPLOAD.md) provide further detail in Chinese.
