# Pydantic for external contracts, deterministic code for business validation

Status: accepted

## Context

Data crosses several boundaries: HTTP requests, LLM structured output, and the data a reviewer submits as Corrections. An LLM can return plausible but wrong values, for example an invalid CNPJ or an end date before the start date.

## Problem

Schema validation tells us a value has the right shape, not that it is right. We need a clear rule for what Pydantic checks and what plain code checks, and we must not let the model grade itself.

## Decision

- **Pydantic** defines the contracts at the edges: the API request/response models (`app/api/schemas.py`), the per-category data models (`ContractData`, `InvoiceData`, `CommercialProposalData`) and the structured outputs asked from the LLM (`app/ai/schemas.py`). Dates stay as ISO strings on purpose, so a model-produced `2024-13-45` becomes an Issue instead of a parse failure.
- **Deterministic validators** in `app/domain/documents/validators.py` decide whether the content is acceptable: required fields, valid dates and amounts, CNPJ/CPF check digits, contract and proposal date order, invoice total equal to the sum of items, and that each Evidence quote appears on the cited page.
- The graph state itself is a plain `TypedDict`, not a Pydantic model.
- Corrections are validated with the same two layers (category schema, then the validators on the merged data) before the graph is resumed.

## Alternatives considered

- **Ask the LLM to validate its own output.** Non-deterministic and unverifiable; it can confirm its own mistake.
- **Pydantic validators for everything.** Mixes "malformed" with "suspicious" and would reject the whole extraction instead of reporting which field is wrong and why.
- **Pydantic for graph state.** Adds validation overhead on every node update for data we already control; a `TypedDict` is enough.

## Consequences

- Every Issue has a field, a reason and the extracted value, which is exactly what a reviewer needs.
- Validation is cheap and fully unit-testable without an LLM.
- Rules are Brazil-specific (CNPJ/CPF) and written by hand; new document categories need new rules.
- LLM-reported confidence is not used as a measure of correctness.
