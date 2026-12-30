"""Does a quote actually state the value that was extracted from it?

Finding the quote in the Document proves the quote exists, not that it backs the value. These
checks compare the two deterministically, per FieldKind. Free text (``subject``, ``duration``,
item descriptions) is paraphrased by models and is not compared.
"""

import re
import unicodedata
from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from typing import Any

from app.domain.documents.enums import FieldKind

_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
_BRAZILIAN = re.compile(r"\d{1,3}(\.\d{3})+(,\d+)?|\d+,\d+")
_ENGLISH = re.compile(r"\d{1,3}(,\d{3})+(\.\d+)?")

# Portuguese and English month names, told apart by their first three letters.
_MONTHS = {
    name: number
    for number, names in enumerate(
        (
            "jan",
            "fev feb",
            "mar",
            "abr apr",
            "mai may",
            "jun",
            "jul",
            "ago aug",
            "set sep",
            "out oct",
            "nov",
            "dez dec",
        ),
        1,
    )
    for name in names.split()
}
_ISO_DATE = re.compile(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)")
_NUMERIC_DATE = re.compile(r"(?<!\d)(\d{1,2})([./-])(\d{1,2})\2(\d{4}|\d{2})(?!\d)")
_DAY_MONTH = re.compile(
    r"(?<!\d)(\d{1,2})[º°o]?\s+(?:de\s+)?([^\W\d_]{3,})\.?,?\s+(?:de\s+)?(\d{4})"
)
_MONTH_DAY = re.compile(r"([^\W\d_]{3,})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})")


def _amounts_in(text: str) -> set[Decimal]:
    found: set[Decimal] = set()
    for token in _NUMBER.findall(text):
        readings = []
        if _BRAZILIAN.fullmatch(token):
            readings.append(token.replace(".", "").replace(",", "."))
        if _ENGLISH.fullmatch(token):
            readings.append(token.replace(",", ""))
        if not readings and token.count(".") <= 1 and "," not in token:
            readings.append(token)
        found.update(Decimal(reading) for reading in readings)
    return found


def _dates_in(text: str) -> set[date]:
    text = text.casefold()
    parts = [(y, m, d) for y, m, d in _ISO_DATE.findall(text)]
    parts += [(y if len(y) == 4 else f"20{y}", m, d) for d, _, m, y in _NUMERIC_DATE.findall(text)]
    parts += [(y, _MONTHS.get(m[:3]), d) for d, m, y in _DAY_MONTH.findall(text)]
    parts += [(y, _MONTHS.get(m[:3]), d) for m, d, y in _MONTH_DAY.findall(text)]
    found = set()
    for year, month, day in parts:
        try:
            found.add(date(int(year), int(month), int(day)))
        except (TypeError, ValueError):
            pass
    return found


def _words(text: str) -> str:
    """Letters and digits only, so punctuation and spacing do not decide a match."""
    return " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold()))


def _compact(text: str) -> str:
    return re.sub(r"[.\-/\s]", "", text).upper()


def _states_amount(value: Any, quotes: Sequence[str]) -> bool:
    try:
        amount = abs(Decimal(str(value).strip()))
    except ArithmeticError:
        return True  # not a number: already an Issue of its own
    return any(amount in _amounts_in(quote) for quote in quotes)


def _states_date(value: Any, quotes: Sequence[str]) -> bool:
    try:
        wanted = date.fromisoformat(str(value).strip())
    except ValueError:
        return True  # not a date: already an Issue of its own
    return any(wanted in _dates_in(quote) for quote in quotes)


def _states_name(value: Any, quotes: Sequence[str]) -> bool:
    name = f" {_words(str(value))} "
    return any(name in f" {_words(quote)} " for quote in quotes)


# The words that let a line name an amount as each Adjustment of an invoice. "taxa" is left
# out on purpose: an omitted "Taxa de instalação" item could otherwise close the total.
ADJUSTMENT_WORDS = {
    "discount": {"desconto", "abatimento"},
    "shipping": {"frete", "entrega", "transporte"},
    "additional_taxes": {"imposto", "tributo", "ipi", "icms", "iss"},
}


def _lines_without(page: str, quotes: Sequence[str]) -> list[str]:
    """The lines of ``page`` that no quote of ``quotes`` touches, spacing and case aside."""
    lines = [line for raw in page.splitlines() if (line := " ".join(raw.split()))]
    text = " ".join(lines).casefold()
    quoted = [" ".join(quote.split()).casefold() for quote in quotes]
    spans = [
        match.span() for quote in quoted if quote for match in re.finditer(re.escape(quote), text)
    ]
    free = []
    start = 0
    for line in lines:
        end = start + len(line.casefold())
        if not any(begin < end and start < stop for begin, stop in spans):
            free.append(line)
        start = end + 1
    return free


def page_names_adjustment(field: str, value: Any, page: str, item_quotes: Sequence[str]) -> bool:
    """True if one line of ``page``, not the line of an item, names ``value`` as ``field``."""
    return any(
        ADJUSTMENT_WORDS[field] & set(_words(line).split()) and _states_amount(value, [line])
        for line in _lines_without(page, item_quotes)
    )


def quotes_state_value(kind: FieldKind, value: Any, quotes: Sequence[str]) -> bool:
    """True if ``quotes`` (all for one field) state ``value``, or its kind is not comparable."""
    match kind:
        case FieldKind.AMOUNT:
            return _states_amount(value, quotes)
        case FieldKind.DATE:
            return _states_date(value, quotes)
        case FieldKind.TAX_ID:
            return any(_compact(str(value)) in _compact(quote) for quote in quotes)
        case FieldKind.NAME:
            return _states_name(value, quotes)
        case FieldKind.NAME_LIST:
            return all(_states_name(entry, quotes) for entry in value)
        case FieldKind.ITEMS:
            return all(
                _states_amount(item["amount"], quotes)
                for item in value
                if item.get("amount") is not None
            )
        case FieldKind.TEXT:
            return True
