# Evaluation Report — AWS EC2 Real ONNX Benchmark (A3)

## Status: `AWS_EC2_REAL_ONNX_SEMANTIC_EVALUATION` (Completed on AWS EC2 `t3.micro`)

All offline semantic caching evaluations were executed directly on AWS EC2 (`eu-north-1`, Ubuntu 24.04, Docker + quantized ONNX Runtime `all-MiniLM-L6-v2`) reading the Quora Question Pairs dataset directly from Amazon S3 (`s3://semantic-cache-api-data-023266517175-eu-north-1/raw/questions.csv`) via the least-privilege EC2 IAM Instance Profile (`EC2AppRole`).

- **Source Artifact:** [docs/charts/aws_onnx_benchmark_report.json](charts/aws_onnx_benchmark_report.json)
- **Runner Script:** [evaluation/run_aws_s3_eval.py](../evaluation/run_aws_s3_eval.py)
- **Chart Generator:** [evaluation/generate_charts.py](../evaluation/generate_charts.py)

---

## 1. Leakage-Free Experimental Setup

- **Dataset:** Kaggle Quora Question Pairs (`raw/questions.csv`, 60.7 MB total; bounded stream of `2,000` valid pairs for 1 GiB `t3.micro` RAM budget).
- **Split Method:** Connected-component graph split (`val_ratio=0.4`, `test_ratio=0.6`, `seed=42`) ensuring **zero direct question overlap (`0`)** and **zero transitive component overlap (`0`)** between validation and test sets (`1,978` connected components, `3,977` unique normalized questions).
- **Untouched Test Sample:** `240` test pairs (`96` positive duplicates, `144` non-duplicates; positive ratio `40.0%`).
- **Threshold Tuning (Validation Only):** Grid search over `[0.65, 0.95]` selected `tuned_threshold_on_val = 0.71` (`val_best_f1 = 0.6917`).
- **Embedding Model:** `sentence-transformers/all-MiniLM-L6-v2` quantized ONNX (`onnx/model_quint8_avx2.onnx`, 384-dim, CPU-only, ~138 MiB container RSS).

---

## 2. Offline Accuracy Comparison vs. Baselines (Untouched Test Split, $n = 240$)

| Strategy | Cache Hits | Hit Rate | False Hits (FP) | False-Hit Rate (95% CI) | Precision (95% CI) | Recall | F1 Score | LLM Call Reduction |
|---|---:|---:|---:|---|---|---|---|---:|
| **1. No Cache Baseline** | 0 | 0.00% | 0 | — | — | 0.0000 | — | 0.00% |
| **2. Exact Match (SHA-256)** | 0 | 0.00% | 0 | — | — | 0.0000 | — | 0.00% |
| **3. Cosine Only (0.80 Baseline)** | 96 | 40.00% | 32 | `33.33%` (`24.71–43.24%`) | `0.6667` (`0.5676–0.7529`) | `0.6667` | `0.6667` | 40.00% |
| **4. Improved (+Safety Guards, 0.71)** | 75 | 31.25% | **24** | **`32.00%`** (`22.54–43.21%`) | **`0.6800`** (`0.5679–0.7746`) | `0.5312` | `0.5965` | 31.25% |

- **Embedding Latency (CPU ONNX on `t3.micro`):** `9.23 ms` / query (`batch_avg_embedding_per_query_ms`).
- **Safety Guard Overhead:** `0.0426 ms` mean (`0.0663 ms` p95) across `143` invocations (`68` candidate matches blocked on test).

### Honest Interpretation: Precision vs. Recall Trade-Off
1. **Why Exact Match gets 0% on Quora Paraphrases:** Every Quora test pair consists of two distinct phrasings of a question; exact SHA-256 hashing cannot match paraphrases (though it provides ~28× speedup on identical repeat traffic in production).
2. **Safety Guards Reduce Absolute False Hits by 25% (`32 → 24` FP) and Improve Precision (`0.6667 → 0.6800`):** Deterministic guards (negation, numbers, currencies, geographic/proper-noun entities, wh-intent, time-sensitive bypass) successfully catch high-risk semantic collisions (e.g., `"NOT"` reversals or country/number swaps) in `< 0.05 ms` with zero extra LLM calls.
3. **Conservative Recall & F1 Trade-Off:** Because the safety guards block `68` high-similarity candidates (including some true duplicates that use slightly different proper nouns or wh-words), Recall drops from `0.6667` to `0.5312` and F1 drops from `0.6667` to `0.5965`. Furthermore, on $n = 240$ pairs, the 95% Wilson confidence intervals for False-Hit Rate overlap (`[22.54%, 43.21%]` vs `[24.71%, 43.24%]`).
4. **Why This Trade-Off Is Desirable in Production LLM Serving:** Returning a *wrong* cached answer (false positive) degrades user trust far more severely than paying for a fallback Cloud LLM call (false negative). Production deployments therefore default to `CACHE_SIMILARITY_THRESHOLD=0.86` with safety guards enabled to prioritize answer correctness over maximum hit rate.

---

## 3. Live AWS End-to-End Latency Comparison (CloudFront + ALB + EC2 + Groq)

Measured live against the deployed AWS endpoint (`https://d2i5hsg3wa32dn.cloudfront.net/query`) using Groq `qwen/qwen3.8-27b`:

| Request Path | Mean E2E Latency | Speedup vs. Cloud LLM | Similarity Score | Tokens Saved |
|---|---:|---:|---:|---|
| **Cloud LLM (Groq `qwen/qwen3.8-27b`)** | `3,873.73 ms` | 1.0× (Baseline) | — | 0 |
| **Semantic Cache Hit (ONNX + pgvector)** | `192.01 ms` | **~20.2× faster** | `0.9482` | 100% of LLM tokens |
| **Exact Cache Hit (SHA-256)** | `138.83 ms` | **~27.9× faster** | `1.0000` | 100% of LLM tokens |

---

## 4. Visual Comparison Charts

- [Accuracy Comparison Chart](charts/cache_accuracy_comparison.png)
- [Latency & Speedup Comparison Chart](charts/latency_speedup_comparison.png)

To regenerate both charts from `docs/charts/aws_onnx_benchmark_report.json`:
```bash
python evaluation/generate_charts.py --report docs/charts/aws_onnx_benchmark_report.json --output-dir docs/charts
```
