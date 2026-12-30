# Cap LLM spending with a global, approximate usage budget

Status: accepted

## Context

Dokus has no authentication. If it is exposed with the owner's API key, repeated uploads or reprocessing spend without bound. Token usage is recorded per Execution only after it stops, so work in flight is not counted.

## Decision

One usage budget for the whole app, over the last 24 hours (by Execution creation time): 500,000 tokens by default, set by `DAILY_TOKEN_BUDGET`, `0` turns it off. It counts recorded usage, including that of failed Executions and of discarded (truncated or unreadable) responses, plus a fixed reservation of 35,000 tokens for each `pending` or `running` Execution. It is checked only where new Executions start (upload and reprocess), which answer `429`. Review decisions, `Idempotency-Key` repeats and reads are not blocked. Before saving a new Execution, the request takes a PostgreSQL advisory lock for the transaction and checks again.

## Alternatives considered

- **Per-client limits.** Needs a way to identify clients, which a demonstration without authentication does not have.
- **Reservation proportional to the Document.** Fairer to small documents, but needs the size stored on each Execution. A fixed reservation only holds while an Execution is unfinished.
- **Check before every LLM call.** Cuts Executions halfway after their tokens are already spent.
- **A ledger table with one row per call.** More exact, at the cost of new schema for a safety net.
- **Count Executions instead of tokens.** Tokens are what costs money, and documents differ widely in size.

## Consequences

- The budget can be exceeded: the reservation covers a long Document on the normal path, not a retry or an output near the cap.
- With the default budget, about 15 Executions can be unfinished at once, however small their Documents.
- Tokens of a request that gets no response from the provider are never seen.
- All of an Execution's usage is dated by its creation, so the summary written after a Review older than 24 hours does not count. It is one short call, not worth a new column.
- One heavy user blocks everyone for up to 24 hours.
