# Reproduce the public artifacts

The standard-library check compares the exact budgeted-coverage and fractional selectors against independent enumeration of every subset on small synthetic inputs.

```sh
python3 reproduce/check.py
```

Use Python 3.10 or newer. The fixtures exercise selection by an objective and a token budget. They do not rerun the language-model evaluations in the draft.

Recalculate the reported QASPER paragraph-selection metrics and paired prompt-screen counts from the [cached experiment results](../lab/README.md).

```sh
python3 lab/check.py
```

The cached results check requires only the Python standard library and the supplied CSVs.

Build the manuscript and course documents with Tectonic.

```sh
(cd docs/paper && tectonic paper.tex)
(cd docs/course && tectonic slides.tex)
(cd docs/course/report-source && tectonic paper.tex)
```

The manuscript build uses the archived aggregate tables supplied with its source. The [course demo](../docs/course/demo.html) checks its optimizer against 12 saved decisions when it opens. It uses recorded model configurations and runs without weights or API access.
