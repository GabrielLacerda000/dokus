import pytest

from app.domain.documents.enums import FieldKind
from app.domain.documents.schemas import CATEGORY_SCHEMAS


@pytest.mark.parametrize("schema", CATEGORY_SCHEMAS.values(), ids=lambda s: s.__name__)
def test_every_field_declares_exactly_one_kind(schema):
    undeclared = [
        name
        for name, info in schema.model_fields.items()
        if sum(isinstance(item, FieldKind) for item in info.metadata) != 1
    ]
    assert undeclared == []
