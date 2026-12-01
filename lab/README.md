# Experiment results

These files let readers recalculate the headline counts from archived experiments. The CSVs preserve the pairing and all recorded cases. Case labels are release ordinals. The exports contain no source passages, questions, generated answers, original dataset IDs, reviewer rationales or execution logs.

```sh
python3 lab/check.py
```

The script uses the Python standard library and runs on cached measurements. It requires no model, tokenizer, dataset download or service.

## Paragraph selection on QASPER

The [selector metrics](selector-metrics.csv) contain one row per paper, budget and method, for 1,000 selections drawn from 100 distinct papers and one eligible question per paper. The evaluation used the official QASPER v0.3 development split. Calibration used 40 separate papers from the official training split. The five methods share a BM25 pool of up to 20 passages from the known source paper. The reported paragraph F1 uses the best score against the available human evidence annotations. In the CSV, `complete` indicates recovery of a full annotated evidence set. `pool_complete` indicates that at least one such set is available before selection.

At 1,024 tokens, the reranked top-three baseline averaged **29.98% paragraph F1** and recovered complete evidence on **47/100** questions. The calibrated selector averaged **28.79%** and recovered complete evidence on **42/100**. The paired change was **−1.19 percentage points**, with 22 wins, 29 losses and 49 ties. The archived percentile bootstrap interval was −5.28 to +2.87 percentage points. The offline script recalculates the point estimates and paired counts. This experiment measures evidence selection. It does not measure generated answers.

Dataset credit goes to Pradeep Dasigi, Kyle Lo, Iz Beltagy, Arman Cohan, Noah A. Smith and Matt Gardner (2021). See the [QASPER paper](https://aclanthology.org/2021.naacl-main.365/) and the [Ai2 dataset card and CC BY 4.0 terms](https://huggingface.co/datasets/allenai/qasper#licensing-information).

## Prompt screens with a fixed small reader

The [prompt outcomes](prompt-outcomes.csv) preserve 40 paired cases per comparison. Each comparison held the Gemma E2B Q4_K_M reader and source evidence fixed between its two arms. Two blinded automated panels assessed the answers. A resolved label requires a usable answer and panel agreement on a valid rating other than `uncertain`. An unresolved pair contains at least one uncertain arm. Unsupported flags count observed valid panel labels and do not establish the absence of unsupported claims.

| Intervention | Control complete | Treatment complete | Resolved gains | Resolved losses | Unresolved pairs | Compatible net range |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Final-check instruction | 18/40 | 17/40 | 0 | 2 | 2 | −2 to 0 |
| Quote-first prompt | 18/40 | 18/40 | 1 | 1 | 10 | −5 to +6 |

The final-check quality gate was inconclusive because one rating failed validation. Even its most favorable compatible net gain was zero, below the required four. The quote-first quality gate was also inconclusive. Its overall screen failed: two outputs lacked an extractable answer and 17 cases failed quote provenance against a limit of four. The quote-first run reserved 512 output tokens in both arms; the final-check run reserved 192. The papers were exposed development cases. These screens supply no independent confirmation and no production answer-quality claim.

## Artifact provenance

The exports project explicit fields from three frozen artifacts, using new case labels and retaining all rows. The original files are held in the research archive. SHA-256 records their identity.

| Archived artifact | SHA-256 |
| --- | --- |
| QASPER evaluation | `6ce4b0ccca5125cf2e0e487e13af7344998190610ad46ce4e2319c4d0da75583` |
| Final-check score | `e8cde743e30885497df286d2a6e0671ddcf33b21d6ce583ab4c1b7b57dfb6f7b` |
| Quote-first score | `d37b252119f623df3dd9d5d3898a970de39e384f1f06360c2d99c574b3c6d7e5` |
