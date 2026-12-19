"""CS489 Auto Scaling Load Test Script (Rubric B6).

Generates concurrent HTTP traffic against the deployed AWS CloudFront / ALB
endpoint to drive EC2 CPU utilization above the 60% Target Tracking threshold
and verify Auto Scaling Group scale-out (1 -> 2 instances across 2 AZs).

Usage:
  # Lightweight readiness/health load test (no API key needed):
  python evaluation/load_test.py --url https://d2i5hsg3wa32dn.cloudfront.net/ready --concurrency 20 --duration 120

  # Authenticated semantic embedding load test (heavier CPU load on ONNX):
  python evaluation/load_test.py --url https://d2i5hsg3wa32dn.cloudfront.net/query --api-key "<X_API_KEY>" --concurrency 12 --duration 180
"""

import argparse
import json
import statistics
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import httpx


def main() -> None:
    parser = argparse.ArgumentParser(description="Concurrent load test to validate AWS ASG scaling")
    parser.add_argument("--url", required=True, help="Target endpoint URL (e.g. https://.../ready or /query)")
    parser.add_argument("--api-key", default="", help="Optional X-API-Key header for POST /query load testing")
    parser.add_argument("--concurrency", type=int, default=16, help="Number of concurrent worker threads")
    parser.add_argument("--duration", type=int, default=120, help="Load test duration in seconds")
    parser.add_argument("--timeout", type=float, default=15.0, help="Per-request HTTP timeout in seconds")
    args = parser.parse_args()

    use_post = args.url.rstrip("/").endswith("/query")
    headers = {"Content-Type": "application/json"}
    if args.api_key:
        headers["X-API-Key"] = args.api_key

    prompts = [
        "Explain cloud auto scaling in one sentence.",
        "Describe how cloud auto scaling works in a single sentence.",
        "What is an AWS Application Load Balancer?",
        "How does semantic caching reduce LLM latency?",
    ]

    lock = threading.Lock()
    latencies_ms: list[float] = []
    status_counts: dict[str, int] = {}
    stop_time = time.monotonic() + args.duration

    def worker(worker_id: int) -> None:
        i = 0
        with httpx.Client(timeout=args.timeout) as client:
            while time.monotonic() < stop_time:
                t0 = time.perf_counter()
                try:
                    if use_post:
                        payload = {"prompt": prompts[(worker_id + i) % len(prompts)]}
                        resp = client.post(args.url, headers=headers, json=payload)
                    else:
                        resp = client.get(args.url, headers=headers)
                    code = str(resp.status_code)
                except Exception as exc:
                    code = f"ERR:{type(exc).__name__}"
                elapsed = (time.perf_counter() - t0) * 1000.0
                with lock:
                    latencies_ms.append(elapsed)
                    status_counts[code] = status_counts.get(code, 0) + 1
                i += 1

    print(
        f"Starting load test: url={args.url}, method={'POST' if use_post else 'GET'}, "
        f"concurrency={args.concurrency}, duration={args.duration}s"
    )
    t_start = time.monotonic()
    with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        futures = [pool.submit(worker, wid) for wid in range(args.concurrency)]
        for fut in futures:
            fut.result()
    elapsed_total = max(0.001, time.monotonic() - t_start)

    sorted_lats = sorted(latencies_ms)
    p95 = sorted_lats[int(0.95 * (len(sorted_lats) - 1))] if sorted_lats else 0.0
    summary = {
        "target_url": args.url,
        "duration_s": round(elapsed_total, 2),
        "concurrency": args.concurrency,
        "total_requests": len(latencies_ms),
        "requests_per_sec": round(len(latencies_ms) / elapsed_total, 2),
        "avg_latency_ms": round(statistics.mean(latencies_ms), 2) if latencies_ms else 0.0,
        "p95_latency_ms": round(p95, 2),
        "status_counts": status_counts,
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
