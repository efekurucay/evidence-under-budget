"""Download the public data bound to the numeric replays."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import urlopen

from finqa_cell_answer import DIGESTS
from tatqa_numeric_screen import TEST_DIGESTS
from tatqa_percentage_screen import INPUTS

FINQA = "https://raw.githubusercontent.com/czyssrs/FinQA/0f16e2867befa6840783e58be38c9efb9229d742/"
TATQA = "https://raw.githubusercontent.com/NExTplusplus/TAT-QA/870accc41953dcde885aabeb963d94aabdc0fbc3/"
TEST = "https://huggingface.co/datasets/next-tat/TAT-QA/resolve/b47dc5894185d2504b3aad7af4af13edd972eb54/"
HERE = Path(__file__).resolve().parent


def benchmark_inputs():
    finqa = {"dev.json": "dataset/dev.json", "test.json": "dataset/test.json",
             "eval_test.json": "code/evaluate/test.json", "pred.json": "code/evaluate/example_predictions.json",
             "evaluate.py": "code/evaluate/evaluate.py"}
    tatqa = {"tat-train.json": "dataset_raw/tatqa_dataset_train.json", "tat-dev.json": "dataset_raw/tatqa_dataset_dev.json",
             "tat-pred.json": "sample_prediction.json", "tat-metric.py": "tatqa_metric.py",
             "tat-utils.py": "tatqa_utils.py"}
    yield from ((name, FINQA + location, DIGESTS[name]) for name, location in finqa.items())
    yield from ((name, TATQA + location, INPUTS[name]) for name, location in tatqa.items())
    yield from ((name, TEST + name, expected) for name, expected in TEST_DIGESTS.items())


def pdf_inputs():
    for manifest in ("exposed-reports.json", "separate-reports.json"):
        sources = json.loads((HERE / "pdf" / manifest).read_bytes())["sources"]
        yield from ((source["id"] + ".pdf", source["pdf"], source["sha256"]) for source in sources)


def fetch(directory, inputs):
    directory.mkdir(parents=True, exist_ok=True)
    for name, url, expected in inputs:
        path = directory / name
        present = path.exists()
        if present:
            content = path.read_bytes()
        else:
            with urlopen(url, timeout=45) as response:
                content = response.read(32 * 1024 * 1024 + 1)
        if sha256(content).hexdigest() != expected:
            raise ValueError(f"SHA-256 mismatch: {name}")
        if not present:
            with path.open("xb") as file:
                file.write(content)
        print(f"Verified {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", choices=("benchmarks", "pdf"))
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    fetch(args.directory, benchmark_inputs() if args.group == "benchmarks" else pdf_inputs())
