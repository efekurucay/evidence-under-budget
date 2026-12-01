"""Measure paired exact-answer changes from source-bound percentage calculation."""

import argparse
from collections import Counter
from decimal import Decimal
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import sys

from finqa_cell_answer import by_id, read_frozen
from table_percentage_answer import PercentageAnswer, folded, percentage_answer

INPUTS = {
    "tat-train.json": "2df6e722cdbaaa37efcbfb280f5c9a15be29a6ec18f618ef936fe63cc6d07c69",
    "tat-dev.json": "8da095a819af6db3c14877c6df2d4d29960e41d1a63dd1fa853507bd2a616af5",
    "tat-pred.json": "ea7a467d35ea5912fa3068e3eb180c238ea8ba3ca9bcbb29f6a853f174f0d7b6",
    "tat-metric.py": "2aeeac479f89f8c76300af1cc0e8d098eb86af84bc386b38b6ab4af484a6dea8",
    "tat-utils.py": "a84bb2f960737cf0a53733637a674cc4b20ef030a2be6a4b21dc2c4356f415ec",
}
LEDGER = "tat-percentage-ledger.json"
OPERAND = re.compile(r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?")


def read_input(folder, name):
    content = (folder / name).read_bytes()
    if sha256(content).hexdigest() != INPUTS[name]:
        raise ValueError(f"Unexpected TAT-QA file hash: {name}")
    return content


def fingerprint(table):
    return tuple(tuple(folded(cell) for cell in row) for row in table)


def flatten(documents):
    questions = {question["uid"]: (doc["table"]["uid"], doc["table"]["table"], question)
                 for doc in documents for question in doc["questions"]}
    if len(questions) != sum(len(doc["questions"]) for doc in documents):
        raise ValueError("Repeated TAT-QA question IDs")
    return questions


def read_test(folder, train):
    docs = json.loads(read_input(folder, "tat-dev.json"))
    exposed_tables = {fingerprint(doc["table"]["table"]) for doc in train}
    exposed_ids = set(flatten(train))
    for name in ("dev.json", "test.json"):
        finqa = by_id(read_frozen(folder, name))
        exposed_tables.update(fingerprint(row["table"]) for row in finqa.values())
    questions = flatten(docs)
    if len(questions) != 1668 or len(docs) != 278:
        raise ValueError("Public TAT-QA development cohort is incomplete")
    return {key: (uid, table, question) for key, (uid, table, question) in questions.items()
            if key not in exposed_ids and fingerprint(table) not in exposed_tables}


def registration():
    directory = Path(__file__).parent
    files = ("tatqa_percentage_screen.py", "table_percentage_answer.py", "finqa_cell_answer.py",
             "TATQA-PERCENTAGE.md")
    return {name: sha256((directory / name).read_bytes()).hexdigest() for name in files}


def prepare(folder, test):
    records = []
    for key, (_, table, question) in test.items():
        proof = percentage_answer(question["question"], table)
        records.append({"id": key, "proof": proof._asdict() if proof is not None else None})
    payload = {"registration": registration(), "predictions": records}
    content = (json.dumps(payload, sort_keys=True, allow_nan=False) + "\n").encode()
    with (folder / LEDGER).open("xb") as file:
        file.write(content)
    return {"ledger_sha256": sha256(content).hexdigest(), "committed_question_ids": len(records)}


def load_metric(folder):
    utils = type(sys)("tatqa_utils")
    if "tatqa_utils" in sys.modules:
        raise RuntimeError("Unexpected loaded evaluator utils")
    exec(compile(read_input(folder, "tat-utils.py"), "tatqa_utils.py", "exec"), utils.__dict__)
    sys.modules["tatqa_utils"] = utils
    module = {"__name__": "tatqa_metric"}
    exec(compile(read_input(folder, "tat-metric.py"), "tatqa_metric.py", "exec"), module)
    metric = module["TaTQAEmAndF1"]()

    def exact(question, prediction, scale):
        if type(prediction) in (int, float):
            prediction = str(prediction)
        metric(question, prediction, scale)
        return bool(metric._details[-1]["em"])

    return exact


def numerals(text):
    return Counter(Decimal(raw.replace(",", "")) for raw in OPERAND.findall(text))


def reference_agrees(table, question, proof):
    row = table[proof.row]
    start = numerals(row[proof.start_column])
    end = numerals(row[proof.end_column])
    if len(start) != 1 or len(end) != 1:
        return False
    return (question["scale"] == "percent" and question["answer_type"] == "arithmetic"
            and start + end <= numerals(question["derivation"]))


def evaluate(exact, question, table, proof):
    return (exact(question, f"{proof.value:.2f}", "percent"),
            reference_agrees(table, question, proof))


def develop(folder, train):
    exact = load_metric(folder)
    counts = Counter(accepted=0, exact=0, supported_exact=0, contradicted=0, no_operand_match=0)
    questions = flatten(train)
    for _, table, question in questions.values():
        proof = percentage_answer(question["question"], table)
        if proof is not None:
            numeric, supported = evaluate(exact, question, table, proof)
            counts["accepted"] += 1
            counts["exact"] += numeric
            counts["supported_exact"] += numeric and supported
            counts["contradicted"] += not numeric
            counts["no_operand_match"] += not supported
    return {"development_questions": len(questions), "counts": dict(counts)}


def score(folder, test, expected_digest):
    content = (folder / LEDGER).read_bytes()
    if sha256(content).hexdigest() != expected_digest:
        raise ValueError("Ledger digest does not match")
    ledger = json.loads(content)
    if ledger["registration"] != registration():
        raise ValueError("Code or protocol changed after ledger preparation")
    records = ledger["predictions"]
    if [row["id"] for row in records] != list(test) or any(set(row) != {"id", "proof"} for row in records):
        raise ValueError("Ledger does not cover the complete frozen cohort")
    proofs = {}
    for row in records:
        if row["proof"] is not None:
            key = row["id"]
            _, table, q = test[key]
            proof = PercentageAnswer(**row["proof"])
            if proof != percentage_answer(q["question"], table):
                raise ValueError("Proof does not bind to the source table")
            proofs[key] = proof
    baseline = json.loads(read_input(folder, "tat-pred.json"))
    if len(baseline) != 1668 or test.keys() - baseline.keys():
        raise ValueError("Cached baseline coverage is incomplete")
    exact = load_metric(folder)
    counts = Counter(baseline_correct=0, hybrid_correct=0, accepted=len(proofs),
                     candidate_correct=0, candidate_wrong=0, candidate_operand_mismatch=0,
                     gained=0, lost=0, supported_gains_from_valid_numeric=0)
    gain_tables = set()
    transitions = []
    for key, (uid, table, question) in test.items():
        original_answer, original_scale = baseline[key]
        original_correct = exact(question, original_answer, original_scale)
        counts["baseline_correct"] += original_correct
        proof = proofs.get(key)
        if proof is None:
            counts["hybrid_correct"] += original_correct
            continue
        numeric, supported = evaluate(exact, question, table, proof)
        counts["hybrid_correct"] += numeric
        counts["candidate_correct"] += numeric
        counts["candidate_wrong"] += not numeric
        counts["candidate_operand_mismatch"] += not supported
        gained = numeric and not original_correct
        lost = original_correct and not numeric
        counts["gained"] += gained
        counts["lost"] += lost
        if gained and supported and type(original_answer) in (int, float) and math.isfinite(original_answer):
            counts["supported_gains_from_valid_numeric"] += 1
            gain_tables.add(uid)
        if gained or lost or not supported or not numeric:
            transitions.append({"id": key, "table_id": uid, "proof": proof._asdict(),
                                "sample_prediction": [original_answer, original_scale],
                                "reference_match": numeric, "reference_operands": supported,
                                "gained": gained, "lost": lost})
    counts["gain_tables"] = len(gain_tables)
    counts["questions"] = len(test)
    counts["excluded_overlap"] = 1668 - len(test)
    counts["table_contexts"] = len({uid for uid, _, _ in test.values()})
    passed = (counts["supported_gains_from_valid_numeric"] >= 3 and counts["gain_tables"] >= 3
              and counts["lost"] == 0 and counts["candidate_wrong"] == 0
              and counts["candidate_operand_mismatch"] == 0)
    return {"counts": dict(counts), "transitions": transitions, "ledger_sha256": expected_digest,
            "passes": passed}


def synthetic():
    q = "What was the percentage change in income from 2017 to 2018?"
    table = [["", "2017", "2018"], ["Income", "$100", "$125"]]
    proof = percentage_answer(q, table)
    assert proof == PercentageAnswer(25.0, 0, 1, 1, 2)
    assert proof.describe(table) == "25% (Income, 2017: $100, 2018: $125)."
    assert percentage_answer(q, [["", "Year ended", ""], *table]).header == 1
    assert percentage_answer(q, [["", "US", "International"], *table]) is None
    assert percentage_answer(q, [["", "Budget", ""], ["Units sold", "2017", "2018"], table[1]]) is None
    assert percentage_answer(q, [["", "2017", "2018", "December 31, 2018"], table[1]]) is None
    assert percentage_answer(q, [["", "2017", "2018", "Change"], ["Income", "100", "125", "25"]]) is None
    assert percentage_answer(q, [table[0], ["Income", "10%", "15%"]]) is None
    assert percentage_answer(q, [table[0], ["Income", "$100", "€125"]]) is None
    assert percentage_answer(q, [table[0], ["Income", "＄100", "€125"]]) is None
    assert percentage_answer(q, [*table, table[1]]) is None
    assert percentage_answer(q, [table[0], ["Income", "0", "2"]]) is None
    assert percentage_answer(q.replace("from 2017 to", "between 2017 and"), table) == proof
    assert percentage_answer(q.replace("from 2017 to 2018", "between 2018 and 2017"), table) is None
    shrink = q.replace("change", "decrease")
    assert percentage_answer(shrink, [table[0], ["Income", "100", "75"]]).value == 25
    assert percentage_answer(shrink, table) is None
    reference = {"scale": "percent", "answer_type": "arithmetic", "derivation": "(125-100)/100"}
    assert reference_agrees(table, reference, proof)
    assert not reference_agrees(table, {**reference, "derivation": "(125-25)/25"}, proof)
    return 18


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("development", "prepare", "score"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("--ledger-sha256")
    args = parser.parse_args()
    checks = synthetic()
    train = json.loads(read_input(args.folder, "tat-train.json"))
    if args.phase == "development":
        result = develop(args.folder, train)
    else:
        test = read_test(args.folder, train)
        if args.phase == "prepare":
            result = prepare(args.folder, test)
        else:
            if not args.ledger_sha256:
                parser.error("--ledger-sha256 is required when scoring")
            result = score(args.folder, test, args.ledger_sha256)
    print(json.dumps({"synthetic_checks": checks, **result}, indent=2, allow_nan=False))
