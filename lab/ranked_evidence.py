"""Replay additive evidence feasibility from anonymized ranks and costs."""

import json
from math import inf


def reference_score(selected, references):
    overlaps = [(count, len(selected & ranks)) for count, ranks in references]
    complete = any(count == overlap for count, overlap in overlaps)
    f1 = max(2 * overlap / (len(selected) + count) for count, overlap in overlaps)
    return complete, f1


def check_ranks(ranks, pool):
    if (not isinstance(ranks, list) or any(type(rank) is not int for rank in ranks)
            or ranks != sorted(set(ranks)) or not set(ranks) <= pool):
        raise ValueError("Invalid candidate ranks in evidence record")
    return set(ranks)


def verify_swap(values, pool, baseline, costs):
    selected = check_ranks(values, pool)
    added, removed = selected - baseline, baseline - selected
    if (len(selected) != len(baseline) or len(added) > 1
            or (baseline and min(baseline) not in selected)
            or any(rank <= 3 for rank in added)
            or sum(costs[item] for item in added) > sum(costs[item] for item in removed)):
        raise ValueError("Query coverage choice violates the frozen swap constraints")
    return selected


def replay(record, swap_ranks):
    if set(record) != {"case", "costs", "control", "references"}:
        raise ValueError("Unexpected ranked evidence fields")
    costs = dict(enumerate(record["costs"], 1))
    pool = set(costs)
    if not pool or any(type(cost) is not int or cost <= 0 for cost in costs.values()):
        raise ValueError("Candidate costs must be positive integers")
    recorded_control = check_ranks(record["control"], pool)
    references = [(size, check_ranks(ranks, pool)) for size, ranks in record["references"]]
    if not references or any(type(size) is not int or size <= 0 or len(ranks) > size
                             for size, ranks in references):
        raise ValueError("Invalid reference size in ranked evidence record")

    baseline, used = set(), 0
    for rank in range(1, min(len(costs), 3) + 1):
        cost = costs[rank]
        if used + cost <= 1024:
            baseline.add(rank)
            used += cost
    if baseline != recorded_control:
        raise ValueError("Replayed top-three context differs from archived control")
    substitution = verify_swap(swap_ranks, pool, baseline, costs)

    full_references = [ranks for size, ranks in references if len(ranks) == size]
    rank_costs = [(max(ranks), sum(costs[rank] for rank in ranks))
                  for ranks in full_references if len(ranks) <= 3]
    missing = [ranks - baseline for ranks in full_references]
    append_requirements = [(len(ranks), sum(costs[rank] for rank in ranks)) for ranks in missing]
    extra_rank = next((rank for rank, cost in costs.items()
                       if rank not in baseline and cost <= min(128, 1024 - used)), None)
    expanded = baseline if extra_rank is None else baseline | {extra_rank}

    return {
        "pool_size": len(costs),
        "pool_complete": bool(full_references),
        "baseline_tokens": used,
        "baseline_score": reference_score(baseline, references),
        "appended_tokens": 0 if extra_rank is None else costs[extra_rank],
        "append_score": reference_score(expanded, references),
        "swap_score": reference_score(substitution, references),
        "swap_tokens": sum(costs[item] for item in substitution),
        "swap_changed": substitution != baseline,
        "first_feasible_prefix": min((rank for rank, cost in rank_costs if cost <= 1024),
                                     default=None),
        "minimum_reference_size": min(size for size, _ in references),
        "rank_costs": rank_costs,
        "append_requirements": append_requirements,
    }


def load_ranked_evidence(path, swap_path):
    with path.open(encoding="utf-8") as stream:
        rows = [json.loads(line) for line in stream]
    expected = [f"P{index:03d}" for index in range(1, 101)]
    expected.extend(f"R{index:02d}" for index in range(1, 61))
    if [row["case"] for row in rows] != expected:
        raise ValueError("Missing, duplicated or unordered ranked evidence records")

    with swap_path.open(encoding="utf-8") as stream:
        substitutions = [json.loads(line) for line in stream]
    if (any(set(row) != {"case", "selected"} for row in substitutions)
            or [row["case"] for row in substitutions] != expected):
        raise ValueError("Missing, duplicated or invalid query coverage choices")
    result = {row["case"]: replay(row, swap["selected"])
              for row, swap in zip(rows, substitutions, strict=True)}
    if any(record["pool_size"] > (20 if case.startswith("P") else 40)
           for case, record in result.items()):
        raise ValueError("Ranked evidence exceeds the frozen pool size")
    return result


def prefix_coverage(cases, depths):
    totals = {limit: dict.fromkeys(depths, 0) for limit in ("matched", "512", "1024")}
    for case in cases:
        for depth in depths:
            cost = min((cost for rank, cost in case["rank_costs"] if rank <= depth), default=inf)
            totals["matched"][depth] += cost <= case["baseline_tokens"]
            totals["512"][depth] += cost <= 512
            totals["1024"][depth] += cost <= 1024
    return totals


def feasible_omissions(cases):
    return [case for case in cases if not case["baseline_score"][0]
            and case["first_feasible_prefix"] is not None]


def append_headroom(cases):
    return {
        str(cap): {
            name: sum(any((limit is None or count <= limit)
                          and tokens <= min(cap, 1024 - case["baseline_tokens"])
                          for count, tokens in case["append_requirements"]) for case in cases)
            for name, limit in (("one", 1), ("two", 2), ("any", None))
        }
        for cap in (64, 128, 256, 512, 1024)
    }
