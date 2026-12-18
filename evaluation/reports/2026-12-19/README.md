# Recorded Phase 6 benchmark — 19 December 2026 (IST)

Measured in [GitHub Actions run 50392490280](https://github.com/pranavsngh36/documind-ai/actions/runs/50392490280), using source commit cfd6285b1e452c734e8f9db860c445b665301f31. The original [CI artifact](https://github.com/pranavsngh36/documind-ai/actions/runs/50392490280/artifacts/17269560759) is preserved here with lossless compression of raw results; the artifact itself is subject to GitHub retention.

- [Benchmark report](report.md)
- [Machine-readable results and metadata](report.json)
- [Frozen dev selection](selection.json)
- Raw 400 question/configuration pairs: raw.jsonl.gz.

To independently verify from the repository root:

```sh
(cd evaluation/reports/2026-12-19 && sha256sum -c SHA256SUMS)
tmp=$(mktemp -d)
cp evaluation/reports/2026-12-19/{report.json,selection.json} "$tmp/"
gzip -dc evaluation/reports/2026-12-19/raw.jsonl.gz > "$tmp/raw.jsonl"
python -m evaluation.verify_report "$tmp"
```

These are actual measurements of an original synthetic corpus using lexical hash embeddings and an extractive generator, not a general-purpose model accuracy estimate. Held-out improvement was limited to ranking: MRR@5 0.8333 → 0.875 (+0.0417 absolute), with Hit@5 and Recall@5 unchanged at 87.5%, answer-key match unchanged at 62.5%, and grounded-key match unchanged at 56.25%. Retrieval p50 increased from 19.93 to 31.33 ms. No configuration default was changed.
