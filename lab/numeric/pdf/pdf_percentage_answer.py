"""Compute a monthly year-over-year change with physical PDF cell evidence."""

import argparse
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP, localcontext
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

import pdfplumber

from pdf_cells import PRINTED_INTEGER, lookup, read_cell, read_tables, source_tables

ROWS = ("Bütçe Giderleri", "Faiz Hariç Giderler", "Faiz Giderleri",
        "Bütçe Gelirleri", "Vergi Gelirleri")


def parse_amount(text):
    if PRINTED_INTEGER.fullmatch(text) is None:
        return None
    return int(text.replace(".", "").replace("−", "-"))


def percentage(resolve, tables, row, start, end, month, unit="Milyon TL"):
    if start == end:
        return None
    old, new = (resolve(tables, row, year, month, unit) for year in (start, end))
    if (not old or not new or old["page"] != new["page"] or old["unit"] != unit or new["unit"] != unit
            or old["source_boxes"]["row"] != new["source_boxes"]["row"]
            or old["source_boxes"]["unit"] != new["source_boxes"]["unit"]):
        return None
    if (old["source_boxes"]["year"] == new["source_boxes"]["year"]
            or old["source_boxes"]["value"] == new["source_boxes"]["value"]):
        return None
    a, b = (parse_amount(item["value"]) for item in (old, new))
    if a is None or b is None or a <= 0:
        return None
    with localcontext() as context:
        context.prec = 60
        change = (Decimal(100) * (b - a) / a).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    return {"percentage": str(change), "row": row, "month": month, "page": old["page"],
            "operands": [{"year": year, **item} for year, item in ((start, old), (end, new))]}


def confirm_boxes(pdf, answer):
    page = pdf.pages[answer["page"] - 1]
    for operand in answer["operands"]:
        bounds = operand["source_boxes"]["value"]
        left, top, right, bottom = bounds
        box = (left - .02, top - .02, right + .02, bottom + .02)
        if page.crop(box).extract_text().strip() != operand["value"]:
            return False
    return True


def read_summary(path, page, month, start, end):
    text = subprocess.check_output(
        ["pdftotext", "-f", str(page), "-l", str(page), "-layout", str(path), "-"],
        text=True, timeout=20,
    )
    lines = text.splitlines()
    headers = []
    for i, line in enumerate(lines):
        cells = re.split(r"\s{2,}", line.strip())
        base = [cell.rstrip("*") for cell in cells[:7]]
        years = [start, end, f"{end}/{start}"]
        lookback = lines[max(0, i - 2):i]
        if (base == ["(Milyon TL)", "Bütçe", month, "Yüzde", "Bütçe", month, "Yüzde"]
                and any(prior.split() == years for prior in lookback)
                and "Değişim" in " ".join(lines[max(0, i - 1):i + 1])):
            headers.append(i)
    if len(headers) != 1:
        return {}
    rows = {}
    seen = set()
    data_started = False
    for line in lines[headers[0] + 1:]:
        cells = re.split(r"\s{2,}", line.strip())
        if cells == [""] or (not data_started and cells == ["(%)"]):
            continue
        if cells[0] in ROWS:
            if cells[0] in seen:
                raise ValueError("Repeated monthly comparison row")
            seen.add(cells[0])
            data_started = True
        if len(cells) != 8:
            break
        data_started = True
        if cells[0] not in ROWS:
            continue
        row, old_budget, old_month, old_share, new_budget, new_month, new_share, rate = cells
        if not (PRINTED_INTEGER.fullmatch(old_budget) and PRINTED_INTEGER.fullmatch(new_budget)
                and re.fullmatch(r"-?[0-9]+,[0-9]", rate)
                and re.fullmatch(r"-?[0-9]+,[0-9]", old_share)
                and re.fullmatch(r"-?[0-9]+,[0-9]", new_share)):
            continue
        a, b = (parse_amount(amount) for amount in (old_month, new_month))
        if a is not None and b is not None:
            rows[row] = (a, b, Decimal(rate.replace(",", ".")))
    return rows


def verify(pdf_dir, cohort_path):
    cohort = json.loads(cohort_path.read_bytes())
    counts = {arm: Counter(exact=0, incorrect=0, abstentions=0, unresolved=0, controls_returned=0)
              for arm in ("whole_row", "coordinates")}
    records = []
    for source in cohort["sources"]:
        pdf_path = pdf_dir / f"{source['id']}.pdf"
        if sha256(pdf_path.read_bytes()).hexdigest() != source["sha256"]:
            raise ValueError(f"Public source differs: {pdf_path.name}")
        month, end = (source["cells"][0][field] for field in ("month", "year"))
        start = str(int(end) - 1)
        arms = {
            "whole_row": (lookup, read_tables(pdf_path, cohort["pdf_pages"])),
            "coordinates": (read_cell, source_tables(pdf_path, cohort["pdf_pages"])),
        }
        references = read_summary(pdf_path, 2, month, start, end)
        with pdfplumber.open(pdf_path) as pdf:
            for row in ROWS:
                base = references.get(row)
                record = {"source": source["id"], "month": month, "start_year": start,
                          "end_year": end, "row": row,
                          "published": None if base is None else [base[0], base[1], str(base[2])]}
                for arm, (reader, tables) in arms.items():
                    proof = percentage(reader, tables, row, start, end, month)
                    record[arm] = proof
                    if base is None:
                        outcome = "unresolved"
                    elif proof is None:
                        outcome = "abstentions"
                    else:
                        a, b = (parse_amount(item["value"]) for item in proof["operands"])
                        actual = a, b, Decimal(proof["percentage"])
                        outcome = "exact" if actual == base and confirm_boxes(pdf, proof) else "incorrect"
                    counts[arm][outcome] += 1
                records.append(record)
        for arm, (reader, tables) in arms.items():
            controls = (percentage(reader, tables, ROWS[0], "1900", end, month),
                        percentage(reader, tables, ROWS[0], start, end, month, "TL"),
                        percentage(reader, tables, ROWS[0], start, start, month))
            counts[arm]["controls_returned"] += sum(proof is not None for proof in controls)
    questions = len(cohort["sources"]) * len(ROWS)
    if not questions or len(records) != questions:
        raise ValueError("Unexpected fixed denominator")
    baseline, candidate = (counts[arm] for arm in ("whole_row", "coordinates"))
    passed = (candidate["exact"] * 5 >= questions * 4 and candidate["exact"] > baseline["exact"]
              and not any(candidate[key] for key in ("incorrect", "unresolved", "controls_returned")))
    return {"questions": questions, "negative_controls_per_arm": len(cohort["sources"]) * 3, "counts": counts,
            "passes": passed, "records": records}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("verify", help="Compare the two PDF extraction paths")
    check.add_argument("pdf_dir", type=Path)
    check.add_argument("cohort", type=Path)
    query = commands.add_parser("answer", help="Calculate a change with cell citations")
    query.add_argument("pdf", type=Path)
    query.add_argument("row")
    query.add_argument("start")
    query.add_argument("end")
    query.add_argument("month")
    args = parser.parse_args()
    if args.command == "verify":
        result = verify(args.pdf_dir, args.cohort)
    else:
        result = percentage(read_cell, source_tables(args.pdf, [1, 2]),
                            args.row, args.start, args.end, args.month)
    print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
