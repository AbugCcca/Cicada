<div align="center">

# Cicada · 蝉语

**Understand your course. Find the words. Join the conversation.**

A study companion for Chinese-speaking students learning and working in English.

**English** · [简体中文](README.zh-CN.md)

[The experience](#the-experience) · [Quick start](#quick-start) · [Configuration](#configuration) · [Documentation](#documentation)

</div>

![Cicada workspace with a leaf companion and four tasks: read, practise an expression, explain a concept, and discuss a project](docs/screenshots/companions/01-partner-home.png)

<p align="center"><sub>Actual application screenshots using the built-in demo. The current interface is primarily in Chinese, with English practice content.</sub></p>

## Why I built Cicada

When I first arrived in the United States, I found it difficult to adjust to the language environment. I started Cicada to practise talking about the material I was actually studying, with a character I could choose to practise alongside.

Cicada connects course reading with English expression: upload a PDF, work through bilingual notes, prepare a few useful phrases, then rehearse a project discussion with two AI teammates. It is an early project under active development. Broader language support is a direction I want to explore.

## The experience

### 1. Read with the original in view

Keep the PDF page beside a bilingual knowledge card. Move between key concepts, terminology and practice questions; follow a citation back to its source page. Course questions use material from the selected course.

![PDF reader showing the original sampling lesson beside an English knowledge card, Chinese explanation and page citation](docs/screenshots/companions/02-compact-reader.png)

### 2. Turn an idea into something you can say

Prepare expressions for class, project kickoffs, progress updates, discussions, clarification or wrap-ups. Choose your language level and US/UK English preferences, edit a phrase into your own words, save it, and bring it into a discussion.

![Bilingual expression library with an editable progress update, Chinese explanation, favourite and use-in-meeting actions](docs/screenshots/companions/03-expression-widget.png)

### 3. Rehearse the discussion before the meeting

Describe your project, responsibilities and progress, then configure two teammates with separate roles and discussion styles. Practise answering follow-up questions using your course material. You can ask for a rephrase, pause, resume or revisit the conversation history.

Text practice works without voice setup. Recording, transcription and character voices are optional integrations.

![Project discussion with two companion teammates, an English follow-up question, source citation, agenda and response box](docs/screenshots/companions/05-companion-discussion.png)

### 4. Leave with something to work on

Review knowledge and language feedback separately, revisit corrections, and export the report as Markdown. For a smaller session, “Tell your companion” offers a four-turn concept retelling exercise, capped at five minutes.

![Saved practice report separating knowledge understanding, language expression and project next steps](docs/screenshots/companions/06-preserved-report.png)

<details>
<summary><strong>A companion you choose, on desktop or mobile</strong></summary>

Pick Sprig (青芽), Pebble (小青) or Coral (桃桃). Your choice and reduced-motion preference are saved. Character appearance is independent of a teammate's project role or voice.

<p align="center">
  <img src="docs/screenshots/companions/08-mobile-home.png" width="260" alt="Mobile workspace with companion selection and four learning tasks">
  <img src="docs/screenshots/companions/09-mobile-conversation.png" width="260" alt="Mobile concept retelling with an English follow-up and reply box">
</p>

</details>

## Quick start

**Requirements:** Python 3.11+ (3.12 recommended), Node.js 20.9+, npm and Git. Verified on Apple Silicon macOS and Ubuntu 24.04.

**Shortcut:** with `make` installed, `make setup && make env` does step 1 (it uses [uv](https://docs.astral.sh/uv/) when available), and `make dev` does step 3. Run `make` to list every command.

### 1. Get the project and install dependencies

```bash
git clone https://github.com/AbugCcca/Cicada.git
cd Cicada

# Keep an existing .env if you already have one.
[ -f .env ] || cp .env.example .env
python3 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements.txt
npm --prefix frontend ci
```

<details>
<summary><strong>Ubuntu 24.04 notes</strong></summary>

- Install build tools with `sudo apt install git make python3-venv`.
- Install Node.js 20.9+ with [nvm](https://github.com/nvm-sh/nvm) rather than the older Ubuntu `nodejs` package.
- If a conda environment is active, the commands above still use the project's own `backend/.venv`; you don't need to deactivate conda.
- For local Qwen, install [Ollama for Linux](https://ollama.com/download/linux). It runs as a system service on `127.0.0.1:11434`, so `make qwen` only has to pull the model.

</details>

### 2. Choose how to try it

**Explore without an API key:** edit the root `.env` and set:

```dotenv
CICADA_STORAGE_BACKEND=local
CICADA_AI_MODE=demo
```

Once the app is running, click **试试可选示例** (“Try the optional example”) on the home screen. This loads a sample market research course. Demo mode uses labelled example content; it does not generate AI study notes for your own uploads.

**Use your own material with AI:** the default mode is local storage with real AI. Set these values in the root `.env`:

```dotenv
CICADA_STORAGE_BACKEND=local
CICADA_AI_MODE=real
OPENAI_API_KEY=your_api_key
OPENAI_MODEL=your_model_id
```

Choose a model available to your account that supports the Responses API and strict structured outputs. Supabase is not required. Keep keys on the server, outside version control. Real AI and optional voice services may incur provider charges.

### 3. Start learning

```bash
./scripts/dev.sh
```

Open **[http://127.0.0.1:3000](http://127.0.0.1:3000)**. The launcher runs the web app, API and document worker together; `Ctrl+C` stops them.

For real AI, open **服务配置与测试** (“Service configuration and tests”) and run the text-model test. Then create a course, add your assignment requirements and upload a PDF. Convert PowerPoint slides to PDF first. New accounts start empty, so you choose what to study.

Need help? See the [setup and troubleshooting guide](docs/SETUP.md).

## Configuration

| What you want | What to configure |
| --- | --- |
| Explore the sample course without keys | `CICADA_AI_MODE=demo` |
| Generate notes, expressions and discussions for your courses | Local Qwen3 via Ollama, or a saved compatible API connection; see [model setup](docs/MODELS_WHITEBOARD.md) |
| Record and transcribe a response | `OPENAI_STT_MODEL`, using the OpenAI key |
| Hear character voices | ElevenLabs credentials and manually verified voices in `voices.json` |
| Parse scanned pages | Optional Docling dependencies and `DOCUMENT_PARSER=docling` |
| Use cloud accounts and storage | Optional Supabase setup and `CICADA_STORAGE_BACKEND=supabase` |

Course records and files are stored locally by default, in `data/cicada.sqlite3` and `data/files/`. **Local storage does not select the model:** local Ollama inference stays on the backend computer; a cloud API receives relevant course text and practice content. Optional speech services receive the audio or text needed for their task.

All settings are listed in [`.env.example`](.env.example); voice, OCR, cloud setup and data handling are covered in the [setup guide](docs/SETUP.md).

## Development

The web app uses **Next.js, React, TypeScript and Tailwind CSS**. A **FastAPI** service handles requests, and a separate **Python worker** parses documents. Storage defaults to **SQLite and local files**, with an optional Supabase adapter.

```text
frontend/       Web interface and API client
backend/app/    API, document processing, retrieval, practice and storage
backend/tests/  Backend tests
supabase/       Database migrations and access policies
examples/       Sample course and subject-specific test PDFs
scripts/        Local launcher, packaging and verification tools
docs/           Setup, architecture, API contract and screenshots
```

From the repository root:

```bash
(cd backend && .venv/bin/python -m pytest -q)
npm --prefix frontend run typecheck
npm --prefix frontend run build -- --webpack
```

`make check` runs all of these plus the offline release-packaging tests.

Browser checks and external-service verification are described in the [setup guide](docs/SETUP.md#verification). The API reference is available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) while running locally.

## Project status

Cicada is an early, locally run application. Reading, expression practice, discussions and saved reports have automated demo and simulated-provider coverage. Real OpenAI, ElevenLabs, Docling OCR and Supabase integrations still need end-to-end validation with live credentials; see the dated [verification record (Chinese)](docs/VERIFICATION.md).

The interface currently focuses on Chinese-speaking learners practising English. General chart/formula understanding, full-duplex voice, pronunciation scoring and multi-user collaboration are not implemented. A configured service is shown separately from a successfully tested service; failed real-AI calls surface an error rather than substitute demo answers.

## Documentation

| Guide | Contents |
| --- | --- |
| [Setup — English](docs/SETUP.md) / [中文](docs/SETUP.zh-CN.md) | Configuration, optional integrations, troubleshooting and verification |
| [Architecture](docs/ARCHITECTURE.md) *(中文)* | Storage, retrieval, source validation and meeting state |
| [API contract](docs/API_CONTRACT.md) *(中文)* | Endpoints and data contracts |
| [Verification record](docs/VERIFICATION.md) *(中文)* | Recorded checks, their scope and remaining work |
| [Companion assets](docs/COMPANION_ASSETS.md) *(中文)* | Character assets, generation notes and animation boundaries |

Found a bug or have a learning scenario in mind? [Open an issue](https://github.com/AbugCcca/Cicada/issues). For a bug report, include the steps to reproduce and whether you used demo or real mode; remove keys and private course material.

## Local models, API connections and whiteboards

The service page now accepts a local Qwen3 connection or a compatible API URL, model name and API key. Keys are encrypted server-side and hidden after saving. The independent PDF worker reads the same per-user connection. Discussions and short retelling include a saved whiteboard with text, shapes, arrows, freehand drawing and PNG export. A text model receives labels and diagram structure; interpreting freehand images requires a configured vision-capable model. See [setup and current limits](docs/MODELS_WHITEBOARD.md).
