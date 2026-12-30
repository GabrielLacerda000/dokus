# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project status

The backend (`backend/`) and the front end (`frontend/`) are both implemented and connected through the REST API. `README.md` says how to run them together and lists the known limitations. `docs/prd.md` is the original specification: the source of truth for scope and design intent; where it differs from the code, check `docs/adr/` for the decision. `samples/` holds synthetic documents with their expected results, used by the manual evaluation (`uv run python -m app.evals`, real LLM).

Dokus is a portfolio-scale document-intelligence app. A user uploads a PDF (selectable text) or TXT file. A LangGraph workflow classifies it as `contract`, `invoice`, `commercial_proposal` or `unknown`. It then extracts structured data, validates it deterministically, and pauses for human review when validation can't be resolved. OCR, scanned PDFs, DOCX and images are out of scope.

## Commands

The backend is a Python 3.12+ project managed with **uv**, with a `uv_build` backend. Run everything from `backend/`.

```bash
uv sync                          # install deps (including the dev group)
uv run pytest                    # all tests
uv run pytest path/to/test_x.py::test_name   # a single test
uv run ruff check . && uv run ruff format .  # lint / format
uv run alembic upgrade head      # apply migrations
uv run uvicorn app.main:app --reload --loop app.loop:selector_loop_factory         # serve the API
```

The backend is an unpackaged app in `backend/app/`, run with `uvicorn app.main:app` (`[tool.uv] package = false`). The frontend in `frontend/` (Nuxt 4 + TypeScript, `ssr: false`, standard Nuxt directory structure, Tailwind CSS 4) has all the screens. They all use the REST API through `app/api/`; the logic behind them (list refresh and notices, Execution polling, upload checks, Review corrections, Portuguese explanations) is in `app/logic/`, with composables and the plugin as thin adapters. Both are plain TypeScript with no Nuxt imports, tested with Vitest in `frontend/tests/`. Run everything from `frontend/`; in development `/api` is proxied to the backend on port 8000.

```bash
pnpm install
pnpm dev      # http://localhost:3000
pnpm build
```

## Design

Read `DESIGN.md` before creating or changing any screen: tokens, component classes and UI rules. `docs/design/prototype.html` is the original prototype.

## Architecture (from the PRD)

The layers are strict, and the PRD's key rules are:

- **`api/`**: FastAPI routes only. It must not contain LLM prompts or workflow internals.
- **`domain/`**: Pydantic schemas, enums, deterministic validators.
- **`services/`**: application orchestration (document parsing, execution management).
- **`repositories/` + `models/` + `db/`**: SQLAlchemy access, entities, sessions, and the LangGraph Postgres checkpointer setup.
- **`ai/`**: the LangGraph graph, `state.py`, `nodes/`, `prompts/`, and `providers/llm.py`. The LLM provider sits behind a small `LLMProvider` abstraction, selected by `LLM_PROVIDER` / `LLM_API_KEY` / `LLM_MODEL`. Gemini (`google-genai`) is the first implementation. Tests use a `FakeLLMProvider`.

The frontend talks only to the REST API. It never sees LangGraph state or the LLM.

**Workflow** (`classify_document` → `extract_information` → `validate_extraction`):

- A valid result goes to `finalize`.
- An invalid result gets one retry through `retry_extraction`, which loops back to validation.
- An invalid result after the retry goes to `human_review`.
- `human_review` uses a LangGraph interrupt backed by the Postgres checkpointer. A review `decision` is `approve` (with optional `corrections`) or `reject`. `approve` leads to `apply_human_corrections` and then `finalize`. `reject` ends the run as `rejected`. Invalid corrections return 422 and do not resume the graph.

**Design constraints from the PRD:**

- Graph state is a `TypedDict` (`DocumentState`). Pydantic is for external input and structured extraction output.
- Routing is deterministic Python (e.g. `route_after_validation`), not LLM-decided. Retries are capped (`retry_count < 1`) to avoid loops and LLM cost.
- Human corrections must never be overwritten by a later LLM extraction. The review endpoint validates the submitted corrections before resuming the graph. The frontend never submits raw graph state.
- LangChain is only for integrations that earn their place. LangGraph does not require it.

**API**: `POST /api/documents` (returns 202 and schedules the workflow, except that a repeated `Idempotency-Key` header returns the Document already created and schedules nothing), `GET /api/documents[/{id}]`, `POST /api/documents/{id}/executions` (reprocess), `GET /api/executions/{id}[/result|/review]`, `POST /api/executions/{id}/review`, `GET /api/limits`, `GET /api/health`. The frontend polls the execution endpoint.

**Async processing** uses FastAPI `BackgroundTasks`. This is not a durable queue: an unfinished task is lost if the process dies, and the checkpointer does not reschedule it. The PRD asks for this limitation to be documented and not "fixed" silently.

**Stack**: FastAPI, LangGraph + `langgraph-checkpoint-postgres`, SQLAlchemy 2 + Alembic, `psycopg` (v3), `pydantic-settings`, `pypdf`, `python-multipart`. Tests use pytest and pytest-asyncio, with httpx for API tests.

## Agent skills

### Issue tracker

Issues live in GitHub Issues for `GabrielLacerda000/dokus` (via the `gh` CLI). See `docs/agents/issue-tracker.md`.

### Triage labels

Default vocabulary: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` + `docs/adr/` at the repo root. See `docs/agents/domain.md`.
