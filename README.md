# Evidence Under Budget

**Selecting source evidence for small local language models.** Research by Yahya Efe Kuruçay.

[Project site](https://efekurucay.com/evidence-under-budget/) · [Research draft](docs/paper/paper.pdf) · [Experiment results](lab/) · [Course materials](docs/course/) · [Reproduction](reproduce/README.md)

## Research question

Which source passages belong in a fixed token budget, and does optimizing that choice improve the answer of a small fixed reader? The study compares simple rankings with exact optimization for relevance and coverage. It reports cases where a better selection score leaves out qualifiers, misses requested information or fails to improve answer quality.

On 100 QASPER papers at a 1,024-token budget, the reranked top-three baseline reached **29.98% paragraph F1** and the calibrated selector reached **28.79%**. The paired difference was **−1.19 percentage points**. The archived 95% bootstrap interval spans **−5.28 to +2.87 points**. [Paired selector measurements](lab/#paragraph-selection-on-qasper)

A separate reader-size diagnostic on 40 exposed development cases found **18/40 complete E2B answers** and **19/40 complete E4B answers** by automated agreement. The manuscript reports the selector comparisons and their limits. [Reader diagnostic](docs/reader-comparison.md)

## Project contents

| Path | Contents |
| --- | --- |
| `docs/paper/` | Research draft, TeX and the tables used to build it. |
| `lab/` | Paired selection metrics, automated prompt-screen outcomes and an offline result calculator. |
| `reproduce/` | Two exact selectors and standalone enumeration checks on synthetic fixtures. |
| `docs/course/` | CSE 413 report, slides and offline configuration-selection demo. The course study chooses model settings under memory and latency limits. |

The manuscript describes data provenance, external model roles and automated evaluation. QASPER source data is available from the [dataset authors](https://huggingface.co/datasets/allenai/qasper). This release contains aggregate results, selected per-case metrics, code, and demonstration fixtures. Tiro is an application context discussed in the research.

If you cite the work, see [CITATION.cff](CITATION.cff).
