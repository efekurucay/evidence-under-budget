# Numeric answers with source evidence

These follow-up experiments separate answer computation from evidence
extraction and citation handling. Each route requires explicit source
bindings and falls back or abstains when it cannot establish them.

| Experiment | Baseline | Candidate | Result |
| --- | ---: | ---: | --- |
| FinQA exact answers, report-disjoint public subset | 464/710 | 460/710 | Four losses and zero gains. Stop the literal-year rule. |
| TAT-QA development exact answers | 766/1,668 | 776/1,668 | Ten gains across nine tables and zero losses. The calculation reaches 26 questions. |
| TAT-QA development, expanded operations | 776/1,668 | 775/1,668 | Zero additional gains and one loss. Stop the expansion. |
| Same-formula PDF answers, three exposed reports | 3/15 | 15/15 | Both values and the rate agree with the printed reference. |
| Same-formula PDF answers, four separately registered reports | 3/20 | 20/20 | Seventeen gains and zero losses. All 12 negative controls abstain. |
| Tiro citation round trip, seven exposed reports | 27/35 | 34/35 | Seven gains and zero losses for already verified numeric answers. |

The TAT-QA expansion accepted 45 of 1,657 eligible official test
questions. It produced 40 exact answers with operand corroboration.
On the same set the percentage route accepted 29 and got 28 exact.
This test measures coverage and selective accuracy. It has no cached
model comparator. [Frozen FinQA protocol](FINQA-CELL-ANSWER.md) ·
[Frozen TAT-QA percentage protocol](TATQA-PERCENTAGE.md) ·
[Frozen expansion protocol](TATQA-NUMERIC.md)

## Findings

- **Bind the direction in the question to source cells.** Nine repaired
  cached TAT-QA values equal the reversed-year calculation at two
  decimal places. This numeric signature leaves the model's internal
  reasoning unresolved. In FinQA, the literal-year rule confused
  parallel column groups and lost four exact answers.
- **Bind PDF operands by geometry.** Both PDF methods use identical
  requests, documents and period-change formulas. The coordinate
  method requires a unique year band, month header, row and value
  with an explicit unit. A second PDF reader supplies the printed
  reference operands and rate. The candidate values are also read
  back at their source boxes. The seven reports share one government
  report format. [Example source, physical page 2](https://ms.hmb.gov.tr/uploads/sites/23/2026/04/Mart-2026-Aylik-Butce-Gerceklesme-Raporu-20aada78645bc815.pdf#page=2)
- **Preserve a corroborated row link.** The local Tiro comparison
  used SQLite and the document-content API for both arms. One arm
  passed an independently verified row through heuristic citation
  grounding. The other sent that exact row to the same API. Seven
  rewrites left the verified physical page, and one parsed row
  lacked its operand pair in both arms. All 21 negative API controls
  passed. This result concerns citations on typed queries in an
  isolated backend. Live chat and desktop rendering remain unmeasured.

## Reproduce

The public [outcome projection](outcomes.json) includes aggregate
benchmark counts, source receipt hashes and all 35 PDF and citation
pairs under release ordinals. The standard-library check recalculates
the paired PDF and citation counts.

```sh
python3.12 -B lab/numeric/check.py
```

For a full FinQA and TAT-QA replay, run these commands from this
directory. Use Python 3.12 with NumPy 2.2.6, pandas 2.2.3 and SciPy 1.15.3
for the TAT-QA metric. The downloader stages only pinned author inputs,
then the replay uses cached predictions. Install dependencies and
download into a separate directory before scoring.

```sh
python -B fetch_inputs.py benchmarks "$inputs"
python -B finqa_cell_answer.py development "$inputs"
python -B finqa_cell_answer.py prepare "$inputs"
python -B finqa_cell_answer.py score "$inputs" \
  --ledger-sha256 e4172366de32a1adcc0d4cd0e9f542ba67526fb4769be2f4a37f1d46d4ad2b0a
python -B tatqa_percentage_screen.py prepare "$inputs"
python -B tatqa_percentage_screen.py score "$inputs" \
  --ledger-sha256 f3636613690b00676ad4402378dad683a60baf2b8bfae1ee74766299e0960a90
python -B tatqa_numeric_screen.py prepare "$inputs"
python -B tatqa_numeric_screen.py score "$inputs" \
  --ledger-sha256 82be1c68ce49d400aa6c7284ad15a29845c7adf318af298f9c28bdfb1ec1c3dd
```

For the PDF replays, install pdfplumber 0.11.9, pdfminer.six 20251230
and Poppler `pdftotext` 26.07.0. The separate report manifest is frozen
before extraction. The same reference parser handles both cohorts,
including blank lines inserted by the layout extractor.

```sh
python -B fetch_inputs.py pdf "$pdf_dir"
python -B pdf/pdf_percentage_answer.py verify "$pdf_dir" pdf/exposed-reports.json
python -B pdf/pdf_percentage_answer.py verify "$pdf_dir" pdf/separate-reports.json
```

The Tiro result can be recounted from the published pairs. Replaying
the actual routes requires the matching local backend snapshot.
Upstream benchmark data and published PDFs remain with their sources.
[FinQA paper](https://aclanthology.org/2021.emnlp-main.300/) ·
[TAT-QA paper](https://aclanthology.org/2021.acl-long.254/)
