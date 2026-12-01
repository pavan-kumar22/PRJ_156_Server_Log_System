
from __future__ import annotations

import json
import math
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

import requests


# Isolated benchmark environment only
ACTION_API_URL = "http://127.0.0.1:18002/api/action"
OPENSEARCH_URL = "http://127.0.0.1:19200"

TOTAL_TESTS = 100
POLL_INTERVAL_SECONDS = 0.05
TIMEOUT_SECONDS = 30

RESULTS_DIR = Path("performance_results")


def percentile_nearest_rank(values: list[float], percentile: float) -> float:
    """Calculate percentile using the nearest-rank method."""
    ordered = sorted(values)
    rank = max(1, math.ceil((percentile / 100) * len(ordered)))
    return ordered[rank - 1]


def wait_for_classified_event(
    session: requests.Session,
    event_uuid: str,
) -> tuple[dict | None, float]:
    """Poll classified OpenSearch until the event becomes visible."""

    search_url = f"{OPENSEARCH_URL}/aicte-classified-*/_search"

    query_body = {
        "size": 1,
        "query": {
            "term": {
                "uuid.keyword": event_uuid
            }
        }
    }

    start = time.perf_counter()
    deadline = start + TIMEOUT_SECONDS

    while time.perf_counter() < deadline:
        try:
            response = session.get(
                search_url,
                json=query_body,
                timeout=3,
            )
            response.raise_for_status()

            hits = response.json().get("hits", {}).get("hits", [])

            if hits:
                return hits[0].get("_source"), time.perf_counter() - start

        except requests.RequestException:
            pass

        time.sleep(POLL_INTERVAL_SECONDS)

    return None, time.perf_counter() - start


def generate_event(
    session: requests.Session,
    index: int,
) -> tuple[dict, float, float]:
    """Submit one non-alerting event and measure API request duration."""

    payload = {
        "action": "login_success",
        "data": {
            "source": "isolated-pipeline-latency-benchmark",
            "benchmark_test_number": index,
            "benchmark_timestamp": datetime.now(timezone.utc).isoformat(),
        },
    }

    request_start = time.perf_counter()

    response = session.post(
        ACTION_API_URL,
        json=payload,
        timeout=15,
    )

    request_duration = time.perf_counter() - request_start
    response.raise_for_status()

    return response.json(), request_duration, request_start


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    run_id = datetime.now(timezone.utc).strftime(
        "pipeline-latency-%Y%m%d-%H%M%S"
    )

    results_file = RESULTS_DIR / f"{run_id}.json"

    measurements = []
    failures = []

    print("=" * 72)
    print("ISOLATED END-TO-END PIPELINE LATENCY TEST")
    print("=" * 72)
    print(f"Events              : {TOTAL_TESTS}")
    print("Workers             : 1 (sequential)")
    print(f"Polling interval    : {POLL_INTERVAL_SECONDS * 1000:.0f} ms")
    print(f"Index timeout       : {TIMEOUT_SECONDS} seconds")
    print("Measurement         : API request start -> classified index visibility")
    print()

    with requests.Session() as session:
        for index in range(1, TOTAL_TESTS + 1):
            try:
                action_response, api_seconds, request_start = generate_event(
                    session, index
                )

                event = action_response.get("event", {})
                event_uuid = event.get("uuid")

                if not event_uuid:
                    raise RuntimeError(
                        "Action API response did not contain an event UUID"
                    )

                indexed_event, search_seconds = wait_for_classified_event(
                    session, event_uuid
                )

                if indexed_event is None:
                    failures.append({
                        "test": index,
                        "uuid": event_uuid,
                        "reason": "Classified OpenSearch visibility timeout",
                        "api_request_ms": round(api_seconds * 1000, 3),
                        "polling_duration_ms": round(search_seconds * 1000, 3),
                    })

                    print(f"[TIMEOUT] {index:03d}/{TOTAL_TESTS}")
                    continue

                # End-to-end wall-clock time includes API request and indexing.
                end_to_end_ms = (time.perf_counter() - request_start) * 1000

                measurement = {
                    "test": index,
                    "uuid": event_uuid,
                    "api_request_ms": round(api_seconds * 1000, 3),
                    "classified_visibility_poll_ms": round(
                        search_seconds * 1000, 3
                    ),
                    "end_to_end_latency_ms": round(end_to_end_ms, 3),
                    "category": indexed_event.get("category"),
                    "confidence": indexed_event.get("confidence"),
                }

                measurements.append(measurement)

                print(
                    f"[OK] {index:03d}/{TOTAL_TESTS} | "
                    f"E2E: {end_to_end_ms:.2f} ms | "
                    f"API: {api_seconds * 1000:.2f} ms"
                )

            except Exception as exc:
                failures.append({
                    "test": index,
                    "reason": str(exc),
                })
                print(f"[ERROR] {index:03d}/{TOTAL_TESTS} | {exc}")

    latencies = [
        item["end_to_end_latency_ms"]
        for item in measurements
    ]

    summary = {
        "run_id": run_id,
        "measurement": (
            "Wall-clock time from Action API request start "
            "until first confirmed visibility in classified OpenSearch"
        ),
        "workload": {
            "events": TOTAL_TESTS,
            "workers": 1,
            "action": "login_success",
            "poll_interval_ms": POLL_INTERVAL_SECONDS * 1000,
            "visibility_timeout_seconds": TIMEOUT_SECONDS,
        },
        "total_tests": TOTAL_TESTS,
        "successful_tests": len(measurements),
        "failed_tests": len(failures),
        "statistics_ms": None,
        "measurements": measurements,
        "failures": failures,
    }

    if latencies:
        summary["statistics_ms"] = {
            "minimum": round(min(latencies), 3),
            "maximum": round(max(latencies), 3),
            "mean": round(statistics.mean(latencies), 3),
            "median": round(statistics.median(latencies), 3),
            "p95_nearest_rank": round(
                percentile_nearest_rank(latencies, 95), 3
            ),
            "p99_nearest_rank": round(
                percentile_nearest_rank(latencies, 99), 3
            ),
        }

    results_file.write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8",
    )

    print()
    print("=" * 72)
    print("LATENCY TEST SUMMARY")
    print("=" * 72)
    print(f"Successful events : {len(measurements)}")
    print(f"Failed events     : {len(failures)}")

    if latencies:
        stats = summary["statistics_ms"]
        print(f"Minimum           : {stats['minimum']:.3f} ms")
        print(f"Maximum           : {stats['maximum']:.3f} ms")
        print(f"Mean              : {stats['mean']:.3f} ms")
        print(f"Median            : {stats['median']:.3f} ms")
        print(f"P95               : {stats['p95_nearest_rank']:.3f} ms")
        print(f"P99               : {stats['p99_nearest_rank']:.3f} ms")
    else:
        print("No successful latency measurements.")

    print(f"\nResults saved to: {results_file}")
    print("=" * 72)


if __name__ == "__main__":
    main()
