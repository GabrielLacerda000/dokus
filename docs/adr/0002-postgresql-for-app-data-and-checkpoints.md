# PostgreSQL for application data and graph checkpoints

Status: accepted

## Context

The app stores Documents and Executions, and the LangGraph workflow must keep its state between the moment it pauses for Review and the moment it resumes.

## Problem

We need durable storage for both. Using separate stores means more infrastructure to run and two places where a pause can be lost or drift out of sync.

## Decision

Use one PostgreSQL database for both. Application tables (`documents`, `executions`) are created with SQLAlchemy 2 (async, `psycopg` v3) and Alembic migrations. Graph checkpoints are written by `langgraph-checkpoint-postgres` (`AsyncPostgresSaver`) into the same database, with its own tables (`checkpoints`, `checkpoint_blobs`, `checkpoint_writes`, `checkpoint_migrations`) created idempotently by the saver's `setup()` at startup. Alembic is configured to ignore those tables. The checkpointer thread id is the Execution id. Uploaded files are stored on local disk, not in the database; only their path is stored.

## Alternatives considered

- **SQLite.** Easy to set up, but the async story and the LangGraph Postgres checkpointer are first-class on PostgreSQL, and the target setup is closer to a real deployment.
- **In-memory checkpointer.** Used only by the manual evaluation (`app.evals`), where nothing needs to survive a restart. It would lose every paused Review on restart.
- **A separate store for checkpoints (Redis, a second database).** More moving parts for no benefit at this scale.

## Consequences

- A run paused for Review survives a process restart: the state is in PostgreSQL, so the Review can still be submitted afterwards.
- Anyone running the project needs a local PostgreSQL and a created database; there is no zero-setup mode (Docker Compose is a listed future improvement).
- The saver owns its tables, so schema changes to them follow the library, not our migrations.
- Integration tests run against a real PostgreSQL, in a temporary schema (`DATABASE_SCHEMA`) that is created and dropped per test session.
