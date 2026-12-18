import json
import shutil

import pytest

from evaluation.benchmark import BASELINE, CONFIGS, RULE, select_challenger
from evaluation.dataset import ROOT, load
from evaluation.metrics import key_matches, percentile, score, summarize

PAGES = {"a": ["📘 Gold is 12 days. Other."], "b": ["Different."]}
GOLD = {
    "document": "a",
    "page": 1,
    "start_offset": 2,
    "end_offset": 18,
    "quote": "Gold is 12 days.",
}
QUESTION = {"answerable": True, "answer_keys": ["12 days"], "evidence": [GOLD]}
HIT = {**GOLD, "text": GOLD["quote"]}
MISS = {
    "document": "b",
    "page": 1,
    "start_offset": 0,
    "end_offset": 10,
    "text": "Different.",
}
ANSWER = {"abstained": False, "answer": "Gold is 12 days.", "citations": [GOLD]}


def test_frozen_dataset():
    dataset = load()
    assert len(dataset.questions["dev"]) == 30
    assert len(dataset.questions["test"]) == 20
    assert not set(dataset.document_ids("dev")) & set(dataset.document_ids("test"))
    assert (
        sum(len(q["evidence"]) for qs in dataset.questions.values() for q in qs) == 50
    )


@pytest.mark.parametrize("file", ["corpus/aurora.txt", "test.json"])
def test_hash_mismatch(tmp_path, file):
    shutil.copytree(
        ROOT, tmp_path / "dataset", ignore=shutil.ignore_patterns("__pycache__")
    )
    path = tmp_path / "dataset" / file
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="hash mismatch"):
        load(tmp_path / "dataset")


def test_cross_split_annotation_even_with_valid_hash(tmp_path):
    from evaluation.dataset import digest

    root = tmp_path / "dataset"
    shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns("__pycache__"))
    dev = json.loads((root / "dev.json").read_text())
    dev[0]["evidence"][0]["document"] = "gale"
    raw = json.dumps(dev).encode()
    (root / "dev.json").write_bytes(raw)
    manifest = json.loads((root / "manifest.json").read_text())
    manifest["dev_sha256"] = digest(raw)
    (root / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="Cross-split"):
        load(root)


def test_rank_and_duplicate_recall():
    m = score(QUESTION, [MISS, HIT, HIT], ANSWER, PAGES)
    assert m["hit_at_k"] == 1
    assert m["reciprocal_rank"] == 0.5
    assert m["recall_at_k"] == 1
    assert m["precision_at_k"] == 0.4
    assert m["grounded_key_match"] == 1
    assert m["valid_citations"] == 1


def test_multisource_partial():
    other = {**MISS, "quote": MISS["text"]}
    m = score({**QUESTION, "evidence": [GOLD, other]}, [HIT], ANSWER, PAGES)
    assert m["recall_at_k"] == 0.5
    assert m["citation_gold_recall"] == 0.5
    assert m["all_evidence_retrieved"] == 0
    assert m["grounded_key_match"] == 0


def test_false_abstention_and_empty():
    m = score(
        QUESTION,
        [],
        {"abstained": True, "answer": "No evidence", "citations": []},
        PAGES,
    )
    assert m["reciprocal_rank"] == m["recall_at_k"] == m["grounded_key_match"] == 0
    assert m["abstained"]


def test_negative_abstention_and_false_positive():
    negative = {"answerable": False, "answer_keys": [], "evidence": []}
    m = score(negative, [HIT], ANSWER, PAGES)
    assert m["hit_at_k"] is None and m["grounded_key_match"] == 0
    assert m["gold_citations"] == 0
    absent = score(
        negative,
        [],
        {"answer": "No evidence", "abstained": True, "citations": []},
        PAGES,
    )
    assert absent["grounded_key_match"] == 1
    summary = summarize(
        [
            {**m, "retrieval_ms": 2, "chat_ms": 3},
            {**absent, "retrieval_ms": 4, "chat_ms": 5},
        ]
    )
    assert summary["negative_abstention"] == 0.5
    assert summary["hit_at_5"] is None
    assert summary["citation_gold_precision"] == 0
    assert summary["citation_provenance"] == 1
    assert summary["retrieval_p50_ms"] == 3
    assert summary["chat_p95_ms"] == 5


def test_span_corruption_and_token_boundary():
    with pytest.raises(ValueError, match="span mismatch"):
        score(QUESTION, [{**HIT, "start_offset": 1}], ANSWER, PAGES)
    m = score(
        QUESTION, [HIT], {**ANSWER, "citations": [{**GOLD, "quote": "wrong"}]}, PAGES
    )
    assert m["valid_citations"] == m["grounded_key_match"] == 0
    assert not key_matches("12 days", "112 days")
    assert key_matches("12 days", "12 days.")


def test_percentile():
    assert percentile([5, 1, 2, 3, 4], 0.95) == 5
    with pytest.raises(ValueError):
        percentile([], 0.95)


def test_selection_ties_and_baseline_exclusion():
    dev = {c["id"]: dict.fromkeys(RULE, 0.4) for c in CONFIGS}
    dev[BASELINE]["mrr_at_5"] = 1
    expected = min(k for k in dev if k != BASELINE)
    assert select_challenger(dev) == expected
    pick = next(k for k in dev if k not in (BASELINE, expected))
    dev[pick]["mrr_at_5"] = 0.5
    assert select_challenger(dev) == pick
    del dev[pick]
    with pytest.raises(RuntimeError):
        select_challenger(dev)
