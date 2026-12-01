# Source-bound percentage answers on FinQA

## Design and decision

Test whether a narrow source-bound calculation repairs actual numeric
answers. Use the [FinQA artifacts](https://github.com/czyssrs/FinQA/tree/0f16e2867befa6840783e58be38c9efb9229d742)
from Chen et al. ([EMNLP 2021](https://aclanthology.org/2021.emnlp-main.300/)).
The supplied `example_predictions.json` is a cached program artifact.
Its exact model and serving conditions are unspecified. The comparison
does not measure an advantage over the current Tiro reader.

The intervention binds explicitly directed percentage-change questions
to two literal year columns and one uniquely named row. It computes
`(new - old) / old` from the two literal cells and retains their coordinates.
The isolated routine receives only the question and supplied table.
Keep the cached baseline result whenever the routine abstains. No model
or model tokenizer enters the experiment.

Use official development questions to check coverage and false bindings.
Freeze the final syntax, input digests, tests and decision logic before
evaluating public test outcomes. The held-out population includes every
public test question whose report ID, defined as the example ID prefix
before `/page_`, does not occur in development. Cases with no supplied
cached prediction stay in the denominator. Verify exact table, question,
execution reference and IDs against the evaluator's copy of the test.

Prepare a hash-committed prediction ledger containing one proof or
abstention for every eligible ID. This phase supplies only the question
and table to the answer routine and reads no cached predictions. A
separate scoring command checks the committed SHA-256 and all bound code
and protocol digests, then validates the literal source coordinates and
arithmetic without routing a second time.

Score the baseline by the pinned official numeric execution routine.
Evaluate exact final answer agreement with `exe_ans` on the whole eligible
cohort. Count gains and losses, distinguishing repair of a valid wrong
finite numeric baseline output from replacing a nonnumeric output or
filling an unavailable output. For every intervention answer, also check
the identified `table_<row index>` against the official support indices.
This source check participates only in evaluation and establishes
reference row agreement.

Advance only with at least three repairs of valid wrong baseline answers
across at least three report IDs, zero losses and zero intervention answers
that are numerically wrong or lack the reference row. Publish the
denominator, acceptance coverage and paired transitions even on failure.
Do not change this rule using public test results. A pass is evidence for
the identifiable question class on supplied financial tables. Raw PDF
table extraction, new sources and Tiro integration require separate checks.
