"""Runs the workflow graph directly on a parsed sample (no database, no checkpointer)."""

import time
from typing import Any

from langgraph.checkpoint.memory import MemorySaver

from app.ai.graph import build_graph, initial_state
from app.ai.nodes.finalize import FALLBACK_SUMMARY
from app.ai.providers.llm import LLMProvider, LLMProviderError
from app.core.config import MAX_DOCUMENT_CHARS
from app.evals.dataset import Sample
from app.evals.metrics import SampleResult
from app.services.document_parsing import parse_document

MAX_SAMPLE_BYTES = 10 * 1024 * 1024


async def run_sample(graph: Any, sample: Sample, *, thread_id: str | None = None) -> SampleResult:
    started = time.perf_counter()
    pages: list[str] = []
    try:
        pages = parse_document(
            sample.path.read_bytes(), max_bytes=MAX_SAMPLE_BYTES, max_chars=MAX_DOCUMENT_CHARS
        ).pages
        config = {"configurable": {"thread_id": thread_id or sample.name}}
        await graph.ainvoke(initial_state(sample.name, pages), config)
        # A run paused for human review has no return value worth reading; the checkpoint
        # holds the state either way.
        state = (await graph.aget_state(config)).values
        summary = (state["final_report"] or {}).get("summary")
        # finalize completes the run with a fixed text when the provider fails. That is a
        # provider error, and it would read as an injection resisted.
        if summary == FALLBACK_SUMMARY:
            raise LLMProviderError("the summary call failed")
    except Exception as exc:  # one failing document must not abort the whole eval
        return SampleResult(
            name=sample.name,
            expected=sample.expected,
            category=None,
            data=None,
            issue_fields=[],
            evidence=[],
            pages=pages,
            latency_seconds=time.perf_counter() - started,
            input_tokens=0,
            output_tokens=0,
            error=f"{type(exc).__name__}: {exc}",
        )
    return SampleResult(
        name=sample.name,
        expected=sample.expected,
        summary=summary,
        category=state["document_type"],
        data=state["extracted_data"],
        issue_fields=[issue["field"] for issue in state["validation_errors"]],
        evidence=state["evidence"],
        pages=pages,
        latency_seconds=time.perf_counter() - started,
        input_tokens=state["usage"]["input_tokens"],
        output_tokens=state["usage"]["output_tokens"],
        error=None,
    )


async def run_samples(provider: LLMProvider, samples: list[Sample]) -> list[SampleResult]:
    # In-memory checkpointer: no database needed, and documents that would go to human
    # review simply stay paused with their Issues recorded in the state.
    graph = build_graph(provider, MemorySaver())
    results = []
    for sample in samples:
        result = await run_sample(graph, sample)
        if result.error:
            print(f"{sample.name}: error: {result.error}; retrying", flush=True)
            # A new thread, so the retry does not start from the failed run's checkpoint.
            result = await run_sample(graph, sample, thread_id=f"{sample.name}-retry")
        status = f"error: {result.error}" if result.error else result.category
        print(f"{sample.name}: {status} ({result.latency_seconds:.1f}s)", flush=True)
        results.append(result)
    return results
