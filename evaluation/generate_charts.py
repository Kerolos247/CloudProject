"""Reproducible chart generator for CS489 AWS Semantic Caching evaluation.

Reads docs/charts/aws_onnx_benchmark_report.json (or any report produced by
evaluation/run_aws_s3_eval.py) and generates:
  1. cache_accuracy_comparison.png  — Hit Rate, False-Hit Rate, Precision & F1 across baselines
  2. latency_speedup_comparison.png — Live AWS end-to-end latency & speedup comparison
"""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def generate_accuracy_chart(report: dict, out_path: Path) -> Path:
    res = report["results_on_untouched_test_split"]
    methods = [
        ("No Cache", res["1_no_cache_baseline"]),
        ("Exact Match\n(SHA-256)", res["2_exact_match_cache"]),
        ("Cosine Only\n(0.80)", res["3_original_semantic_cache_0.80"]),
        ("Improved\n(+Safety Guards)", res["4_improved_semantic_cache"]),
    ]

    labels = [m[0] for m in methods]
    hit_rates = [float(m[1].get("hit_rate_pct") or 0.0) for m in methods]
    false_hit_rates = [float(m[1].get("false_cache_hit_rate_pct") or 0.0) for m in methods]
    precisions = [float(m[1].get("precision") or 0.0) * 100.0 for m in methods]
    f1_scores = [float(m[1].get("f1") or 0.0) * 100.0 for m in methods]

    x = np.arange(len(labels))
    width = 0.20

    fig, ax = plt.subplots(figsize=(10, 5.2), dpi=180)
    b1 = ax.bar(x - 1.5 * width, hit_rates, width, label="Hit Rate (%)", color="#2563EB")
    b2 = ax.bar(x - 0.5 * width, false_hit_rates, width, label="False-Hit Rate (%)", color="#DC2626")
    b3 = ax.bar(x + 0.5 * width, precisions, width, label="Precision (%)", color="#059669")
    b4 = ax.bar(x + 1.5 * width, f1_scores, width, label="F1 Score (%)", color="#7C3AED")

    for bars in (b1, b2, b3, b4):
        for bar in bars:
            h = bar.get_height()
            if h > 0:
                ax.annotate(
                    f"{h:.1f}%",
                    xy=(bar.get_x() + bar.get_width() / 2, h),
                    xytext=(0, 3),
                    textcoords="offset points",
                    ha="center",
                    va="bottom",
                    fontsize=8,
                    fontweight="bold",
                )

    ax.set_ylabel("Percentage (%)", fontsize=11, fontweight="bold")
    ax.set_title(
        "AWS EC2 Real ONNX Evaluation — Cache Accuracy vs. Baselines (n = 240 Untouched Test Pairs)",
        fontsize=12,
        fontweight="bold",
        pad=14,
    )
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=10)
    ax.set_ylim(0, 85)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.legend(loc="upper left", ncol=2, frameon=True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    fig.tight_layout()
    fig.savefig(out_path, dpi=180)
    plt.close(fig)
    return out_path


def generate_latency_chart(
    out_path: Path,
    llm_ms: float = 3873.73,
    semantic_ms: float = 192.01,
    exact_ms: float = 138.83,
) -> Path:
    labels = [
        "Cloud LLM\n(Groq qwen3.8-27b)",
        "Semantic Cache Hit\n(ONNX + pgvector)",
        "Exact Cache Hit\n(SHA-256)",
    ]
    values = [llm_ms, semantic_ms, exact_ms]
    colors = ["#DC2626", "#2563EB", "#059669"]
    speedups = [1.0, llm_ms / max(semantic_ms, 0.01), llm_ms / max(exact_ms, 0.01)]

    fig, ax = plt.subplots(figsize=(9.5, 4.8), dpi=180)
    bars = ax.barh(labels[::-1], values[::-1], color=colors[::-1], height=0.52)

    for bar, val, spd in zip(bars, values[::-1], speedups[::-1]):
        note = f"{val:,.2f} ms  ({spd:.1f}x faster)" if spd > 1.05 else f"{val:,.2f} ms  (Baseline)"
        ax.annotate(
            note,
            xy=(val, bar.get_y() + bar.get_height() / 2),
            xytext=(8, 0),
            textcoords="offset points",
            ha="left",
            va="center",
            fontsize=10,
            fontweight="bold",
        )

    ax.set_xlabel("End-to-End Response Latency (ms) — Lower Is Better", fontsize=11, fontweight="bold")
    ax.set_title(
        "Live AWS Deployment End-to-End Latency & Speedup (CloudFront + ALB + EC2)",
        fontsize=12,
        fontweight="bold",
        pad=14,
    )
    ax.set_xlim(0, llm_ms * 1.32)
    ax.grid(axis="x", linestyle="--", alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    fig.tight_layout()
    fig.savefig(out_path, dpi=180)
    plt.close(fig)
    return out_path


def generate_all_charts(
    report: dict,
    output_dir: Path,
    llm_ms: float = 3873.73,
    semantic_ms: float = 192.01,
    exact_ms: float = 138.83,
) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    acc_path = generate_accuracy_chart(report, output_dir / "cache_accuracy_comparison.png")
    lat_path = generate_latency_chart(
        output_dir / "latency_speedup_comparison.png",
        llm_ms=llm_ms,
        semantic_ms=semantic_ms,
        exact_ms=exact_ms,
    )
    return acc_path, lat_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate CS489 comparison charts from benchmark JSON")
    parser.add_argument(
        "--report",
        type=Path,
        default=Path("docs/charts/aws_onnx_benchmark_report.json"),
        help="Path to aws_onnx_benchmark_report.json",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("docs/charts"),
        help="Directory to write PNG charts",
    )
    parser.add_argument("--llm-ms", type=float, default=3873.73)
    parser.add_argument("--semantic-ms", type=float, default=192.01)
    parser.add_argument("--exact-ms", type=float, default=138.83)
    args = parser.parse_args()

    report = json.loads(args.report.read_text(encoding="utf-8"))
    acc_path, lat_path = generate_all_charts(
        report=report,
        output_dir=args.output_dir,
        llm_ms=args.llm_ms,
        semantic_ms=args.semantic_ms,
        exact_ms=args.exact_ms,
    )
    print(f"Generated: {acc_path}")
    print(f"Generated: {lat_path}")


if __name__ == "__main__":
    main()
