# Human-in-the-loop for data that validation cannot resolve

Status: accepted

## Context

Even with validation and one retry, an extraction can still contain Issues, for instance because the document itself is inconsistent (a trap sample has an end date before the start date).

## Problem

Failing the Execution throws away useful work, and silently accepting bad data defeats the purpose of validating. A second model call is not a reliable arbiter either.

## Decision

After one retry (`MAX_RETRIES = 1`) a still-invalid extraction goes to `human_review`, which pauses the graph with `interrupt()`. The Execution becomes `awaiting_review` and exposes its Issues through the API. A person submits a Decision through `POST /api/executions/{id}/review`:

- `approve`, with optional Corrections, resumes the graph through `apply_human_corrections` and then `finalize`.
- `reject` ends the Execution as `rejected`.

The endpoint validates Corrections (category schema plus validators) before resuming, and answers `422` without resuming if they are invalid. The `awaiting_review` to `running` change is an atomic conditional `UPDATE`, so only one submission wins and the others get `409`. Corrections are final: `apply_human_corrections` runs after extraction and `finalize` only writes the summary, so later model output cannot overwrite them. The frontend never submits raw graph state.

## Alternatives considered

- **Fail the Execution on any Issue.** Simple, but a person could fix most of these in seconds.
- **Retry the LLM until the data is valid.** Unbounded cost and no guarantee; the retry is capped at one.
- **Accept and flag.** Leaves wrong data in the result with only a warning.

## Consequences

- Review is part of the normal lifecycle; `awaiting_review` is not an error and those Executions are left alone by the startup sweep.
- Approving without corrections accepts the extraction as it is, Issues included. Fields supplied by a person are listed in the result as `human_provided_fields`.
- A Correction removes the model's Evidence for that field, since the quote no longer supports the human value.
- Reviewers currently see the Issues and their extracted values, not the whole extraction, until the Execution completes.
