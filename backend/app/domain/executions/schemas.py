from collections.abc import Sequence
from enum import StrEnum

from app.domain.documents.enums import ValidationRoute
from app.domain.documents.schemas import Issue

MAX_RETRIES = 1


class ExecutionStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    AWAITING_REVIEW = "awaiting_review"
    COMPLETED = "completed"
    REJECTED = "rejected"
    FAILED = "failed"


class Decision(StrEnum):
    """A person's answer in a Review."""

    APPROVE = "approve"
    REJECT = "reject"


class IllegalStatusTransitionError(Exception):
    def __init__(self, current: ExecutionStatus, new: ExecutionStatus):
        super().__init__(f"Illegal Execution status transition: {current} -> {new}")
        self.current = current
        self.new = new


_ALLOWED: dict[ExecutionStatus, frozenset[ExecutionStatus]] = {
    # pending -> failed: the startup sweep of Executions interrupted before they started.
    ExecutionStatus.PENDING: frozenset({ExecutionStatus.RUNNING, ExecutionStatus.FAILED}),
    ExecutionStatus.RUNNING: frozenset(
        {
            ExecutionStatus.AWAITING_REVIEW,  # also: startup sweep undoing an unfinished resume
            ExecutionStatus.COMPLETED,
            ExecutionStatus.REJECTED,
            ExecutionStatus.FAILED,
        }
    ),
    ExecutionStatus.AWAITING_REVIEW: frozenset({ExecutionStatus.RUNNING}),
    ExecutionStatus.COMPLETED: frozenset(),
    ExecutionStatus.REJECTED: frozenset(),
    ExecutionStatus.FAILED: frozenset(),
}


def transition_status(current: ExecutionStatus, new: ExecutionStatus) -> ExecutionStatus:
    """Return `new` if the transition is legal, otherwise raise."""
    if new not in _ALLOWED[current]:
        raise IllegalStatusTransitionError(current, new)
    return new


def route_after_validation(*, retry_count: int, issues: Sequence[Issue]) -> ValidationRoute:
    if not issues:
        return ValidationRoute.FINALIZE
    if retry_count < MAX_RETRIES:
        return ValidationRoute.RETRY_EXTRACTION
    return ValidationRoute.HUMAN_REVIEW
