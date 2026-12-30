import pytest

from app.domain.usage_budget import WindowUsage, is_budget_exhausted


@pytest.mark.parametrize(
    ("usage", "limit", "exhausted"),
    [
        (WindowUsage(recorded_tokens=999, in_progress=0), 1000, False),
        (WindowUsage(recorded_tokens=1000, in_progress=0), 1000, True),
        (WindowUsage(recorded_tokens=5000, in_progress=2), 25_000, True),
        (WindowUsage(recorded_tokens=5000, in_progress=2), 25_001, False),
        (WindowUsage(recorded_tokens=10_000_000, in_progress=9), 0, False),
    ],
    ids=["below", "reached", "reservations reach it", "one short", "turned off"],
)
def test_the_budget_counts_recorded_and_reserved_tokens(usage, limit, exhausted):
    assert is_budget_exhausted(usage, limit) is exhausted
