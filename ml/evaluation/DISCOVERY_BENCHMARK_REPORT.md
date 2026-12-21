# NexteRaS Opportunity Discovery Benchmark Report

- **Generated (UTC):** 2026-12-21T06:32:21.678040+00:00
- **ONNX Embedding Model:** `1.0.0-nexteras-v1` (384-d MiniLM)

## 1. Preserved 24-Query Held-Out Baseline (`matching_curriculum_v2`, Synthetic)

| System | Precision@1 | Recall@1 | Recall@3 | MRR@10 | NDCG@10 | Latency (ms/q) |
|---|---:|---:|---:|---:|---:|---:|
| Lexical Baseline | 0.875 | 0.875 | 0.9583 | 0.9097 | 0.9221 | 3.182 |
| Updated ONNX MiniLM | 0.9583 | 0.9583 | 1.0 | 0.9792 | 0.9846 | 136.161 |

## 2. Expanded Multi-Scenario Benchmark (`matching_curriculum_v3_expanded`, 64 Queries, Synthetic)

| System | P@1 | P@3 | R@1 | R@3 | MRR@10 | NDCG@10 | Duplicate Rate | Freshness Acc | Eligibility Acc | Latency (ms/q) | Provider Failure Rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Basic Lexical Fallback | 0.75 | 0.3177 | 0.6771 | 0.7943 | 0.8115 | 0.8218 | 0.0156 | 0.9969 | 0.9531 | 0.784 | 0.0 |
| Updated Hybrid Semantic + Eligibility | 0.9375 | 0.4115 | 0.8112 | 0.9466 | 0.957 | 0.9575 | 0.0 | 1.0 | 1.0 | 56.703 | 0.0 |

- Failed / Low-Recall Top-3 Queries (`expanded_v3`): 6

## 3. Reproducible Reproduction Command

```bash
apps/api/.venv/Scripts/python.exe ml/scripts/run_discovery_benchmark.py --live-db
```

## 4. Real Deployed Supabase Catalog Separation (`is_synthetic: false`)

- **Status:** evaluated_live_catalog
- **Precision@K / Recall@K / MRR / NDCG:** `unavailable (real production catalog has no manual relevance labels)`
- **Active Real Opportunities:** 283 / 310
- **Ready Embeddings:** 133 (`{"1.0.0-pretrained": 223, "1.0.0-nexteras-v1": 87}`)
- **Mean Live pgvector Latency:** 702.72 ms
- **Mean Top-1 Cosine Similarity:** 0.5474