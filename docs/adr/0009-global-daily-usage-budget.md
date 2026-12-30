# Cap LLM spending with a global, approximate usage budget

Status: accepted

## Context

Dokus has no authentication. If it is exposed with the owner's API key, repeated uploads or reprocessing spend without bound. Token usage is recorded per Execution only after it stops, so work in flight is not counted.

## Decision

One usage budget for the whole app, over the last 24 hours (by Execution creation time): 500,000 tokens by default, set by `DAILY_TOKEN_BUDGET`, `0` turns it off. It counts recorded usage, including that of failed Executions, plus a fixed reservation of 10,000 tokens for each `pending` or `running` Execution. It is checked only where new Executions start (upload and reprocess), which answer `429`. Review decisions, `Idempotency-Key` repeats and reads are not blocked.

## Alternatives considered

- **Per-client limits.** Needs a way to identify clients, which a demonstration without authentication does not have.
- **Check before every LLM call.** Cuts Executions halfway after their tokens are already spent.
- **A ledger table with one row per call.** More exact, at the cost of new schema for a safety net.
- **Count Executions instead of tokens.** Tokens are what costs money, and documents differ widely in size.

## Consequences

- The budget can be exceeded slightly: the reservation is an estimate and simultaneous requests may both pass.
- Tokens of a request that fails at the provider are never seen.
- One heavy user blocks everyone for up to 24 hours.
