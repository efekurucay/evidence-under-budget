# Reproduce the two studies

## Study 1 · Model configuration

[Replay all six policies](configuration/) with 18 recorded profiles. The [browser demo](https://efekurucay.com/evidence-under-budget/course/demo.html) uses the same measurements and checks 12 session decisions.

## Study 2 · Evidence selection

The standard-library check compares the exact budgeted-coverage and fractional selectors against independent enumeration of every subset on small synthetic inputs.

```sh
python3.12 -B reproduce/check.py
```

Use Python 3.10 or newer. The fixtures exercise selection by an objective and a token budget. They do not rerun the language-model evaluations in the draft.

Recalculate the manuscript's paired selection, packing and reader outcomes, and the separate prompt screens, from the [cached experiment records](../lab/README.md).

```sh
python3.12 -B lab/check.py
python3.12 -B lab/paper_results.py
```

The default checks require only the Python standard library and the supplied CSV and JSONL records. Optional NumPy replays the bootstrap intervals. Figure and table generation includes that verification.

```sh
uv run --no-project --python 3.12 --with numpy==2.4.4 --with matplotlib==3.11.2 -- python -B reproduce/build_paper.py
```

## Build the papers and slides

Run Tectonic from each source directory.

```sh
(cd docs/paper && tectonic paper.tex)
(cd docs/course && tectonic slides.tex)
(cd docs/course/report-source && tectonic paper.tex)
```

The manuscript build uses the supplied generated numerical macros and vector figures. Rebuilding the TeX source can use these artifacts without plotting dependencies.
