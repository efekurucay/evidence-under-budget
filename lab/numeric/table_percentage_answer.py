"""Calculate explicit year-to-year percentage questions from a single table."""

from decimal import localcontext
import re
from typing import NamedTuple

from finqa_cell_answer import YEAR, amount, folded, label_tokens

PERIOD = rf"(?:fy\s*|fiscal (?:year )?)?({YEAR})"
QUESTION = re.compile(
    r"what (?:is|was) the (?:percent(?:age)?|%) (change|increase|decrease) (?:in|of) "
    rf"(.+?) (?:from {PERIOD} to {PERIOD}|between {PERIOD} and {PERIOD})\s*\?"
)
YEAR_IN_HEADER = re.compile(rf"(?<![0-9]){YEAR}(?![0-9])")
PERIOD_ROW = re.compile(
    r"(?:(?:fiscal )?years?|\(?(?:amounts? )?in (?:[a-z]{3} )?"
    r"(?:units|hundreds|thousands|millions|billions)\)?)?"
)
MONTH = r"(?:january|february|march|april|may|june|july|august|september|october|november|december)"
PERIOD_CAPTION = re.compile(
    rf"(?:(?:for )?(?:the )?(?:fiscal )?years? ended(?: {MONTH} [0-9]{{1,2}},?)?"
    rf"|(?:as (?:of|at) )?{MONTH} [0-9]{{1,2}},?)"
)
COMPARISON_COLUMN = re.compile(r"\b(?:change|variance|difference|increase|decrease)\b")


class PercentageAnswer(NamedTuple):
    value: float
    header: int
    row: int
    start_column: int
    end_column: int

    def describe(self, table):
        row = table[self.row]
        start_year, end_year = (table[self.header][index] for index in
                                (self.start_column, self.end_column))
        return (f"{self.value:g}% ({row[0]}, {start_year}: {row[self.start_column]}, "
                f"{end_year}: {row[self.end_column]}).")


def percentage_answer(question, table):
    """Return a rounded percentage with its source coordinates, or abstain."""
    match = QUESTION.fullmatch(folded(question))
    if match is None or len(table) < 2:
        return None
    direction, label, start, end, between_start, between_end = match.groups()
    if start is None:
        start, end = between_start, between_end
        if start >= end:
            return None
    if start == end:
        return None
    headers = [[folded(cell) for cell in row] for row in table[:2]]
    if any(COMPARISON_COLUMN.search(cell) for row in headers for cell in row[1:]):
        return None
    positions = {
        year: [(row_index, column_index)
               for row_index, row in enumerate(headers)
               for column_index, header in enumerate(row[1:], 1)
               if year in YEAR_IN_HEADER.findall(header)]
        for year in (start, end)
    }
    if any(len(columns) != 1 for columns in positions.values()):
        return None
    (header, start_column), (end_header, end_column) = positions[start][0], positions[end][0]
    if (header != end_header or start_column == end_column
            or headers[header][start_column] != start or headers[header][end_column] != end
            or (header == 1 and len(headers[0]) != len(headers[1]))):
        return None
    if header == 1 and (not PERIOD_ROW.fullmatch(headers[1][0])
                        or any(not (PERIOD_ROW.fullmatch(cell) or PERIOD_CAPTION.fullmatch(cell))
                               for cell in headers[0][1:])):
        return None
    key = label_tokens(label)
    matches = [(index, row) for index, row in enumerate(table[header + 1:], header + 1)
               if row and key and label_tokens(row[0]) == key]
    if len(matches) != 1:
        return None
    row_index, row = matches[0]
    if len(row) != len(headers[header]):
        return None
    start_cell, end_cell = (folded(row[index]) for index in (start_column, end_column))
    currencies = set(start_cell + end_cell) & {"$", "€", "£", "¥"}
    if len(currencies) > 1:
        return None
    old, new = (amount(re.sub(r"^\s*([(]?\s*)[€£¥]", r"\1", cell))
                for cell in (start_cell, end_cell))
    if old is None or new is None or old <= 0:
        return None
    with localcontext() as context:
        context.prec = 60
        change = new - old
        if (direction == "increase" and change <= 0) or (direction == "decrease" and change >= 0):
            return None
        numerator = -change if direction == "decrease" else change
        score = round(float(100 * numerator / old), 2)
    return PercentageAnswer(score, header, row_index, start_column, end_column)
