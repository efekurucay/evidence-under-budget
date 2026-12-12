# Study 01 · Model configuration

[Paper](../../docs/course/report-source/paper.pdf) · [Graphical abstract](../../docs/course/graphical-abstract.pdf) · [Session demo](https://efekurucay.com/evidence-under-budget/course/demo.html) · [Both studies](../../README.md)

Run from the repository root with Python 3.12, NumPy 2.4.4 and SciPy 1.17.1.

```sh
uv run --no-project --python 3.12 --with numpy==2.4.4 --with scipy==1.17.1 -- python -B reproduce/configuration/check.py
```

The script reads the [18 development profiles](../../docs/course/measurements.js) shared with the browser demo. Each profile summarizes 36 timed requests. The code groups configurations by model name. The two model names uniquely identify the two artifacts in this study. Each measurement digest identifies the underlying run.

1. Filter settings by process RSS and p95 latency, then maximize normalized accuracy. Compare the optimum with a binary SciPy/HiGHS solution.
2. Replay [three baseline policies](baselines.py) and [three constrained search policies](optimizer.py) over the same 100 random seeds in three resource scenarios. Each policy receives configuration metadata and can access outcomes only by paying the recorded cost of an evaluation.
3. Count runs reaching the best feasible accuracy at 300 seconds. Ties count as hits. For the primary scenario, resample paired seed differences 5,000 times.

The main comparison is 75 hits for structured cost-aware search and 61 for random search. At 4 GiB and 0.75 seconds p95, cost-aware search reached 49 hits and the structured variant reached 48. The method ranking depends on the constraints.

The public replay covers the search result in the first paper. It uses fixed measurements, requires no model or weights, and excludes held-out responses and machine-specific logs. The demo adds a separate amortized session limit. Run the [evidence-selection checks](../README.md) separately.
