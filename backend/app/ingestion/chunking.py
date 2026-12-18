"""Page-local sentence and embedding-boundary chunking, with exact source offsets."""

import math
import re
from collections.abc import Callable

from app.ingestion.extract import Chunk, IngestionError, Page, chunk_pages

Embed = Callable[[list[str]], list[list[float]]]


def cosine(left: list[float], right: list[float]) -> float:
    norm = math.sqrt(sum(x * x for x in left) * sum(x * x for x in right))
    return sum(a * b for a, b in zip(left, right, strict=True)) / norm if norm else 0.0


def sentence_units(text: str, size: int) -> tuple[list[re.Match[str]], list[tuple[int, int]]]:
    tokens = list(re.finditer(r"\w+|[^\w\s]", text))
    units = []
    start = 0
    for i, token in enumerate(tokens):
        end = i + 1
        separator = text[token.end() : tokens[end].start()] if end < len(tokens) else ""
        boundary = (
            "\n" in separator or ("\r" in separator) or (token.group() in ".!?" and bool(separator))
        )
        if boundary or end - start == size or end == len(tokens):
            units.append((start, end))
            start = end
    return tokens, units


def advanced_chunks(
    pages: list[Page],
    size: int,
    overlap: int,
    strategy: str,
    threshold: float = 0.35,
    embed: Embed | None = None,
) -> list[Chunk]:
    if strategy == "fixed":
        return chunk_pages(pages, size, overlap)
    if strategy not in ("sentence", "semantic") or not 0 <= overlap < size:
        raise ValueError("invalid chunk configuration")
    if strategy == "semantic" and embed is None:
        raise ValueError("semantic chunking requires an embedding provider")
    output: list[Chunk] = []
    total_units = 0
    for page in pages:
        tokens, units = sentence_units(page.text, size)
        if not units:
            continue

        def span(a: int, b: int) -> str:
            return page.text[tokens[a].start() : tokens[b - 1].end()]

        boundaries = set()
        if strategy == "semantic":
            total_units += len(units)
            if total_units > 5000:
                raise IngestionError("semantic_unit_limit")
            previous = None
            assert embed is not None
            for offset in range(0, len(units), 16):
                batch = [span(a, b) for a, b in units[offset : offset + 16]]
                if any(len(text) > 12000 for text in batch):
                    raise IngestionError("chunk_limit")
                vectors = embed(batch)
                for index, vector in enumerate(vectors, offset):
                    if previous is not None and cosine(previous, vector) < threshold:
                        boundaries.add(index)
                    previous = vector
        start, end = units[0]
        groups = []
        for i, (a, b) in enumerate(units[1:], 1):
            if b - start > size or (i in boundaries and end - start >= max(1, size // 4)):
                groups.append((start, end))
                start = a
            end = b
        groups.append((start, end))
        for a, b in groups:
            # Include only as much prior context as fits within the hard size limit.
            a = max(0, a - min(overlap, size - (b - a)))
            start_offset, end_offset = tokens[a].start(), tokens[b - 1].end()
            output.append(
                Chunk(
                    len(output),
                    page.number,
                    start_offset,
                    end_offset,
                    page.text[start_offset:end_offset],
                )
            )
    return output
