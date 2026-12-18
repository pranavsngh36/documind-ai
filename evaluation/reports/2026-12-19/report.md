# DocuMind AI synthetic RAG benchmark

Source commit: `cfd6285b1e452c734e8f9db860c445b665301f31`; dataset: `d8a32b061dff608a838d1c710f9c287fa2ac9e2c664dba96572a35a165adceb9`.
Run: 2026-12-18T21:31:33.257734+00:00 to 2026-12-18T21:31:56.656906+00:00.

Fixed tuning-only selection: sentence-hybrid-lexical.
Hash embeddings, extractive answers; synthetic data, not a real-world accuracy claim.

## dev

| Config | n | Hit@5 | Recall@5 | Precision@5 | MRR@5 | All gold | Answer keys | Grounded keys | Citation gold P | Citation gold R | Quote validity | Negative abstention | False abstention |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| fixed-vector-none | 30 | 0.958 | 0.958 | 0.250 | 0.847 | 0.958 | 0.667 | 0.583 | 0.917 | 0.667 | 1.000 | 1.000 | 0.333 |
| fixed-keyword-none | 30 | 0.375 | 0.354 | 0.075 | 0.375 | 0.333 | 0.333 | 0.292 | 0.900 | 0.354 | 1.000 | 1.000 | 0.625 |
| fixed-hybrid-none | 30 | 0.958 | 0.958 | 0.250 | 0.889 | 0.958 | 0.667 | 0.583 | 0.917 | 0.667 | 1.000 | 1.000 | 0.333 |
| fixed-hybrid-lexical | 30 | 0.958 | 0.958 | 0.250 | 0.917 | 0.958 | 0.667 | 0.583 | 0.917 | 0.667 | 1.000 | 1.000 | 0.333 |
| sentence-vector-none | 30 | 0.958 | 0.958 | 0.258 | 0.875 | 0.958 | 0.667 | 0.625 | 0.957 | 0.667 | 1.000 | 1.000 | 0.333 |
| sentence-keyword-none | 30 | 0.375 | 0.354 | 0.075 | 0.375 | 0.333 | 0.333 | 0.292 | 0.900 | 0.354 | 1.000 | 1.000 | 0.625 |
| sentence-hybrid-none | 30 | 0.958 | 0.958 | 0.258 | 0.938 | 0.958 | 0.667 | 0.625 | 0.957 | 0.667 | 1.000 | 1.000 | 0.333 |
| sentence-hybrid-lexical | 30 | 0.958 | 0.958 | 0.258 | 0.958 | 0.958 | 0.667 | 0.625 | 0.957 | 0.667 | 1.000 | 1.000 | 0.333 |
| semantic-vector-none | 30 | 0.917 | 0.917 | 0.275 | 0.875 | 0.917 | 0.667 | 0.625 | 0.957 | 0.667 | 1.000 | 1.000 | 0.333 |
| semantic-keyword-none | 30 | 0.333 | 0.333 | 0.083 | 0.333 | 0.333 | 0.333 | 0.292 | 0.889 | 0.333 | 1.000 | 1.000 | 0.667 |
| semantic-hybrid-none | 30 | 0.917 | 0.917 | 0.275 | 0.917 | 0.917 | 0.667 | 0.625 | 0.957 | 0.667 | 1.000 | 1.000 | 0.333 |
| semantic-hybrid-lexical | 30 | 0.917 | 0.917 | 0.275 | 0.896 | 0.917 | 0.667 | 0.625 | 0.957 | 0.667 | 1.000 | 1.000 | 0.333 |

| Config | Retrieval p50 ms | Retrieval p95 ms | Chat p50 ms | Chat p95 ms |
|---|---:|---:|---:|---:|
| fixed-vector-none | 20.40 | 26.02 | 20.66 | 25.10 |
| fixed-keyword-none | 20.89 | 21.64 | 20.95 | 22.48 |
| fixed-hybrid-none | 30.86 | 32.69 | 31.26 | 32.50 |
| fixed-hybrid-lexical | 31.59 | 34.25 | 31.76 | 39.79 |
| sentence-vector-none | 20.23 | 26.27 | 20.52 | 25.26 |
| sentence-keyword-none | 21.42 | 26.86 | 21.35 | 28.08 |
| sentence-hybrid-none | 31.09 | 32.99 | 31.62 | 40.50 |
| sentence-hybrid-lexical | 31.80 | 32.87 | 31.93 | 33.33 |
| semantic-vector-none | 20.08 | 20.68 | 20.34 | 20.93 |
| semantic-keyword-none | 21.05 | 23.44 | 20.96 | 26.45 |
| semantic-hybrid-none | 31.71 | 33.61 | 31.91 | 38.38 |
| semantic-hybrid-lexical | 32.64 | 40.02 | 32.43 | 38.88 |

## test

| Config | n | Hit@5 | Recall@5 | Precision@5 | MRR@5 | All gold | Answer keys | Grounded keys | Citation gold P | Citation gold R | Quote validity | Negative abstention | False abstention |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| fixed-vector-none | 20 | 0.875 | 0.875 | 0.225 | 0.833 | 0.875 | 0.625 | 0.562 | 0.933 | 0.625 | 1.000 | 1.000 | 0.375 |
| sentence-hybrid-lexical | 20 | 0.875 | 0.875 | 0.225 | 0.875 | 0.875 | 0.625 | 0.562 | 0.933 | 0.625 | 1.000 | 1.000 | 0.375 |

| Config | Retrieval p50 ms | Retrieval p95 ms | Chat p50 ms | Chat p95 ms |
|---|---:|---:|---:|---:|
| fixed-vector-none | 19.93 | 23.23 | 20.71 | 25.67 |
| sentence-hybrid-lexical | 31.33 | 33.57 | 31.25 | 33.03 |

Interpretation: values are fractions, not percentages. Quote validity is exact source provenance, not semantic relevance. Latencies include local HTTP and are hardware-dependent.
No paid provider calls; no cost estimate or statistical significance claim.
