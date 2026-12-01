"""Evaluate guarded numeric table answers against cached and fresh TAT-QA references."""

import argparse
from collections import Counter, defaultdict
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
from hashlib import sha256
import json
from pathlib import Path

from finqa_cell_answer import by_id, read_frozen
from table_numeric_answer import NumericAnswer, numeric_answer
from table_percentage_answer import percentage_answer
from tatqa_percentage_screen import fingerprint, flatten, load_metric, numerals, read_input

TEST_INPUT = "tatqa_dataset_test.json"
TEST_LABELS = "tatqa_dataset_test_gold.json"
TEST_DIGESTS = {
    TEST_INPUT: "478d92c377b1d66947be264e188de08c8cea6ef1551f7defc70c1d06ae35836f",
    TEST_LABELS: "15763f73a9839009d148d35ab3371f78fc6dc67bbdd95547bcd3ecb550f52a08",
}
FILES = ("table_numeric_answer.py", "table_percentage_answer.py", "finqa_cell_answer.py",
         "tatqa_percentage_screen.py", "tatqa_numeric_screen.py", "TATQA-NUMERIC.md")


def read_test(folder, name):
    content = (folder / name).read_bytes()
    if sha256(content).hexdigest() != TEST_DIGESTS[name]:
        raise ValueError(f"Unexpected TAT-QA release artifact: {name}")
    return flatten(json.loads(content))


def candidate(question, table):
    percent = percentage_answer(question, table)
    if percent is not None:
        return NumericAnswer(str(percent.value), "percent", "percentage", percent.header,
                             ((percent.row, percent.start_column), (percent.row, percent.end_column)))
    return numeric_answer(question, table)


def decision_digest():
    parent = Path(__file__).parent
    return {name: sha256((parent / name).read_bytes()).hexdigest() for name in FILES}


def projected(rows, excluded_fingerprints=(), excluded_ids=()):
    return {key: (table_id, table, q["question"])
            for key, (table_id, table, q) in rows.items()
            if key not in excluded_ids and fingerprint(table) not in excluded_fingerprints}


def development_and_test(folder, train):
    dev = flatten(json.loads(read_input(folder, "tat-dev.json")))
    test = read_test(folder, TEST_INPUT)
    if len(dev) != 1668 or len(test) != 1663:
        raise ValueError("Unexpected cohort inventory")
    exposed = {fingerprint(table) for _, table, _ in train.values()}
    for name in ("dev.json", "test.json"):
        exposed.update(fingerprint(row["table"]) for row in by_id(read_frozen(folder, name)).values())
    dev_input = projected(dev, exposed, train)
    exposed.update(fingerprint(table) for _, table, _ in dev.values())
    test_input = projected(test, exposed, train.keys() | dev.keys())
    return {"development_replay": dev_input, "fresh_test": test_input}


def prepare(folder, cohorts):
    predictions = {}
    for cohort, rows in cohorts.items():
        records = []
        for key, (_, table, question) in rows.items():
            proof = candidate(question, table)
            records.append({"id": key, "proof": proof._asdict() if proof else None})
        predictions[cohort] = records
    ledger = {"decision": decision_digest(), "predictions": predictions}
    content = (json.dumps(ledger, sort_keys=True, allow_nan=False) + "\n").encode()
    with (folder / "numeric-expansion-ledger.json").open("xb") as file:
        file.write(content)
    return {"ledger_sha256": sha256(content).hexdigest(),
            "prepared_questions": {name: len(rows) for name, rows in cohorts.items()}}


def read_ledger(folder, cohorts, digest):
    content = (folder / "numeric-expansion-ledger.json").read_bytes()
    if sha256(content).hexdigest() != digest:
        raise ValueError("Unexpected ledger")
    ledger = json.loads(content)
    if ledger["decision"] != decision_digest() or ledger["predictions"].keys() != cohorts.keys():
        raise ValueError("Ledger disagrees with code or cohort")
    proofs = {}
    for cohort, inputs in cohorts.items():
        records = ledger["predictions"][cohort]
        if [row["id"] for row in records] != list(inputs):
            raise ValueError("Ledger does not cover the frozen input order")
        proofs[cohort] = {}
        for row in records:
            key, raw = row["id"], row["proof"]
            _, table, question = inputs[key]
            expected = candidate(question, table)
            canonical = json.loads(json.dumps(expected._asdict())) if expected else None
            if canonical != raw:
                raise ValueError("Committed cell proof does not reproduce")
            if expected:
                proofs[cohort][key] = expected
    return proofs


def score_proof(exact, question, table, proof):
    values = [table[row][column] for row, column in proof.cells]
    if proof.operation == "lookup":
        prediction = values[0]
        supported = question["answer_from"] in ("table", "table-text")
    else:
        with localcontext() as ctx:
            ctx.prec = 64
            prediction = format(Decimal(proof.value).quantize(Decimal("0.01"), ROUND_HALF_EVEN), "f")
        operands = sum((numerals(text) for text in values), Counter())
        supported = (question["answer_type"] == "arithmetic"
                     and operands <= numerals(question["derivation"]))
    return exact(question, prediction, proof.scale), supported


def assess(exact, inputs, labels, proofs, baseline=None):
    counts = Counter({"questions": len(inputs), "accepted": len(proofs), "supported_exact": 0,
                      "accepted_wrong": 0, "operand_disagreement": 0, "new_accepted": 0,
                      "new_supported_exact": 0, "new_accepted_wrong": 0})
    by_operation = defaultdict(Counter)
    transitions = []
    changed_tables = set()
    paired = baseline is not None
    if paired:
        counts.update({"baseline_exact": 0, "combined_exact": 0, "gains": 0, "losses": 0,
                       "new_gains": 0, "new_losses": 0})
    for key, (table_id, table, text) in inputs.items():
        label_id, label_table, question = labels[key]
        if (label_id, fingerprint(label_table), question["question"]) != (table_id, fingerprint(table), text):
            raise ValueError("Public test and answer annotation do not describe the same input")
        original = exact(question, *baseline[key]) if paired else None
        if paired:
            counts["baseline_exact"] += original
        proof = proofs.get(key)
        if proof is None:
            if paired:
                counts["combined_exact"] += original
            continue
        matches, supported = score_proof(exact, question, table, proof)
        new = proof.operation != "percentage"
        counts["supported_exact"] += matches and supported
        counts["accepted_wrong"] += not matches
        counts["operand_disagreement"] += not supported
        counts["new_accepted"] += new
        counts["new_supported_exact"] += new and matches and supported
        counts["new_accepted_wrong"] += new and not matches
        op = by_operation[proof.operation]
        op["accepted"] += 1
        op["exact"] += matches
        op["supported_exact"] += matches and supported
        if not paired:
            continue
        counts["combined_exact"] += matches
        gained, lost = matches and not original, original and not matches
        counts["gains"] += gained
        counts["losses"] += lost
        counts["new_gains"] += new and gained and supported
        counts["new_losses"] += new and lost
        op["gains"] += gained
        op["losses"] += lost
        if new and gained and supported:
            changed_tables.add(table_id)
        if gained or lost:
            transitions.append({"id": key, "table": table_id, "proof": proof._asdict(),
                                "gained": gained, "lost": lost, "reference_operands": supported})
    if paired:
        counts["new_gain_tables"] = len(changed_tables)
    return {"counts": dict(counts), "by_operation": dict(by_operation), "transitions": transitions}


def score(folder, cohorts, digest):
    proofs = read_ledger(folder, cohorts, digest)
    dev_labels = flatten(json.loads(read_input(folder, "tat-dev.json")))
    test_labels = read_test(folder, TEST_LABELS)
    if len(test_labels) != 1663 or set(cohorts["fresh_test"]) - test_labels.keys():
        raise ValueError("Missing official test annotations")
    cached = json.loads(read_input(folder, "tat-pred.json"))
    if cached.keys() != dev_labels.keys():
        raise ValueError("Incomplete cached prediction inventory")
    exact = load_metric(folder)
    dev = assess(exact, cohorts["development_replay"], dev_labels, proofs["development_replay"], cached)
    test = assess(exact, cohorts["fresh_test"], test_labels, proofs["fresh_test"])
    d, t = dev["counts"], test["counts"]
    passes = (d["new_gains"] - d["new_losses"] >= 20 and d["new_gain_tables"] >= 15
              and d["new_losses"] <= 2 and t["accepted"] * 100 >= 4 * t["questions"]
              and t["supported_exact"] * 100 >= 97 * t["accepted"])
    return {"ledger_sha256": digest, "development_replay": dev, "fresh_test": test, "passes": passes}


def synthetic():
    table = [["(in thousands)", "2018", "2019", "2020"],
             ["Revenue", "100", "150", "290"], ["Costs", "40", "60", "84"]]
    assert candidate("What was Revenue in 2019?", table).value == "150"
    assert candidate("In 2019, what was Revenue?", table).scale == "thousand"
    assert candidate("What was the change in Revenue from 2019 to 2018?", table).value == "-50"
    assert candidate("What was the difference in Revenue between 2018 and 2019?", table).value == "50"
    assert candidate("What was the sum of Revenue from 2018 to 2020?", table).value == "540"
    assert candidate("What was the average Revenue in 2018 and 2020?", table).value == "195"
    assert candidate("What percentage of Revenue was Costs in 2019?", table).value == "40.0"
    assert candidate("What was the ratio of Costs to Revenue in 2019?", table).value == "0.4"
    transpose = [list(x) for x in zip(*table)]
    assert candidate("What was Revenue in 2019?", transpose).cells == ((2, 1),)
    assert candidate("What was Revenue in 2019?", [["", "2018", "2019", "2020"], table[1]]) is None
    assert candidate("What was Revenue in 2019?", [["(in thousands)", "2018", "2019", "December 31, 2019"],
                                                    table[1]]) is None
    assert candidate("What was Revenue in 2019?", [*table, table[1]]) is None
    assert candidate("What was the average Revenue from 2018 to 2021?", table) is None
    assert candidate("What was the ratio of Costs to Costs in 2019?", table) is None
    assert candidate("What was the change in Revenue from 2018 to 2019?",
                     [["", "US operations (in USD millions)", "International (in EUR millions)"],
                      ["", "2018", "2019"], ["Revenue", "100", "150"]]) is None
    assert candidate("What was the change in Revenue from 2018 to 2019?",
                     [["", "(in USD millions)", ""], ["", "2018", "2019"],
                      ["Revenue", "100", "150"]]) is None
    return 16


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("train", "prepare", "score"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("--ledger-sha256")
    args = parser.parse_args()
    checks = synthetic()
    train = flatten(json.loads(read_input(args.folder, "tat-train.json")))
    if args.phase == "train":
        inputs = projected(train)
        proofs = {key: proof for key, (_, table, query) in inputs.items()
                  if (proof := candidate(query, table)) is not None}
        result = assess(load_metric(args.folder), inputs, train, proofs)
    else:
        cohorts = development_and_test(args.folder, train)
        if args.phase == "prepare":
            result = prepare(args.folder, cohorts)
        else:
            if not args.ledger_sha256:
                parser.error("--ledger-sha256 is required for scoring")
            result = score(args.folder, cohorts, args.ledger_sha256)
    print(json.dumps({"synthetic_checks": checks, **result}, indent=2, allow_nan=False))
