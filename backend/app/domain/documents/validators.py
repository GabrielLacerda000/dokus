"""Deterministic validators for extracted Document data."""

import re
from collections.abc import Collection, Sequence
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from app.domain.documents.enums import DocumentCategory, FieldKind
from app.domain.documents.grounding import page_names_adjustment, quotes_state_value
from app.domain.documents.schemas import ADJUSTMENTS, Evidence, Issue, field_kinds


def _digits(value: str) -> str:
    return re.sub(r"\D", "", value)


def _check_digit(digits: list[int], weights: list[int]) -> int:
    remainder = sum(d * w for d, w in zip(digits, weights, strict=True)) % 11
    return 0 if remainder < 2 else 11 - remainder


def is_valid_cpf(value: str) -> bool:
    """Validate a Brazilian CPF using its two check digits."""
    if re.search(r"[^\d.\-\s]", value):
        return False
    digits = _digits(value)
    if len(digits) != 11 or len(set(digits)) == 1:
        return False
    nums = [int(c) for c in digits]
    first = _check_digit(nums[:9], list(range(10, 1, -1)))
    second = _check_digit(nums[:10], list(range(11, 1, -1)))
    return nums[9] == first and nums[10] == second


def is_valid_cnpj(value: str) -> bool:
    """Validate a Brazilian CNPJ, numeric or alphanumeric, using its two check digits.

    Alphanumeric CNPJs (IN RFB 2.229/2024) allow A-Z in the first 12 positions; each character
    counts as its ASCII code minus 48, which leaves digits with their own value.
    """
    text = re.sub(r"[.\-/\s]", "", value).upper()
    if not re.fullmatch(r"[0-9A-Z]{12}[0-9]{2}", text) or len(set(text)) == 1:
        return False
    nums = [ord(c) - ord("0") for c in text]
    first = _check_digit(nums[:12], [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    second = _check_digit(nums[:13], [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    return nums[12] == first and nums[13] == second


# --- Extraction validation -------------------------------------------------

_REQUIRED: dict[DocumentCategory, tuple[str, ...]] = {
    DocumentCategory.CONTRACT: ("parties", "subject"),
    DocumentCategory.INVOICE: (
        "issuer",
        "recipient",
        "issuer_tax_id",
        "total_amount",
        "issue_date",
    ),
    DocumentCategory.COMMERCIAL_PROPOSAL: ("company", "services", "expiration_date"),
}


def _is_blank(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, list | tuple | dict):
        return len(value) == 0
    return False


def _parse_date(value: Any) -> date | None:
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        return None


def _parse_amount(value: Any) -> Decimal | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        amount = Decimal(str(value).strip())
    except InvalidOperation:
        return None
    return amount if amount.is_finite() else None


def _normalise(text: str) -> str:
    return " ".join(text.split()).casefold()


def _check_amount(field: str, value: Any) -> Issue | None:
    amount = _parse_amount(value)
    if amount is None:
        return Issue(field=field, reason="amount is not a valid number", extracted_value=value)
    if amount < 0:
        return Issue(field=field, reason="amount must not be negative", extracted_value=value)
    return None


def _check_tax_id(field: str, value: Any) -> Issue | None:
    text = str(value)
    if is_valid_cpf(text) or is_valid_cnpj(text):
        return None
    return Issue(
        field=field,
        reason="not a valid CNPJ or CPF (check digits do not match)",
        extracted_value=value,
    )


def _check_total(data: dict[str, Any]) -> Issue | None:
    """Total = items - discount + shipping + taxes charged on top, within one cent."""
    total = _parse_amount(data.get("total_amount"))
    amounts = [_parse_amount(i.get("amount")) for i in data.get("items") or []]
    if total is None or not amounts or any(a is None for a in amounts):
        return None
    expected = sum(amounts, Decimal(0))
    for field, (sign, _) in ADJUSTMENTS.items():
        if data.get(field) is None:
            continue
        adjustment = _parse_amount(data[field])
        if adjustment is None:
            return None  # already flagged as an invalid amount
        expected += sign * adjustment
    if abs(total - expected) <= Decimal("0.01"):
        return None
    return Issue(
        field="total_amount",
        reason="total does not equal the sum of the items, less discount, plus shipping and taxes",
        extracted_value=data["total_amount"],
    )


def _check_cross_fields(category: DocumentCategory, data: dict[str, Any]) -> list[Issue]:
    issues: list[Issue] = []
    if category is DocumentCategory.CONTRACT:
        start, end = _parse_date(data.get("start_date")), _parse_date(data.get("end_date"))
        if start and end and end <= start:
            issues.append(
                Issue(
                    field="end_date",
                    reason="end date must be after start date",
                    extracted_value=data["end_date"],
                )
            )
    elif category is DocumentCategory.COMMERCIAL_PROPOSAL:
        doc, exp = _parse_date(data.get("document_date")), _parse_date(data.get("expiration_date"))
        if doc and exp and exp <= doc:
            issues.append(
                Issue(
                    field="expiration_date",
                    reason="expiration date must be after the document date",
                    extracted_value=data["expiration_date"],
                )
            )
    elif category is DocumentCategory.INVOICE:
        if issue := _check_total(data):
            issues.append(issue)
    return issues


def _is_adjustment_named(
    field: str,
    value: Any,
    entries: Sequence[Evidence],
    item_entries: Sequence[Evidence],
    pages: Sequence[str],
) -> bool:
    """True if a cited page names ``value`` as ``field``, on a line its own quote touches."""
    return any(
        page_names_adjustment(
            field,
            value,
            pages[page - 1],
            [entry.quote for entry in entries if entry.page == page],
            [entry.quote for entry in item_entries if entry.page == page],
        )
        for page in {entry.page for entry in entries}
    )


def _check_evidence(
    kinds: dict[str, FieldKind],
    data: dict[str, Any],
    evidence: Sequence[Evidence],
    pages: Sequence[str],
    human_fields: Collection[str],
) -> list[Issue]:
    """Every populated field needs a quote that is on the cited page and states its value.

    Fields a reviewer supplied (``human_fields``) are exempt: their model quote was dropped on
    purpose. Evidence for a field that is not populated in the data is flagged, not ignored.
    """
    issues: list[Issue] = []
    populated = {name for name, value in data.items() if not _is_blank(value)}
    found: dict[str, list[Evidence]] = {}  # quotes that are really on their page, per field
    for item in evidence:
        if item.field not in populated:
            issues.append(
                Issue(
                    field=item.field,
                    reason="evidence refers to a field that is not in the extracted data",
                )
            )
        elif not 1 <= item.page <= len(pages):
            issues.append(
                Issue(
                    field=item.field,
                    reason=f"evidence cites page {item.page}, which does not exist",
                    extracted_value=data[item.field],
                )
            )
        elif _normalise(item.quote) not in _normalise(pages[item.page - 1]):
            issues.append(
                Issue(
                    field=item.field,
                    reason=f"evidence quote not found on page {item.page}",
                    extracted_value=data[item.field],
                )
            )
        else:
            found.setdefault(item.field, []).append(item)
    for name, entries in found.items():
        if not quotes_state_value(kinds[name], data[name], [entry.quote for entry in entries]):
            reason = "evidence quote does not state the extracted value"
        elif name in ADJUSTMENTS and not _is_adjustment_named(
            name, data[name], entries, found.get("items", []), pages
        ):
            reason = "no line on the cited page names this value as this adjustment"
        else:
            continue
        issues.append(Issue(field=name, reason=reason, extracted_value=data[name]))
    backed = {item.field for item in evidence}
    for name in sorted(populated - backed - set(human_fields)):
        issues.append(
            Issue(field=name, reason="no supporting evidence", extracted_value=data[name])
        )
    return issues


def validate_extraction(
    category: DocumentCategory,
    data: dict[str, Any],
    evidence: Sequence[Evidence],
    pages: Sequence[str],
    *,
    human_fields: Collection[str] = (),
) -> list[Issue]:
    """Run every deterministic rule and return the Issues found (empty when valid)."""
    if category is DocumentCategory.UNKNOWN:
        return []

    issues: list[Issue] = []
    for field in _REQUIRED[category]:
        if _is_blank(data.get(field)):
            issues.append(Issue(field=field, reason="required field is missing"))

    kinds = field_kinds(category)
    for field, kind in kinds.items():
        value = data.get(field)
        if kind is FieldKind.DATE:
            if not _is_blank(value) and _parse_date(value) is None:
                issues.append(
                    Issue(
                        field=field,
                        reason="not a valid date (expected YYYY-MM-DD)",
                        extracted_value=value,
                    )
                )
        elif kind is FieldKind.AMOUNT:
            if value is not None and (issue := _check_amount(field, value)):
                issues.append(issue)
        elif kind is FieldKind.ITEMS:
            for item in value or []:
                if item.get("amount") is not None and (
                    issue := _check_amount("items.amount", item["amount"])
                ):
                    issues.append(issue)
        elif kind is FieldKind.TAX_ID:
            if not _is_blank(value) and (issue := _check_tax_id(field, value)):
                issues.append(issue)

    issues += _check_cross_fields(category, data)
    issues += _check_evidence(kinds, data, evidence, pages, human_fields)
    return issues
