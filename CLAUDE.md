# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project status

The repo (DocFlow AI, in `docs/prd.md`) is at the very beginning. `backend/src/backend/__init__.py` is still the `uv init` stub and there is no frontend yet. `docs/prd.md` is the source of truth for scope and design. Read it before building anything, and treat it as a plan rather than a description of existing code. `samples/` is empty and presumably holds test documents.

DocFlow AI is a portfolio-scale document-intelligence app. A user uploads a PDF (selectable text) or TXT file. A LangGraph workflow classifies it as `contract`, `invoice`, `commercial_proposal` or `unknown`. It then extracts structured data, validates it deterministically, and pauses for human review when validation can't be resolved. OCR, scanned PDFs, DOCX and images are out of scope.

## Commands

The backend is a Python 3.12+ project managed with **uv**, with a `uv_build` backend. Run everything from `backend/`.

```bash
uv sync                          # install deps (including the dev group)
uv run backend                   # run the placeholder entry point (backend:main)
uv run pytest                    # all tests
uv run pytest path/to/test_x.py::test_name   # a single test
uv run ruff check . && uv run ruff format .  # lint / format
uv run alembic upgrade head      # apply migrations (once alembic/ is initialized)
uv run uvicorn <module>:app --reload         # serve the API (once main.py exists)
```

The code lives under `backend/src/backend/` (src layout). The PRD sketches an `app/` tree, but the real package is `src/backend`, so adapt the PRD's paths to that. The planned frontend (Vue 3 + TypeScript + Vite, tested with Vitest) is not scaffolded.

## Architecture (from the PRD)

The layers are strict, and the PRD's key rules are:

- **`api/`**: FastAPI routes only. It must not contain LLM prompts or workflow internals.
- **`domain/`**: Pydantic schemas, enums, deterministic validators.
- **`services/`**: application orchestration (document parsing, execution management).
- **`repositories/` + `models/` + `db/`**: SQLAlchemy access, entities, sessions, and the LangGraph Postgres checkpointer setup.
- **`ai/`**: the LangGraph graph, `state.py`, `nodes/`, `prompts/`, and `providers/llm.py`. The LLM provider (OpenAI or Anthropic) sits behind a small abstraction so it can be swapped.

The frontend talks only to the REST API. It never sees LangGraph state or the LLM.

**Workflow** (`classify_document` → `extract_information` → `validate_extraction`):

- A valid result goes to `finalize`.
- An invalid result gets one retry through `retry_extraction`, which loops back to validation.
- An invalid result after the retry goes to `human_review`.
- `human_review` uses a LangGraph interrupt backed by the Postgres checkpointer. A decision of corrections leads to `apply_human_corrections` and then `finalize`. A decision of rejected ends the run as rejected.

**Design constraints from the PRD:**

- Graph state is a `TypedDict` (`DocumentState`). Pydantic is for external input and structured extraction output.
- Routing is deterministic Python (e.g. `route_after_validation`), not LLM-decided. Retries are capped (`retry_count < 1`) to avoid loops and LLM cost.
- Human corrections must never be overwritten by a later LLM extraction. The review endpoint validates the submitted corrections before resuming the graph. The frontend never submits raw graph state.
- LangChain is only for integrations that earn their place. LangGraph does not require it.

**API**: `POST /api/documents` (returns 202 and schedules the workflow), `GET /api/documents[/{id}]`, `GET /api/executions/{id}[/result]`, `POST /api/executions/{id}/review`, `GET /api/health`. The frontend polls the execution endpoint.

**Async processing** uses FastAPI `BackgroundTasks`. This is not a durable queue: an unfinished task is lost if the process dies, and the checkpointer does not reschedule it. The PRD asks for this limitation to be documented and not "fixed" silently.

**Stack**: FastAPI, LangGraph + `langgraph-checkpoint-postgres`, SQLAlchemy 2 + Alembic, `psycopg` (v3), `pydantic-settings`, `pypdf`, `python-multipart`. Tests use pytest and pytest-asyncio, with httpx for API tests.
