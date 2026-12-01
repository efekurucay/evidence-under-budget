"""Check the public selectors against small, exhaustive fixtures."""

from itertools import combinations
from random import Random

from coverage import coverage
from fractional import expected_f1


def feasible_sets(costs, budget):
    for size in range(len(costs) + 1):
        for chosen in combinations(range(len(costs)), size):
            if sum(costs[i] for i in chosen) <= budget:
                yield chosen


def distinct_units(chosen, masks):
    union = 0
    for i in chosen:
        union |= masks[i]
    return union.bit_count()


def expected_score(chosen, probabilities):
    denominator = len(chosen) + sum(probabilities)
    return 2 * sum(probabilities[i] for i in chosen) / denominator if denominator else 0


def main():
    rng = Random(413)
    for _ in range(64):
        size = rng.randint(1, 8)
        costs = [rng.randint(1, 8) for _ in range(size)]
        masks = [rng.randint(0, 63) for _ in range(size)]
        probabilities = [rng.randint(0, 10) / 10 for _ in range(size)]
        budget = rng.randint(0, 16)
        candidates = list(feasible_sets(costs, budget))

        chosen = coverage(costs, masks, budget)
        assert chosen in candidates
        assert distinct_units(chosen, masks) == max(distinct_units(x, masks) for x in candidates)

        chosen, score, _ = expected_f1(costs, probabilities, budget)
        assert chosen in candidates
        optimum = max(expected_score(x, probabilities) for x in candidates)
        assert abs(expected_score(chosen, probabilities) - optimum) < 1e-8
        assert abs(score - optimum) < 1e-8
    print("128 selector checks passed against enumeration.")


if __name__ == "__main__":
    main()
