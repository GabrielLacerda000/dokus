# Separation between domain logic and AI infrastructure

Status: accepted

## Context

The project mixes business rules (what a valid invoice is, which status changes are legal) with infrastructure that changes often and is hard to test (LangGraph, prompts, an LLM provider).

## Problem

If the rules live inside graph nodes or prompts, they can only be tested through the model, and swapping the framework or the provider means rewriting them.

## Decision

Keep strict layers under `backend/app/`:

- `api/` has the routes and HTTP schemas only. No prompts, no graph internals.
- `domain/` has enums, Pydantic schemas, the Execution status machine, `route_after_validation`, the validators and the corrections logic. It imports nothing from `ai/`, `api/` or the database.
- `services/` orchestrates: document parsing, upload, running and resuming Executions.
- `repositories/`, `models/` and `db/` hold SQLAlchemy access, the entities, sessions and the checkpointer setup.
- `ai/` has the graph, state, nodes, prompts and providers. Nodes are thin: they call the LLM or delegate to `domain/`.

## Alternatives considered

- **Put validation in the nodes.** Fewer files, but the rules would only run inside the graph.
- **A single `app` module per feature.** Quicker to start, but it blurs what is stable domain knowledge and what is replaceable infrastructure.

## Consequences

- The deterministic rules are unit-tested with no database, graph or LLM.
- The graph can be exercised with a fake provider, and the eval harness reuses the same graph without a database.
- More files and some indirection for a small codebase. The cost is accepted to keep the rules independent.
- The boundary relies on discipline: nothing but code review stops `domain/` from importing `ai/`.
