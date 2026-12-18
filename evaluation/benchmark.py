"""Run frozen evaluation using the real loopback Docker API, never production data."""

import argparse
import json
import platform
import subprocess
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from urllib.request import Request, urlopen
from uuid import uuid4

from evaluation.dataset import ROOT, digest, load
from evaluation.metrics import score, summarize

BASE = "http://127.0.0.1:8000/api/v1"
CONFIGS = [
    {
        "id": f"{strategy}-{mode}-{reranker}",
        "chunk_strategy": strategy,
        "retrieval_mode": mode,
        "reranker": reranker,
    }
    for strategy in ("fixed", "sentence", "semantic")
    for mode, reranker in (
        ("vector", "none"),
        ("keyword", "none"),
        ("hybrid", "none"),
        ("hybrid", "lexical"),
    )
]
BASELINE = CONFIGS[0]["id"]
QUERY = {"top_k": 5, "candidate_pool": 30, "rrf_k": 60}
INDEX = {
    "chunk_size": 96,
    "chunk_overlap": 16,
    "semantic_threshold": 0.35,
    "embedding_model": "hash-words-v1",
}
RULE = ["mrr_at_5", "recall_at_5", "grounded_key_match", "negative_abstention"]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def request(path, method="GET", data=None, headers=None, status=200):
    with urlopen(
        Request(BASE + path, data=data, headers=headers or {}, method=method),
        timeout=30,
    ) as response:
        require(
            response.status == status,
            f"Unexpected status for {path}: {response.status}",
        )
        body = response.read()
        return json.loads(body) if body else None


def upload(name, data, strategy):
    boundary = uuid4().hex
    body = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; '
        f'filename="{name}.txt"\r\nContent-Type: text/plain\r\n\r\n'
    ).encode()
    body += data + f"\r\n--{boundary}--\r\n".encode()
    return request(
        "/documents?chunk_strategy=" + strategy,
        "POST",
        body,
        {"Content-Type": f"multipart/form-data; boundary={boundary}"},
        202,
    )["document"]["id"]


@contextmanager
def indexed(dataset, split, strategy):
    require(request("/documents?limit=1") == [], "Use an empty disposable database")
    ids, metadata = {}, {}
    try:
        for name in dataset.document_ids(split):
            ids[name] = upload(name, dataset.documents[name], strategy)
        for name, doc_id in ids.items():
            deadline = time.monotonic() + 90
            while True:
                doc = request(f"/documents/{doc_id}")
                if doc["status"] == "ready":
                    break
                require(
                    doc["status"] != "failed" and time.monotonic() < deadline,
                    f"Ingestion failed/timed out: {doc}",
                )
                time.sleep(0.25)
            require(
                all(doc[k] == v for k, v in INDEX.items()),
                f"Index setting mismatch: {doc}",
            )
            require(
                doc["chunk_strategy"] == strategy
                and doc["page_count"] == len(dataset.pages[name]),
                "Document strategy/page count mismatch",
            )
            for page, expected in enumerate(dataset.pages[name], 1):
                actual = request(f"/documents/{doc_id}/pages/{page}")
                require(
                    actual["text"] == expected,
                    "Extracted page differs from frozen corpus",
                )
            metadata[name] = doc
        yield ids, metadata
    finally:
        errors = []
        for doc_id in ids.values():
            try:
                request(f"/documents/{doc_id}", "DELETE", status=204)
            except (OSError, RuntimeError, ValueError) as exc:
                errors.append(str(exc))
        require(not errors, f"Cleanup failed: {errors}")


def timed_post(path, body):
    start = time.perf_counter_ns()
    result = request(
        path, "POST", json.dumps(body).encode(), {"Content-Type": "application/json"}
    )
    return result, (time.perf_counter_ns() - start) / 1e6


def select_challenger(dev):
    require(set(dev) == {c["id"] for c in CONFIGS}, "Incomplete dev comparison")
    # Descending quality metrics, ascending stable ID. No latency-dependent selection.
    return min(
        (key for key in dev if key != BASELINE),
        key=lambda key: (*(-dev[key][metric] for metric in RULE), key),
    )


def evaluate(dataset, split, config, ids):
    rows = []
    lookup = {value: key for key, value in ids.items()}
    options = {k: config[k] for k in ("retrieval_mode", "reranker")}
    for question in dataset.questions[split]:
        body = {
            **QUERY,
            **options,
            "question": question["question"],
            "document_ids": list(ids.values()),
        }
        retrieval, retrieval_ms = timed_post("/retrieval/search", body)
        answer, chat_ms = timed_post("/chat", body)
        for result in (retrieval, answer):
            expected = {
                **options,
                "candidate_pool": QUERY["candidate_pool"],
                "rrf_k": QUERY["rrf_k"],
                "embedding_model": INDEX["embedding_model"],
            }
            require(
                all(result[k] == v for k, v in expected.items()),
                "Query configuration mismatch",
            )
        require(answer["answer_provider"] == "extractive", "Unexpected answer provider")
        evidence = retrieval["evidence"]
        require(len(evidence) <= QUERY["top_k"], "Too many retrieved chunks")
        require(
            len({(e["document_id"], e["ordinal"]) for e in evidence}) == len(evidence),
            "Duplicate retrieval evidence",
        )
        for item in evidence + answer["citations"]:
            require(item["document_id"] in lookup, "Out-of-scope evidence")
            item["document"] = lookup[item["document_id"]]
        require(
            not answer["abstained"] or not (answer["citations"] or answer["claims"]),
            "Abstention returned claims/citations",
        )
        citations = {c["number"]: c for c in answer["citations"]}
        require(len(citations) == len(answer["citations"]), "Duplicate citation number")
        require(
            all(
                claim["citation_numbers"]
                and all(
                    n in citations and claim["text"] == citations[n]["quote"]
                    for n in claim["citation_numbers"]
                )
                for claim in answer["claims"]
            ),
            "Invalid claim citation reference",
        )
        require(
            {n for claim in answer["claims"] for n in claim["citation_numbers"]}
            == set(citations),
            "Unreferenced citation",
        )
        metrics = score(question, evidence, answer, dataset.pages, QUERY["top_k"])
        require(
            metrics["valid_citations"] == metrics["citation_count"],
            "Invalid citation provenance",
        )
        rows.append(
            {
                "split": split,
                "config": config["id"],
                "question_id": question["id"],
                "retrieval_ms": retrieval_ms,
                "chat_ms": chat_ms,
                "retrieval": retrieval,
                "answer": answer,
                **metrics,
            }
        )
    return rows


def write_json(path, value):
    path.write_text(
        json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )


def markdown(report):
    lines = [
        "# DocuMind AI synthetic RAG benchmark",
        "",
        f"Source commit: `{report['commit']}`; dataset: `{report['dataset_sha256']}`.",
        f"Run: {report['started_utc']} to {report['finished_utc']}.",
        "",
        "Fixed tuning-only selection: " + report["selected_challenger"] + ".",
        "Hash embeddings, extractive answers; synthetic data, not a real-world accuracy claim.",
        "",
    ]
    fields = [
        ("Hit@5", "hit_at_5"),
        ("Recall@5", "recall_at_5"),
        ("Precision@5", "precision_at_5"),
        ("MRR@5", "mrr_at_5"),
        ("All gold", "all_evidence_retrieved"),
        ("Answer keys", "answer_key_match"),
        ("Grounded keys", "grounded_key_match"),
        ("Citation gold P", "citation_gold_precision"),
        ("Citation gold R", "citation_gold_recall"),
        ("Quote validity", "citation_provenance"),
        ("Negative abstention", "negative_abstention"),
        ("False abstention", "positive_false_abstention"),
    ]
    for split in ("dev", "test"):
        lines.extend(
            [
                f"## {split}",
                "",
                "| Config | n | " + " | ".join(k for k, _ in fields) + " |",
                "|---|---:" + "|---:" * len(fields) + "|",
            ]
        )
        for config, m in report["metrics"][split].items():
            values = ["N/A" if m[k] is None else f"{m[k]:.3f}" for _, k in fields]
            lines.append(
                f"| {config} | {m['questions']} | " + " | ".join(values) + " |"
            )
        lines.extend(
            [
                "",
                "| Config | Retrieval p50 ms | Retrieval p95 ms | Chat p50 ms | Chat p95 ms |",
                "|---|---:|---:|---:|---:|",
            ]
        )
        for config, m in report["metrics"][split].items():
            values = [
                m[f"{api}_{p}_ms"]
                for api in ("retrieval", "chat")
                for p in ("p50", "p95")
            ]
            lines.append(
                f"| {config} | " + " | ".join(f"{v:.2f}" for v in values) + " |"
            )
        lines.append("")
    lines += [
        (
            "Interpretation: values are fractions, not percentages. Quote validity is exact source "
            "provenance, not semantic relevance. Latencies include local HTTP and are hardware-dependent."
        ),
        "No paid provider calls; no cost estimate or statistical significance claim.",
        "",
    ]
    return "\n".join(lines)


def verify_stack():
    # Check runtime settings before uploading or invoking any model.
    code = """from app.core.config import Settings
s = Settings()
assert (s.embedding_provider, s.answer_provider, s.chunk_size, s.chunk_overlap,
        s.semantic_threshold, s.retrieval_min_similarity) == ('hash', 'extractive', 96, 16, .35, .15)
assert not s.openai_api_key or not s.openai_api_key.get_secret_value()
"""
    for service in ("backend", "worker"):
        subprocess.run(
            [
                "docker",
                "compose",
                "-p",
                "documind-evaluation",
                "exec",
                "-T",
                service,
                "python",
                "-c",
                code,
            ],
            check=True,
        )


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    dataset = load()
    report = {
        "commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip(),
        "started_utc": datetime.now(UTC).isoformat(),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "dataset_sha256": digest((ROOT / "manifest.json").read_bytes()),
        "index": INDEX,
        "query": QUERY,
        "retrieval_min_similarity": 0.15,
        "configs": CONFIGS,
        "rule": RULE,
        "baseline": BASELINE,
        "metrics": {},
        "ingestion": {},
    }
    rows = []
    for split in ("dev", "test"):
        configs = (
            CONFIGS
            if split == "dev"
            else [
                c
                for c in CONFIGS
                if c["id"] in (BASELINE, report["selected_challenger"])
            ]
        )
        report["metrics"][split], report["ingestion"][split] = {}, {}
        for strategy in dict.fromkeys(c["chunk_strategy"] for c in configs):
            with indexed(dataset, split, strategy) as (ids, metadata):
                report["ingestion"][split][strategy] = metadata
                for config in (c for c in configs if c["chunk_strategy"] == strategy):
                    subset = evaluate(dataset, split, config, ids)
                    rows.extend(subset)
                    report["metrics"][split][config["id"]] = summarize(subset)
                    print(
                        split,
                        config["id"],
                        len(subset),
                        "questions complete",
                        flush=True,
                    )
        if split == "dev":
            report["selected_challenger"] = select_challenger(report["metrics"]["dev"])
            write_json(
                output / "selection.json",
                {
                    "rule": RULE,
                    "baseline": BASELINE,
                    "selected_challenger": report["selected_challenger"],
                    "dev_metrics": report["metrics"]["dev"],
                },
            )
    require(len(rows) == 400, "Incorrect total run size")
    require(
        request("/documents?limit=1") == [],
        "Benchmark database not empty after cleanup",
    )
    report["finished_utc"] = datetime.now(UTC).isoformat()
    write_json(output / "report.json", report)
    (output / "raw.jsonl").write_text(
        "".join(json.dumps(row, allow_nan=False) + "\n" for row in rows)
    )
    (output / "report.md").write_text(markdown(report), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-disposable", action="store_true", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    verify_stack()
    run(args.output)


if __name__ == "__main__":
    main()
