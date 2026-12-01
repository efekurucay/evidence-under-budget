"""Read and execute unambiguous percentage questions from source table cells."""

import argparse
import ast
from collections import Counter
from decimal import Decimal, localcontext
from hashlib import sha256
import json
import math
from pathlib import Path
import re
from typing import NamedTuple
from unicodedata import normalize

DIGESTS = {
    "dev.json": "a847fb7e0d61a3125a1e2909852df6b89f1ee64d2c5ff1bf689e332214deee51",
    "test.json": "831dbfb2e785dbc227f895ce3f24046433467aec67b09db2bd6ac7692a8a30dc",
    "eval_test.json": "1a509efc61d87796728decfc405f053055214946f294de04578c237237155bad",
    "pred.json": "cdd96086e5086cd5544f4e92885fc71635fe812b628a455fdc882adaaa9b4e9e",
    "evaluate.py": "845cd131cab843eceff256cf6d392978cc470a7da4a80107beb56027fdca5c13",
}
YEAR = r"(?:19|20)[0-9]{2}"
PERIOD = rf"(?:fiscal (?:year )?)?({YEAR})"
QUESTION = re.compile(
    rf"what (?:is|was) the percent(?:age)? (change|increase) (?:in|of) "
    rf"(.+?) from {PERIOD} to {PERIOD}\s*\?"
)
NUMERIC = re.compile(r"[+-]?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?")
TOKENS = re.compile(r"[^\W_]+")
OPERATIONS = ("add", "subtract", "multiply", "divide", "exp", "greater",
              "table_max", "table_min", "table_sum", "table_average")


class CellAnswer(NamedTuple):
    value: float
    row: int
    old_column: int
    new_column: int


def folded(text):
    return " ".join(normalize("NFKC", text).casefold().split())


def label_tokens(text):
    tokens = TOKENS.findall(folded(text))
    return tokens[1:] if tokens[:1] == ["the"] else tokens


def amount(text):
    raw = folded(text).replace("−", "-")
    accounting = raw.startswith("(") and raw.endswith(")")
    if accounting:
        raw = raw[1:-1].strip()
    raw = raw.removeprefix("$").strip()
    if len(raw) > 40 or not NUMERIC.fullmatch(raw) or (accounting and raw.startswith(("+", "-"))):
        return None
    value = Decimal(raw.replace(",", ""))
    return -value if accounting else value


def answer(question, table):
    match = QUESTION.fullmatch(folded(question))
    if not match or not table or len(table) < 2:
        return None
    direction, name, old_year, new_year = match.groups()
    if old_year == new_year:
        return None
    headers = [folded(cell) for cell in table[0]]
    if headers[1:].count(old_year) != 1 or headers[1:].count(new_year) != 1:
        return None
    old_column, new_column = (headers.index(year, 1) for year in (old_year, new_year))
    key = label_tokens(name)
    matches = [(index, row) for index, row in enumerate(table[1:], 1)
               if row and key and label_tokens(row[0]) == key]
    if len(matches) != 1:
        return None
    row_index, row = matches[0]
    if len(row) != len(headers):
        return None
    old, new = amount(row[old_column]), amount(row[new_column])
    if old is None or new is None or old <= 0 or (direction == "increase" and new <= old):
        return None
    with localcontext() as context:
        context.prec = 60
        value = round(float((new - old) / old), 5)
    return CellAnswer(value, row_index, old_column, new_column)


def read_frozen(folder, name):
    content = (folder / name).read_bytes()
    if sha256(content).hexdigest() != DIGESTS[name]:
        raise ValueError(f"Unexpected FinQA file hash: {name}")
    return content


def report_id(example_id):
    report, separator, _ = example_id.rpartition("/page_")
    if not report or not separator:
        raise ValueError("Example does not identify its source report")
    return report.casefold()


def by_id(content):
    rows = json.loads(content)
    indexed = {row["id"]: row for row in rows}
    if len(rows) != len(indexed):
        raise ValueError("Repeated FinQA example IDs")
    return indexed


def load_official_executor(content):
    names = {"str_to_num", "process_row", "eval_program"}
    functions = [node for node in ast.parse(content).body
                 if isinstance(node, ast.FunctionDef) and node.name in names]
    if {node.name for node in functions} != names or len(functions) != 3:
        raise ValueError("Pinned evaluator functions are missing")
    namespace = {"all_ops": OPERATIONS}
    module = ast.Module(body=functions, type_ignores=[])
    exec(compile(module, "pinned_finqa_numeric_execution.py", "exec"), namespace)
    return namespace["eval_program"]


def verify_proof(question, table, proof):
    if (not isinstance(proof, dict) or set(proof) != set(CellAnswer._fields)
            or type(proof["value"]) is not float or not math.isfinite(proof["value"])):
        raise ValueError("Malformed cell proof")
    result = CellAnswer(**proof)
    value, row, old_column, new_column = result
    if (any(type(index) is not int for index in (row, old_column, new_column))
            or not 0 < row < len(table)
            or not 0 < old_column < len(table[0])
            or not 0 < new_column < len(table[0])
            or old_column == new_column or len(table[row]) != len(table[0])):
        raise ValueError("Invalid source coordinates")
    match = QUESTION.fullmatch(folded(question))
    if match is None:
        raise ValueError("Cell proof does not identify a supported question")
    direction, name, old_year, new_year = match.groups()
    expected_years = (old_year, new_year)
    bound_years = tuple(folded(table[0][index]) for index in (old_column, new_column))
    old, new = (amount(table[row][index]) for index in (old_column, new_column))
    if (bound_years != expected_years or label_tokens(name) != label_tokens(table[row][0])
            or old is None or new is None or old <= 0 or (direction == "increase" and new <= old)):
        raise ValueError("Cell proof disagrees with source or question")
    with localcontext() as context:
        context.prec = 60
        if value != round(float((new - old) / old), 5):
            raise ValueError("Cell proof arithmetic disagrees with source")
    return result


def evaluate_proof(proposal, row):
    actual = row["qa"]["exe_ans"]
    numeric = type(actual) in (int, float) and proposal.value == actual
    supported = f"table_{proposal.row}" in row["qa"]["gold_inds"]
    return numeric, supported


def baseline_value(predict, execute, table):
    if predict is None:
        return None
    error, value = execute(predict["predicted"], table)
    if error:
        return None
    if type(value) in (int, float) and math.isfinite(value):
        return value
    return value if value in ("yes", "no") else None


def development(rows):
    counts = Counter()
    for row in rows.values():
        result = answer(row["qa"]["question"], row["table"])
        if result is not None:
            numeric, supported = evaluate_proof(result, row)
            counts["accepted"] += 1
            counts["numeric_and_reference_row"] += numeric and supported
            counts["wrong_numeric"] += not numeric
            counts["unmatched_reference_row"] += not supported
    return {"full_development_denominator": len(rows), "development": dict(counts)}


def test_inputs(folder, dev):
    rows = by_id(read_frozen(folder, "test.json"))
    if len(rows) != 1147:
        raise ValueError("Public test cohort is incomplete")
    excluded = {report_id(key) for key in dev}
    return {key: (row["qa"]["question"], row["table"]) for key, row in rows.items()
            if report_id(key) not in excluded}


def preregistration():
    code = Path(__file__)
    protocol = code.with_name("FINQA-CELL-ANSWER.md")
    return {"code_sha256": sha256(code.read_bytes()).hexdigest(),
            "protocol_sha256": sha256(protocol.read_bytes()).hexdigest(),
            "inputs_sha256": DIGESTS}


def write_ledger(folder, dev):
    records = []
    for key, (question, table) in test_inputs(folder, dev).items():
        result = answer(question, table)
        records.append({"id": key, "proof": result._asdict() if result is not None else None})
    payload = {"preregistration": preregistration(), "predictions": records}
    content = (json.dumps(payload, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n").encode()
    with (folder / "prediction-ledger.json").open("xb") as file:
        file.write(content)
    return {"ledger_sha256": sha256(content).hexdigest(), "committed_question_ids": len(records)}


def challenge(folder, dev, ledger_hash):
    content = (folder / "prediction-ledger.json").read_bytes()
    if sha256(content).hexdigest() != ledger_hash:
        raise ValueError("Ledger does not match the committed hash")
    ledger = json.loads(content)
    if ledger["preregistration"] != preregistration():
        raise ValueError("Code, protocol or input digests changed after ledger preparation")
    inputs = test_inputs(folder, dev)
    records = ledger["predictions"]
    if ([record["id"] for record in records] != list(inputs)
            or any(set(record) != {"id", "proof"} for record in records)):
        raise ValueError("Ledger does not cover the complete cohort in its fixed order")
    proofs = {record["id"]: verify_proof(*inputs[record["id"]], record["proof"])
              for record in records if record["proof"] is not None}
    rows = by_id(read_frozen(folder, "test.json"))
    evaluator_rows = by_id(read_frozen(folder, "eval_test.json"))
    predictions = by_id(read_frozen(folder, "pred.json"))
    if len(rows) != 1147 or len(predictions) != 1050 or rows.keys() != evaluator_rows.keys():
        raise ValueError("Public evaluation records are missing or changed")
    if predictions.keys() - rows.keys():
        raise ValueError("Prediction IDs exceed the test cohort")
    for key, row in rows.items():
        evaluation = evaluator_rows[key]
        if (row["table"], row["qa"]["question"], row["qa"]["exe_ans"]) != (
                evaluation["table"], evaluation["qa"]["question"], evaluation["qa"]["exe_ans"]):
            raise ValueError("Test and evaluator record disagreement")
    execute = load_official_executor(read_frozen(folder, "evaluate.py"))
    counts = Counter({
        key: 0 for key in ("baseline_missing", "baseline_invalid", "baseline_outputs",
                           "baseline_correct", "hybrid_correct", "accepted", "changed",
                           "wrong_numeric_overrides", "unsupported_overrides", "gains",
                           "losses", "filled_without_baseline", "repaired_valid_baseline",
                           "repaired_nonnumeric_baseline")
    })
    counts["excluded_overlap"] = len(rows) - len(inputs)
    counts["questions"] = len(inputs)
    counts["supplied_baseline_all_test"] = len(predictions)
    repaired_reports = set()
    transitions = []
    for key in inputs:
        row = rows[key]
        prediction = predictions.get(key)
        original = baseline_value(prediction, execute, row["table"])
        counts["baseline_missing"] += prediction is None
        counts["baseline_invalid"] += prediction is not None and original is None
        actual = row["qa"]["exe_ans"]
        baseline_correct = original is not None and original == actual
        counts["baseline_outputs"] += original is not None
        counts["baseline_correct"] += baseline_correct
        proposal = proofs.get(key)
        if proposal is None:
            counts["hybrid_correct"] += baseline_correct
            continue
        counts["accepted"] += 1
        numeric, supported = evaluate_proof(proposal, row)
        counts["hybrid_correct"] += numeric
        counts["changed"] += original != proposal.value
        counts["wrong_numeric_overrides"] += not numeric
        counts["unsupported_overrides"] += not supported
        counts["gains"] += not baseline_correct and numeric
        counts["losses"] += baseline_correct and not numeric
        if original != proposal.value:
            transitions.append({"id": key, "baseline": original, "proposal": proposal._asdict(),
                                "correct": numeric, "reference_row": supported})
        if not baseline_correct and numeric and supported:
            if original is None:
                counts["filled_without_baseline"] += 1
            elif type(original) in (int, float):
                counts["repaired_valid_baseline"] += 1
                repaired_reports.add(report_id(key))
            else:
                counts["repaired_nonnumeric_baseline"] += 1
    counts["repair_reports"] = len(repaired_reports)
    counts["reports"] = len({report_id(key) for key in inputs})
    return {"counts": dict(counts), "changed_cases": transitions, "ledger_sha256": ledger_hash,
            "passes": counts["repaired_valid_baseline"] >= 3 and counts["repair_reports"] >= 3
            and not (counts["losses"] or counts["wrong_numeric_overrides"] or counts["unsupported_overrides"])}


def synthetic():
    table = [["", "2017", "2018"], ["Revenue", "$1,000", "$1,250"]]
    q = "What was the percentage change in revenue from 2017 to 2018?"
    assert answer(q, table) == CellAnswer(0.25, 1, 1, 2)
    assert answer(q.replace("2017 to 2018", "2018 to 2017"), table).value == -0.2
    assert answer(q, [*table, ["revenue", "50", "20"]]) is None
    assert answer(q, [["", "2017", "2018", "2018"], table[1]]) is None
    assert answer(q, [table[0], ["Revenue", "(1,000)", "1,250"]]) is None
    assert answer(q, [table[0], ["Revenue", "10%", "15%"]]) is None
    assert answer(q, [table[0], ["Revenue", "0", "1,250"]]) is None
    assert answer(q.replace("change", "increase"), [table[0], ["Revenue", "1,250", "1,000"]]) is None
    assert answer(q.replace("percentage change", "difference"), table) is None
    assert answer(q.replace("from 2017 to 2018", "between 2017 and 2018"), table) is None
    result = answer(q, table)
    assert verify_proof(q, table, result._asdict()) == result
    for invalid in (result._replace(old_column=0), result._replace(new_column=1),
                    result._replace(value=25.0), result._replace(row=True)):
        try:
            verify_proof(q, table, invalid._asdict())
        except ValueError:
            continue
        raise AssertionError("Invalid cell proof was accepted")
    return 15


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("development", "prepare", "score"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("--ledger-sha256")
    args = parser.parse_args()
    checks = synthetic()
    dev = by_id(read_frozen(args.folder, "dev.json"))
    if args.phase == "development":
        result = development(dev)
    elif args.phase == "prepare":
        result = write_ledger(args.folder, dev)
    else:
        if not args.ledger_sha256:
            parser.error("--ledger-sha256 is required when scoring")
        result = challenge(args.folder, dev, args.ledger_sha256)
    print(json.dumps({"synthetic_checks": checks, **result}, indent=2))
