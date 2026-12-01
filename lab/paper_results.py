"""Recalculate the manuscript's main counts from the released paired records."""

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
from statistics import mean, median

from ranked_evidence import append_headroom, feasible_omissions, load_ranked_evidence, prefix_coverage

ROOT = Path(__file__).resolve().parent
ARCHIVED_INTERVALS = {"fractional": [-5.28, 2.87], "answer_token_f1": [5.61, 32.98]}
LABELS = {"complete", "incomplete", "unsupported", "abstain", "uncertain"}
RANK_DEPTHS = (3, 5, 10, 20, 40)


def read(name):
    with (ROOT / name).open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def pairs(name, prefix, count):
    rows = read(name)
    if [row["case"] for row in rows] != [f"{prefix}{i:02d}" for i in range(1, count + 1)]:
        raise ValueError(f"Missing, duplicated or unordered study pairs in {name}")
    return rows


def flag(row, field):
    if row[field] not in {"0", "1"}:
        raise ValueError(f"Invalid binary flag: {field}")
    return row[field] == "1"


def fractional(ranked):
    rows = read("selector-metrics.csv")
    methods = ("rerank_top3", "calibrated_f1", "rerank_pack")
    expected = {f"P{i:03d}" for i in range(1, 101)}
    all_methods = (*methods, "bm25_top3", "uncalibrated_dp")
    row_keys = {(row["case"], row["budget"], row["method"]) for row in rows}
    if len(rows) != 1000 or row_keys != {
            (case, budget, method) for case in expected
            for budget in ("512", "1024") for method in all_methods}:
        raise ValueError("The archive must contain one record for each case, budget and method")
    by_method = {
        method: {row["case"]: row for row in rows if row["budget"] == "1024" and row["method"] == method}
        for method in methods
    }
    stats = {}
    for method, group in by_method.items():
        stats[method] = {
            "mean_f1": 100 * mean(float(row["f1"]) for row in group.values()),
            "complete": sum(flag(row, "complete") for row in group.values()),
            "mean_tokens": mean(int(row["tokens"]) for row in group.values()),
        }
    if any(int(row["tokens"]) > int(row["budget"]) for row in rows):
        raise ValueError("An archived selector record exceeds its evidence budget")
    control, treatment = (by_method[key] for key in methods[:2])
    for case, row in control.items():
        replay = ranked[case]
        recorded = (flag(row, "complete"), float(row["f1"]))
        if (replay["baseline_tokens"] != int(row["tokens"])
                or replay["baseline_score"] != recorded
                or replay["pool_complete"] != flag(row, "pool_complete")):
            raise ValueError("Stage A ranked record diverges from its control metrics")
    differences = [float(treatment[key]["f1"]) - float(control[key]["f1"]) for key in sorted(expected)]
    return stats, differences


def packing(ranked):
    rows = pairs("packing-outcomes.csv", "R", 60)
    methods = ("bm25_20", "bm25_40", "rrf_40", "anchored_40")
    result = {
        method: {where: sum(flag(row, f"{method}_{where}_complete") for row in rows)
                 for where in ("pool", "context")} for method in methods
    }
    depth_twenty, depth_forty = ([flag(row, f"{method}_context_complete") for row in rows]
                                 for method in methods[:2])
    transitions = list(zip(depth_twenty, depth_forty, strict=True))
    result["depth_changes_context"] = {
        "gains": sum(after and not before for before, after in transitions),
        "losses": sum(before and not after for before, after in transitions),
    }
    result["anchored_pool_same"] = sum(flag(row, "bm25_40_pool_complete")
                                       == flag(row, "anchored_40_pool_complete") for row in rows)
    result["anchored_context_identical"] = sum(flag(row, "bm25_40_anchored_context_identical") for row in rows)
    result["depth_context_identical"] = sum(flag(row, "depth_context_identical") for row in rows)
    missing = [row for row in rows if not flag(row, "bm25_40_context_complete")]
    new_pool = [row for row in rows if not flag(row, "bm25_20_pool_complete")
                and flag(row, "bm25_40_pool_complete")]
    for row in rows:
        replay = ranked[row["case"]]
        if not 0 <= int(row["bm25_40_tokens"]) <= 1024:
            raise ValueError("An archived BM25-40 context exceeds the tokenizer budget")
        if (replay["baseline_tokens"] != int(row["bm25_40_additive_tokens"])
                or replay["baseline_score"] != (flag(row, "bm25_40_context_complete"), float(row["bm25_40_f1"]))
                or replay["pool_complete"] != flag(row, "bm25_40_pool_complete")
                or replay["append_score"] != (flag(row, "append_complete"), float(row["append_f1"]))
                or replay["appended_tokens"] != int(row["append_extra_tokens"])):
            raise ValueError("Stage B ranked record diverges from its control or append metrics")
        if flag(row, "bm25_20_pool_complete") and not flag(row, "bm25_40_pool_complete"):
            raise ValueError("Widening a nested pool cannot remove evidence")
    omissions = [ranked[row["case"]] for row in missing]
    omitted_ranks = [record["first_feasible_prefix"] for record in feasible_omissions(omissions)]
    new_pool_ranks = [ranked[row["case"]]["first_feasible_prefix"] for row in new_pool
                      if ranked[row["case"]]["first_feasible_prefix"] is not None]
    result["rank_diagnostic"] = {
        "feasible_but_omitted": len(omitted_ranks),
        "omitted_requires_rank_below_top_three": sum(rank > 3 for rank in omitted_ranks),
        "omitted_min_prefix": {"median": median(omitted_ranks),
                               "range": [min(omitted_ranks), max(omitted_ranks)]},
        "new_pool_complete": len(new_pool),
        "new_pool_unchanged_context": sum(flag(row, "depth_context_identical") for row in new_pool),
        "new_pool_feasible": len(new_pool_ranks),
        "new_pool_median_prefix": median(new_pool_ranks),
    }
    result["reference_cost"] = reference_costs([ranked[row["case"]] for row in rows], RANK_DEPTHS)
    result["headroom"] = append_headroom(omissions)
    result["append"] = {
        "complete": sum(flag(row, "append_complete") for row in rows),
        "mean_f1_control": 100 * mean(float(row["bm25_40_f1"]) for row in rows),
        "mean_f1": 100 * mean(float(row["append_f1"]) for row in rows),
        "changed_contexts": sum(int(row["append_extra_tokens"]) > 0 for row in rows),
        "mean_added_tokens": mean(int(row["append_extra_tokens"]) for row in rows),
    }
    return result


def reference_costs(cases, depths):
    omissions = feasible_omissions(cases)
    multiple_required = [case for case in omissions if case["minimum_reference_size"] > 1]
    largest_prefix = depths[-1]
    multi_counts = prefix_coverage(multiple_required, (largest_prefix,))
    return {"all_cases": prefix_coverage(cases, depths),
            "feasible_omissions": prefix_coverage(omissions, depths),
            "omitted_requires_rank_below_top_three": sum(case["first_feasible_prefix"] > 3 for case in omissions),
            "multi_paragraph_references_only": {"feasible_omissions": len(multiple_required),
                                                "matched_omissions": multi_counts["matched"][largest_prefix]}}


def query_coverage(cases):
    control, swapped = ([case[field] for case in cases] for field in ("baseline_score", "swap_score"))
    outcomes = list(zip(control, swapped, strict=True))
    gains = sum(not baseline[0] and treatment[0] for baseline, treatment in outcomes)
    losses = sum(baseline[0] and not treatment[0] for baseline, treatment in outcomes)
    mean_f1 = [100 * mean(f1 for _, f1 in scores) for scores in (control, swapped)]
    delta_f1 = mean_f1[1] - mean_f1[0]
    return {
        "papers": len(cases), "changed": sum(case["swap_changed"] for case in cases),
        "complete": [sum(complete for complete, _ in scores) for scores in (control, swapped)],
        "gains": gains, "losses": losses, "mean_evidence_f1_percent": mean_f1, "mean_f1_delta_pp": delta_f1,
        "mean_additive_tokens": [mean(case[field] for case in cases)
                                 for field in ("baseline_tokens", "swap_tokens")],
        "passed": gains >= 4 and losses == 0 and delta_f1 >= -1 - 1e-12,
    }


def semantic(rows, protocol):
    complete = dict.fromkeys(("control", "annotated"), 0)
    gains = losses = unresolved = low = high = unsupported = 0
    for row in rows:
        votes = {arm: [row[f"{arm}_{protocol}_panel_{panel}"] for panel in ("a", "b")]
                 for arm in complete}
        if any(label not in LABELS for pair in votes.values() for label in pair):
            raise ValueError("Unknown blinded review label")
        ambiguous = protocol == "astra" and flag(row, "ambiguous_scope")
        labels = {arm: a if a == b and not ambiguous else "uncertain" for arm, (a, b) in votes.items()}
        for arm, label in labels.items():
            complete[arm] += label == "complete"
        a, b = labels.values()
        pending = "uncertain" in labels.values()
        gains += not pending and a != "complete" and b == "complete"
        losses += not pending and a == "complete" and b != "complete"
        unresolved += pending
        low += (b == "complete") - (a in {"complete", "uncertain"})
        high += (b in {"complete", "uncertain"}) - (a == "complete")
        unsupported += "unsupported" in votes["annotated"] and "unsupported" not in votes["control"]
    return {"complete": complete, "resolved_gains": gains, "resolved_losses": losses,
            "unresolved": unresolved, "compatible_range": [low, high], "new_unsupported": unsupported}


def annotated_context():
    rows = pairs("annotated-context-outcomes.csv", "Q", 20)
    reported = {
        "mean_answer_f1": {arm: 100 * mean(float(row[f"{arm}_answer_f1"]) for row in rows)
                           for arm in ("control", "annotated")},
        "mean_context_tokens": {arm: mean(int(row[f"{arm}_context_tokens"]) for row in rows)
                                for arm in ("control", "annotated")},
        "plain": semantic(rows, "plain"),
        "astra": semantic(rows, "astra"),
        "ambiguous_scope": sum(flag(row, "ambiguous_scope") for row in rows),
    }
    differences = [float(row["annotated_answer_f1"]) - float(row["control_answer_f1"]) for row in rows]
    relations = ("strict_subset", "same_set", "new_paragraph")
    if any(row["context_relation"] not in relations for row in rows):
        raise ValueError("Unknown relationship between control and annotated paragraphs")
    groups = {relation: [delta for row, delta in zip(rows, differences, strict=True)
                         if row["context_relation"] == relation] for relation in relations}
    reported["context_relation"] = {
        relation: {"pairs": len(group), "mean_delta_f1_pp": 100 * mean(group)}
        for relation, group in groups.items() if group
    }
    return reported, differences


def reference_sensitivity():
    rows = read("reference-sensitivity.csv")
    selector_methods = ("rerank_top3", "calibrated_f1", "rerank_pack")
    depth_methods = ("bm25_20_pool", "bm25_40_pool", "bm25_20_context", "bm25_40_context")
    expected = {
        (f"{prefix}{number:0{width}d}", method)
        for prefix, count, width, methods in (("P", 100, 3, selector_methods),
                                               ("R", 60, 2, depth_methods))
        for number in range(1, count + 1) for method in methods
    }
    if len(rows) != len(expected) or {(row["case"], row["method"]) for row in rows} != expected:
        raise ValueError("Sensitivity records must include every scheduled case and arm")

    reference_totals, by_method = {}, defaultdict(list)
    any_reference = {
        (row["case"], row["method"]): flag(row, "complete")
        for row in read("selector-metrics.csv") if row["budget"] == "1024"
    }
    any_reference.update({
        (row["case"], method): flag(row, f"{method}_complete")
        for row in read("packing-outcomes.csv") for method in depth_methods
    })
    for row in rows:
        case, method = row["case"], row["method"]
        count, total = int(row["covered_references"]), int(row["distinct_references"])
        if total <= 0 or not 0 <= count <= total or total != reference_totals.setdefault(case, total):
            raise ValueError("Invalid or inconsistent per-case reference counts")
        if (count > 0) != any_reference[case, method]:
            raise ValueError("Sensitivity export differs from the primary completeness measure")
        by_method[method].append((count, total))
    return {method: {"reference_coverage_percent": 100 * mean(count / total for count, total in group),
                     "complete_all": sum(count == total for count, total in group)}
            for method, group in by_method.items()}


def results(bootstrap=False):
    ranked = load_ranked_evidence(ROOT / "ranked-evidence.jsonl", ROOT / "query-coverage-outcomes.jsonl")
    selector, selection_differences = fractional(ranked)
    selection = [record for case, record in ranked.items() if case.startswith("P")]
    depth = [record for case, record in ranked.items() if case.startswith("R")]
    context, answer_differences = annotated_context()
    if bootstrap:
        import numpy as np

        intervals = {}
        for name, diffs in (("fractional", selection_differences), ("answer_token_f1", answer_differences)):
            sample = np.random.default_rng(413).choice(diffs, (5000, len(diffs)), replace=True)
            intervals[name] = [round(float(limit), 2)
                               for limit in 100 * np.percentile(sample.mean(axis=1), [2.5, 97.5])]
        if intervals != ARCHIVED_INTERVALS:
            raise ValueError("A paired interval differs from the archived result")
    return {
        "selector": selector,
        "selector_difference_pp": 100 * mean(selection_differences),
        "selection_reference_cost": reference_costs(selection, RANK_DEPTHS[:-1]),
        "packing": packing(ranked),
        "query_coverage": {"selection": query_coverage(selection), "depth": query_coverage(depth)},
        "annotated_context": context,
        "answer_difference_pp": 100 * mean(answer_differences),
        "bootstrap_intervals_pp": ARCHIVED_INTERVALS,
        "reference_sensitivity": reference_sensitivity(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bootstrap", action="store_true", help="independently replay both paired intervals")
    print(json.dumps(results(parser.parse_args().bootstrap), indent=2))
