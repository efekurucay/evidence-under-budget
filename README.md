# Evidence Under Budget

**Selecting source evidence for small local language models.** Research by Yahya Efe Kuruçay.

[Project site](https://efekurucay.com/evidence-under-budget/) · [Research manuscript](docs/paper/paper.pdf) · [Download research package](https://github.com/efekurucay/evidence-under-budget/releases/download/manuscript/Evidence-Under-Budget.zip) · [One-figure summary](docs/paper/figures/share.png) · [Experiment results](lab/)

## Research question

Search can find all the evidence for a question and still leave key passages out of the model’s input. This study measures where evidence drops out and whether supplying it leads to better answers from a small language model.

On 60 QASPER papers, letting search return up to 40 passages instead of 20 raised the number of questions with full reference evidence in the search results from **44 to 53**. The model received full evidence for the same **31 questions**. Without increasing the token cost of the selected passages, full reference evidence could fit for **20 of 22** feasible omissions in this group and **23 of 26** in the separate 100-paper group. [Paired retrieval and packing records](lab/#retrieval-depth-and-final-context)

On 100 QASPER papers at a 1,024-token budget, the reranked top-three baseline reached **29.98% paragraph F1** and the calibrated selector reached **28.79%**. The paired difference was **−1.19 percentage points**. The archived 95% bootstrap interval spans **−5.28 to +2.87 points**. [Paired selector measurements](lab/#paragraph-selection-on-qasper)

On 20 exposed reader pairs, supplying annotated evidence raised answer token F1 by **17.85 points**. In the checklist-first automated audit, agreed complete and supported answers moved from **7/20 to 8/20**, with unresolved judgments compatible with a net change of **−4 to +5** answers. [Reader comparison and protocols](lab/#annotated-context-and-reader-outcomes)

## Numeric answer follow-up

On four public budget reports, binding both operands directly to their PDF cells increased exact year-over-year answers from **3/20 to 20/20**. In a separate isolated Tiro backend check, keeping verified rows increased valid document citations from **27/35 to 34/35**. The PDF results cover one report family and typed queries. [Methods, paired results and replay code](lab/numeric/)

## Project contents

| Path | Contents |
| --- | --- |
| `docs/paper/` | Research manuscript, TeX and vector figures. |
| `lab/` | Paired evidence selection, packing and reader outcomes, with offline result calculators. |
| `reproduce/` | Two exact selectors and standalone enumeration checks on synthetic fixtures. |
| `docs/course/` | CSE 413 report, slides and offline configuration-selection demo. The course study chooses model settings under memory and latency limits. |

The manuscript describes data provenance, external model roles and automated evaluation. QASPER source data is available from the [dataset authors](https://huggingface.co/datasets/allenai/qasper). This release contains aggregate results, selected per-case metrics, code, and demonstration fixtures. Tiro is an application context discussed in the research.

If you cite the work, see [CITATION.cff](CITATION.cff).
