"""Recalculate public result counts and evidence metrics from saved outcomes."""

import argparse
import csv
from collections import Counter
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent
METHODS = ("bm25_top3", "rerank_top3", "rerank_pack", "uncalibrated_dp", "calibrated_f1")


def read_rows(filename):
    with (ROOT / filename).open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def selection_metrics(bootstrap):
    rows = read_rows("selector-metrics.csv")
    by_key = {(r["case"], int(r["budget"]), r["method"]): r for r in rows}
    cases = [f"P{i:03d}" for i in range(1, 101)]
    expected = {(case, budget, method) for case in cases
                for budget in (512, 1024) for method in METHODS}
    if len(rows) != len(expected) or by_key.keys() != expected:
        raise ValueError("Each paper needs exactly one row per method and budget")
    print("QASPER paragraph evidence results")
    for budget in (512, 1024):
        for method in METHODS:
            group = [by_key[case, budget, method] for case in cases]
            f1 = mean(float(r["f1"]) for r in group)
            complete = sum(int(r["complete"]) for r in group)
            tokens = mean(int(r["tokens"]) for r in group)
            print(f"{budget:4d}  {method:16s}  F1 {f1:6.2%}  "
                  f"complete {complete}/100  tokens {tokens:.2f}")
    differences = [float(by_key[case, 1024, "calibrated_f1"]["f1"])
                   - float(by_key[case, 1024, "rerank_top3"]["f1"]) for case in cases]
    wins = sum(d > 1e-12 for d in differences)
    losses = sum(d < -1e-12 for d in differences)
    print(f"Paired change at 1024: {100 * mean(differences):+.2f} points, "
          f"{wins} wins, {losses} losses, {len(cases) - wins - losses} ties")
    if bootstrap:
        print_bootstrap(differences)


def print_bootstrap(differences):
    try:
        import numpy as np
    except ModuleNotFoundError as error:
        raise SystemExit("Install NumPy 2.4.4 to replay the archived bootstrap.") from error
    generator = np.random.default_rng(413)
    resamples = generator.choice(differences, (5000, len(differences)), replace=True)
    low, high = 100 * np.percentile(resamples.mean(axis=1), [2.5, 97.5])
    print(f"95% paired percentile bootstrap interval: [{low:+.2f}, {high:+.2f}] points")


def prompt_outcomes():
    screens = {"final-check": "B", "quote-first": "Q"}
    cases = [f"C{i:02d}" for i in range(1, 41)]
    rows = read_rows("prompt-outcomes.csv")
    by_key = {(r["screen"], r["case"], r["arm"]): r for r in rows}
    expected = {(screen, case, arm) for screen, treatment in screens.items()
                for case in cases for arm in ("A", treatment)}
    if len(rows) != len(expected) or by_key.keys() != expected:
        raise ValueError("Each study needs both arms for each of its 40 cases")
    lower = {"complete": 1, "uncertain": 0, "incomplete": 0, "abstain": 0, "unsupported": 0}
    upper = {**lower, "uncertain": 1}

    def recorded_bounds(row):
        if row["generation_failed"] == "1":
            return 0, 0
        label = row["label"]
        return lower[label], upper[label]

    print("\nAutomated prompt screen results")
    for screen, treatment in screens.items():
        pairs = [(by_key[screen, case, "A"], by_key[screen, case, treatment]) for case in cases]
        labels = [(a["label"], b["label"]) for a, b in pairs]
        a_counts, b_counts = (Counter(column) for column in zip(*labels))
        resolved = [(lower[a], lower[b]) for a, b in labels if "uncertain" not in (a, b)]
        gains = resolved.count((0, 1))
        losses = resolved.count((1, 0))
        unresolved = len(cases) - len(resolved)
        minimum = sum(lower[b] - upper[a] for a, b in labels)
        maximum = sum(upper[b] - lower[a] for a, b in labels)
        recorded_minimum = recorded_maximum = 0
        for a, b in pairs:
            a_lower, a_upper = recorded_bounds(a)
            b_lower, b_upper = recorded_bounds(b)
            recorded_minimum += b_lower - a_upper
            recorded_maximum += b_upper - a_lower
        generation_failures = sum(int(row["generation_failed"]) for pair in pairs for row in pair)
        new_unsupported = sum(a["unsupported_flag"] == "0" and b["unsupported_flag"] == "1"
                              for a, b in pairs)
        print(f"{screen}: A {a_counts['complete']}/40, {treatment} {b_counts['complete']}/40; "
              f"{gains} gains, {losses} losses, {unresolved} unresolved; "
              f"permissive sensitivity range [{minimum}, {maximum}]; "
              f"range for usable recorded outputs [{recorded_minimum}, {recorded_maximum}]; "
              f"{generation_failures} generation failures; "
              f"{new_unsupported} new observed unsupported flags")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bootstrap", action="store_true", help="replay the QASPER confidence interval")
    args = parser.parse_args()
    selection_metrics(args.bootstrap)
    prompt_outcomes()
