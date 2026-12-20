import logging
import time
import uuid
from pathlib import Path
from typing import Any

from sqlalchemy.ext.asyncio import async_sessionmaker

from app.ai.graph import build_graph, initial_state
from app.ai.providers.factory import build_llm_provider
from app.ai.providers.llm import LLMProvider
from app.core.config import Settings
from app.domain.executions.schemas import ExecutionStatus
from app.models import Execution
from app.repositories.executions import ExecutionRepository
from app.services.document_parsing import parse_document

logger = logging.getLogger("app.workflow")


class ExecutionService:
    """Reads Executions for the API."""

    def __init__(self, repository: ExecutionRepository) -> None:
        self._repository = repository

    async def get(self, execution_id: uuid.UUID) -> Execution | None:
        return await self._repository.get(execution_id)

    async def document_type(self, execution: Execution) -> str | None:
        document = await self._repository.get_document(execution.document_id)
        return document.document_type if document else None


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
        execution = await repository.get(execution_id)
        if execution is None or execution.status != ExecutionStatus.PENDING:
            return
        document = await repository.get_document(execution.document_id)
        await repository.mark_running(execution)
        log_extra: dict[str, Any] = {
            "execution_id": str(execution_id),
            "document_id": str(execution.document_id),
            "llm_provider": settings.llm_provider,
            "llm_model": settings.llm_model,
        }
        try:
            llm = provider or build_llm_provider(settings)
            pages = parse_document(
                Path(document.file_path).read_bytes(), max_bytes=settings.max_upload_bytes
            ).pages
            graph = build_graph(llm, checkpointer)
            final = await graph.ainvoke(
                initial_state(str(document.id), pages),
                {"configurable": {"thread_id": execution.thread_id}},
            )
            usage = {
                **final["usage"],
                "provider": settings.llm_provider,
                "model": settings.llm_model,
            }
            if final.get("__interrupt__"):
                await repository.await_review(
                    execution,
                    document,
                    document_type=final["document_type"],
                    extracted_data=final["extracted_data"],
                    validation_errors=final["validation_errors"],
                    model_usage=usage,
                )
                logger.info(
                    "execution awaiting review",
                    extra={
                        **log_extra,
                        "status": ExecutionStatus.AWAITING_REVIEW,
                        "issue_count": len(final["validation_errors"]),
                        "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                    },
                )
                return
            await repository.complete(
                execution,
                document,
                document_type=final["document_type"],
                extracted_data=final["extracted_data"],
                validation_errors=final["validation_errors"],
                final_report={**final["final_report"], "evidence": final["evidence"]},
                model_usage=usage,
            )
            logger.info(
                "execution finished",
                extra={
                    **log_extra,
                    "status": ExecutionStatus.COMPLETED,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                    **final["usage"],
                },
            )
        except Exception as exc:
            await session.rollback()
            execution = await repository.get(execution_id)
            await repository.fail(
                execution, error={"type": type(exc).__name__, "message": str(exc)}
            )
            logger.error(
                "execution failed",
                exc_info=True,
                extra={
                    **log_extra,
                    "status": ExecutionStatus.FAILED,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                },
            )
