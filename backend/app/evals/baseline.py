"""The saved run that each report is compared with."""

from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, ValidationError

from app.evals.dataset import DatasetError
from app.evals.metrics import Metrics


class Baseline(BaseModel):
    model: str
    date: datetime
    samples: int
    evaluated: int
    # Keyed as `Metrics.comparable`; None where there was nothing to measure.
    metrics: dict[str, float | None]


def load_baseline(path: Path) -> Baseline | None:
    if not path.exists():
        return None
    try:
        return Baseline.model_validate_json(path.read_text(encoding="utf-8"))
    except ValidationError as exc:
        raise DatasetError(f"invalid baseline file {path}: {exc}") from exc


def save_baseline(path: Path, metrics: Metrics, *, model: str, date: datetime) -> None:
    baseline = Baseline(
        model=model,
        date=date,
        samples=metrics.documents + metrics.errors,
        evaluated=metrics.documents,
        metrics=metrics.comparable,
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(baseline.model_dump_json(indent=2) + "\n", encoding="utf-8")
