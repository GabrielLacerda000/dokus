# Dokus — Technical Specification

> **Document Intelligence Workflow**
>
> A stateful document processing system built with Python, LangGraph, FastAPI and Nuxt.

| Information | Value |
|---|---|
| Project | Dokus |
| Type | AI Engineering Portfolio |
| Estimated development | 3–5 days |
| Backend | Python + FastAPI |
| AI orchestration | LangGraph |
| Frontend | Nuxt 4 (Vue 3) + TypeScript |
| Database | PostgreSQL |

---

# 1. Project Overview

## 1.1. Purpose

Dokus is an intelligent document processing application capable of receiving documents, understanding their content, extracting structured information, validating results and requesting human intervention when inconsistencies are detected.

The primary objective is to demonstrate practical AI Engineering concepts, software architecture decisions and backend development skills.

The project is not intended to become a full SaaS product. Its scope is deliberately limited to a functional, well-tested and well-documented portfolio application.

## 1.2. Problem

Companies receive documents in different formats and frequently need to manually identify important information, verify data and organize extracted results.

This process is repetitive, time-consuming and susceptible to human error.

## 1.3. Solution

Dokus automates document processing through a controlled workflow powered by LangGraph.

The user uploads a document and receives:

- Document classification.
- Content summary.
- Structured information extraction.
- Data validation.
- Identification of inconsistencies.
- Human review when necessary.
- Final report with supporting document evidence.

## 1.4. Supported Documents

The MVP will support:

- PDF files with selectable text.
- TXT files.

Out of scope:

- OCR.
- Scanned PDFs.
- DOCX.
- Image recognition.
- Complex document layouts.

These limitations are intentional to keep the project focused on AI orchestration and software engineering.

## 1.5. Supported Document Categories

| Category | Extracted information |
|---|---|
| Contract | Parties, subject, amounts, dates and duration |
| Invoice | Issuer, recipient, tax identification, amount and date |
| Commercial Proposal | Company, services, prices and expiration date |

Unknown document types must be classified as `unknown`, without forcing an incorrect classification.

---

# 2. Technology Stack

| Layer | Technology | Responsibility |
|---|---|---|
| Language | Python 3.12+ | Main backend language |
| API | FastAPI | HTTP endpoints |
| AI Orchestration | LangGraph | Stateful workflow execution |
| LLM API | Google Gemini (`google-genai` SDK) | Classification, extraction and summary generation |
| LLM Integration | LangChain | Only where it adds concrete value (not required) |
| Validation | Pydantic | Schemas and data contracts |
| Database | PostgreSQL | Application persistence |
| ORM | SQLAlchemy | Database access |
| Migrations | Alembic | Database schema management |
| Checkpointing | LangGraph PostgreSQL Checkpointer | Workflow persistence |
| Frontend | Nuxt 4 (Vue 3) + TypeScript | User interface |
| Build Tool | Vite (bundled with Nuxt) | Frontend development |
| Backend Tests | Pytest | Automated testing |
| Frontend Tests | Vitest | Component testing |

## 2.1. LLM Provider

Use an LLM through an external API. The initial provider is **Google Gemini**, chosen because its API has a free tier that fits development and demos.

The provider integration is isolated behind a small abstraction (`LLMProvider`) so the provider can be swapped with configuration only, with no code changes outside `ai/providers/`:

- `LLM_PROVIDER` selects the implementation (`gemini` initially; others such as `openai` or `anthropic` can be added later).
- `LLM_API_KEY` and `LLM_MODEL` hold the credentials and the model identifier.
- The interface is structured-output oriented: `complete_structured(prompt, schema) -> (parsed_model, usage)`. It returns token usage so it can be stored in `model_usage`.
- Transient provider failures (rate limit `429`, timeouts, `5xx`) are retried inside the provider with a short backoff, at most 2 times. If it still fails, the execution ends as `failed` with the error recorded. This technical retry is separate from `retry_extraction`, which is a business rule for invalid extraction results.
- Automated tests use a `FakeLLMProvider`; they never call a real provider.

Local model hosting is out of scope.

## 2.2. LangGraph vs. LangChain

LangGraph will be the core orchestration engine.

Responsibilities:

- Workflow execution.
- Shared state management.
- Conditional routing.
- Checkpointing.
- Interruptions.
- Human-in-the-loop.
- Workflow resumption.

LangChain will only be introduced when it provides concrete value, such as model integrations, document loaders, embeddings or retrievers.

LangGraph does not require LangChain.

The architecture should avoid unnecessary dependencies and abstractions.

---

# 3. System Architecture

The application will be divided into three main responsibilities.

## 3.1. API Layer

Responsible for:

- Receiving HTTP requests.
- Validating request data.
- Handling file uploads.
- Returning structured responses.
- Exposing processing status.
- Managing human review requests.

Technology: FastAPI.

## 3.2. Application and Domain Layer

Responsible for:

- Document processing orchestration.
- Business rules.
- Document validation.
- Execution management.
- Database interactions.

The API layer must not contain LLM prompts or workflow implementation details.

## 3.3. AI Layer

Responsible for:

- Document classification.
- Information extraction.
- Validation workflow.
- Conditional routing.
- Human intervention.
- Final report generation.

Technology: LangGraph.

## 3.4. Architecture Diagram

```text
                 DOKUS
                     |
          +----------+----------+
          |                     |
       FRONTEND              BACKEND
       Nuxt                   FastAPI
          |                     |
          | HTTP/REST           |
          +-------------------->|
                                |
                         Application Layer
                                |
                         Domain / Services
                                |
                         LangGraph Workflow
                                |
                      +---------+---------+
                      |                   |
                   LLM API            PostgreSQL
                                      - Documents
                                      - Executions
                                      - Checkpoints
```

The frontend must communicate exclusively through the REST API.

It must not access LangGraph internals or interact directly with the LLM provider.

---

# 4. LangGraph Workflow

## 4.1. Workflow Overview

The document processing workflow will consist of the following nodes:

1. `classify_document`
2. `extract_information`
3. `validate_extraction`
4. `retry_extraction`
5. `human_review`
6. `apply_human_corrections`
7. `finalize`

### Workflow Diagram

```mermaid
flowchart TD
    A([START]) --> B[classify_document]
    B --> U{Category}
    U -->|unknown| G
    U -->|known category| C[extract_information]
    C --> D[validate_extraction]

    D --> E{Validation result}

    E -->|Valid| G[finalize]
    E -->|Invalid and retry available| F[retry_extraction]
    E -->|Invalid after retry| H[human_review]

    F --> D

    H --> I{Human decision}

    I -->|approve, with optional corrections| J[apply_human_corrections]
    I -->|reject| K[mark as rejected]

    J --> G
    G --> L([END])
    K --> L
```

## 4.2. Node Responsibilities

### classify_document

Identifies the document category.

Possible results:

- `contract`
- `invoice`
- `commercial_proposal`
- `unknown`

Routing is deterministic: an `unknown` document skips extraction and validation and goes straight to `finalize`. The execution ends as `completed` with `document_type = unknown`, a summary and no extracted fields. No human review is requested, because there is nothing to validate.

### extract_information

Uses an LLM to extract structured information based on the identified document category.

The extraction must follow predefined Pydantic schemas.

For every extracted field the LLM must also return an **evidence**: the literal quote from the document and the page it came from. Evidence is stored in `evidence` in the graph state.

### validate_extraction

Performs deterministic validation.

Examples:

- Evidence quote does not appear (after whitespace/case normalization) in the cited page. The field is flagged as an issue instead of being trusted.
- Required fields are missing.
- Invalid dates.
- Negative monetary values.
- Invalid tax identification: Brazilian CNPJ/CPF validated with their check digits.
- Cross-field consistency: end date after start date, invoice total equal to the sum of its items (when items exist), proposal expiration date after the document date (not after today's date).

### retry_extraction

Requests one additional extraction attempt when validation fails.

Retries must be limited to prevent infinite loops and unnecessary LLM costs.

### human_review

Interrupts the workflow when information cannot be reliably validated.

The interruption must preserve the workflow state through checkpointing.

### apply_human_corrections

Applies the submitted corrections without allowing subsequent LLM extraction to overwrite human decisions.

### finalize

Generates the final report, including a short summary written by the LLM from the already validated data (no extra classification or extraction call), and updates the execution status.

A rejected review decision does not pass through `finalize`: the run ends with the execution marked as `rejected`.

## 4.3. Shared Graph State

Use `TypedDict` to represent the internal workflow state.

```python
class DocumentState(TypedDict):
    document_id: str
    document_pages: list[str]  # text per page; a TXT file is a single page
    document_type: str | None

    extracted_data: dict | None
    validation_errors: list[str]
    evidence: list[dict]

    requires_review: bool
    review_decision: dict | None

    retry_count: int
    status: str
    final_report: dict | None
```

The graph state is responsible for sharing information between nodes.

Pydantic schemas should be used for validating external inputs and structured extraction outputs.

## 4.4. Conditional Routing

Workflow transitions must be explicit.

Example:

```python
def route_after_validation(state: DocumentState):
    if state["retry_count"] < 1 and state["validation_errors"]:
        return "retry_extraction"

    if state["validation_errors"]:
        return "human_review"

    return "finalize"
```

The workflow must use deterministic rules whenever possible instead of delegating every decision to the LLM.

## 4.5. Human-in-the-loop

Human intervention is one of the main technical features of the project.

When the system identifies an inconsistency:

1. The graph execution is interrupted.
2. The current state is persisted.
3. The frontend receives the review status.
4. The user reviews the extracted information.
5. The user approves the result (with optional corrections) or rejects it.
6. The backend resumes the workflow using the existing checkpoint.

Implementation:

- LangGraph `interrupt()`.
- PostgreSQL checkpointer.
- `thread_id` associated with the execution.
- `Command(resume=...)` for resuming execution.

Human corrections must be validated before being applied.

The system must prevent subsequent LLM operations from silently replacing human-approved values.

---

# 5. Backend Folder Structure

## 5.1. Repository layout

```text
dokus/
├── backend/
├── frontend/
├── docs/
├── samples/
├── .gitignore
└── README.md
```

## 5.2. Backend layout

The backend is an application, not a library: the code lives in `backend/app/` and is run as `uvicorn app.main:app`. It is not packaged.

The backend uses a layered structure.

```text
backend/
├── app/
│   ├── api/
│   │   ├── routes/
│   │   │   ├── documents.py
│   │   │   ├── executions.py
│   │   │   └── health.py
│   │   ├── dependencies.py
│   │   └── middleware.py
│   │
│   ├── core/
│   │   ├── config.py
│   │   ├── logging.py
│   │   └── exceptions.py
│   │
│   ├── domain/
│   │   ├── documents/
│   │   │   ├── schemas.py
│   │   │   ├── enums.py
│   │   │   └── validators.py
│   │   └── executions/
│   │       └── schemas.py
│   │
│   ├── services/
│   │   ├── document_service.py
│   │   └── document_parser.py
│   │
│   ├── ai/
│   │   ├── graph.py
│   │   ├── state.py
│   │   ├── nodes/
│   │   ├── prompts/
│   │   └── providers/
│   │
│   ├── repositories/
│   ├── models/
│   ├── db/
│   └── main.py
│
├── tests/
│   ├── unit/
│   ├── integration/
│   └── fixtures/
│
├── alembic/
├── storage/              # uploaded files (git-ignored)
├── pyproject.toml
├── .python-version
└── .env.example
```

Responsibilities:

- `api/`: HTTP endpoints only. No LLM prompts or workflow internals.
- `core/`: configuration, logging and shared exceptions.
- `domain/`: business rules and data contracts (schemas, enums, deterministic validators).
- `services/`: application-level operations (document parsing, execution management).
- `ai/`: LLM integrations and workflow orchestration (graph, state, nodes, prompts, providers).
- `repositories/`: database access.
- `models/`: database entities.
- `db/`: sessions and the LangGraph PostgreSQL checkpointer setup.

Avoid excessive abstraction. Introduce additional layers only when they solve an actual problem.

---

# 6. Frontend Structure

The frontend is a Nuxt 4 application rendered on the client only (`ssr: false`). It is an internal tool with no SEO requirement, so server-side rendering would only add a second server to run.

It follows the standard Nuxt directory structure. Components are grouped by subject in subfolders.

```text
frontend/
├── app/
│   ├── assets/
│   ├── components/
│   │   ├── documents/
│   │   ├── executions/
│   │   └── review/
│   ├── composables/          # API access and state
│   ├── layouts/
│   ├── pages/
│   ├── utils/
│   └── app.vue
├── shared/
│   └── types/                # API request and response types
└── nuxt.config.ts
```

Routing is file-based (`pages/`); there is no hand-written router.

Frontend responsibilities:

- Document upload.
- Document listing.
- Execution status visualization.
- Extracted data visualization.
- Human review.
- Processing history.

Use Vue 3 Composition API and TypeScript.

The frontend must consume the backend REST API through composables; pages and components do not call the API directly.

In development, Nuxt proxies `/api` to the FastAPI server (`nitro.devProxy`), so the backend needs no CORS configuration.

---

# 7. Database Design

Two primary application entities are sufficient.

## 7.1. Documents

| Field | Type | Description |
|---|---|---|
| id | UUID | Primary identifier |
| filename | VARCHAR | Original filename |
| file_path | VARCHAR | Stored file location |
| mime_type | VARCHAR | File content type |
| document_type | VARCHAR | Identified category |
| created_at | TIMESTAMP | Creation date |

## 7.2. Executions

### Status lifecycle

```text
pending -> running -> awaiting_review -> running -> completed
                  \-> completed                  \-> rejected
                  \-> failed                     \-> failed
```

Valid statuses: `pending`, `running`, `awaiting_review`, `completed`, `rejected`, `failed`. Allowed transitions are enforced by a pure function in `domain/executions`; an illegal transition (for example reviewing a `completed` execution) raises an error.

### Fields

| Field | Type | Description |
|---|---|---|
| id | UUID | Primary identifier |
| document_id | UUID | Associated document |
| thread_id | VARCHAR | LangGraph checkpoint identifier |
| status | VARCHAR | Execution status |
| extracted_data | JSONB | Extracted information |
| validation_errors | JSONB | Validation errors |
| review_data | JSONB | Human corrections |
| final_report | JSONB | Final result |
| model_usage | JSONB | Token and model information |
| created_at | TIMESTAMP | Execution start |
| completed_at | TIMESTAMP | Execution completion |

A document can have multiple executions.

The document has no `status` column of its own. Its status is derived from its latest execution, so there are never two states that can diverge.

`thread_id` equals the execution `id`, so a new execution of the same document starts a fresh graph.

LangGraph checkpoint data must be managed by the PostgreSQL checkpointer in its own tables, in the same database. The checkpointer creates them with its idempotent `setup()` call in the FastAPI `lifespan`. Alembic manages only `documents` and `executions` and must ignore the checkpointer tables during autogenerate.

Do not manually duplicate the entire graph state inside the application execution table.

---

# 8. REST API Specification

## 8.1. Endpoints

| Method | Endpoint | Responsibility |
|---|---|---|
| POST | `/api/documents` | Upload document and start processing |
| GET | `/api/documents` | List documents |
| GET | `/api/documents/{id}` | Retrieve document details |
| GET | `/api/executions/{id}` | Retrieve execution details |
| GET | `/api/executions/{id}/result` | Retrieve final result |
| GET | `/api/executions/{id}/review` | Values, issues, evidence and text of an execution awaiting review |
| POST | `/api/executions/{id}/review` | Submit human corrections, or a rejection with its reason |
| GET | `/api/health` | Health check |

## 8.2. Upload Flow

1. User uploads a document.
2. Backend validates the file: maximum 10 MB, only PDF and plain text, checked by content (not only extension or declared MIME type). A PDF with no extractable text (scanned) is rejected immediately with `422`.
3. File is stored on local disk under `backend/storage/uploads/<document_id>.<ext>`, using a server-generated name. The original filename is kept only in the database.
4. Document record is created.
5. Execution record is created.
6. Workflow is scheduled.
7. API returns HTTP 202 Accepted.
8. Frontend polls the execution endpoint.

The upload accepts an optional `Idempotency-Key` header. A repeated key returns the Document created by the first request, with the same 202 shape, and schedules no workflow.

## 8.3. Execution Response

Example:

```json
{
  "id": "execution-uuid",
  "status": "awaiting_review",
  "document_type": "contract",
  "issues": [
    {
      "field": "expiration_date",
      "reason": "Could not identify a valid date",
      "extracted_value": null
    }
  ]
}
```

## 8.4. Human Review Request

Example:

```json
{
  "corrections": {
    "expiration_date": "2027-12-31"
  },
  "decision": "approve"
}
```

`decision` is either `approve` or `reject`:

- `approve` accepts optional `corrections` (a map of field name to value).
- `reject` accepts no corrections and ends the execution as `rejected`.

The backend must validate the submitted corrections (category schema plus deterministic rules) before resuming the graph. If the corrections are still invalid, the API returns `422` and the graph is **not** resumed: the execution stays in `awaiting_review`.

The frontend must never submit arbitrary internal LangGraph state.

## 8.5. Asynchronous Processing

Concurrency and recovery rules:

- Submitting a review moves the execution from `awaiting_review` to `running` with an atomic `UPDATE ... WHERE status = 'awaiting_review'`. Only the request that changes a row resumes the graph; a second concurrent or repeated submission receives `409 Conflict`.
- On application startup, executions left in `running` or `pending` are marked `failed` with reason `interrupted`. They are not rescheduled. This only keeps the stored state honest; the limitation below stays documented.

For the MVP, use FastAPI `BackgroundTasks`.

The API should return immediately while the workflow executes in the background.

The whole backend is asynchronous: FastAPI, SQLAlchemy 2 async (with `psycopg` v3) and `AsyncPostgresSaver`. The connection pool is created in the FastAPI `lifespan`. The background task opens its own database session; it never reuses the request session.

Important limitation:

`BackgroundTasks` is not a durable job queue. If the application process stops unexpectedly, an unfinished task may be lost.

LangGraph checkpointing preserves graph state but does not independently guarantee automatic task rescheduling.

This limitation must be documented. A persistent queue and dedicated worker are potential future improvements.

---

# 9. MVP Features

## Dashboard

- Total processed documents.
- Completed executions.
- Documents awaiting review.
- Recent documents.

## Document Upload

- Drag-and-drop upload.
- File validation.
- Processing status.
- Execution history.

## Analysis Results

- Document classification.
- Generated summary.
- Extracted fields.
- Evidence and source pages.
- Detected inconsistencies.

## Human Review

- Editable extracted fields.
- Original extracted values.
- Validation explanations.
- Approval and workflow resumption.

## Out of Scope

- Authentication.
- Multi-tenancy.
- OCR.
- Vector databases.
- RAG.
- Complex agent collaboration.
- WhatsApp integration.
- Payments.
- Advanced permissions.

RAG is intentionally excluded because the MVP processes the supplied document directly. Vector retrieval would introduce complexity without solving a necessary problem.

---

# 10. Testing and Evaluation

Testing must cover both deterministic application behavior and non-deterministic LLM outputs.

## 10.1. Unit Tests

- Document classification.
- Pydantic schema validation.
- Required field validation.
- Invalid date detection.
- Conditional routing.
- Retry limits.
- Human correction application.

## 10.2. Integration Tests

- Complete upload-to-processing workflow.
- Unknown document classification.
- Incomplete extraction.
- Extraction retry.
- Human review interruption.
- Checkpoint resumption.
- LLM provider failure.

Use a `FakeLLMProvider` with canned responses for deterministic automated tests. Real provider calls are never made in automated tests.

Unit tests need no database. Integration tests run against a real local PostgreSQL (the checkpointer cannot run on SQLite) and are marked `integration`, so they can be run separately (`pytest -m integration`).

## 10.3. AI Evaluation

Create a small dataset of 9 to 12 **synthetic** sample documents with expected outputs, stored in `samples/`. No real documents are used, for privacy.

- Written in Brazilian Portuguese (code, field names and documentation stay in English).
- `.txt` files plus PDFs generated by a script.
- Coverage: 2 to 3 per category, at least 2 `unknown`, and at least 2 trap cases (for example a CNPJ with a wrong check digit, inconsistent dates).
- Each sample has an `.expected.json` file.

The evaluation is run manually with `uv run python -m app.evals`, which uses the real provider and writes a Markdown report with the metrics below. It never runs in CI, to avoid spending the free API quota.

| Metric | Evaluation |
|---|---|
| Classification Accuracy | Correct document category |
| Field Extraction Accuracy | Correct extracted values |
| Evidence Accuracy | Evidence matches the source document |
| Validation Precision | Correct identification of inconsistencies |
| Processing Latency | Processing duration |
| Token Usage | Cost per document |

LLM-reported confidence must not be treated as a calibrated probability of correctness.

Evidence verification, deterministic validation and evaluation against known examples are more useful indicators.

---

# 11. Observability and Logging

The goal is to make workflow execution observable and debugging possible without leaking document contents or secrets.

## 11.1. Log format

- Structured JSON, one object per line, written to stdout (12-factor). Implemented with the standard `logging` module plus a small JSON formatter in `core/logging.py`; no extra logging dependency.
- Level configurable via `LOG_LEVEL`.
- Timestamps are ISO 8601 in UTC.

## 11.2. HTTP access log

One `INFO` line per request, written by a pure ASGI middleware (`api/middleware.py`) after the response is sent:

| Field | Description | Example |
|---|---|---|
| `timestamp` | Exact date and time, ISO 8601 (UTC) | `2026-12-20T18:04:00Z` |
| `level` | Event severity | `INFO`, `ERROR` |
| `request_id` | Unique request identifier | `f47ac10b-58cc-4372-a567-0e02b2c3d479` |
| `method` | HTTP verb | `POST` |
| `path` | Route path, without query string | `/api/documents` |
| `status_code` | HTTP response code | `202`, `404`, `500` |
| `duration_ms` | Total processing time in milliseconds | `42.5` |
| `client_ip` | Origin IP address | `192.168.1.10` |

Rules:

- `request_id` is taken from the incoming `X-Request-ID` header when present and valid, otherwise generated (UUID4). It is always returned in the `X-Request-ID` response header.
- `request_id` is stored in a `contextvar`, so every log line emitted during the request carries it, including logs from services and the graph.
- `path` never includes the query string.
- `client_ip` is `request.client.host`. Proxy headers (`X-Forwarded-For`) are only trusted if explicitly configured.
- Level by outcome: `INFO` for 1xx-3xx, `WARNING` for 4xx, `ERROR` for 5xx and unhandled exceptions (with stack trace). `GET /api/health` is logged at `DEBUG` to avoid noise.

## 11.3. Workflow log events

Events emitted by the background workflow carry the `request_id` of the request that started it, plus:

- `execution_id` and `document_id`.
- `node`: current workflow node.
- `status`: execution status.
- `llm_provider` and `llm_model`.
- `input_tokens` and `output_tokens`.
- `duration_ms` per node and per execution.
- `retry_count`.
- Errors: error type and message, plus a stack trace at `ERROR`.

## 11.4. What must never be logged

- Document contents or extracted values.
- Human corrections.
- API keys, credentials, or database URLs with passwords.
- Request or response bodies, uploaded file contents, query strings.

Identifiers (IDs, node names, counts, field names) are enough to debug.

---

# 12. Architecture Decision Records (ADR)

The repository should contain the following architecture decisions.

| ADR | Decision |
|---|---|
| 001 | LangGraph as the workflow orchestration engine |
| 002 | PostgreSQL for application persistence and graph checkpoints |
| 003 | Pydantic for structured contracts and validation |
| 004 | Human-in-the-loop for inconsistent information |
| 005 | Separation between domain logic and AI infrastructure |
| 006 | Provider-agnostic LLM abstraction, Gemini as the initial provider |

Each ADR should explain:

- Context.
- Problem.
- Decision.
- Alternatives considered.
- Consequences.

---

# 13. Implementation Plan

Estimated completion: 5 days.

## Day 1 — Backend Foundation

- Create repository and folder structure.
- Configure FastAPI.
- Configure a local PostgreSQL database (Docker Compose may be added later).
- Configure SQLAlchemy and Alembic.
- Implement document upload.
- Implement PDF/TXT text extraction.
- Create database entities and migrations.

**Deliverable:** functional document upload API.

## Day 2 — LangGraph Workflow

- Configure the LLM provider abstraction with Gemini as the first implementation.
- Create Pydantic document schemas.
- Implement document classification.
- Implement structured information extraction.
- Create shared graph state.
- Implement workflow nodes.
- Configure graph transitions.

**Deliverable:** working document processing workflow.

## Day 3 — Validation and Human Review

- Implement deterministic validation.
- Implement limited extraction retry.
- Configure PostgreSQL checkpointer.
- Implement workflow interruption.
- Implement human correction.
- Implement workflow resumption.
- Create review API endpoints.

**Deliverable:** complete stateful workflow with human intervention.

## Day 4 — Nuxt Frontend

- Create application layout.
- Implement dashboard.
- Implement document upload.
- Implement execution monitoring.
- Implement analysis results.
- Implement human review interface.

**Deliverable:** functional full-stack application.

## Day 5 — Quality and Presentation

- Create unit and integration tests.
- Build evaluation dataset.
- Add execution logs and metrics.
- Document architecture decisions.
- Prepare README.
- Add screenshots.
- Record short demonstration video.
- Prepare deployment (including a Docker Compose setup).

**Deliverable:** portfolio-ready GitHub repository.

---

# 14. GitHub Presentation

Repository name:

`dokus`

Suggested description:

> A stateful document intelligence system built with Python, LangGraph, FastAPI and Nuxt, featuring structured extraction, deterministic validation and human-in-the-loop workflows.

Suggested README structure:

1. Overview
2. Features
3. Architecture
4. Workflow Diagram
5. Technology Stack
6. Installation
7. Environment Variables
8. API Documentation
9. Testing and Evaluation
10. Architecture Decisions
11. Limitations
12. Future Improvements

The repository should use English for documentation, code, variables and commit messages.

A short demonstration video should show:

1. Uploading a document.
2. Automatic classification.
3. Structured information extraction.
4. Detection of an inconsistency.
5. Human correction.
6. Workflow resumption.
7. Final report.

---

# 15. Technical Interview Objectives

After completing the project, the developer should be able to explain:

1. Why LangGraph instead of a simple sequence of LLM calls?
2. What is the difference between graph state and conversational memory?
3. How does checkpointing and workflow resumption work?
4. How can hallucinations be reduced during structured extraction?
5. When should Pydantic and deterministic validation be used?
6. Why is RAG unnecessary for this particular use case?
7. How can retries and inference costs be controlled?
8. How can non-deterministic workflows be tested?
9. What are the limitations of in-process background execution?
10. How should human corrections be protected from subsequent model operations?

---

# 16. Final Scope

The final MVP must include:

- Python + FastAPI backend.
- LangGraph orchestration.
- LangChain only where useful.
- Nuxt 4 + TypeScript frontend.
- PostgreSQL persistence.
- PostgreSQL graph checkpointing.
- PDF/TXT processing.
- Document classification.
- Structured information extraction.
- Deterministic validation.
- Human-in-the-loop.
- Workflow resumption.
- Automated tests.
- Basic AI evaluation.
- Observability.
- Technical documentation.

**Primary objective:** demonstrate practical AI Engineering, stateful workflow orchestration, backend architecture and full-stack integration in a compact portfolio project.

The project should prioritize technical depth over feature quantity.
