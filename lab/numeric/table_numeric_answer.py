"""Bind year-specific quantities to uniquely identified table cells."""

from decimal import localcontext
import re
from typing import NamedTuple

from finqa_cell_answer import amount, folded, label_tokens
from table_percentage_answer import MONTH, PERIOD, PERIOD_CAPTION, YEAR_IN_HEADER

LOOKUP = re.compile(rf"what (?:is|was) (.+?) (?:in|for|as of) {PERIOD}\s*\?")
YEAR_FIRST = re.compile(rf"(?:in|for) {PERIOD},\s+what (?:is|was) (.+?)\s*\?")
PAIR = re.compile(
    r"what (?:is|was) the (average|sum|combined amount|difference|change|increase|decrease) "
    r"(?:(?:in|of|amount of) )?(.+?) "
    rf"(?:(from|between) {PERIOD} (to|and)|(?:in|for|of) {PERIOD} (and)) {PERIOD}\s*\?"
)
RATIOS = (
    (re.compile(rf"what (?:is|was) the ratio of (.+?) to (.+?) (?:in|for) {PERIOD}\s*\?"), "ratio"),
    (re.compile(rf"what (?:is|was) (.+?) as a percentage of (.+?) (?:in|for) {PERIOD}\s*\?"), "share"),
    (re.compile(rf"what percentage of (.+?) (?:is|was) (.+?) (?:in|for) {PERIOD}\s*\?"), "share-reversed"),
)
DERIVED_LABEL = re.compile(
    r"^(?:the )?(?:percentage|percent|change|difference|increase|decrease|"
    r"average|combined|sum|ratio|total of|proportion|how much)\b"
)
YEAR_HEADER = re.compile(
    rf"(?P<date>{MONTH} [0-9]{{1,2}},? )?(?:fy\s*)?"
    r"(?P<year>(?:19|20)[0-9]{2})(?P<currency> \([$€£¥]\))?"
)
SCALE = re.compile(r"\b(?:in|amounts in) (?:[a-z]{3} )?(thousands?|millions?|billions?)\b")
CURRENCY_SCALE = re.compile(r"(?:(?:usd|cad|eur|gbp|aud)|[$€£¥])\s*(m|bn|k|'000)")
UNIT_CAPTION = re.compile(
    r"(?:amounts |dollars |pounds |euros )?in (?:[a-z]{3} )?(?:thousands?|millions?|billions?)"
    r"(?: of (?:[$€£¥]|dollars|pounds|euros|usd|cad|eur|gbp|aud))?"
    r"(?:,? except (?:for )?(?:per (?:common )?share (?:data|amounts)|percentages?))?"
)
PER_SHARE = re.compile(r"\bper (?:common |ordinary |diluted )?share\b")
SHARE_COUNT = re.compile(r"\b(?:number of|shares outstanding|shares used)\b")
UNIT_EXCEPTIONS = re.compile(r"\b(?:exchange|interest|tax|discount) rates?\b")
COMPARISON = re.compile(r"\b(?:change|variance|difference|increase|decrease|growth)\b")


class NumericAnswer(NamedTuple):
    value: str
    scale: str
    operation: str
    header: int
    cells: tuple[tuple[int, int], ...]


def question_form(question):
    text = folded(question)
    for pattern, operation in RATIOS:
        match = pattern.fullmatch(text)
        if match:
            first, second, year = match.groups()
            if operation == "share-reversed":
                return "share", (second, first), (year,)
            return operation, (first, second), (year,)
    pair = PAIR.fullmatch(text)
    if pair:
        operation, label, direction, directed_year, joiner, listed_year, _, end = pair.groups()
        start = directed_year or listed_year
        if ((direction == "from" and joiner != "to") or
                (direction == "between" and joiner != "and") or start == end
                or (direction == "between" and start >= end)
                or (direction is None and operation not in ("average", "sum", "combined amount"))):
            return None
        if operation in ("change", "increase", "decrease") and direction != "from":
            return None
        if operation == "difference" and direction != "between":
            return None
        if label.startswith(("of ", "in ")):
            return None
        if operation in ("average", "sum", "combined amount") and direction == "from":
            if not 0 < int(end) - int(start) <= 7:
                return None
            return operation, (label,), tuple(str(year) for year in range(int(start), int(end) + 1))
        return operation, (label,), (start, end)
    lookup = LOOKUP.fullmatch(text)
    if lookup:
        label, year = lookup.groups()
        return "lookup", (label,), (year,)
    year_first = YEAR_FIRST.fullmatch(text)
    if year_first:
        year, label = year_first.groups()
        return "lookup", (label,), (year,)
    return None


def scale_marks(text):
    units = {match.rstrip("s") for match in SCALE.findall(text)}
    short = CURRENCY_SCALE.fullmatch(text.strip("() "))
    if short:
        units.add({"m": "million", "bn": "billion", "k": "thousand", "'000": "thousand"}[short[1]])
    return units


def locate_columns(headers, years):
    found = []
    for year in years:
        occurrences = [(i, j) for i, cells in enumerate(headers)
                       for j, label in enumerate(cells[1:], 1)
                       if year in YEAR_IN_HEADER.findall(label)]
        if len(occurrences) != 1:
            return None
        i, j = occurrences[0]
        match = YEAR_HEADER.fullmatch(headers[i][j])
        if match is None or match["year"] != year:
            return None
        found.append((i, j, match["date"], match["currency"]))
    first_header, _, date, currency = found[0]
    if any((i, d, c) != (first_header, date, currency) for i, _, d, c in found):
        return None
    return first_header, tuple(j for _, j, _, _ in found)


def period_caption(text):
    return (not text or text in {"year", "years", "fiscal year", "fiscal years", "year ended"}
            or PERIOD_CAPTION.fullmatch(text) is not None or unit_caption(text))


def unit_caption(text):
    caption = text.strip("() ")
    return bool(UNIT_CAPTION.fullmatch(caption) or CURRENCY_SCALE.fullmatch(caption))


def money_amount(text):
    cell = folded(text)
    if cell and cell[0] in "$€£¥":
        cell = cell[1:].strip()
    elif cell.startswith("(") and cell[1:2] in {"$", "€", "£", "¥"}:
        cell = "(" + cell[2:]
    return amount(cell)


def bind_answer(form, table):
    operation, labels, years = form
    if any(DERIVED_LABEL.match(label) for label in labels):
        return None
    headers = [[folded(cell) for cell in row] for row in table[:2]]
    located = locate_columns(headers, years)
    if located is None:
        return None
    header, columns = located
    if header == 1 and (len(headers[0]) != len(headers[1])
                        or not period_caption(headers[1][0])
                        or not all(period_caption(cell) for cell in headers[0][1:])):
        return None
    column_captions = tuple(headers[0][column] if header == 1 and unit_caption(headers[0][column])
                            else "" for column in columns)
    if len(set(column_captions)) != 1:
        return None
    compare = operation in ("difference", "change", "increase", "decrease")
    if compare and any(COMPARISON.search(cell) for row in headers[:header + 1] for cell in row[1:]):
        return None
    rows = []
    for label in labels:
        key = label_tokens(label)
        matches = [i for i, row in enumerate(table)
                   if i > header and row and key and label_tokens(row[0]) == key]
        if len(matches) != 1 or len(table[matches[0]]) != len(headers[header]):
            return None
        rows.append(matches[0])
    if len(set(rows)) != len(rows):
        return None
    cells = tuple((row, column) for row in rows for column in columns)
    texts = [folded(table[row][column]) for row, column in cells]
    if len(set("".join(texts)) & {"$", "€", "£", "¥"}) > 1:
        return None
    percents = all(text.endswith("%") for text in texts)
    amounts = [money_amount(text.removesuffix("%")) if percents else money_amount(text)
               for text in texts]
    ratio = operation in ("ratio", "share")
    if any(value is None for value in amounts) or (percents and (compare or ratio)):
        return None
    labels_in_source = [folded(table[row][0]) for row in rows]
    scopes = [header_row[0] for header_row in headers[:header + 1] if unit_caption(header_row[0])]
    if column_captions[0]:
        scopes.append(column_captions[0])
    if len(set(caption.strip("() ") for caption in scopes)) > 1:
        return None
    marks = {unit for cell in scopes + labels_in_source for unit in scale_marks(cell)}
    if len(marks) > 1:
        return None
    per_share = [bool(PER_SHARE.search(label) and not SHARE_COUNT.search(label)) for label in labels]
    if ratio and (per_share[0] != per_share[1] or amounts[1] <= 0 or amounts[0] < 0):
        return None
    if percents or operation == "share":
        scale = "percent"
    elif ratio or per_share[0] or UNIT_EXCEPTIONS.search(labels[0]):
        scale = ""
    elif marks and not any("except" in cell and "per share" not in cell and
                           "percentage" not in cell for cell in scopes):
        scale = marks.pop()
    else:
        return None
    with localcontext() as context:
        context.prec = 60
        value = amounts[0]
        if ratio:
            value = value / amounts[1] * (100 if operation == "share" else 1)
        elif operation == "average":
            value = sum(amounts) / len(amounts)
        elif operation in ("sum", "combined amount"):
            value = sum(amounts)
        elif compare:
            value = amounts[1] - value
            if operation == "difference":
                value = abs(value)
            if operation in ("increase", "decrease"):
                if (operation == "increase" and value <= 0) or (operation == "decrease" and value >= 0):
                    return None
                value = abs(value)
    return NumericAnswer(format(value, "f"), scale, operation, header, cells)


def numeric_answer(question, table):
    form = question_form(question)
    if form is None or len(table) < 2 or len(table[0]) < 2:
        return None
    direct = bind_answer(form, table)
    if any(len(row) != len(table[0]) for row in table):
        return direct
    transposed = bind_answer(form, list(map(list, zip(*table))))
    if transposed is None:
        return direct
    transposed = transposed._replace(cells=tuple((column, row) for row, column in transposed.cells))
    if direct and (direct.cells, direct.value, direct.scale) != (transposed.cells, transposed.value, transposed.scale):
        return None
    return direct or transposed
