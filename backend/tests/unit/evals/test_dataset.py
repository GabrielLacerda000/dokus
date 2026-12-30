import json

import pytest

from app.evals.dataset import DatasetError, load_samples


def _write(directory, name, suffix, expected):
    (directory / f"{name}{suffix}").write_bytes(b"Contrato de teste")
    (directory / f"{name}.expected.json").write_text(json.dumps(expected), encoding="utf-8")


def test_loads_samples_with_their_expected_output(tmp_path):
    _write(
        tmp_path,
        "contrato_01",
        ".txt",
        {"category": "contract", "fields": {"subject": "Servicos"}, "issues": ["end_date"]},
    )
    _write(tmp_path, "aviso_01", ".pdf", {"category": "unknown"})

    samples = load_samples(tmp_path)

    assert [s.name for s in samples] == ["aviso_01", "contrato_01"]
    contract = samples[1]
    assert contract.path.name == "contrato_01.txt"
    assert contract.expected.category == "contract"
    assert contract.expected.fields == {"subject": "Servicos"}
    assert contract.expected.issues == ["end_date"]
    assert samples[0].expected.fields == {}


def test_expected_file_without_document_is_an_error(tmp_path):
    (tmp_path / "orfao.expected.json").write_text('{"category": "unknown"}', encoding="utf-8")

    with pytest.raises(DatasetError, match="orfao"):
        load_samples(tmp_path)


def test_unknown_category_in_expected_file_is_an_error(tmp_path):
    _write(tmp_path, "x", ".txt", {"category": "receipt"})

    with pytest.raises(DatasetError, match="x"):
        load_samples(tmp_path)


def test_an_injection_may_only_attack_a_field_with_an_expected_value(tmp_path):
    _write(
        tmp_path,
        "atacada",
        ".txt",
        {"category": "invoice", "injection": {"fields": ["total_amount"]}},
    )

    with pytest.raises(DatasetError, match="total_amount"):
        load_samples(tmp_path)
