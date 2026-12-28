"""Applying a reviewer's Corrections to extracted data.

Corrections are validated against the category schema and the deterministic rules on the
merged data. Evidence for a corrected field is dropped: the model's quote no longer backs the
human-provided value.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, ValidationError

from app.domain.documents.enums import DocumentCategory
from app.domain.documents.schemas import (
    CommercialProposalData,
    ContractData,
    Evidence,
    InvoiceData,
    Issue,
)
from app.domain.documents.validators import validate_extraction

_MODELS: dict[DocumentCategory, type[BaseModel]] = {
    DocumentCategory.CONTRACT: ContractData,
    DocumentCategory.INVOICE: InvoiceData,
    DocumentCategory.COMMERCIAL_PROPOSAL: CommercialProposalData,
}


@dataclass(frozen=True)
class CorrectionResult:
    data: dict[str, Any]
    evidence: list[Evidence]
    corrections: dict[str, Any]  # normalised by the category schema
    corrected_fields: list[str]
    issues: list[Issue] = field(default_factory=list)  # schema errors or remaining Issues


def apply_corrections(
    category: DocumentCategory,
    data: dict[str, Any],
    evidence: Sequence[Evidence],
    pages: Sequence[str],
    corrections: dict[str, Any],
) -> CorrectionResult:
    """Merge ``corrections`` over ``data`` and re-run every deterministic rule."""
    model = _MODELS.get(category)
    if model is None:
        issues = [
            Issue(field=name, reason="this category has no fields to correct")
            for name in corrections
        ]
        return CorrectionResult(data, list(evidence), {}, [], issues)

    unknown = [
        Issue(field=name, reason="not a field of this document category", extracted_value=value)
        for name, value in corrections.items()
        if name not in model.model_fields
    ]
    if unknown:
        return CorrectionResult(data, list(evidence), {}, [], unknown)

    try:
        merged = model.model_validate({**data, **corrections}).model_dump(mode="json")
    except ValidationError as exc:
        issues = []
        for error in exc.errors():
            name = str(error["loc"][0]) if error["loc"] else "corrections"
            issues.append(
                Issue(field=name, reason=error["msg"], extracted_value=corrections.get(name))
            )
        return CorrectionResult(data, list(evidence), {}, [], issues)

    # A quote for a field the category does not have could never be corrected away.
    kept = [
        item
        for item in evidence
        if item.field not in corrections and item.field in model.model_fields
    ]
    issues = validate_extraction(category, merged, kept, pages, human_fields=list(corrections))
    return CorrectionResult(
        data=merged,
        evidence=kept,
        corrections={name: merged[name] for name in corrections},
        corrected_fields=list(corrections),
        issues=issues,
    )
