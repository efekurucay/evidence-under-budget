"""Replay the six profiling policies on the public development measurements."""
import json
from pathlib import Path

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

import baselines
import optimizer

DATA = Path(__file__).resolve().parents[2] / "docs/course/measurements.js"
METHODS = ("random", "local", "surrogate", "cbo", "cbo_cost", "structured_cost")


def load():
    raw = DATA.read_text().strip().removeprefix("const measured = ").removesuffix(";")
    profiles = json.loads(raw)["configs"]
    assert len(profiles) == len({p["id"] for p in profiles}) == 18
    rows = []
    for p in profiles:
        # Only model identity enters the one-hot encoding. Keep outcomes out of features.
        config = {k: p[k] for k in ("id", "context", "gpu_layers")}
        config["model"] = p["id"].split("-c")[0]
        rows.append(dict(p, config=config, status="ok"))
    return rows


def optimum(rows, memory, latency):
    matrix = np.array([
        np.ones(len(rows)),
        [r["peak_rss_bytes"] / 2**30 for r in rows],
        [r["p95_seconds"] for r in rows],
    ])
    result = milp(
        -np.array([r["quality"] for r in rows]), integrality=np.ones(len(rows)),
        bounds=Bounds(0, 1),
        constraints=LinearConstraint(matrix, [1, -np.inf, -np.inf], [1, memory, latency]),
    )
    best = optimizer.best(rows, memory * 2**30, latency)
    assert result.success and abs(best["quality"] + result.fun) < 1e-9
    return best


def replay(rows, memory, latency, method, seed):
    configs = [row["config"] for row in rows]
    paid = set()

    def evaluate(i):
        assert i not in paid
        paid.add(i)
        return rows[i]

    policy = baselines.trace if method in METHODS[:3] else optimizer.trace
    elapsed = 0.0
    for seen in policy(configs, evaluate, method, seed, memory * 2**30, latency):
        elapsed += seen[-1]["elapsed_seconds"]
        best = optimizer.best(seen, memory * 2**30, latency)
        yield (elapsed, best["quality"] if best else None, best["id"] if best else None)
    assert len(paid) == len(rows)


def main():
    rows = load()
    for memory, latency in [(8, 10), (8, 1), (4, 0.75)]:
        best = optimum(rows, memory, latency)
        print(f"{memory} GiB, {latency} s p95, best setting {best['id']}")
        hits = {}
        for method in METHODS:
            flags = []
            for seed in range(100):
                trace = list(replay(rows, memory, latency, method, seed))
                assert trace[-1][1] == best["quality"]
                eligible = [q for seconds, q, _ in trace if seconds <= 300]
                flags.append(int(bool(eligible) and eligible[-1] == best["quality"]))
            hits[method] = np.array(flags)
            print(f"  {method}: {sum(flags)}/100")
        if (memory, latency) == (8, 10):
            assert [int(hits[m].sum()) for m in METHODS] == [61, 61, 57, 67, 70, 75]
            delta = hits["structured_cost"] - hits["random"]
            rng = np.random.default_rng(60031)
            means = rng.choice(delta, (5000, len(delta))).mean(axis=1)
            interval = np.quantile(means, [0.025, 0.975])
            np.testing.assert_allclose(interval, [0.08, 0.21])
            print(f"  Paired difference {100*delta.mean():.0f} pp, 95% interval {100*interval} pp")


if __name__ == "__main__":
    main()
