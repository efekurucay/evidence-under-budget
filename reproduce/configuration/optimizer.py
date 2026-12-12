"""Finite-domain constrained search; acquisition sees only paid observations."""

import math
import random

import numpy as np
from scipy.special import ndtr


def feasible(row, memory, latency):
    return (
        row["status"] == "ok"
        and row["peak_rss_bytes"] <= memory
        and row["p95_seconds"] <= latency
    )


def best(rows, memory, latency):
    valid = [r for r in rows if feasible(r, memory, latency)]
    return max(
        valid,
        key=lambda r: (r["quality"], -r["p95_seconds"], -r["peak_rss_bytes"]),
        default=None,
    )


def features(configs, factor_quality=False):
    artifacts = sorted({c["model"] for c in configs})
    # Counts include the output layer, audited in the original runtime logs.
    layers = {"gemma-4-E2B": 36, "gemma-4-E4B": 43}
    vectors = []
    for c in configs:
        v = [int(c["model"] == m) for m in artifacts]
        v.append(math.log2(c["context"] / 512))
        if not factor_quality:
            count = layers[c["id"].split("-c")[0]]
            v.append(1.0 if c["gpu_layers"] == -1 else c["gpu_layers"] / count)
        vectors.append(v)
    return np.array(vectors, dtype=float)


def kernel(a, b):
    return np.exp(-0.5 * ((a[:, None, :] - b[None, :, :]) ** 2).sum(axis=2))


def posterior(train, y, query, prior=0.0, scale=1.0, noise=0.05):
    """Fixed RBF Gaussian posterior, implemented by Cholesky solves."""
    k = kernel(train, train) + noise * np.eye(len(train))
    cross = kernel(query, train)
    chol = np.linalg.cholesky(k)
    alpha = np.linalg.solve(
        chol.T, np.linalg.solve(chol, (np.asarray(y) - prior) / scale)
    )
    mean = prior + scale * (cross @ alpha)
    projected = np.linalg.solve(chol, cross.T)
    variance = scale**2 * np.maximum(1e-12, 1 - (projected**2).sum(axis=0))
    return mean, np.sqrt(variance)


def expected_improvement(mean, std, incumbent):
    z = (mean - incumbent) / std
    density = np.exp(-0.5 * z**2) / math.sqrt(2 * math.pi)
    return np.maximum(0, (mean - incumbent) * ndtr(z) + std * density)


def trace(configs, evaluate, method, seed, memory, latency):
    """Yield only completed evaluations, never consulting unpaid outcomes."""
    if method not in ("cbo", "cbo_cost", "structured_cost"):
        raise ValueError(method)
    rng = random.Random(seed)
    pending = list(range(len(configs)))
    rng.shuffle(pending)
    observed, indices = [], []
    x = features(configs)
    qx = features(configs, factor_quality=method == "structured_cost")
    while pending:
        choice = pending[0]
        if len(observed) >= 3:
            qi, qs = posterior(
                qx[indices],
                [r["quality"] for r in observed],
                qx[pending],
                prior=0.5,
                scale=0.5,
            )
            ti, ts = posterior(
                x[indices], np.log([r["p95_seconds"] for r in observed]), x[pending]
            )
            mi, ms = posterior(
                x[indices],
                np.log([r["peak_rss_bytes"] / 1024**3 for r in observed]),
                x[pending],
                prior=math.log(4),
            )
            probability = ndtr((math.log(latency) - ti) / ts) * ndtr(
                (math.log(memory / 1024**3) - mi) / ms
            )
            incumbent = best(observed, memory, latency)
            gain = (
                expected_improvement(qi, qs, incumbent["quality"])
                if incumbent
                else np.ones(len(pending))
            )
            score = gain * probability
            if method != "cbo":
                ci, _ = posterior(
                    x[indices],
                    np.log([r["elapsed_seconds"] for r in observed]),
                    x[pending],
                    prior=math.log(60),
                )
                score = score / np.exp(np.clip(ci, -10, 20))
            choice = pending[int(np.argmax(score))]
        pending.remove(choice)
        row = evaluate(choice)
        if row["status"] != "ok":
            raise ValueError("This replay requires complete successful observations")
        indices.append(choice)
        observed.append(row)
        yield observed.copy()
