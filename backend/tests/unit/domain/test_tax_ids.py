import pytest

from app.domain.documents.validators import is_valid_cnpj, is_valid_cpf


@pytest.mark.parametrize("cpf", ["529.982.247-25", "52998224725", "111.444.777-35"])
def test_valid_cpf_is_accepted_with_or_without_punctuation(cpf):
    assert is_valid_cpf(cpf)


@pytest.mark.parametrize(
    "cpf",
    [
        "529.982.247-26",  # wrong check digit
        "111.111.111-11",  # repeated digits pass the checksum but are not real CPFs
        "5299822472",  # too short
        "529.982.247-255",  # too long
        "abc.def.ghi-jk",
        "",
    ],
)
def test_invalid_cpf_is_rejected(cpf):
    assert not is_valid_cpf(cpf)


@pytest.mark.parametrize("cnpj", ["11.222.333/0001-81", "11222333000181", "11.444.777/0001-61"])
def test_valid_cnpj_is_accepted_with_or_without_punctuation(cnpj):
    assert is_valid_cnpj(cnpj)


@pytest.mark.parametrize(
    "cnpj",
    [
        "11.222.333/0001-82",  # wrong check digit
        "00.000.000/0000-00",  # repeated digits
        "1122233300018",  # too short
        "11.222.333/0001-811",  # too long
        "",
    ],
)
def test_invalid_cnpj_is_rejected(cnpj):
    assert not is_valid_cnpj(cnpj)
