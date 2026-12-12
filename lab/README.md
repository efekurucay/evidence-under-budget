# Study 02 · Evidence selection experiments

[Project overview](../README.md) · [Manuscript](../docs/paper/paper.pdf) · [Study 01 model search](../reproduce/configuration/)

These files let readers recalculate the headline counts from archived experiments. The CSVs preserve the pairing and all recorded cases. Case labels are release ordinals. The exports contain no source passages, questions, generated answers, original dataset IDs, reviewer rationales or execution logs.

```sh
python3 lab/check.py
```

The default check uses the Python standard library and cached measurements. It requires no model, tokenizer, dataset download or service.

The [numeric answer follow-up](numeric/) covers cached FinQA and TAT-QA outputs, official PDF comparisons and a separate Tiro citation replay.

## Paragraph selection on QASPER

The [selector metrics](selector-metrics.csv) contain one row per paper, budget and method, for 1,000 selections drawn from 100 distinct papers and one eligible question per paper. The evaluation used the official QASPER v0.3 development split. Calibration used 40 separate papers from the official training split. The five methods share a BM25 pool of up to 20 passages from the known source paper. The reported paragraph F1 uses the best score against the available human evidence annotations. In the CSV, `complete` indicates recovery of a full annotated evidence set. `pool_complete` indicates that at least one such set is available before selection.

At 1,024 tokens, the reranked top-three baseline averaged **29.98% paragraph F1** and recovered complete evidence on **47/100** questions. The calibrated selector averaged **28.79%** and recovered complete evidence on **42/100**. The primary paired comparison was **−1.19 percentage points** in mean paragraph F1, with 22 wins, 29 losses and 49 ties. The 95% paired percentile bootstrap interval for that F1 change spans **−5.28 to +2.87 percentage points**. This experiment measures evidence selection.

Use NumPy 2.4.4 to reproduce the interval from the same CSV. The check uses release case order, a seed of 413 and 5,000 paper-level resamples of within-paper differences.

```sh
uv run --no-project --python 3.12 --with numpy==2.4.4 -- python -B lab/check.py --bootstrap
```

Dataset credit goes to Pradeep Dasigi, Kyle Lo, Iz Beltagy, Arman Cohan, Noah A. Smith and Matt Gardner (2021). See the [QASPER paper](https://aclanthology.org/2021.naacl-main.365/) and the [Ai2 dataset card and CC BY 4.0 terms](https://huggingface.co/datasets/allenai/qasper#licensing-information).

## Retrieval depth and final context

The [60 paired outcome records](packing-outcomes.csv) cover the disjoint candidate-rescue cohort. Binary fields record whether the pool or selected context contains an entire annotated reference. The BM25-20 and BM25-40 columns support paired comparisons at both stages. Unanchored and anchored reciprocal rank fusion are separate equal-depth comparators. Byte-identity indicators record whether the historical context text is exact across the named conditions.

The [160 ranked evidence records](ranked-evidence.jsonl) cover the BM25-20 control in the 100-paper selector study (`P` ordinals) and BM25-40 in the 60-paper retrieval study (`R` ordinals). The `costs` array gives positive standalone token costs in BGE order. The `control` array gives the retained one-based ranks. Each reference entry gives the size of a distinct annotated reference and its in-pool ranks. If the reference size exceeds the length of that list, part of the reference falls outside the pool. Distinct references with the same in-pool projection retain their multiplicity.

The replay rebuilds the archived controls, checks their coverage, and computes the first feasible prefix at 1,024 tokens. It reports coverage by depth at 512 tokens, 1,024 tokens and the control's per-question additive token cost. At depth 40, a complete reference fits within the matched budget on 51/60 papers, including 20 of the 22 feasible control omissions. At depth 20 on the other cohort, it fits on 70/100, including 23 of 26 feasible omissions. Both calculations allow passage replacement. The replay also checks the separate one-paragraph append at 128 additional tokens and computes the bound for preserving every selected paragraph. The append's concatenated tokenizer cost and reader behavior were outside this replay.

The feasible omissions include five in the 60-paper cohort and eight in the 100-paper cohort whose recorded references all require multiple paragraphs. Of those, three and six respectively remain feasible at matched cost. This descriptive subgroup uses all recorded reference sizes, including references that extend past the candidate pool.

### Query-coverage swap

The [swap records](query-coverage-outcomes.jsonl) retain all 160 case ordinals and the chosen BGE ranks. The rule protects the best retained rank. It chooses at most one replacement outside the top three at no greater additive cost, maximizing the increase in covered question terms weighted by their inverse document frequency within the candidate pool. Ties prefer the earlier candidate rank, then dropping the later control rank. Each cohort must gain at least four complete references, lose zero and drop at most one percentage point in paragraph F1.

| Cohort | Control complete | Swap complete | Paired gains | Paired losses | Paragraph F1 change |
| --- | ---: | ---: | ---: | ---: | ---: |
| Selection | 47/100 | 44/100 | 2 | 5 | −1.57 pp |
| Retrieval depth | 31/60 | 27/60 | 0 | 4 | −3.00 pp |

Both cohorts fail the gate. The replay checks the chosen ranks for eligibility and calculates paired scores. Recreating the coverage objective requires the archived question and passage texts. The screen used exposed papers and made no reader calls.

The selector uses distinct Unicode word tokens, splits on punctuation and underscores, and applies NFKC normalization followed by casefolding. Candidate text joins the section heading and the paragraph with a newline. For term document frequency `df` among `N` candidates, the weight is `log(1 + (N - df + 0.5) / (df + 0.5))`. The improved score sums the weights of distinct question terms in the selected context, in sorted order using `math.fsum`, and rounds to 12 decimal places.

## Annotated context and reader outcomes

The [20 reader-pair records](annotated-context-outcomes.csv) use the first 20 papers of the same candidate-rescue sample. The lexical F1 columns average the two recorded seeds within paper. Context token counts are the recorded serialized evidence lengths. The context relationship indicates a strict subset, the same paragraph set or the presence of a paragraph outside the selected control context. Blinded label columns refer to the seed-413 response and distinguish source-only from checklist-first automated assessment. Materially ambiguous scope is kept unresolved in the checklist-first audit.

To reproduce the paper's point estimates, paired coverage transitions and compatible semantic bounds, run:

```sh
python3.12 -B lab/paper_results.py
```

Adding `--bootstrap` in an environment with NumPy 2.4.4 also replays the paired intervals for selection F1 and answer token F1. The two semantic protocols judge the same cached outputs. Their compatible ranges hold agreed labels fixed and let unresolved labels vary. They are distinct from bootstrap intervals and from human evaluations.

## Sensitivity to the reference definition

The [reference counts](reference-sensitivity.csv) list the number of distinct nonempty reference sets for each question and the number fully covered. The calculator gives each paper equal weight when averaging the covered fraction. It also counts complete coverage of all distinct alternatives, a deliberately strict stress test. The original any-reference endpoint is retained and checked against the public records. No label changes any of the evaluated selections.

## Prompt screens with a fixed small reader

The [prompt outcomes](prompt-outcomes.csv) preserve 40 paired cases per comparison. Each comparison held the Gemma E2B Q4_K_M reader and source evidence fixed between its two arms. Two blinded automated panels assessed the answers. A resolved label requires a usable answer and panel agreement on a valid rating other than `uncertain`. An unresolved pair contains at least one uncertain arm. Unsupported flags count observed valid panel labels and do not establish the absence of unsupported claims.

| Intervention | Control complete | Treatment complete | Resolved gains | Resolved losses | Unresolved pairs | Permissive sensitivity range | Range for usable recorded outputs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Final-check instruction | 18/40 | 17/40 | 0 | 2 | 2 | −2 to 0 | −2 to 0 |
| Quote-first prompt | 18/40 | 18/40 | 1 | 1 | 10 | −5 to +6 | −5 to +4 |

Both ranges bound the treatment-minus-control count of complete answers across all 40 pairs under the automated screen labels. The archived permissive sensitivity analysis lets any uncertain arm count as complete, including generation failures. The range for usable recorded outputs sets every generation-failed arm's completeness to zero and still allows other uncertain arms to count as complete.

The final-check quality gate was inconclusive because one rating failed validation. Its most favorable net gain was zero, below the required four. The quote-first quality gate was also inconclusive. Its overall screen failed because two outputs lacked an extractable answer and 17 cases failed quote provenance against a limit of four. The provenance count comes from the archived score. The public CSV supports recalculation of the generation-failure count and both ranges. The quote-first run reserved 512 output tokens in both arms, and the final-check run reserved 192. The papers were exposed development cases. The ranges describe automated assessments on those cases. Measuring human accuracy or production answer quality requires separate evaluation.

## Artifact provenance

The exports project explicit fields from frozen artifacts, using release case labels and retaining all pairs in each comparison. The original files are held in the research archive. The public checks reproduce arithmetic from the projections. Passage matching, model inference and source-quote validation use the archived inputs.

| Archived artifact | SHA-256 |
| --- | --- |
| QASPER evaluation | `6ce4b0ccca5125cf2e0e487e13af7344998190610ad46ce4e2319c4d0da75583` |
| QASPER candidate scores and costs | `aa087364b78886db274476fd291f09a1e48aef40887cbc69798f1fdc7f45983c` |
| Final-check score | `e8cde743e30885497df286d2a6e0671ddcf33b21d6ce583ab4c1b7b57dfb6f7b` |
| Quote-first score | `d37b252119f623df3dd9d5d3898a970de39e384f1f06360c2d99c574b3c6d7e5` |
| Candidate-rescue evidence evaluation | `f3256f152f5dfb3a506ba56c95b8df7749d04163350c31016779c9316221a2e9` |
| Candidate-rescue scores and selections | `9c06eb1837ed68767574621cd0753d6157178abcbd9ef30ee0bbdcbaaeb817ab` |
| Annotated-context lexical summary | `2bf7a583157df6aee168075312f625d8304436059ade7dfa4edb6e31ba3b7696` |
| Source-only automated semantic audit | `631f49c2dcdd349d6d2cded2007764c4dcec09330dd8e4fe3b7d0550abb89d9b` |
| Checklist-first Astra audit | `56d43cf7dd6d496611640a940664291630bf6a4467e9ffb8d9b2cf463609b068` |
