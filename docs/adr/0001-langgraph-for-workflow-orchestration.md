# LangGraph as the workflow orchestration engine

Status: accepted

## Context

Processing a Document is a multi-step flow with branches: classify, extract, validate, retry once, pause for a person, then either resume or end. The pause can last hours, and the process may restart while it lasts.

## Problem

A plain sequence of LLM calls in a function cannot pause midway and resume later without us building our own persistence, and routing logic spread across `if` statements is hard to read, test and extend.

## Decision

Model the flow as a LangGraph `StateGraph` (`backend/app/ai/graph.py`) with seven nodes: `classify_document`, `extract_information`, `validate_extraction`, `retry_extraction`, `human_review`, `apply_human_corrections` and `finalize`. Routing is deterministic Python (`route_after_classification`, `route_after_validation`, `route_after_review`), never decided by the LLM. `human_review` uses LangGraph's `interrupt()` and the run is resumed with `Command(resume=...)`. The graph state is a `TypedDict` (`DocumentState`). We use LangGraph without LangChain: the only model integration is our own `LLMProvider` ([ADR 0006](0006-provider-agnostic-llm-abstraction.md)).

## Alternatives considered

- **Hand-written async function with a state table.** Fewer dependencies, but pause/resume, checkpointing and the retry loop would be code we write and maintain ourselves.
- **A durable workflow engine such as Temporal.** Stronger guarantees, but a separate service to run, which is out of proportion for a portfolio project (see the limitations in the README).
- **LangChain chains or agents.** The flow is a fixed graph, not an open-ended agent loop, and LangChain adds an abstraction layer we do not need.

## Consequences

- Pause for review and resume come from `interrupt()` plus a checkpointer ([ADR 0002](0002-postgresql-for-app-data-and-checkpoints.md)) instead of custom code.
- The flow is visible as a graph and each node is a small function that can be tested with a fake provider.
- We take on the LangGraph dependency and its API churn, and the state must stay serialisable (hence a `TypedDict` of JSON-friendly values).
- LangGraph preserves state but does not reschedule work: the process that runs the graph is still a FastAPI background task (see the README limitations).
