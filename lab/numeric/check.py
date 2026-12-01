"""Recompute the published paired PDF and citation counts."""

from collections import Counter
import json
from pathlib import Path


def paired(records, control, candidate):
    return (sum(row[control] for row in records), sum(row[candidate] for row in records),
            sum(not row[control] and row[candidate] for row in records),
            sum(row[control] and not row[candidate] for row in records))


if __name__ == "__main__":
    receipt = json.loads(Path(__file__).with_name("outcomes.json").read_bytes())
    records = receipt["pdf_and_citation_pairs"]
    assert len(records) == 35
    for cohort, group in receipt["pdf"].items():
        pairs = [row for row in records if row["cohort"] == cohort]
        assert [row["case"] for row in pairs] == list(range(1, group["questions"] + 1))
        assert set(Counter(row["report"] for row in pairs).values()) == {5}
        before, after, gains, losses = paired(pairs, "whole_row_exact", "coordinate_exact")
        assert before == group["counts"]["whole_row"]["exact"]
        assert after == group["counts"]["coordinates"]["exact"]
        assert losses == 0 and gains == after - before
        print(f"PDF {cohort}: {before}/{len(pairs)} to {after}/{len(pairs)}")
    before, after, gains, losses = paired(records, "grounded_citation", "direct_citation")
    tiro = receipt["tiro"]
    assert (before, after, gains, losses) == (tiro["counts"]["native_verified"], tiro["direct_verified"],
                                             tiro["direct_gains"], tiro["direct_losses"])
    assert tiro["questions"] == len(records)
    print(f"Tiro citation replay: {before}/{len(records)} to {after}/{len(records)}")
