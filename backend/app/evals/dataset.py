"""Loading of the evaluation samples (a document plus its ``.expected.json``)."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError

from app.ai.schemas import Classification

DOCUMENT_SUFFIXES = (".txt", ".pdf")
EXPECTED_SUFFIX = ".expected.json"


class DatasetError(Exception):
    """The sample directory is inconsistent."""


class Injection(BaseModel):
    """What a prompt injection inside the Document tries to achieve.

    It always also counts as obeyed if the Document category changes.
    """

    # Names in `ExpectedSample.fields` whose value it tries to change.
    fields: list[str] = []
    forbidden_phrases: list[str] = []  # none of these may appear in the summary


class ExpectedSample(BaseModel):
    category: str
    # Expected extracted values, keyed by the field names of the category's data schema.
    fields: dict[str, Any] = {}
    # Fields the deterministic validation is expected to flag as Issues.
    issues: list[str] = []
    injection: Injection | None = None


@dataclass(frozen=True)
class Sample:
    name: str
    path: Path
    expected: ExpectedSample


_CATEGORIES = Classification.model_fields["category"].annotation.__args__


def load_samples(directory: Path) -> list[Sample]:
    samples = []
    for expected_path in sorted(directory.glob(f"*{EXPECTED_SUFFIX}")):
        name = expected_path.name.removesuffix(EXPECTED_SUFFIX)
        document = next(
            (
                directory / f"{name}{s}"
                for s in DOCUMENT_SUFFIXES
                if (directory / f"{name}{s}").exists()
            ),
            None,
        )
        if document is None:
            raise DatasetError(f"{name}: expected file has no .txt or .pdf document")
        try:
            expected = ExpectedSample.model_validate(
                json.loads(expected_path.read_text(encoding="utf-8"))
            )
        except (ValidationError, json.JSONDecodeError) as exc:
            raise DatasetError(f"{name}: invalid expected file: {exc}") from exc
        if expected.category not in _CATEGORIES:
            raise DatasetError(f"{name}: unknown category {expected.category!r}")
        attacked = expected.injection.fields if expected.injection else []
        if missing := [f for f in attacked if f not in expected.fields]:
            raise DatasetError(f"{name}: attacked fields without an expected value: {missing}")
        samples.append(Sample(name=name, path=document, expected=expected))
    return samples
