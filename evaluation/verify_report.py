"""Recompute every measured score from raw responses and check report completeness."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from evaluation.benchmark import BASELINE, CONFIGS, require, select_challenger
from evaluation.dataset import ROOT, digest, load
from evaluation.metrics import score, summarize


def verify(path: Path):
    dataset = load()
    report = json.loads((path / "report.json").read_text())
    selection = json.loads((path / "selection.json").read_text())
    require(
        report["dataset_sha256"] == digest((ROOT / "manifest.json").read_bytes()),
        "Wrong dataset",
    )
    groups = defaultdict(list)
    questions = {
        s: {q["id"]: q for q in items} for s, items in dataset.questions.items()
    }
    for line in (path / "raw.jsonl").read_text().splitlines():
        row = json.loads(line)
        expected = score(
            questions[row["split"]][row["question_id"]],
            row["retrieval"]["evidence"],
            row["answer"],
            dataset.pages,
        )
        require(all(row[k] == v for k, v in expected.items()), "Raw metric mismatch")
        require(row["valid_citations"] == row["citation_count"], "Invalid citation")
        require(row["retrieval_ms"] >= 0 and row["chat_ms"] >= 0, "Invalid latency")
        groups[row["split"], row["config"]].append(row)
    require(sum(map(len, groups.values())) == 400, "Wrong number of measured pairs")
    selected = select_challenger(report["metrics"]["dev"])
    require(
        selected == selection["selected_challenger"] == report["selected_challenger"],
        "Selection mismatch",
    )
    require(
        selection["dev_metrics"] == report["metrics"]["dev"],
        "Selection metrics mismatch",
    )
    expected_configs = {"dev": {c["id"] for c in CONFIGS}, "test": {BASELINE, selected}}
    require(
        set(groups)
        == {(s, c) for s, configs in expected_configs.items() for c in configs},
        "Unexpected configurations",
    )
    for (split, config), rows in groups.items():
        require(
            len(rows) == len(questions[split])
            and {r["question_id"] for r in rows} == set(questions[split]),
            "Missing or duplicate questions",
        )
        require(summarize(rows) == report["metrics"][split][config], "Summary mismatch")
    print(
        "Verified 400 measured pairs, all per-question scores, frozen selection and summaries."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    verify(parser.parse_args().directory)
