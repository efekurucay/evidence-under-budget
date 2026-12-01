# Source-bound percentage answers on TAT-QA

## Question

Can a strict table calculation repair answers from the published sample
predictions on another benchmark? Use the public TAT-QA development split
for this transfer screen and the public training split for development.
Pin the dataset, metric and cached sample to repository commit
`870accc41953dcde885aabeb963d94aabdc0fbc3`. The model and tuning lineage of
the sample are unspecified. [TAT-QA repository](https://github.com/NExTplusplus/TAT-QA/tree/870accc41953dcde885aabeb963d94aabdc0fbc3)
and [paper](https://aclanthology.org/2021.acl-long.254/).

## Intervention

Only explicit percentage change, increase and decrease questions qualify.
Require two distinct years, literal year headers in one of the first two
rows, a single uniquely matching row, and finite plain scalars with a
positive starting value. Duplicate year mentions across those header rows
force abstention, including years embedded in dates or group labels. A
second header row allows a blank, period or unit label. The cells above
its year groups must be blank or recognized period or unit captions.
Allow ascending “between YEAR and YEAR” for a chronological
comparison. Respect the stated direction. Reject percent-valued cells,
mixed explicit currencies and a contradicted increase or decrease.
Abstain if either header row names a comparison column. In that layout
the question can refer to a reported comparison at a different precision
or on a different reporting basis.

Return the relative difference as a percentage with two decimal places,
keeping the original row and both cell coordinates. For “decrease” the
result is the positive size of the decrease. Apply each accepted
calculation. Fall back to the exact cached prediction when the rule abstains.
The calculation receives only the question and its supplied table.

## Cohort and decision

Keep all 1,668 official development questions except exact question ID
overlap with TAT-QA training or an exact normalized table match against
TAT-QA training and the exposed FinQA development/test inputs. Normalize
table cells for whitespace, case and Unicode width. This audit detects
exact table reuse. Report IDs are unavailable, so it cannot establish
report independence or rule out differently transcribed tables.

Freeze the code and this document by SHA-256. Generate a committed ledger
of one proof or abstention per eligible ID before reading cached
predictions and answer annotations for scoring. On scoring, check the
ledger binding and regenerate accepted proofs from input only before
opening the cached predictions.

Use the pinned official exact-match implementation for both arms, with
no model or tokenizer calls. Convert scalar numeric predictions in both
arms to strings so a literal zero is not treated as a missing answer by
the evaluator. Report the whole-cohort change, accepted questions and
paired gains and losses. Check that accepted candidates are
labeled arithmetic and percent and that the two numeric cell magnitudes
occur in the published derivation, with multiplicity. This is operand-level
corroboration. It cannot establish every semantic qualifier.

Advance only with at least three operand-corroborated repairs of finite
JSON-number baseline answers across at least three table contexts, zero lost
correct baseline answers, zero wrong accepted candidates and zero missing
operand corroborations. Stop this variant if the gate fails. Raw PDF
tables and Tiro user queries require a separate product validation.
