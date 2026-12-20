# DocFlow AI — Technical Specification

> **Document Intelligence Workflow**
>
> A stateful document processing system built with Python, LangGraph, FastAPI and Vue 3.

| Information | Value |
|---|---|
| Project | DocFlow AI |
| Type | AI Engineering Portfolio |
| Estimated development | 3–5 days |
| Backend | Python + FastAPI |
| AI orchestration | LangGraph |
| Frontend | Vue 3 + TypeScript |
| Database | PostgreSQL |

---

# 1. Project Overview

## 1.1. Purpose

DocFlow AI is an intelligent document processing application capable of receiving documents, understanding their content, extracting structured information, validating results and requesting human intervention when inconsistencies are detected.

The primary objective is to demonstrate practical AI Engineering concepts, software architecture decisions and backend development skills.

The project is not intended to become a full SaaS product. Its scope is deliberately limited to a functional, well-tested and well-documented portfolio application.

## 1.2. Problem

Companies receive documents in different formats and frequently need to manually identify important information, verify data and organize extracted results.

This process is repetitive, time-consuming and susceptible to human error.

## 1.3. Solution

DocFlow AI automates document processing through a controlled workflow powered by LangGraph.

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
| LLM Integration | LangChain | Integrations when useful |
| Validation | Pydantic | Schemas and data contracts |
| Database | PostgreSQL | Application persistence |
| ORM | SQLAlchemy | Database access |
| Migrations | Alembic | Database schema management |
| Checkpointing | LangGraph PostgreSQL Checkpointer | Workflow persistence |
| Frontend | Vue 3 + TypeScript | User interface |
| Build Tool | Vite | Frontend development |
| Backend Tests | Pytest | Automated testing |
| Frontend Tests | Vitest | Component testing |

## 2.1. LLM Provider

Use an LLM through an external API, initially choosing either OpenAI or Anthropic.

The provider integration should be isolated behind a small abstraction to facilitate future model replacement.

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
                 DOCFLOW AI
                     |
          +----------+----------+
          |                     |
       FRONTEND              BACKEND
       Vue 3                  FastAPI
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
    B --> C[extract_information]
    C --> D[validate_extraction]

    D --> E{Validation result}

    E -->|Valid| G[finalize]
    E -->|Invalid and retry available| F[retry_extraction]
    E -->|Invalid after retry| H[human_review]

    F --> D

    H --> I{Human decision}

    I -->|Corrections submitted| J[apply_human_corrections]
    I -->|Rejected| K[mark as rejected]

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

### extract_information

Uses an LLM to extract structured information based on the identified document category.

The extraction must follow predefined Pydantic schemas.

### validate_extraction

Performs deterministic validation.

Examples:

- Required fields are missing.
- Invalid dates.
- Negative monetary values.
- Invalid tax identification formats.
- Inconsistent information.

### retry_extraction

Requests one additional extraction attempt when validation fails.

Retries must be limited to prevent infinite loops and unnecessary LLM costs.

### human_review

Interrupts the workflow when information cannot be reliably validated.

The interruption must preserve the workflow state through checkpointing.

### apply_human_corrections

Applies the submitted corrections without allowing subsequent LLM extraction to overwrite human decisions.

### finalize

Generates the final report and updates the execution status.

## 4.3. Shared Graph State

Use `TypedDict` to represent the internal workflow state.

```python
class DocumentState(TypedDict):
    document_id: str
    document_text: str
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
5. The user submits corrections or rejects the result.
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

```text
backend/
├── app/
│   ├── api/
│   │   ├── routes/
│   │   │   ├── documents.py
│   │   │   ├── executions.py
│   │   │   └── health.py
│   │   └── dependencies.py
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
│   │   ├── document_parser.py
│   │   └── document_service.py
│   │
│   ├── ai/
│   │   ├── graph.py
│   │   ├── state.py
│   │   ├── nodes/
│   │   │   ├── classify.py
│   │   │   ├── extract.py
│   │   │   ├── validate.py
│   │   │   ├── review.py
│   │   │   └── finalize.py
│   │   ├── prompts/
│   │   │   ├── classification.py
│   │   │   └── extraction.py
│   │   └── providers/
│   │       └── llm.py
│   │
│   ├── repositories/
│   │   ├── document_repository.py
│   │   └── execution_repository.py
│   │
│   ├── models/
│   │   ├── document.py
│   │   └── execution.py
│   │
│   ├── db/
│   │   ├── session.py
│   │   └── checkpoint.py
│   │
│   └── main.py
│
├── tests/
│   ├── unit/
│   │   ├── test_classification.py
│   │   ├── test_extraction.py
│   │   └── test_validation.py
│   ├── integration/
│   │   ├── test_document_workflow.py
│   │   └── test_human_review.py
│   └── fixtures/
│
├── alembic/
├── pyproject.toml
└── .env.example
```

The project should maintain clear separation between:

- `ai/`: LLM integrations and workflow orchestration.
- `domain/`: business rules and data contracts.
- `services/`: application-level operations.
- `repositories/`: database access.
- `api/`: HTTP endpoints.
- `models/`: database entities.

Avoid excessive abstraction. Introduce additional layers only when they solve an actual problem.

---

# 6. Frontend Structure

```text
frontend/
├── src/
│   ├── components/
│   │   ├── documents/
│   │   ├── executions/
│   │   ├── review/
│   │   └── ui/
│   │
│   ├── composables/
│   ├── pages/
│   ├── services/
│   ├── types/
│   ├── layouts/
│   └── router/
│
├── package.json
└── vite.config.ts
```

Frontend responsibilities:

- Document upload.
- Document listing.
- Execution status visualization.
- Extracted data visualization.
- Human review.
- Processing history.

Use Vue 3 Composition API and TypeScript.

The frontend must consume the backend REST API through a dedicated service layer.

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
| status | VARCHAR | Current status |
| created_at | TIMESTAMP | Creation date |

## 7.2. Executions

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

LangGraph checkpoint data must be managed by the PostgreSQL checkpointer in its own tables.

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
| POST | `/api/executions/{id}/review` | Submit human corrections |
| GET | `/api/health` | Health check |

## 8.2. Upload Flow

1. User uploads a document.
2. Backend validates file type and size.
3. File is stored.
4. Document record is created.
5. Execution record is created.
6. Workflow is scheduled.
7. API returns HTTP 202 Accepted.
8. Frontend polls the execution endpoint.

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

The backend must validate the submitted corrections before resuming the graph.

The frontend must never submit arbitrary internal LangGraph state.

## 8.5. Asynchronous Processing

For the MVP, use FastAPI `BackgroundTasks`.

The API should return immediately while the workflow executes in the background.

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

Use mocked LLM responses for deterministic automated tests.

## 10.3. AI Evaluation

Create a small dataset of sample documents with expected outputs.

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

# 11. Observability

The system should record:

- Execution ID.
- Document ID.
- Current workflow node.
- Execution status.
- LLM provider.
- Model identifier.
- Input and output token usage.
- Processing duration.
- Retry count.
- Errors.

Avoid logging full document contents, API keys or sensitive extracted information.

The goal is to make workflow execution observable and debugging possible.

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
- Configure PostgreSQL.
- Configure SQLAlchemy and Alembic.
- Implement document upload.
- Implement PDF/TXT text extraction.
- Create database entities and migrations.

**Deliverable:** functional document upload API.

## Day 2 — LangGraph Workflow

- Configure LLM provider.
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

## Day 4 — Vue Frontend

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
- Prepare deployment.

**Deliverable:** portfolio-ready GitHub repository.

---

# 14. GitHub Presentation

Repository name:

`docflow-ai`

Suggested description:

> A stateful document intelligence system built with Python, LangGraph, FastAPI and Vue 3, featuring structured extraction, deterministic validation and human-in-the-loop workflows.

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
- Vue 3 + TypeScript frontend.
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
docflow-ai/
├── backend/
│   ├── app/
│   ├── tests/
│   ├── pyproject.toml
│   └── .python-version
│
├── docs/
├── samples/
├── .gitignore
└── README.md


backend will follow a modular strucuture

like this

frontend/
└── src/
    ├── app/
    │   ├── router/
    │   └── layouts/
    │
    ├── modules/
    │   ├── documents/
    │   │   ├── components/
    │   │   ├── composables/
    │   │   ├── services/
    │   │   ├── types/
    │   │   └── pages/
    │   │
    │   ├── executions/
    │   │   ├── components/
    │   │   ├── composables/
    │   │   ├── services/
    │   │   ├── types/
    │   │   └── pages/
    │   │
    │   └── review/
    │       ├── components/
    │       ├── composables/
    │       ├── services/
    │       ├── types/
    │       └── pages/
    │
    ├── shared/
    │   ├── components/
    │   ├── composables/
    │   ├── utils/
    │   └── types/
    │
    ├── assets/
    └── main.ts