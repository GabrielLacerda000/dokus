"""Does a quote actually state the value that was extracted from it?

Finding the quote in the Document proves the quote exists, not that it backs the value. These
checks compare the two deterministically, per FieldKind. Free text (``subject``, ``duration``,
item descriptions) is paraphrased by models and is not compared.
"""

import re
import unicodedata
from collections.abc import Collection, Sequence
from datetime import date
from decimal import Decimal
from typing import Any, assert_never

from app.domain.documents.enums import FieldKind
from app.domain.documents.schemas import ADJUSTMENTS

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
_DOTTED = re.compile(r"(?<!\w)(?:[^\W\d_]\.){2,}(?:[^\W\d_](?!\w))?")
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


def _lines_touched(lines: Sequence[str], quote: str) -> list[set[int]]:
    """For each place ``quote`` occurs in ``lines``, spacing and case aside, the lines it touches.

    A match cannot start or end inside a word or a number: "50,00" is not in "150,00".
    """
    wanted = " ".join(quote.split()).casefold()
    if not wanted:
        return []
    pattern = re.escape(wanted)
    if wanted[0].isalnum():
        pattern = r"(?<!\w)(?<!\d[.,])" + pattern
    if wanted[-1].isalnum():
        pattern += r"(?!\w)(?![.,]\d)"
    folded = [line.casefold() for line in lines]
    spans = []
    start = 0
    for line in folded:
        spans.append((start, start + len(line)))
        start += len(line) + 1
    return [
        {
            index
            for index, (begin, end) in enumerate(spans)
            if begin < match.end() and match.start() < end
        }
        for match in re.finditer(pattern, " ".join(folded))
    ]


def _lines_of_items(
    lines: Sequence[str], item_quotes: Sequence[str], words: Collection[str]
) -> set[int]:
    """The lines holding the items: each quote claims one place where it occurs.

    A short quote ("500,00") may occur in several places. The most specific quotes choose first,
    and each prefers a place no other item holds and no word of the Adjustment names.
    """
    claimed: set[int] = set()
    for places in sorted((_lines_touched(lines, quote) for quote in item_quotes), key=len):
        free = [place for place in places if not place & claimed]
        if free:
            claimed |= min(free, key=lambda place: any(_names(lines[i], words) for i in place))
    return claimed


def _names(line: str, words: Collection[str]) -> bool:
    # "I.P.I." is read as "IPI".
    undotted = _DOTTED.sub(lambda match: match[0].replace(".", ""), line)
    return not set(words).isdisjoint(_words(undotted).split())


def page_names_adjustment(
    field: str, value: Any, page: str, quotes: Sequence[str], item_quotes: Sequence[str]
) -> bool:
    """True if a line of ``page`` touched by ``quotes``, and holding no item, names ``value``."""
    lines = [line for raw in page.splitlines() if (line := " ".join(raw.split()))]
    words = ADJUSTMENTS[field].words
    quoted = {i for quote in quotes for place in _lines_touched(lines, quote) for i in place}
    return any(
        _names(lines[i], words) and _states_amount(value, [lines[i]])
        for i in quoted - _lines_of_items(lines, item_quotes, words)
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
        case _:
            assert_never(kind)
