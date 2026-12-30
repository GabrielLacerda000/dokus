# Provider-agnostic LLM abstraction, Gemini first

Status: accepted

## Context

The workflow needs structured output from an LLM at four points (classification, extraction, retry and the final summary). The free tier of Gemini is enough for a portfolio project, but providers and models change quickly.

## Problem

Calling a vendor SDK from the nodes ties the workflow to one provider and makes tests depend on the network and on quota.

## Decision

Define a small `LLMProvider` protocol (`app/ai/providers/llm.py`) with one method, `generate_structured(prompt, schema, system=..., max_output_tokens=...)`, returning the parsed Pydantic object and token usage. A response cut off at `max_output_tokens` is an `LLMProviderError`. The provider is selected by `LLM_PROVIDER`, `LLM_API_KEY` and `LLM_MODEL` through `build_llm_provider`. `GeminiProvider` (official `google-genai` SDK, JSON output with the Pydantic schema) is the only real implementation; it retries transient errors (HTTP 429, server errors, timeouts) up to two times (waits are described in [ADR 0007](0007-wait-out-llm-rate-limits.md)) and wraps failures in `LLMProviderError`. Tests use `FakeLLMProvider`, which replays canned responses. The provider is synchronous and called from nodes through `asyncio.to_thread`.

## Alternatives considered

- **Call the Gemini SDK directly in the nodes.** Less code, but not testable without the network.
- **LangChain chat models.** Gives many providers at once, but pulls in a large dependency for one method and one implementation.
- **A multi-provider library such as LiteLLM.** Possible later, behind the same protocol.

## Consequences

- Adding a provider means one class and one branch in the factory; the graph does not change.
- Unit and integration tests never call a real model.
- The abstraction only covers structured generation. Provider-specific features (tool calling, streaming, caching) are deliberately not exposed.
- An unknown `LLM_PROVIDER` or a missing `LLM_API_KEY` is not detected at startup: the Execution fails when it runs.
- Free-tier rate limits apply to the manual evaluation and to real use.
