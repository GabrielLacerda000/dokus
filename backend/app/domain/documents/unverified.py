"""Keeping Unverified fields apart from validated data.

Free text cannot be compared with its Evidence, so it only reports what the Document says.
"""

from collections.abc import Collection
from typing import Any

from app.domain.documents.enums import DocumentCategory, FieldKind
from app.domain.documents.schemas import field_kinds


def split_unverified(
    category: DocumentCategory, data: dict[str, Any], human_fields: Collection[str]
) -> tuple[dict[str, Any], dict[str, Any]]:
    """``data`` split into (validated, unverified).

    Free-text fields and the descriptions of item lists are unverified, unless a reviewer
    supplied the field. Descriptions keep the order of their items.
    """
    validated, unverified = dict(data), {}
    for name, kind in field_kinds(category).items():
        if name in human_fields or not validated.get(name):
            continue
        if kind is FieldKind.TEXT:
            unverified[name] = validated.pop(name)
        elif kind is FieldKind.ITEMS:
            items = validated[name]
            validated[name] = [{"amount": item.get("amount")} for item in items]
            unverified[name] = [{"description": item.get("description")} for item in items]
    return validated, unverified
