# Source-bound numeric answer expansion

Evaluate whether a single-table executor materially expands the verified
benefit of the [percentage calculation](TATQA-PERCENTAGE.md). Preserve
the percentage route and compare an additional deterministic route for
literal lookups, averages, sums, absolute and directional differences,
ratios and percentage shares on explicitly named rows and years.

This is a prototype for reliable structured tables. It receives the
question and table only. An applicable operation must bind to unique
year headers and row labels. Absolute calculations require a
scale-bearing table caption, a literal percentage cell, or an explicit
per-share or rate quantity. Relative amounts and ratios are
dimensionless under a common scale. The procedure declines conflicts in
years, currencies, rows, and the row-oriented and column-oriented
interpretations. A scale caption is either a recognized whole-table
label or uniformly present above the selected columns, with scope
and currency descriptors kept for the comparison. It records the exact source coordinates for every
answer. Abstention preserves the existing result in the paired replay.

## Data and scoring

Use official TAT-QA training records for development. Run a paired
replay on exposed TAT-QA development with the authors' cached sample
predictions. Separately evaluate the official test release as a frozen
selective-accuracy check. No matching cached test predictions are
available. This check measures accepted accuracy and answer yield.
It does not compare against an inference model on test.

Use [TAT-QA's public dataset release](https://huggingface.co/datasets/next-tat/TAT-QA/tree/b47dc5894185d2504b3aad7af4af13edd972eb54),
the [pinned upstream evaluator](https://github.com/NExTplusplus/TAT-QA/tree/870accc41953dcde885aabeb963d94aabdc0fbc3)
and the previously pinned FinQA artifacts for the exposure check.
Remove reused question IDs and exact normalized table matches with
training, FinQA development and FinQA test. On official test also
remove reuse with TAT-QA development. This check does not identify
report-level overlap when tables differ.

Prepare one signed-off proof or abstention per eligible case from
projected questions and tables, then commit its SHA-256 digest. The
prepare phase reads neither official test answers nor cached responses.
The scorer verifies artifact digests, alignment and proof equivalence
before reading cached predictions or reference answers.

Use the official exact-answer matcher for both paired arms. Pass the
original source string for direct lookups. Present computed values
to two decimal places with half-even rounding and explicit units. A
supported exact calculation also requires agreement between operand
magnitudes and the annotated derivation. A direct lookup requires
table evidence in the annotation and an exact answer match. These
are reference-based indicators of support.

## Advance gate

Require at least 20 additional net corroborated paired gains from
the new route on development, including gains in at least 15 tables,
and at most two new losses. On official test, require at least 4%
combined coverage and at least 97% corroborated exact agreement among
accepted answers. Keep all eligible IDs in coverage and paired
denominators. Publish both outcomes on failure. Stop the expansion if
the gate fails. Reader inference and product deployment stay outside
the experiment.
