"""Budgeted search with no access to unobserved outcomes in acquisition."""

import math
import random
import numpy as np


from optimizer import best, feasible


def features(configs):
    models = sorted({c["model"] for c in configs})
    return np.array(
        [
            [
                *(int(c["model"] == m) for m in models),
                math.log2(c["context"] / 512),
                {0: 0, 16: 0.5, -1: 1}[c["gpu_layers"]],
            ]
            for c in configs
        ],
        dtype=float,
    )


def trace(configs, evaluate, method, seed, memory, latency):
    """evaluate(index) is the sole outcome oracle. Return every paid evaluation."""
    rng = random.Random(seed)
    pending = list(range(len(configs)))
    rng.shuffle(pending)
    observed = []
    indices = []
    X = features(configs)
    while pending:
        choice = pending[0]
        if method == "local" and observed:
            incumbent = best(observed, memory, latency)
            if incumbent is not None:
                c = incumbent["config"]
                neighbors = [
                    i
                    for i in pending
                    if sum(
                        configs[i][k] != c[k]
                        for k in ("model", "context", "gpu_layers")
                    )
                    == 1
                ]
                if neighbors:
                    choice = neighbors[0]
        elif method == "surrogate" and len(observed) >= 3:
            # Fixed RBF kernel ridge surrogate; confidence is a heuristic,
            # not a calibrated Gaussian-process feasibility probability.
            Z = X[indices]
            K = np.exp(
                -0.5 * ((Z[:, None, :] - Z[None, :, :]) ** 2).sum(axis=2)
            ) + 0.05 * np.eye(len(Z))
            cross = np.exp(
                -0.5 * ((X[pending, None, :] - Z[None, :, :]) ** 2).sum(axis=2)
            )
            utility = np.array(
                [
                    r["quality"] if feasible(r, memory, latency) else -1.0
                    for r in observed
                ]
            )
            weights = np.linalg.solve(K, utility)
            mean = cross @ weights
            variance = np.maximum(
                0, 1 - np.sum(cross * np.linalg.solve(K, cross.T).T, axis=1)
            )
            acquisition = mean + 0.5 * np.sqrt(variance)
            choice = pending[int(np.argmax(acquisition))]
        elif method not in ("random", "local", "surrogate"):
            raise ValueError("Unknown search method")
        pending.remove(choice)
        indices.append(choice)
        observed.append(evaluate(choice))
        yield observed.copy()
