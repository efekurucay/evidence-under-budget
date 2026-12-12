# Evidence Under Budget

Two studies of small local language models by **Yahya Efe Kuruçay**. One asks which configuration fits a device. The other asks which source passages fit a reader's context. The studies use separate workloads and measure different outcomes.

[Project overview](https://efekurucay.com/evidence-under-budget/) · [Türkçe özet](https://efekurucay.com/evidence-under-budget/#turkish-summary) · [Reproduction guide](reproduce/) · [Citation](CITATION.cff)

| Study | Read | Explore | Reproduce |
| --- | --- | --- | --- |
| **01 · Model configuration** · CSE 413 | [Paper](docs/course/report-source/paper.pdf) · [Graphical abstract](docs/course/graphical-abstract.pdf) | [Interactive demo](https://efekurucay.com/evidence-under-budget/course/demo.html) · [Slides](docs/course/slides.pdf) | [Search policies](reproduce/configuration/) · [18 measured profiles](docs/course/measurements.js) |
| **02 · Evidence selection** · Research manuscript | [Paper](docs/paper/paper.pdf) · [Main figure](docs/paper/figures/share.png) | [Paired results](lab/) · [Study 02 package](https://github.com/efekurucay/evidence-under-budget/releases/download/manuscript/Evidence-Under-Budget.zip) | [Exact selectors](reproduce/) · [Outcome calculator](lab/paper_results.py) |

## Study 01 · Which setting fits the device?

[Choosing a Local Language Model Configuration Under Memory and Latency Constraints](https://efekurucay.com/evidence-under-budget/course/)

One setting must serve the entire session. We measured 18 combinations of model, context length and GPU offload. With an 8 GiB process memory limit and a 10-second p95 latency limit, the exact selector chose the predefined baseline, Gemma E2B with 2,048 tokens and full GPU offload. Accuracy was **88.9%** on held-out tasks and **72.2%** on rewritten cases.

How much measurement is needed to find the best feasible accuracy? At a recorded budget of 300 seconds, structured cost-aware search reached it in **75/100** runs and random search in **61/100**. The paired 95% bootstrap interval for the difference was +8 to +21 percentage points across seeds. This is exploratory replay on one device. Live speedup remains untested.

## Study 02 · Which passages reach the reader?

[Where Evidence Is Lost in Small-Model QA](https://efekurucay.com/evidence-under-budget/paper/)

Search can find all the evidence for a question and still leave key passages out of the model’s input. This study measures where evidence drops out and whether supplying it leads to better answers from a small language model.

On 60 QASPER papers, letting search return up to 40 passages instead of 20 raised the number of questions with full reference evidence in the search results from **44 to 53**. The model received full evidence for the same **31 questions**. Without increasing the token cost of the selected passages, full reference evidence could fit for **20 of 22** feasible omissions in this group and **23 of 26** in the separate 100-paper group. [Paired retrieval and packing records](lab/#retrieval-depth-and-final-context)

On 100 QASPER papers at a 1,024-token budget, the reranked top-three baseline reached **29.98% paragraph F1** and the calibrated selector reached **28.79%**. The paired difference was **−1.19 percentage points**. The archived 95% bootstrap interval spans **−5.28 to +2.87 points**. [Paired selector measurements](lab/#paragraph-selection-on-qasper)

On 20 exposed reader pairs, supplying annotated evidence raised answer token F1 by **17.85 points**. In the checklist-first automated audit, agreed complete and supported answers moved from **7/20 to 8/20**, with unresolved judgments compatible with a net change of **−4 to +5** answers. [Reader comparison and protocols](lab/#annotated-context-and-reader-outcomes)

## Numeric answer follow-up

On four public budget reports, binding both operands directly to their PDF cells increased exact year-over-year answers from **3/20 to 20/20**. In a separate isolated Tiro backend check, keeping verified rows increased valid document citations from **27/35 to 34/35**. The PDF results cover one report family and typed queries. [Methods, paired results and replay code](lab/numeric/)

## Repository map

- [docs/course/](docs/course/) holds the first paper, presentation, graphical abstract and offline demo.
- [docs/paper/](docs/paper/) holds the second manuscript, TeX source and figures.
- [reproduce/](reproduce/) contains executable checks for both studies.
- [lab/](lab/) contains the evidence-selection records, reader audits and [numeric answer experiments](lab/numeric/).

The public materials contain measured profiles and selected outcome records. Raw device logs and the identified course submission stay private. Automated reviewer judgments are labeled separately from human annotations. The QASPER dataset is available from the [dataset authors](https://huggingface.co/datasets/allenai/qasper).
