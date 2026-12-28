# Wait out LLM rate limits and overload inside the provider

Status: accepted

## Context

Dokus is currently a demonstration and runs on the Gemini free tier, which allowed 15 requests per minute when tested. One Execution makes up to four calls, so a handful of uploads in the same minute exceeds the limit. Gemini also answers `503 UNAVAILABLE` when the model is in high demand.

## Problem

The provider retried a `429` after 0.5 s and 1.5 s, while Gemini asked for 10 to 41 s. Both retries were spent inside the same window and the Execution failed. The same short waits also ran out on a `503`.

## Decision

On a `429`, wait the `retryDelay` that Gemini sends in the error (`google.rpc.RetryInfo`), capped at 60 s and never shorter than the usual backoff. On a `503`, wait 5 s and then 15 s. Other transient errors keep the usual 0.5 s and 1.5 s. The number of attempts stays at three. The execution timeout is raised from 900 to 1200 s to cover the longer worst case.

## Alternatives considered

- **Limit the request rate inside the application** to stay under the quota. Avoids the error, but adds shared state and depends on a quota value that varies by model and plan.
- **Move to the paid tier.** Removes most of the problem, at a cost a demonstration does not justify.

## Consequences

- A document can take a minute or more longer under load instead of failing.
- An overload that lasts longer than about 20 s still fails the Execution.
- It is not a guarantee: with many simultaneous uploads, or when the daily quota is exhausted, the three attempts still run out and the Execution fails. Lowering `MAX_CONCURRENT_EXECUTIONS` reduces the pressure.
- A waiting call keeps its worker thread and its execution slot.
- Revisit if the project stops being a demonstration.
