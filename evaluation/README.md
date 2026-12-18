# Phase 6 — reproducible evaluation

## Dataset and protocol

Original fictional research/operations documents, authored for this project (no external documents, human annotation review or confidential data). Ten two-page TXT documents, with form-feed page separators, frozen by SHA-256 in `manifest.json`. Each item has a question, answerability, expected answer, answer keys and exact document/page/Unicode-code-point spans. Negative items have null answers and no gold evidence.

| Split | Documents | Questions | Answerable | Unanswerable | Gold spans |
|---|---:|---:|---:|---:|---:|
| Dev (tuning) | 6 | 30 | 24 | 6 | 30 |
| Test (held-out) | 4 | 20 | 16 | 4 | 20 |

All documents in a split are searched together, with no cross-split indexing. The manifest validator checks file digests, unique questions/documents, disjoint evidence, answer keys and exact source spans. Dev compares 3 chunkers (fixed, sentence, embedding-boundary) × 4 retrieval settings (vector, keyword, hybrid RRF, hybrid RRF + lexical reranker). Fixed/vector/no reranker is the baseline. All arms use 96 word/punctuation units, overlap 16, embedding-boundary threshold 0.35, top-k 5, configured candidate pool 30, RRF k=60, vector minimum similarity 0.15. Baseline retains its top-k candidate limit. The smaller chunk size is a predeclared experimental setting, not a change to application defaults (500/100).

The best *non-baseline* dev challenger is selected by descending MRR@5, Recall@5, grounded key match, negative abstention, then lexicographically ascending configuration ID. Selection is written before test indexing. Only the locked challenger and baseline run on test; no further tuning. 360 dev + 40 test question/config pairs; each measures both retrieval and chat separately. All configurations are serial, same question order; no independent repetitions or randomized execution order.

## Run

Use Docker Compose v2, Python 3.12 and a **fresh, dedicated local environment**. Stop any other services on port 8000 first. Do not use a personal or production database. The named project creates a separate volume; the harness refuses a nonempty document store and deletes only documents it created. The output directory must not already exist.

```sh
export EMBEDDING_PROVIDER=hash ANSWER_PROVIDER=extractive OPENAI_API_KEY=
export CHUNK_SIZE=96 CHUNK_OVERLAP=16 SEMANTIC_THRESHOLD=0.35 RETRIEVAL_MIN_SIMILARITY=0.15
docker compose -p documind-evaluation up --build --wait --wait-timeout 180 db redis migrate worker backend
python -m evaluation.benchmark --confirm-disposable --output phase6-artifacts
docker compose -p documind-evaluation down
```

The harness checks the actual worker/backend settings before upload. No network model calls or token cost; no cost estimate. Only remove the dedicated evaluation volume with `docker compose -p documind-evaluation down -v` if you intend to discard it. CI runs in a fresh ephemeral environment and uploads its artifacts. To run unit tests from the repository root: `python -m pytest -q evaluation/tests` (install backend dev requirements first).

## Metrics

- Hit@5: answerable questions with at least one relevant chunk; MRR@5: reciprocal rank of first relevant chunk (zero for misses).
- Recall@5: average fraction of unique annotated gold spans fully contained within returned chunks; Precision@5: relevant returned chunks divided by five, counting missing slots as irrelevant. All gold retrieved: fraction with every gold span retrieved. A hit requires exact document, page and full gold-span containment, not a matching chunk ID.
- Answer key match: all expected normalized token sequences present, without abstention. Grounded key match additionally requires every gold span cited and every citation gold-relevant. These are strict automated proxies, not semantic entailment or human judgments.
- Citation gold precision: number of citations covering a gold span divided by all citations (including inappropriate citations on negative items). Gold recall: mean fraction of gold spans fully cited on answerable items. Quote provenance: fraction of citations whose text exactly matches the extracted source interval; the harness rejects invalid spans/claim references. No-citation ratios are null.
- Negative abstention: fraction of unanswerable items abstained; false abstention: fraction of answerable items abstained.
- Latency: wall-clock milliseconds for separate local retrieval and chat HTTP requests, including network/serialization; chat includes retrieval and generation. p50 is median; p95 is nearest rank. Excludes indexing. Measurements are machine-dependent.

## Artifacts and limitations

`selection.json` records the tuning decision; `report.json` includes source commit, corpus manifest digest, index settings, ingestion metadata, metrics and time; `report.md` summarizes results; `raw.jsonl` contains every scored response, timings and IDs. Every run is a new experiment. UUID tie-breaking and hardware can change timings or tied ranks. The synthetic templated corpus is small, public, not independently reviewed, and not representative of arbitrary documents or PDFs. The hash embedding model and reranker are lexical; PostgreSQL English full-text search is not BM25. Embedding-boundary chunking with hash vectors is not true language-model semantics. No claims about live OpenAI models, general accuracy, statistical significance or production latency.

## Recorded run

The [19 December 2026 report](reports/2026-12-19/README.md) includes actual measured results, compressed raw responses, machine-readable reports, the frozen selection and checksums. Recompute its results using the instructions there.
