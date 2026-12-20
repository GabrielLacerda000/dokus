import pytest

from app.domain.documents.enums import ValidationRoute
from app.domain.documents.schemas import Issue
from app.domain.executions.schemas import (
    ExecutionStatus,
    IllegalStatusTransitionError,
    route_after_validation,
    transition_status,
)

S = ExecutionStatus

LEGAL = [
    (S.PENDING, S.RUNNING),
    (S.PENDING, S.FAILED),
    (S.RUNNING, S.AWAITING_REVIEW),
    (S.RUNNING, S.COMPLETED),
    (S.RUNNING, S.REJECTED),
    (S.RUNNING, S.FAILED),
    (S.AWAITING_REVIEW, S.RUNNING),
]


@pytest.mark.parametrize(("current", "new"), LEGAL)
def test_legal_transition_returns_the_new_status(current, new):
    assert transition_status(current, new) == new


@pytest.mark.parametrize(
    ("current", "new"),
    [(c, n) for c in S for n in S if (c, n) not in LEGAL],
)
def test_illegal_transition_raises(current, new):
    with pytest.raises(IllegalStatusTransitionError):
        transition_status(current, new)


def test_reviewing_a_completed_execution_is_illegal():
    with pytest.raises(IllegalStatusTransitionError):
        transition_status(S.COMPLETED, S.RUNNING)


def _issue():
    return Issue(field="x", reason="bad", extracted_value="v")


def test_valid_result_goes_to_finalize():
    assert route_after_validation(retry_count=0, issues=[]) == ValidationRoute.FINALIZE


def test_invalid_result_with_retry_left_goes_to_retry():
    assert (
        route_after_validation(retry_count=0, issues=[_issue()]) == ValidationRoute.RETRY_EXTRACTION
    )


def test_invalid_result_after_retry_goes_to_review():
    assert route_after_validation(retry_count=1, issues=[_issue()]) == ValidationRoute.HUMAN_REVIEW


def test_valid_result_after_retry_goes_to_finalize():
    assert route_after_validation(retry_count=1, issues=[]) == ValidationRoute.FINALIZE
