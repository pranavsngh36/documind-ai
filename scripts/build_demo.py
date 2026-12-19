"""Build a portable, read-only demo from the immutable Phase 6 measurements."""

import argparse
import gzip
import json
import shutil
import tempfile
from pathlib import Path

from evaluation.dataset import digest, load
from evaluation.verify_report import verify

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "evaluation/reports/2026-12-19"
FILES = ("index.html", "styles.css", "app.js", ".nojekyll")


def build(output: Path) -> None:
    # Refuse to publish changed data or accidentally use a fresh run.
    for line in (REPORT / "SHA256SUMS").read_text().splitlines():
        expected, filename = line.split()
        if digest((REPORT / filename).read_bytes()) != expected:
            raise ValueError(f"Historical artifact checksum mismatch: {filename}")
    raw = gzip.decompress((REPORT / "raw.jsonl.gz").read_bytes())
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory)
        (path / "raw.jsonl").write_bytes(raw)
        for name in ("report.json", "selection.json"):
            shutil.copyfile(REPORT / name, path / name)
        verify(path)

    dataset = load()
    report = json.loads((REPORT / "report.json").read_text())
    configs = [report["baseline"], report["selected_challenger"]]
    results = {}
    for line in raw.decode().splitlines():
        row = json.loads(line)
        if row["split"] != "test":
            continue
        # Publish only explicitly selected synthetic fields; no runtime IDs, logs or credentials.
        spans = [
            {
                key: passage[key]
                for key in (
                    "document",
                    "page",
                    "start_offset",
                    "end_offset",
                    "text",
                    "similarity",
                    "keyword_score",
                    "rrf_score",
                    "rerank_score",
                )
            }
            for passage in row["retrieval"]["evidence"]
        ]
        citations = [
            {
                key: cite[key]
                for key in (
                    "number",
                    "document",
                    "page",
                    "start_offset",
                    "end_offset",
                    "quote",
                )
            }
            for cite in row["answer"]["citations"]
        ]
        results.setdefault(row["question_id"], {})[row["config"]] = {
            "answer": row["answer"]["answer"],
            "abstained": row["answer"]["abstained"],
            "reason": row["answer"]["reason"],
            "claims": row["answer"]["claims"],
            "citations": citations,
            "retrieved": spans,
            "retrieval_ms": row["retrieval_ms"],
            "chat_ms": row["chat_ms"],
            "hit": row["hit_at_k"],
            "grounded": row["grounded_key_match"],
        }
    if set(results) != {q["id"] for q in dataset.questions["test"]} or any(
        set(value) != set(configs) for value in results.values()
    ):
        raise ValueError("Incomplete held-out replay")
    payload = {
        "commit": report["commit"],
        "dataset_sha256": report["dataset_sha256"],
        "started_utc": report["started_utc"],
        "configs": configs,
        "questions": dataset.questions["test"],
        "pages": {name: dataset.pages[name] for name in dataset.document_ids("test")},
        "metrics": {name: report["metrics"]["test"][name] for name in configs},
        "dev_count": len(dataset.questions["dev"]),
        "dev_configurations": len(report["metrics"]["dev"]),
        "results": results,
    }
    output.mkdir(parents=True, exist_ok=True)
    if set(p.name for p in output.iterdir()) - {*FILES, "data.json"}:
        raise ValueError("Output directory contains unrelated files")
    for name in FILES:
        shutil.copyfile(ROOT / "demo" / name, output / name)
    (output / "data.json").write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    )
    print(
        f"Demo built: {len(results)} held-out questions, "
        f"{sum(len(v) for v in results.values())} verified recordings"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    build(parser.parse_args().output)
