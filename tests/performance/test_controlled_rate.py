import concurrent.futures
import json
import math
import statistics
import time
import uuid
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ACTION_URL = "http://127.0.0.1:18002/api/action"
OS_URL = "http://127.0.0.1:19200"

RATE_PER_MINUTE = 10000
DURATION_SECONDS = 120
WORKERS = 20
RUN_ID = f"controlled-{uuid.uuid4().hex[:12]}"
BENCHMARK_TAG = "batch" + "".join(c for c in uuid.uuid4().hex if c.isalpha())

def send_event(sequence):
    test_id = f"{RUN_ID}-{sequence:06d}"
    payload = {
        "action": "login_success",
        "data": {
            "source": "controlled-rate-benchmark",
            "benchmark_tag": BENCHMARK_TAG,
            "benchmark_run_id": RUN_ID,
            "test_id": test_id,
            "benchmark_sequence": sequence
        }
    }

    request = urllib.request.Request(
        ACTION_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            body = json.loads(response.read().decode("utf-8"))
            elapsed = (time.perf_counter() - started) * 1000
            return {
                "test_id": test_id,
                "success": response.status == 200
                    and body.get("status") == "accepted",
                "latency_ms": elapsed,
                "error": None
            }
    except Exception as exc:
        return {
            "test_id": test_id,
            "success": False,
            "latency_ms": None,
            "error": str(exc)
        }

def count_in_index(index_pattern, benchmark_tag):
    query = {
        "size": 0,
        "track_total_hits": True,
        "query": {
            "term": {"payload.benchmark_tag.keyword": benchmark_tag}
        }
    }
    request = urllib.request.Request(
        f"{OS_URL}/{index_pattern}/_search",
        data=json.dumps(query).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read().decode("utf-8"))
    return result["hits"]["total"]["value"]

def percentile(values, p):
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, math.ceil(p * len(ordered)) - 1)
    return round(ordered[index], 3)

def main():
    interval = 60.0 / RATE_PER_MINUTE
    total_events = RATE_PER_MINUTE * DURATION_SECONDS // 60

    print("=" * 65)
    print("CONTROLLED ARRIVAL-RATE BENCHMARK")
    print("=" * 65)
    print(f"Run ID             : {RUN_ID}")
    print(f"Target rate        : {RATE_PER_MINUTE} events/min")
    print(f"Duration           : {DURATION_SECONDS} seconds")
    print(f"Expected events    : {total_events}")
    print(f"Workers            : {WORKERS}")
    print()

    results = []
    futures = []
    start = time.perf_counter()

    with concurrent.futures.ThreadPoolExecutor(
        max_workers=WORKERS
    ) as pool:
        for sequence in range(total_events):
            due = start + sequence * interval
            delay = due - time.perf_counter()
            if delay > 0:
                time.sleep(delay)
            futures.append(pool.submit(send_event, sequence))

        results = [
            future.result()
            for future in concurrent.futures.as_completed(futures)
        ]

    submission_duration = time.perf_counter() - start
    successful = [r for r in results if r["success"]]
    failed = [r for r in results if not r["success"]]
    successful_ids = [r["test_id"] for r in successful]
    latencies = [
        r["latency_ms"] for r in successful
        if r["latency_ms"] is not None
    ]

    print("INGESTION RESULTS")
    print(f"Submitted          : {total_events}")
    print(f"Accepted           : {len(successful)}")
    print(f"Failed             : {len(failed)}")
    print(f"Submission duration: {submission_duration:.3f} sec")
    print(f"Actual rate        : {len(successful) / submission_duration * 60:.2f}/min")
    print(f"API latency p50    : {percentile(latencies, 0.50)} ms")
    print(f"API latency p95    : {percentile(latencies, 0.95)} ms")
    print(f"API latency p99    : {percentile(latencies, 0.99)} ms")

    if failed:
        print("\nSample failures:")
        for item in failed[:5]:
            print(item["error"])

    print("\nWAITING FOR OPENSEARCH PERSISTENCE")
    raw_count = 0
    classified_count = 0
    persistence_start = time.perf_counter()
    max_wait = 180

    while time.perf_counter() - persistence_start < max_wait:
        try:
            raw_count = count_in_index("aicte-logs-*", BENCHMARK_TAG)
            classified_count = count_in_index(
                "aicte-classified-*", BENCHMARK_TAG
            )
        except Exception as exc:
            print(f"OpenSearch query error: {exc}")

        print(
            f"Raw: {raw_count}/{len(successful_ids)} | "
            f"Classified: {classified_count}/{len(successful_ids)}"
        )

        if (
            raw_count >= len(successful_ids)
            and classified_count >= len(successful_ids)
        ):
            break
        time.sleep(2)

    persistence_duration = time.perf_counter() - persistence_start

    result_document = {
        "run_id": RUN_ID,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "target_events_per_minute": RATE_PER_MINUTE,
        "duration_seconds": DURATION_SECONDS,
        "expected_events": total_events,
        "workers": WORKERS,
        "accepted_events": len(successful),
        "failed_events": len(failed),
        "submission_duration_seconds": round(submission_duration, 3),
        "actual_accepted_events_per_minute": round(
            len(successful) / submission_duration * 60, 3
        ),
        "api_latency_ms": {
            "p50": percentile(latencies, 0.50),
            "p95": percentile(latencies, 0.95),
            "p99": percentile(latencies, 0.99)
        },
        "raw_indexed_events": raw_count,
        "classified_indexed_events": classified_count,
        "raw_persistence_percent": round(
            raw_count / len(successful) * 100, 3
        ) if successful else 0,
        "classified_persistence_percent": round(
            classified_count / len(successful) * 100, 3
        ) if successful else 0,
        "persistence_observation_seconds": round(
            persistence_duration, 3
        ),
        "api_failures": failed
    }

    output_dir = Path("performance_results")
    output_dir.mkdir(exist_ok=True)
    output_path = output_dir / f"{RUN_ID}.json"
    output_path.write_text(
        json.dumps(result_document, indent=2),
        encoding="utf-8"
    )

    print(f"\nResults saved: {output_path}")
    print("BENCHMARK COMPLETED")

if __name__ == "__main__":
    main()






