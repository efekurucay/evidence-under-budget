"""Expected evidence-F1 optimization; known fractional-programming machinery."""
import math


def linear_knapsack(costs, values, budget):
    dp = [None] * (budget + 1)
    dp[0] = (0.0, ())
    for i, (cost, value) in enumerate(zip(costs, values, strict=True)):
        if value <= 0:
            continue
        for b in range(budget, cost - 1, -1):
            if dp[b - cost] is not None:
                score, indices = dp[b - cost]
                if dp[b] is None or score + value > dp[b][0] + 1e-12:
                    dp[b] = (score + value, indices + (i,))
    _, best = max(enumerate(dp), key=lambda item: (item[1][0], -item[0]) if item[1] else (-math.inf, 0))
    return best[1]


def expected_f1(costs, probabilities, budget):
    if len(costs) != len(probabilities) or budget < 0:
        raise ValueError("Invalid dimensions or budget")
    if any(not isinstance(c, int) or c <= 0 for c in costs):
        raise ValueError("Positive integer costs required")
    if any(not math.isfinite(p) or not 0 <= p <= 1 for p in probabilities):
        raise ValueError("Invalid probability")
    mass = sum(probabilities)
    if mass == 0:
        return (), 0.0, 0
    ratio = 0.0
    for iteration in range(1, 101):
        chosen = linear_knapsack(costs, [2 * p - ratio for p in probabilities], budget)
        numerator = 2 * sum(probabilities[i] for i in chosen)
        denominator = len(chosen) + mass
        updated = numerator / denominator
        if abs(numerator - ratio * denominator) <= 1e-9:
            return chosen, updated, iteration
        ratio = updated
    raise RuntimeError("Fractional optimization failed to converge")
