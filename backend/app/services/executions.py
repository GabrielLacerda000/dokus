import asyncio
import logging
import time
import traceback
import uuid
from dataclasses import dataclass
from typing import Any

from langgraph.types import Command
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.ai.graph import build_graph, initial_state, is_paused_for_review, load_state
from app.ai.nodes.llm_calls import add_usage
from app.ai.providers.factory import build_llm_provider
from app.ai.providers.llm import LLMProvider, LLMProviderError
from app.ai.state import DocumentState
from app.core.config import Settings
from app.core.logging import log_context_var
from app.core.timing import elapsed_ms
from app.domain.documents.corrections import apply_corrections
from app.domain.documents.enums import DocumentCategory
from app.domain.documents.schemas import Evidence, Issue
from app.domain.executions.schemas import Decision, ExecutionStatus
from app.models import Document, Execution
from app.repositories.executions import ExecutionRepository
from app.services.document_parsing import parse_document
from app.services.storage import FileStorage

logger = logging.getLogger("app.workflow")


MAX_ERROR_MESSAGE_LENGTH = 300
GENERIC_ERROR_MESSAGE = "the workflow failed unexpectedly"


def safe_error(exc: BaseException) -> dict[str, str]:
    """The only description of a workflow failure that is stored, returned or logged.

    Exception messages can echo document text, extracted values or keys (Pydantic validation
    errors do), so only ``LLMProviderError`` messages, which we write, are kept (length-limited).
    """
    message = GENERIC_ERROR_MESSAGE
    if isinstance(exc, LLMProviderError):
        message = str(exc)[:MAX_ERROR_MESSAGE_LENGTH]
    return {"type": type(exc).__name__, "message": message}


def error_log_extra(exc: BaseException) -> dict[str, str]:
    """Log fields for a workflow failure: safe message plus a frames-only stack (no values)."""
    error = safe_error(exc)
    return {
        "error_type": error["type"],
        "error_message": error["message"],
        "error_stack": "".join(traceback.format_tb(exc.__traceback__)),
    }


class ExecutionNotFoundError(Exception):
    pass


class NotAwaitingReviewError(Exception):
    """The Execution is not (or is no longer) awaiting Review."""


class InvalidCorrectionsError(Exception):
    def __init__(self, issues: list[Issue]) -> None:
        super().__init__("invalid corrections")
        self.issues = issues


class ExecutionService:
    """Reads Executions for the API."""

    def __init__(self, repository: ExecutionRepository, checkpointer: Any) -> None:
        self._repository = repository
        self._checkpointer = checkpointer

    async def get(self, execution_id: uuid.UUID) -> Execution | None:
        return await self._repository.get(execution_id)

    async def document_type(self, execution: Execution) -> str | None:
        document = await self._repository.get_document(execution.document_id)
        return document.document_type if document else None

    async def pending_review(self, execution_id: uuid.UUID) -> tuple[Execution, DocumentState]:
        """The Execution awaiting Review and the paused state its reviewer looks at."""
        execution = await self._repository.get(execution_id)
        if execution is None:
            raise ExecutionNotFoundError
        if execution.status != ExecutionStatus.AWAITING_REVIEW:
            raise NotAwaitingReviewError
        return execution, await load_state(self._checkpointer, execution.thread_id)

    async def submit_review(
        self,
        execution_id: uuid.UUID,
        decision: Decision,
        corrections: dict[str, Any] | None,
        reason: str | None = None,
    ) -> dict[str, Any]:
        """Validate a Decision, claim the Execution atomically and return the resume value.

        Corrections are validated before anything changes; the ``awaiting_review`` -> ``running``
        claim is a conditional UPDATE, so only one concurrent submission can resume the graph.
        """
        execution = await self._repository.get(execution_id)
        if execution is None:
            raise ExecutionNotFoundError
        if execution.status != ExecutionStatus.AWAITING_REVIEW:
            raise NotAwaitingReviewError
        resume: dict[str, Any] = {"decision": Decision(decision).value}
        if decision == Decision.APPROVE:
            resume["corrections"] = corrections or {}
        elif reason and reason.strip():
            resume["reason"] = reason.strip()
        if corrections:
            state = await load_state(self._checkpointer, execution.thread_id)
            result = apply_corrections(
                DocumentCategory(state["document_type"]),
                state["extracted_data"] or {},
                [Evidence(**item) for item in state["evidence"]],
                state["document_pages"],
                corrections,
            )
            if result.issues:
                raise InvalidCorrectionsError(result.issues)
            resume["corrections"] = result.corrections
        if not await self._repository.claim_for_resume(execution_id, resume):
            raise NotAwaitingReviewError
        return resume


class ExecutionTimeoutError(LLMProviderError):
    """The run exceeded its wall-clock limit.

    Subclasses ``LLMProviderError`` so ``safe_error`` keeps its (number-only) message.
    """


async def _invoke(graph: Any, graph_input: Any, thread_id: str, timeout_seconds: float) -> Any:
    """Run the graph under a wall-clock limit so a hung LLM call cannot keep an Execution running.

    Only our own deadline is reported as a timeout; a ``TimeoutError`` raised inside the graph
    (socket, DB pool) propagates as itself. Cancelling does not stop the worker thread running the
    synchronous provider: the provider's HTTP timeout (``LLM_TIMEOUT_SECONDS``) is what frees it.
    """
    try:
        async with asyncio.timeout(timeout_seconds) as deadline:
            return await graph.ainvoke(graph_input, {"configurable": {"thread_id": thread_id}})
    except TimeoutError as exc:
        if not deadline.expired():
            raise
        raise ExecutionTimeoutError(f"the execution timed out after {timeout_seconds:g}s") from exc


def _bind_log_context(execution: Execution, settings: Settings):
    return log_context_var.set(
        {
            "execution_id": str(execution.id),
            "document_id": str(execution.document_id),
            "llm_provider": settings.llm_provider,
            "llm_model": settings.llm_model,
        }
    )


def _usage(tokens: dict[str, int], settings: Settings) -> dict[str, Any]:
    return {**tokens, "provider": settings.llm_provider, "model": settings.llm_model}


async def _checkpoint_tokens(checkpointer: Any | None, thread_id: str) -> dict[str, int]:
    """The tokens of the calls that the checkpoint of an unfinished Execution holds."""
    if checkpointer is None:
        return {}
    try:
        state = await load_state(checkpointer, thread_id)
    except Exception as exc:  # accounting must never keep an Execution from being marked failed
        logger.error("could not read the usage of a failed run", extra=error_log_extra(exc))
        return {}
    return state.get("usage", {})


async def _spent_usage(
    checkpointer: Any | None,
    thread_id: str,
    settings: Settings,
    failure: BaseException | None = None,
) -> dict[str, Any] | None:
    """What an unfinished Execution had spent; None if nothing.

    Its checkpoint holds the calls that returned, and ``failure`` the response it discarded.
    A request that got no response reports no tokens.
    """
    discarded = failure.usage if isinstance(failure, LLMProviderError) else None
    tokens = add_usage(await _checkpoint_tokens(checkpointer, thread_id), discarded)
    if not any(tokens.values()):
        return None
    return _usage(tokens, settings)


async def _complete(
    repository: ExecutionRepository,
    execution: Execution,
    document: Document,
    final: dict[str, Any],
    settings: Settings,
) -> None:
    await repository.complete(
        execution,
        document,
        document_type=final["document_type"],
        extracted_data=final["extracted_data"],
        validation_errors=final["validation_errors"],
        final_report={**final["final_report"], "evidence": final["evidence"]},
        model_usage=_usage(final["usage"], settings),
    )


@dataclass(frozen=True)
class _Run:
    """What stays the same through one background run."""

    session: AsyncSession
    repository: ExecutionRepository
    execution_id: uuid.UUID
    checkpointer: Any | None
    settings: Settings
    started: float


async def _fail(run: _Run, exc: Exception, **extra: Any) -> None:
    """Record a workflow failure; only the safe error description is stored or logged."""
    await run.session.rollback()
    execution = await run.repository.get(run.execution_id)
    await run.repository.fail(
        execution,
        error=safe_error(exc),
        model_usage=await _spent_usage(run.checkpointer, execution.thread_id, run.settings, exc),
    )
    logger.error(
        "execution failed",
        extra={
            "status": ExecutionStatus.FAILED,
            **extra,
            **error_log_extra(exc),
            "duration_ms": elapsed_ms(run.started),
        },
    )


async def run_execution(
    execution_id: uuid.UUID,
    *,
    session_factory: async_sessionmaker,
    settings: Settings,
    provider: LLMProvider | None,
    checkpointer: Any | None = None,
) -> None:
    """Background task: process one pending Execution with its own database session.

    ``BackgroundTasks`` is not a durable queue; an unfinished run is lost if the process dies.
    """
    started = time.perf_counter()
    async with session_factory() as session:
        repository = ExecutionRepository(session)
        run = _Run(session, repository, execution_id, checkpointer, settings, started)
        execution = await repository.get(execution_id)
        if execution is None or execution.status != ExecutionStatus.PENDING:
            return
        document = await repository.get_document(execution.document_id)
        await repository.mark_running(execution)
        context_token = _bind_log_context(execution, settings)
        retry_count = 0
        try:
            llm = provider or build_llm_provider(settings)
            storage = FileStorage(settings.storage_dir)
            data = await asyncio.to_thread(storage.read, document.file_path)
            pages = (
                await asyncio.to_thread(
                    parse_document,
                    data,
                    max_bytes=settings.max_upload_bytes,
                    max_chars=settings.max_document_chars,
                )
            ).pages
            graph = build_graph(llm, checkpointer)
            final = await _invoke(
                graph,
                initial_state(str(document.id), pages),
                execution.thread_id,
                settings.execution_timeout_seconds,
            )
            retry_count = final["retry_count"]
            if final.get("__interrupt__"):
                await repository.await_review(
                    execution,
                    document,
                    document_type=final["document_type"],
                    extracted_data=final["extracted_data"],
                    validation_errors=final["validation_errors"],
                    model_usage=_usage(final["usage"], settings),
                )
                logger.info(
                    "execution awaiting review",
                    extra={
                        "status": ExecutionStatus.AWAITING_REVIEW,
                        "retry_count": retry_count,
                        "issue_count": len(final["validation_errors"]),
                        "duration_ms": elapsed_ms(started),
                    },
                )
                return
            await _complete(repository, execution, document, final, settings)
            logger.info(
                "execution finished",
                extra={
                    "status": ExecutionStatus.COMPLETED,
                    "retry_count": retry_count,
                    "duration_ms": elapsed_ms(started),
                    **final["usage"],
                },
            )
        except Exception as exc:
            await _fail(run, exc, retry_count=retry_count)
        finally:
            log_context_var.reset(context_token)


async def resume_execution(
    execution_id: uuid.UUID,
    decision: dict[str, Any],
    *,
    session_factory: async_sessionmaker,
    settings: Settings,
    provider: LLMProvider | None,
    checkpointer: Any,
) -> None:
    """Background task: resume a claimed (``running``) Execution from its checkpoint.

    Own database session, like ``run_execution``. Never logs corrections or extracted values.
    """
    started = time.perf_counter()
    async with session_factory() as session:
        repository = ExecutionRepository(session)
        run = _Run(session, repository, execution_id, checkpointer, settings, started)
        execution = await repository.get(execution_id)
        if execution is None or execution.status != ExecutionStatus.RUNNING:
            return
        document = await repository.get_document(execution.document_id)
        context_token = _bind_log_context(execution, settings)
        try:
            llm = provider or build_llm_provider(settings)
            graph = build_graph(llm, checkpointer)
            final = await _invoke(
                graph,
                Command(resume=decision),
                execution.thread_id,
                settings.execution_timeout_seconds,
            )
            if final["status"] == ExecutionStatus.REJECTED:
                await repository.reject(execution, document)
                logger.info(
                    "execution rejected",
                    extra={
                        "status": ExecutionStatus.REJECTED,
                        "duration_ms": elapsed_ms(started),
                    },
                )
                return
            await _complete(repository, execution, document, final, settings)
            logger.info(
                "execution finished",
                extra={
                    "status": ExecutionStatus.COMPLETED,
                    "retry_count": final["retry_count"],
                    "human_corrected_count": len(final["human_corrected_fields"]),
                    "duration_ms": elapsed_ms(started),
                    **final["usage"],
                },
            )
        except Exception as exc:
            await _fail(run, exc)
        finally:
            log_context_var.reset(context_token)


async def fail_interrupted_executions(
    session_factory: async_sessionmaker, settings: Settings, checkpointer: Any | None = None
) -> int:
    """Startup sweep: Executions left pending or running by a dead process are recovered.

    An Execution claimed for resume (``review_data`` set) whose checkpoint is still parked at
    ``human_review`` goes back to ``awaiting_review``: the reviewer's Decision was lost with the
    process, but nothing else was, so they can submit again. Everything else is marked failed.
    Nothing is rescheduled (BackgroundTasks is not a durable queue). Executions awaiting review
    are left alone: they are paused on purpose, not interrupted.
    """
    async with session_factory() as session:
        repository = ExecutionRepository(session)
        interrupted = await repository.list_by_status(
            ExecutionStatus.PENDING, ExecutionStatus.RUNNING
        )
        for execution in interrupted:
            extra = {
                "execution_id": str(execution.id),
                "document_id": str(execution.document_id),
            }
            if (
                checkpointer is not None
                and execution.status == ExecutionStatus.RUNNING
                and execution.review_data is not None
                and await is_paused_for_review(checkpointer, execution.thread_id)
            ):
                await repository.return_to_review(execution)
                logger.warning(
                    "execution returned to review",
                    extra={**extra, "status": ExecutionStatus.AWAITING_REVIEW},
                )
                continue
            await repository.fail(
                execution,
                error={
                    "type": "interrupted",
                    "message": "the process stopped before the execution finished",
                },
                model_usage=await _spent_usage(checkpointer, execution.thread_id, settings),
            )
            logger.warning(
                "execution interrupted", extra={**extra, "status": ExecutionStatus.FAILED}
            )
        return len(interrupted)
