"""Read exact fiscal table cells from physical PDF page geometry."""

from dataclasses import dataclass
import re

import pdfplumber


YEAR = re.compile(r"(?:19|20)[0-9]{2}")


GROUP = re.compile(r"(?:19|20)[0-9]{2}(?:\s*/\s*(?:19|20)[0-9]{2})?")


AMOUNT = re.compile(r"[+−-]?[0-9]+(?:[.,][0-9]+)*")


MIN_PARENT_SHARE = 0.90


ALIGN_TOLERANCE = 1.0


@dataclass(frozen=True)
class Cell:
    text: str
    box: tuple[float, float, float, float]


def row_cells(values, boxes):
    return [Cell(" ".join(value.split()), box)
            for value, box in zip(values, boxes, strict=True) if box and value and value.strip()]


def parent_share(leaf, band):
    left, _, right, _ = leaf.box
    band_left, _, band_right, _ = band.box
    return max(0.0, min(right, band_right) - max(left, band_left)) / (right - left)


def column_bindings(table):
    rows = table.extract()
    if len(rows) < 3:
        return None
    groups, leaves = [row_cells(rows[i], table.rows[i].cells) for i in (0, 1)]
    years = [group for group in groups if YEAR.fullmatch(group.text)]
    if len(years) < 2 or len({group.text for group in groups}) != len(groups):
        return None
    if not all(GROUP.fullmatch(group.text) for group in groups):
        return None
    bindings = []
    for leaf in leaves:
        parents = [group for group in groups if parent_share(leaf, group) >= MIN_PARENT_SHARE]
        if len(parents) != 1 or not any(char.isalpha() for char in leaf.text):
            return None
        bindings.append((parents[0], leaf))
    names = [tuple(leaf.text.casefold() for parent, leaf in bindings if parent == group) for group in years]
    if len(names[0]) < 2 or len(set(names[0])) != len(names[0]) or any(group != names[0] for group in names):
        return None
    if len(set((group.text, leaf.text.casefold()) for group, leaf in bindings)) != len(bindings):
        return None
    return bindings, rows


def aligned(value, leaf):
    return all(abs(value.box[index] - leaf.box[index]) <= ALIGN_TOLERANCE for index in (0, 2))


def bound_rows(table):
    resolved = column_bindings(table)
    if resolved is None:
        return []
    bindings, rows = resolved
    leftmost = min(leaf.box[0] for _, leaf in bindings)
    result = []
    for row_index in range(2, len(rows)):
        cells = row_cells(rows[row_index], table.rows[row_index].cells)
        labels = [cell for cell in cells if cell.box[2] <= leftmost + ALIGN_TOLERANCE
                  and any(char.isalpha() for char in cell.text)]
        if len(labels) != 1:
            continue
        values = [[cell for cell in cells if aligned(cell, leaf) and AMOUNT.fullmatch(cell.text)]
                  for _, leaf in bindings]
        if any(len(matches) != 1 for matches in values) or len(cells) != len(values) + 1:
            continue
        unique_values = [matches[0] for matches in values]
        if len(set(unique_values)) != len(bindings):
            continue
        result.append((labels[0], list(zip(bindings, unique_values, strict=True))))
    return result


def lookup(tables, row_label, year, month, unit):
    matches = []
    for page, rows, unit_box, source_unit in tables:
        if source_unit != f"({unit})":
            continue
        for row, values in rows:
            if row.text.casefold() != row_label.casefold():
                continue
            for (group, leaf), cell in values:
                if (group.text, leaf.text.casefold()) != (year, month.casefold()):
                    continue
                boxes = {name: item.box for name, item in
                         (("row", row), ("year", group), ("month", leaf), ("value", cell))}
                boxes["unit"] = unit_box
                matches.append({
                    "value": cell.text, "unit": unit, "page": page,
                    "source_boxes": {name: [round(point, 3) for point in box]
                                     for name, box in boxes.items()},
                })
    return matches[0] if len(matches) == 1 else None


def read_tables(path, pages):
    found = []
    with pdfplumber.open(path) as pdf:
        for page_number in pages:
            page = pdf.pages[page_number - 1]
            for table in page.find_tables():
                rows = bound_rows(table)
                if not rows:
                    continue
                left, top, _, _ = table.bbox
                right = min(leaf.box[0] for (_, leaf), _ in rows[0][1])
                if right <= left:
                    continue
                unit_box = (left, top, right, table.rows[1].bbox[3])
                source_unit = " ".join(page.crop(unit_box).extract_text().split())
                found.append((page_number, rows, unit_box, source_unit))
    return found


PRINTED_INTEGER = re.compile(r"[+−-]?(?:[0-9]{1,3}(?:\.[0-9]{3})+|[0-9]+)")


BOX_KEYS = ("x0", "top", "x1", "bottom")


def box(item):
    return tuple(item[key] for key in BOX_KEYS)


def source_tables(path, page_numbers):
    candidates = []
    with pdfplumber.open(path) as pdf:
        for number in page_numbers:
            page = pdf.pages[number - 1]
            for table in page.find_tables():
                if len(table.rows) < 3:
                    continue
                extracted = table.extract()
                raw_groups, leaves = [row_cells(extracted[i], table.rows[i].cells) for i in (0, 1)]
                years = [group for group in raw_groups if YEAR.fullmatch(group.text)]
                if len({year.text for year in years}) != len(years) or len(years) < 2:
                    continue
                if not all(GROUP.fullmatch(group.text) for group in raw_groups):
                    continue
                left, top, right, bottom = table.bbox
                header_bottom = table.rows[1].bbox[3]
                body_left = min(group.box[0] for group in raw_groups)
                if not left < body_left < right or not header_bottom < bottom:
                    continue
                unit_box = (left, top, body_left, header_bottom)
                unit = " ".join(page.crop(unit_box).extract_text().split())
                if unit != "(Milyon TL)":
                    continue
                bindings = []
                for leaf in leaves:
                    parents = [group for group in raw_groups if parent_share(leaf, group) >= .9]
                    if len(parents) == 1 and parents[0] in years:
                        bindings.append((parents[0], leaf))
                label_area = (left, header_bottom, body_left, bottom)
                labels = page.within_bbox(label_area).extract_text_lines()
                words = page.within_bbox((left, header_bottom, right, bottom)).extract_words()
                candidates.append((number, bindings, unit_box, labels, words))
    return candidates


def aligned_value(words, label, group, leaf):
    left, _, right, _ = leaf.box
    numeric_band = [
        word for word in words
        if word["x0"] < right and word["x1"] > left
        and word["top"] < label["bottom"] and word["bottom"] > label["top"]
    ]
    if len(numeric_band) != 1:
        return None
    word = numeric_band[0]
    if (
        max(left, group.box[0]) <= word["x0"] < word["x1"] <= min(right, group.box[2])
        and abs(word["bottom"] - label["bottom"]) <= 1
        and PRINTED_INTEGER.fullmatch(word["text"])
    ):
        return word
    return None


def read_cell(candidates, row, year, month, unit):
    if unit != "Milyon TL":
        return None
    scoped = []
    for page, bindings, unit_box, labels, words in candidates:
        period = [(group, leaf) for group, leaf in bindings if leaf.text.casefold() == month.casefold()]
        if len(period) != len({group.text for group, _ in period}) or len(period) < 2:
            continue
        for group, leaf in period:
            if group.text == year:
                scoped.extend((page, group, leaf, unit_box, label, words) for label in labels
                              if " ".join(label["text"].split()).casefold() == row.casefold())
    if len(scoped) != 1:
        return None
    page, group, leaf, unit_box, label, words = scoped[0]
    value = aligned_value(words, label, group, leaf)
    if value is None:
        return None
    boxes = {"row": box(label), "year": group.box, "month": leaf.box, "unit": unit_box,
             "value": box(value)}
    return {"value": value["text"], "unit": unit, "page": page,
            "source_boxes": {name: [round(point, 3) for point in bounds]
                             for name, bounds in boxes.items()}}
