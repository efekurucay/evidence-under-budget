"""Exact budgeted coverage for a small set of inferred support units."""


def coverage(costs, masks, budget):
    if (
        len(costs) != len(masks)
        or budget < 0
        or any(c <= 0 for c in costs)
        or any(m < 0 for m in masks)
    ):
        raise ValueError("Invalid costs, masks or budget")
    states = {0: (0, ())}
    for i, (cost, mask) in enumerate(zip(costs, masks, strict=True)):
        for old, (used, chosen) in list(states.items()):
            new = old | mask
            if new == old or used + cost > budget:
                continue
            candidate = (used + cost, chosen + (i,))
            if new not in states or candidate < states[new]:
                states[new] = candidate
    best = max(states, key=lambda m: (m.bit_count(), -states[m][0], -m))
    return states[best][1]


def additive(costs, masks, budget):
    states = {0: (0, ())}
    for i, (cost, mask) in enumerate(zip(costs, masks, strict=True)):
        if not mask:
            continue
        for used, (value, chosen) in sorted(list(states.items()), reverse=True):
            new = used + cost
            candidate = (value + mask.bit_count(), chosen + (i,))
            if new <= budget and (new not in states or candidate[0] > states[new][0]):
                states[new] = candidate
    best = max(states, key=lambda c: (states[c][0], -c))
    return states[best][1]
