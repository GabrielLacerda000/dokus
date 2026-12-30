# Dokus

A stateful document-intelligence app built with Python, FastAPI, LangGraph and Nuxt. A user uploads a PDF (selectable text) or a TXT file. A workflow classifies it, extracts structured data with an LLM, validates that data with deterministic code, and pauses for a human Review when validation cannot be resolved.

> **Status:** a demonstration project. The REST API and the web front end are both working; the screens are in Brazilian Portuguese.

## Contents

1. [Overview](#overview)
2. [Features](#features)
3. [Architecture](#architecture)
4. [Workflow diagram](#workflow-diagram)
5. [Technology stack](#technology-stack)
6. [Installation](#installation)
7. [Environment variables](#environment-variables)
8. [API documentation](#api-documentation)
9. [Testing and evaluation](#testing-and-evaluation)
10. [Architecture decisions](#architecture-decisions)
11. [Limitations](#limitations)
12. [Future improvements](#future-improvements)
13. [Technical questions this project can answer](#technical-questions-this-project-can-answer)

Domain terms (Document, Execution, Extraction, Evidence, Issue, Review, Decision, Correction) are defined in [GLOSSARY.md](GLOSSARY.md). The original specification is [docs/prd.md](docs/prd.md).

## Overview

Reading contracts, invoices and proposals by hand is slow, and trusting an LLM blindly is risky. Dokus uses the LLM only where it is useful (classifying, extracting, summarising) and puts deterministic checks around it: CNPJ/CPF check digits (including alphanumeric CNPJs), date order, totals that must add up (items, less discount, plus shipping and added taxes), and a check that every populated field has a quote that really appears on the cited page, and that the quote states the value for amounts, dates, tax ids and names. When a result still has Issues after one retry, the Execution stops and waits for a person to approve (optionally with Corrections) or reject.

**What it does**

1. Receives a PDF or TXT file.
2. Says what it is: contract, invoice, commercial proposal or unknown.
3. Extracts the fields of that category, each with a quote from the document.
4. Checks the data with code.
5. Asks a person to decide when the data cannot be trusted.
6. Returns the structured data and a short summary.

**What it is for:** instead of typing every document by hand, a person reviews only the exceptions, for example an invoice whose CNPJ is wrong or whose total does not match its items.

To run it, see [Installation](#installation): PostgreSQL, the API in `backend/` and the front end in `frontend/`.

Sample documents are Brazilian Portuguese; code, field names and documentation are English.

## Features

- Upload of PDF (with selectable text) or TXT files, up to 10 MB and 60,000 characters of text, validated by content and not by extension or declared MIME type.
- Classification into `contract`, `invoice`, `commercial_proposal` or `unknown`. `unknown` is a valid answer and skips extraction.
- Structured extraction per category, with Evidence (a literal quote and a page) for every populated field.
- Deterministic validation producing Issues (field, reason, extracted value).
- One automatic retry of the extraction, then human review through a LangGraph interrupt.
- A review `decision` of `approve` (with optional `corrections`) or `reject`. Corrections are validated before the workflow resumes and are never overwritten by the model.
- Asynchronous processing: `POST /api/documents` returns `202` and the client polls the Execution.
- Uploads accept an optional `Idempotency-Key` header: a repeated key returns the Document already created and starts no new Execution. The front end reuses the key for the same file until the API accepts the file or refuses it (a `408` or `429` is neither); a page reload loses it.
- Resume from the PostgreSQL checkpoint, so a run waiting for Review survives a restart.
- Web front end: Document list, upload (with sample files), progress, result with Evidence, the Review screen next to the original text, rejection with a reason, and reprocessing.
- Structured JSON logs with request and Execution ids, token usage per Execution, and a manual evaluation harness with synthetic samples.

## Architecture

The backend lives in `backend/app/`. The layers are strict:

| Layer | Contents |
|---|---|
| `api/` | FastAPI routes, HTTP schemas, request-id middleware. No prompts and no graph internals. |
| `services/` | Orchestration: document parsing, upload, running and resuming Executions. |
| `domain/` | Enums, Pydantic data models, Execution status rules, deterministic validators, corrections. |
| `repositories/`, `models/`, `db/` | SQLAlchemy 2 access, entities, sessions and the LangGraph Postgres checkpointer setup. |
| `ai/` | The LangGraph graph, state, nodes, prompts and the `LLMProvider` abstraction (Gemini, plus a fake for tests). |
| `evals/` | The manual evaluation harness (`python -m app.evals`). |

`domain/` imports nothing from the other layers.

The front end lives in `frontend/` (Nuxt 4, client-side only). `app/api/` is its only data access, `app/logic/` holds the plain TypeScript behind the screens (tested with Vitest), and composables connect the two to the pages.

### Request flow

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as API (FastAPI)
    participant DB as PostgreSQL
    participant BG as Background task
    participant G as LangGraph + LLM

    C->>A: POST /api/documents (file)
    A->>A: validate content (type, size, extractable text)
    A->>DB: store Document + Execution (pending)
    A-->>C: 202 Accepted
    A->>BG: schedule run_execution
    BG->>DB: Execution -> running
    BG->>G: run graph (checkpoints in PostgreSQL)
    alt valid
        G-->>BG: final state
        BG->>DB: Execution -> completed
    else issues remain after one retry
        G-->>BG: paused at human_review
        BG->>DB: Execution -> awaiting_review
    end
    C->>A: GET /api/executions/{id} (polling)
    A-->>C: status, issues
    C->>A: POST /api/executions/{id}/review
    A->>A: validate corrections against the checkpointed state
    A->>DB: claim awaiting_review -> running (atomic)
    A-->>C: 202 Accepted
    A->>BG: schedule resume_execution
    BG->>G: resume from the checkpoint
    BG->>DB: Execution -> completed or rejected
    C->>A: GET /api/executions/{id}/result
```

The front end talks only to the REST API. It never sees LangGraph state or the LLM. A Document has no status column of its own: it reports the status of its latest Execution. The checkpointer thread id is the Execution id.

## Workflow diagram

The graph in `backend/app/ai/graph.py`. Routing is plain Python, never decided by the LLM. Every node writes to a shared `TypedDict` state (`DocumentState`).

```mermaid
flowchart TD
    START([START]) --> classify[classify_document]
    classify -->|unknown| finalize
    classify -->|contract / invoice / commercial_proposal| extract[extract_information]
    extract --> validate[validate_extraction]
    validate -->|no issues| finalize
    validate -->|issues and retry_count < 1| retry[retry_extraction]
    retry --> validate
    validate -->|issues and retry already used| review[["human_review (interrupt)"]]
    review -->|approve| apply[apply_human_corrections]
    review -->|reject| REJ([END: rejected])
    apply --> finalize[finalize]
    finalize --> END([END: completed])
```

### Nodes

A node is one step: it reads the state and returns only what changed. [`graph.py`](backend/app/ai/graph.py) only wires the steps together; each one lives in [`backend/app/ai/nodes/`](backend/app/ai/nodes/).

| Node | Uses the LLM | What it does |
|---|---|---|
| `classify_document` | Yes | Decides the document category |
| `extract_information` | Yes | Extracts the fields and the Evidence for each one |
| `validate_extraction` | No | Applies the deterministic rules and records Issues |
| `retry_extraction` | Yes | Runs the extraction one more time |
| `human_review` | No | Pauses the graph until a Decision arrives |
| `apply_human_corrections` | No | Merges the reviewer's Corrections into the data |
| `finalize` | Yes | Writes the summary |

These nodes are steps of a fixed workflow, not AI agents: the LLM answers specific questions and Python code chooses the next step. A node calls the model through the `LLMProvider` protocol, implemented for Gemini in [`gemini.py`](backend/app/ai/providers/gemini.py), so LangGraph does not know which model is used.

Example, an invoice with an invalid CNPJ: classify → extract → validate (Issue) → retry → validate (Issue remains) → human review.

### Routing

- `unknown` documents skip extraction and validation. `finalize` still produces a short summary.
- `retry_extraction` runs at most once (`MAX_RETRIES = 1`) to bound cost and avoid loops.
- `human_review` pauses with `interrupt()`; the Execution is `awaiting_review` until a Decision arrives.
- `finalize` writes only the summary and the list of fields a person supplied; it does not touch extracted data.

### Execution status

`pending` → `running` → `completed` | `rejected` | `failed` | `awaiting_review`; `awaiting_review` → `running` (after a Decision). Transitions are enforced by `transition_status` in `domain/executions/schemas.py`.

## Technology stack

| Area | Technology |
|---|---|
| API | FastAPI, Uvicorn, `python-multipart` |
| Workflow | LangGraph and `langgraph-checkpoint-postgres` (no LangChain code; `langchain-core` is installed only as a LangGraph dependency) |
| LLM | Gemini through `google-genai`, behind an `LLMProvider` protocol |
| Data | PostgreSQL, SQLAlchemy 2 (async), Alembic, `psycopg` v3 |
| Contracts | Pydantic v2, `pydantic-settings` |
| Documents | `pypdf` (selectable text only) |
| Front end | Nuxt 4, Vue 3, TypeScript, Tailwind CSS 4, Vitest |
| Tooling | Python 3.12+, `uv`, pytest, pytest-asyncio, httpx, ruff, `fpdf2` (sample PDFs) |

## Installation

### Prerequisites

- Python 3.12 or newer and [uv](https://docs.astral.sh/uv/)
- A local PostgreSQL server
- Node.js 24 and [pnpm](https://pnpm.io/) for the front end (the versions CI uses: Node 24, pnpm 12)
- A Gemini API key (only needed to process documents with the real provider; tests do not need one)

The app is two processes: the API in `backend/` and the front end in `frontend/`. Steps 1 to 5 set up and start the API, step 6 starts the front end.

### 1. Install dependencies

```bash
cd backend
uv sync
```

### 2. Create the database

Any PostgreSQL database works. For example:

```bash
createdb dokus
# or: psql -U postgres -c "CREATE DATABASE dokus;"
```

### 3. Configure `.env`

```bash
cp .env.example .env     # inside backend/
```

`.env.example` lists every variable with placeholders. Set `DATABASE_URL` to your database and fill in `LLM_API_KEY`; the other values can stay as they are:

```dotenv
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/dokus
DATABASE_SCHEMA=
STORAGE_DIR=storage
MAX_UPLOAD_BYTES=10485760
LLM_PROVIDER=gemini
LLM_API_KEY=your-gemini-api-key
LLM_MODEL=gemini-3.5-flash-lite
```

An empty `DATABASE_SCHEMA` is the same as unset. A `postgresql://` URL is converted to the `postgresql+psycopg://` driver automatically. `.env` is git-ignored; never commit it.

### 4. Run the migrations

```bash
uv run alembic upgrade head
```

This creates the `documents` and `executions` tables. The LangGraph checkpoint tables are created by the app at startup.

### 5. Run the API

```bash
uv run uvicorn app.main:app --reload --loop app.loop:selector_loop_factory
```

The API is served at `http://127.0.0.1:8000`, interactive docs at `/docs`, and a health check at `GET /api/health`. Uploaded files are stored under `backend/storage/uploads/` (git-ignored). Run commands from `backend/`, since `.env` is resolved relative to the working directory. The database keeps only the file name, so the storage directory can be moved together with `STORAGE_DIR`.

Try it:

```bash
curl -F "file=@../samples/fatura_servicos_ti.pdf" http://127.0.0.1:8000/api/documents
```

On Windows, `psycopg` async mode does not work with the default event loop, which is what the `--loop` flag replaces. Without the flag (and without `--reload`), the app refuses to start and prints the command to use.

### 6. Run the front end

Keep the API running and, in a second terminal:

```bash
cd frontend
pnpm install
pnpm dev
```

Open `http://localhost:3000`. The development server proxies `/api` to the API at `http://localhost:8000` (`nitro.devProxy` in `nuxt.config.ts`), so no CORS or front-end environment variable is needed. That proxy exists only in development: `pnpm build` produces the client application, and serving it anywhere else requires something that forwards `/api` to the API.

## Environment variables

These come from `Settings` in `backend/app/core/config.py`. Names are case-insensitive; a real environment variable overrides `.env`.

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | none (required to start the API) | PostgreSQL URL. `postgresql://` is rewritten to `postgresql+psycopg://`. |
| `LLM_PROVIDER` | `gemini` | LLM provider. Only `gemini` is implemented. |
| `LLM_API_KEY` | none | Provider API key. Required by the `gemini` provider when an Execution runs. |
| `LLM_MODEL` | `gemini-3.5-flash-lite` | Model name. |
| `LOG_LEVEL` | `INFO` | Log level for the JSON logs on stdout. |
| `STORAGE_DIR` | `storage` | Directory for uploaded files (`<STORAGE_DIR>/uploads/`), a relative path is resolved against `backend/`. |
| `MAX_UPLOAD_BYTES` | `10485760` (10 MB) | Maximum accepted upload size. |
| `MAX_DOCUMENT_CHARS` | `60000` | Maximum text length of a Document; longer ones are refused with `413`. |
| `DAILY_TOKEN_BUDGET` | `500000` | [Usage budget](#usage-budget): LLM tokens of the last 24 hours at which new Executions are refused. `0` turns it off. |
| `MAX_CONCURRENT_EXECUTIONS` | `4` | Workflow runs in flight at once in this process; the rest wait. |
| `EXECUTION_TIMEOUT_SECONDS` | `1200` | Wall-clock limit for one run or resume; beyond it the Execution fails. |
| `LLM_TIMEOUT_SECONDS` | `60` | HTTP timeout of a single LLM request. |
| `DATABASE_SCHEMA` | none | Optional PostgreSQL schema pinned through `search_path`. Used by the integration tests to isolate runs; leave unset otherwise. |

A missing `DATABASE_URL` stops the app at startup. A missing `LLM_API_KEY` or an unknown `LLM_PROVIDER` is not checked at startup: the Execution that needs the provider ends as `failed` with the error.

### Usage budget

One cap for the whole app, so that an exposed instance cannot spend the API key without bound ([ADR 0009](docs/adr/0009-global-daily-usage-budget.md)). It counts the recorded tokens (input plus output) of the Executions created in the last 24 hours, plus 35,000 reserved for each one still `pending` or `running`, about what the longest Document accepted spends. Once that reaches `DAILY_TOKEN_BUDGET`, upload and reprocessing answer `429`. Review decisions, `Idempotency-Key` repeats and reads keep working.

Requests that start an Execution take turns at the check, so simultaneous ones cannot pass it together. It is still approximate: the reservation is an estimate, which a retry or a very long extraction exceeds, and a request that gets no response from the provider reports no tokens.

## API documentation

All routes are under `/api`. Identifiers are UUIDs.

Every refusal the API raises on purpose answers with a structured `detail`: a stable `code`, an English `message` and `params` (empty unless listed below).

```json
{
  "detail": {
    "code": "file_too_large",
    "message": "File exceeds the maximum size of 10 MB",
    "params": { "max_bytes": 10485760 }
  }
}
```

The codes are the `ErrorCode` enum in [backend/app/domain/errors.py](backend/app/domain/errors.py). Match on `code`, never on `message`. Request-validation errors raised by the framework (and unknown routes or unexpected failures) keep FastAPI's own `detail` format and carry no code.

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/documents` | Upload a Document and start an Execution (`202`) |
| `GET` | `/api/documents` | List Documents, newest first, paginated |
| `GET` | `/api/documents/{id}` | Get one Document |
| `POST` | `/api/documents/{id}/executions` | Reprocess a Document: start a new Execution of the stored file (`202`) |
| `GET` | `/api/executions/{id}` | Execution status and Issues |
| `GET` | `/api/executions/{id}/result` | Final result of a completed Execution |
| `POST` | `/api/executions/{id}/review` | Submit a Decision on an Execution awaiting Review (`202`) |
| `GET` | `/api/limits` | The upload limits the server applies |
| `GET` | `/api/health` | Health check |

### `POST /api/documents`

Multipart upload with a `file` field.

```bash
curl -F "file=@contract.pdf" http://127.0.0.1:8000/api/documents
```

`202 Accepted`:

```json
{
  "id": "0b6f9f3e-6a52-4a3c-9f47-3b5d6c1f2a10",
  "filename": "contract.pdf",
  "mime_type": "application/pdf",
  "document_type": null,
  "status": "pending",
  "execution_id": "c1d6a2e4-91b8-4d7e-8a35-2f0e7b9d4c66",
  "created_at": "2026-01-15T12:00:00.000000Z"
}
```

Rejected uploads:

| Status | Code | Case |
|---|---|---|
| `413` | `file_too_large` | The file is larger than `MAX_UPLOAD_BYTES` (10 MB by default). `params`: `max_bytes`. |
| `413` | `text_too_long` | The text is longer than `MAX_DOCUMENT_CHARS` (60,000 by default). `params`: `characters`, `max_characters`. |
| `422` | `unsupported_file_type` | Not a PDF or text file by content. |
| `422` | `pdf_unreadable` | The PDF cannot be read. |
| `422` | `pdf_without_text` | The PDF has no extractable text (scanned). |
| `422` | `empty_text` | The text file is empty. |
| `429` | `usage_budget_exhausted` | The [Usage budget](#usage-budget) is exhausted. No Document is saved. Also answers `POST /api/documents/{id}/executions`. |

`POST /api/documents/{id}/executions` checks the stored file against the current limits and answers `413` (`text_too_long` or `file_too_large`) like an upload, for a Document accepted under higher ones.

### `GET /api/limits`

```json
{ "max_bytes": 10485760, "max_characters": 60000, "budget_exhausted": false }
```

The upload screen states the two limits and, while `budget_exhausted` is `true`, disables upload, samples and reprocessing with an explanation. If the request fails it states no numbers and the server still validates the upload.

Each model response is capped as well: 16,384 tokens for extraction (about 170 invoice items: Gemini spent some 93 output tokens per item on a 100-item test invoice) and 1,024 for classification and for the summary. A truncated response fails the Execution with `LLMTruncatedError`, except the summary, which falls back to a fixed text. Its tokens are still recorded. Gemini thinking tokens count against this cap as well as the answer itself, and they are recorded as output tokens, since they are billed as output. No thinking level is set, so the model's default applies.

### `GET /api/documents` and `GET /api/documents/{id}`

A Document has the same shape as the upload response. `status` and `execution_id` always come from the latest Execution, and `document_type` is filled once classification finishes. `GET /api/documents/{id}` returns `404` (`document_not_found`) for an unknown id.

`GET /api/documents` returns one page, newest first:

```json
{ "items": [], "next_cursor": null }
```

| Query parameter | Description |
|---|---|
| `limit` | Page size, 1 to 200 (default 50). |
| `cursor` | The `next_cursor` of the previous page. `next_cursor` is `null` on the last page. |

A malformed `cursor` returns `422` (`invalid_cursor`). An out-of-range `limit` returns a request-validation `422`.

### `POST /api/documents/{id}/executions`

Starts a new Execution of an existing Document, using the stored file, with no body. Use it after a `failed` Execution or to run the workflow again. Earlier Executions are kept, and the Document then reports the status of this new one.

`202 Accepted` returns the new Execution (`status` is `pending`; poll `GET /api/executions/{id}`). `404` (`document_not_found`) for an unknown id; `409` (`execution_in_progress`) while the Document already has an Execution in progress.

### `GET /api/executions/{id}`

Poll this endpoint. `status` is one of `pending`, `running`, `awaiting_review`, `completed`, `rejected`, `failed`.

```json
{
  "id": "c1d6a2e4-91b8-4d7e-8a35-2f0e7b9d4c66",
  "document_id": "0b6f9f3e-6a52-4a3c-9f47-3b5d6c1f2a10",
  "status": "awaiting_review",
  "document_type": "invoice",
  "issues": [
    {
      "field": "issuer_tax_id",
      "reason": "not a valid CNPJ or CPF (check digits do not match)",
      "extracted_value": "11.111.111/1111-11"
    }
  ],
  "error": null,
  "rejection_reason": null,
  "created_at": "2026-01-15T12:00:00.000000Z",
  "completed_at": null
}
```

When an Execution ends as `failed`, `error` carries `"<type>: <message>"`. The message is safe by construction: a provider error keeps its (length-limited) message, and any other exception is reduced to its type with a generic message, so document text and extracted values never reach the API or the logs (for example a provider error, or `interrupted: the process stopped before the execution finished` after a restart). `404` (`execution_not_found`) for an unknown id. `GET /api/executions/{id}` shows Issues but not the full extraction; the extracted fields are returned by `/review` while the Execution awaits Review and by `/result` once it completes. On a `rejected` Execution, `rejection_reason` carries the reviewer's reason, if one was sent.

### `GET /api/executions/{id}/result`

Available only when the Execution is `completed`.

```json
{
  "execution_id": "c1d6a2e4-91b8-4d7e-8a35-2f0e7b9d4c66",
  "document_id": "0b6f9f3e-6a52-4a3c-9f47-3b5d6c1f2a10",
  "status": "completed",
  "document_type": "invoice",
  "fields": {
    "issuer": "Loja X",
    "recipient": "Cliente Y",
    "issuer_tax_id": "11.222.333/0001-81",
    "total_amount": "100.00",
    "issue_date": "2026-01-10",
    "items": []
  },
  "evidence": [{ "field": "issuer", "quote": "Emitente: Loja X", "page": 1 }],
  "issues": [],
  "summary": "Invoice issued by Loja X to Cliente Y.",
  "human_provided_fields": ["issuer_tax_id"]
}
```

For an `unknown` document, `fields` is `null` and `evidence` is empty. Errors: `404` (`execution_not_found`) for an unknown id; `409` (`result_not_ready`) when the status is anything other than `completed`, including `rejected` and `failed`.

### `GET /api/executions/{id}/review`

What a reviewer needs while the Execution is `awaiting_review`: `document_type`, every extracted value in `fields`, `evidence`, `issues`, and `pages` (the Document text, one entry per page). Errors: `404` (`execution_not_found`) for an unknown id; `409` (`not_awaiting_review`) in any other status.

### `POST /api/executions/{id}/review`

Submit a Decision for an Execution in `awaiting_review`. The body is never raw graph state.

```json
{
  "decision": "approve",
  "corrections": { "issuer_tax_id": "11.222.333/0001-81" }
}
```

- `decision` is `approve` or `reject`.
- `corrections` is an optional map of field name to value. It is accepted with `approve` only: a `reject` that carries corrections fails request validation with `422`.
- `reason` is an optional text of up to 1000 characters saying why the Document was rejected. It is accepted with `reject` only.

`202 Accepted` returns the Execution, now `running`, and the graph resumes in the background. Poll `GET /api/executions/{id}` until it becomes `completed` or `rejected`.

| Status | Case |
|---|---|
| `202` | Decision accepted; the workflow resumes in the background. |
| `404` | `execution_not_found`. |
| `409` | `not_awaiting_review`: the Execution is in another status, or another submission already claimed it. Only one concurrent submission resumes the graph. |
| `422` | The corrections are invalid (`invalid_corrections`: unknown field, wrong type, or the merged data still breaks a validation rule), or the body itself is invalid (request validation, no code). The graph is not resumed and the Execution stays `awaiting_review`. |

`422` for invalid corrections:

```json
{
  "detail": {
    "code": "invalid_corrections",
    "message": "The corrections are invalid",
    "params": {},
    "issues": [
      {
        "field": "issuer_tax_id",
        "reason": "not a valid CNPJ or CPF (check digits do not match)",
        "extracted_value": "11.111.111/1111-11"
      }
    ]
  }
}
```

An `approve` with no corrections accepts the extraction as it stands, Issues included.

### `GET /api/health`

```json
{ "status": "ok" }
```

## Testing and evaluation

Backend commands run from `backend/`.

```bash
uv run pytest                          # everything; integration tests skip without DATABASE_URL
uv run pytest -m "not integration"     # unit tests only
uv run pytest -m integration           # integration tests only
uv run ruff check . && uv run ruff format .
```

The front end is checked from `frontend/`:

```bash
pnpm test        # Vitest
pnpm typecheck
pnpm build
```

### Unit tests

`tests/unit/`: the deterministic validators and tax-id check digits, the Execution status rules and routing, the Gemini provider (with a fake client), and the evaluation harness. They need no database, network or API key.

### Integration tests

`tests/integration/` (marked `integration`) run the real FastAPI app against a real local PostgreSQL, with `FakeLLMProvider` instead of a real model. The whole suite runs with `LLM_API_KEY` emptied, so no test can reach the real model, even with a key in `backend/.env`. They cover upload, the full workflow, retry, human review and resume, the startup sweep, access logs and observability. Each test session creates a uniquely named schema, runs the Alembic migrations in it and drops it afterwards, so nothing else in the database is touched. They are skipped when `DATABASE_URL` is not configured (set it in `backend/.env` or the environment).

### AI evaluation (manual)

```bash
uv run python -m app.evals
```

This runs the workflow over the synthetic documents in [`samples/`](samples/README.md) and writes a Markdown report to `evals/reports/` (git-ignored). Options: `--samples-dir`, `--output-dir`, `--baseline` and `--save-baseline`.

- It is **manual and never part of pytest or CI**.
- It uses the **real LLM provider** from your `.env` (`LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL`), so it spends API quota; the Gemini free tier has rate limits and a run over all samples can hit them.
- It runs the graph directly, without the API or the database, using an in-memory checkpointer. Documents that would go to human review simply stay paused with their Issues recorded.
- The 16 samples are synthetic Brazilian-Portuguese documents (no real data): contracts, invoices, proposals, `unknown` documents, and "trap" documents with deliberate inconsistencies (an invalid CNPJ, inverted dates), five of them carrying prompt injections. Each has an `.expected.json`. Regenerate them with `uv run python ../samples/generate_samples.py`.
- The report covers classification accuracy, field extraction accuracy, evidence accuracy, validation precision and recall, injections resisted, latency and token usage. LLM-reported confidence is not used.
- A sample that fails (a provider `503`, say) is retried once. One that fails again is listed apart, the report says "N of M evaluated", and it is left out of every metric. A failed summary call counts as a failed sample too. A run that pauses for Review writes no summary, so an injection aimed only at the summary is reported as not tested and left out of the injections resisted count.

#### Baseline

`evals/baseline.json` is the run every report is compared with: its metrics, model, date and sample counts. It is committed to the repository and written only on request:

```bash
uv run python -m app.evals --save-baseline
```

Each report then shows the change in every metric (percentage points for the ratios) and warns when the model or the sample count differs from the baseline's, since those runs are not alike. A drop never fails the command, and without a baseline file the report just says there is none. A run in which no sample could be evaluated is not saved. No baseline is recorded yet.

## Architecture decisions

Short records of the choices that are hard to reverse or surprising:

| ADR | Decision |
|---|---|
| [0001](docs/adr/0001-langgraph-for-workflow-orchestration.md) | LangGraph as the workflow orchestration engine |
| [0002](docs/adr/0002-postgresql-for-app-data-and-checkpoints.md) | PostgreSQL for application data and graph checkpoints |
| [0003](docs/adr/0003-pydantic-for-contracts-and-validation.md) | Pydantic for external contracts, deterministic code for business validation |
| [0004](docs/adr/0004-human-in-the-loop-for-inconsistent-data.md) | Human-in-the-loop for data that validation cannot resolve |
| [0005](docs/adr/0005-separate-domain-logic-from-ai-infrastructure.md) | Separation between domain logic and AI infrastructure |
| [0006](docs/adr/0006-provider-agnostic-llm-abstraction.md) | Provider-agnostic LLM abstraction, Gemini first |
| [0007](docs/adr/0007-wait-out-llm-rate-limits.md) | Wait out LLM rate limits and overload inside the provider |
| [0008](docs/adr/0008-check-extracted-values-against-the-document.md) | Check extracted values against their quotes and treat Document text as untrusted |

## Limitations

- **Background execution is in-process and not durable.** Processing uses FastAPI `BackgroundTasks`, which is not a job queue. If the process stops, an unfinished run is lost. The LangGraph checkpointer preserves graph state, but it does not reschedule the task: nothing restarts the run by itself.
- **Interrupted Executions are marked failed, not rescheduled.** On startup, every Execution left `pending` or `running` is marked `failed` with the error type `interrupted`, so stored state stays honest. They are not retried; call `POST /api/documents/{id}/executions` to run a new Execution of the same Document. Executions in `awaiting_review` are left alone, because they are paused on purpose and can still be reviewed after a restart. A resume that was claimed but not finished when the process died is also marked `failed`.
- **Some spent tokens are never seen.** A failed Execution records the tokens its checkpoint holds, including those of a response that arrived truncated or unreadable. A request that gets no response (an HTTP error, a network failure, a timeout) reports no usage, so whatever the provider billed for it is missing from the record.
- **Scanned PDFs and OCR are out of scope.** Only PDFs with selectable text and TXT files are accepted; a scanned PDF is rejected with `422`. DOCX and images are not supported either.
- **Gemini free-tier rate limits.** The provider retries transient errors (429, server errors, timeouts) twice, waiting as long as a `429` asks (up to 60 s) and longer on a `503` ([ADR 0007](docs/adr/0007-wait-out-llm-rate-limits.md)). Beyond that the Execution ends as `failed`, and the manual evaluation may stop partway through its samples.
- Only the `gemini` provider exists; a wrong `LLM_PROVIDER` or missing key shows up when an Execution runs, not at startup.
- Uploaded files are kept on local disk and are never deleted by the app.
- The validators encode Brazilian rules (CNPJ/CPF) and a fixed set of fields per category.
- **Evidence does not prove meaning.** A quote that states the value can still be the wrong one, such as the due date taken as the issue date. `subject`, `duration` and item and service descriptions are not compared with their quotes; the summary receives them apart from the validated data, as what the document says. A value the Document only implies ("valid for 30 days") or writes in words goes to Review.
- **Prompt injection is mitigated, not prevented.** Document text is delimited and declared untrusted to the model, and its output is bound to a schema and checked by the validators. An author can still hide a false value in a PDF (white on white text, for instance): the quote exists and states it.
- No authentication and no multi-user separation.
- The front end has a development setup only; there is no production deployment.

## Future improvements

- A durable job queue and a dedicated worker, so unfinished runs survive restarts and can be rescheduled.
- Docker Compose for the API and PostgreSQL.
- More LLM providers behind `LLMProvider`.
- Server-side validation of `LLM_PROVIDER` and `LLM_API_KEY` at startup.

## Technical questions this project can answer

**1. Why LangGraph instead of a simple sequence of LLM calls?**
The flow branches (unknown documents skip extraction, one retry, review, approve or reject), and it has to pause for a person and resume later. LangGraph gives named nodes, explicit routing, `interrupt()` and checkpointing out of the box. A plain function would need hand-written persistence and resume logic. See [ADR 0001](docs/adr/0001-langgraph-for-workflow-orchestration.md).

**2. What is the difference between graph state and conversational memory?**
Graph state (`DocumentState`) is a typed record of one Execution: pages, category, extracted data, Issues, retry count, review decision, token usage. Nodes read and update it explicitly, and it is checkpointed. There is no chat history: each LLM call gets a prompt built from the state, and nothing is remembered between Executions.

**3. How does checkpointing and workflow resumption work?**
The graph is compiled with `AsyncPostgresSaver`, and the thread id is the Execution id. When `human_review` calls `interrupt()`, the state is saved and the run stops; the Execution becomes `awaiting_review`. The review endpoint loads that state to validate the Corrections, atomically moves the Execution to `running`, and a background task calls the graph with `Command(resume=decision)`. Because the state is in PostgreSQL, this works after a restart too.

**4. How can hallucinations be reduced during structured extraction?**
The output must match a Pydantic schema; the prompt asks for a literal quote and page per field; and the validators check that each quote is on the cited page and states the value (amounts, dates, tax ids and names), plus required fields, dates, amounts, tax-id check digits and totals. The model may answer `unknown` for a category. Anything that still fails goes to a person after one retry. Confidence scores from the model are not trusted.

**5. When should Pydantic and deterministic validation be used?**
Pydantic checks shape at boundaries: HTTP bodies, LLM output and Corrections. Deterministic validators check meaning: is this CNPJ valid, does the total match the items, is the end date after the start? Dates are kept as strings in the schema so a bad date becomes an Issue and not a parse error. See [ADR 0003](docs/adr/0003-pydantic-for-contracts-and-validation.md).

**6. Why is RAG unnecessary for this particular use case?**
Each task works on one short document that fits in the model's context, and the answer is in that document. There is no corpus to search and no external knowledge to retrieve. Retrieval would add chunking, embeddings and a vector store without improving the extraction.

**7. How can retries and inference costs be controlled?**
Retries are capped by `MAX_RETRIES = 1` in deterministic routing, so there is no loop. After the retry, a person decides instead of the model trying again. A run makes at most four LLM calls (classify, extract, one retry, summary). Token usage is accumulated in the state and stored per Execution, and `unknown` documents skip extraction. The Gemini provider retries transient errors only, twice.

**8. How can non-deterministic workflows be tested?**
By making the non-deterministic part replaceable. `FakeLLMProvider` replays canned responses, so the graph, routing, retry, review and resume paths are tested deterministically against a real PostgreSQL. The validators are pure functions with unit tests. Model quality is measured separately, by hand, with `python -m app.evals` over labelled synthetic samples.

**9. What are the limitations of in-process background execution?**
The task lives in the API process: if it dies, an unfinished run is lost, and neither FastAPI nor the checkpointer reschedules it. There is no queue, no worker separation and no retry policy. The app marks interrupted Executions as `failed` at startup, which keeps data honest but does not recover work. A durable queue and a worker are the next step. See [Limitations](#limitations).

**10. How should human corrections be protected from subsequent model operations?**
Corrections are validated before the graph resumes and applied in `apply_human_corrections` after extraction. The only node that runs afterwards, `finalize`, writes the summary and never touches extracted data. Corrected fields are recorded in `human_corrected_fields` and returned as `human_provided_fields`, and the model's Evidence for them is dropped. See [ADR 0004](docs/adr/0004-human-in-the-loop-for-inconsistent-data.md).
