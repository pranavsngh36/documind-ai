"""Load and verify the frozen synthetic corpus and annotation spans."""

import json
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Dataset:
    manifest: dict
    pages: dict[str, list[str]]
    documents: dict[str, bytes]
    questions: dict[str, list[dict]]

    def document_ids(self, split: str) -> list[str]:
        return [d["id"] for d in self.manifest["documents"] if d["split"] == split]


def digest(data: bytes) -> str:
    return sha256(data).hexdigest()


def load(root: Path = ROOT) -> Dataset:
    manifest = json.loads((root / "manifest.json").read_text())
    pages, documents, questions = {}, {}, {}
    seen_ids, seen_questions = set(), set()
    for doc in manifest["documents"]:
        name, split = doc["id"], doc["split"]
        if (
            name in documents
            or split not in ("dev", "test")
            or doc["file"] != f"corpus/{name}.txt"
        ):
            raise ValueError("Invalid document manifest")
        data = (root / doc["file"]).read_bytes()
        if digest(data) != doc["sha256"]:
            raise ValueError(f"Corpus hash mismatch: {name}")
        documents[name] = data
        pages[name] = data.decode("utf-8").split("\f")
        if len(pages[name]) != doc["pages"]:
            raise ValueError("Page count mismatch")
    if len(documents) != 10 or len({digest(data) for data in documents.values()}) != 10:
        raise ValueError("Expected ten distinct documents")
    for split, count in (("dev", 30), ("test", 20)):
        raw = (root / f"{split}.json").read_bytes()
        if digest(raw) != manifest[f"{split}_sha256"]:
            raise ValueError(f"Annotation hash mismatch: {split}")
        questions[split] = json.loads(raw)
        if len(questions[split]) != count:
            raise ValueError("Incorrect split size")
        allowed = {d["id"] for d in manifest["documents"] if d["split"] == split}
        if len(allowed) != count // 5:
            raise ValueError("Incorrect document split size")
        for item in questions[split]:
            if item["id"] in seen_ids or item["question"].casefold() in seen_questions:
                raise ValueError("Duplicate question")
            seen_ids.add(item["id"])
            seen_questions.add(item["question"].casefold())
            if not item["question"].strip() or item["answerable"] != bool(
                item["answer_keys"]
            ):
                raise ValueError("Invalid answerability")
            if item["answerable"] != bool(item["evidence"]):
                raise ValueError("Missing evidence or unexpected gold")
            if item["expected_answer"] != ("; ".join(item["answer_keys"]) or None):
                raise ValueError("Expected answer does not match answer keys")
            for key in item["answer_keys"]:
                if not key.strip() or not any(
                    key.casefold() in span["quote"].casefold()
                    for span in item["evidence"]
                ):
                    raise ValueError("Answer key does not appear in evidence")
            spans = set()
            for span in item["evidence"]:
                name, page = span["document"], span["page"]
                start, end = span["start_offset"], span["end_offset"]
                if name not in allowed or not 1 <= page <= len(pages[name]):
                    raise ValueError("Cross-split evidence or invalid page")
                if not 0 <= start < end <= len(pages[name][page - 1]):
                    raise ValueError("Invalid evidence offsets")
                if pages[name][page - 1][start:end] != span["quote"]:
                    raise ValueError("Annotation text mismatch")
                identity = (name, page, start, end)
                if identity in spans:
                    raise ValueError("Duplicate evidence span")
                spans.add(identity)
        if sum(q["answerable"] for q in questions[split]) != count * 4 // 5:
            raise ValueError("Incorrect answerability distribution")
    return Dataset(manifest, pages, documents, questions)
