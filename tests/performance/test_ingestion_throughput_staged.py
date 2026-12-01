import concurrent.futures
import json
import time
import uuid
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError

ACTION_URL = "http://127.0.0.1:18002/api/action"
OS_URL = "http://127.0.0.1:19200"

TOTAL_EVENTS = 500
WORKERS = 20
RUN_ID = f"throughput-{uuid.uuid4().hex[:12]}"
POLL_SECONDS = 2
MAX_WAIT_SECONDS = 120

def post_event(sequence):
    test_id = f"{RUN_ID}-{sequence:04d}"
    payload = {
        "action": "login_success",
        "data": {
            "source": "isolated-throughput-benchmark",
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

    start = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            body = json.loads(response.read().decode("utf-8"))
            elapsed = (time.perf_counter() - start) * 1000
            event = body.get("event", {})
            return {
                "test_id": test_id,
                "success": response.status == 200 and body.get("status") == "accepted",
                "uuid": event.get("uuid"),
                "trace_id": event.get("trace_id"),
                "latency_ms": elapsed,
                "error": None
            }
    except Exception as exc:
        return {
            "test_id": test_id,
            "success": False,
            "uuid": None,
            "trace_id": None,
            "latency_ms": None,
            "error": str(exc)
        }

def count_in_index(index_pattern, test_ids):
    if not test_ids:
        return 0

    query = {
        "size": 0,
        "track_total_hits": True,
        "query": {
            "terms": {
                "payload.test_id.keyword": test_ids
            }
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

def main():
    print("=" * 65)
    print("ISOLATED THROUGHPUT BASELINE")
    print("=" * 65)
    print(f"Run ID             : {RUN_ID}")
    print(f"Events             : {TOTAL_EVENTS}")
    print(f"Workers            : {WORKERS}")
    print("Action             : login_success")
    print()

    start = time.perf_counter()

    with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = [pool.submit(post_event, i) for i in range(TOTAL_EVENTS)]
        results = [future.result() for future in concurrent.futures.as_completed(futures)]

    generation_duration = time.perf_counter() - start

    successful = [r for r in results if r["success"]]
    failed = [r for r in results if not r["success"]]
    successful_ids = [r["test_id"] for r in successful]

    api_rate = len(successful) / generation_duration if generation_duration else 0

    print("GENERATION RESULTS")
    print(f"Submitted          : {TOTAL_EVENTS}")
    print(f"Accepted           : {len(successful)}")
    print(f"Failed             : {len(failed)}")
    print(f"Generation time    : {generation_duration:.3f} sec")
    print(f"API throughput     : {api_rate:.2f} events/sec")

    if failed:
        print("\nSample API failures:")
        for item in failed[:5]:
            print(f"  {item['test_id']}: {item['error']}")

    print("\nWAITING FOR BOTH OPENSEARCH INDICES")
    raw_count = 0
    classified_count = 0
    poll_start = time.perf_counter()
    query_errors = []

    while time.perf_counter() - poll_start < MAX_WAIT_SECONDS:
        try:
            raw_count = count_in_index("aicte-logs-*", successful_ids)
            classified_count = count_in_index("aicte-classified-*", successful_ids)
        except Exception as exc:
            query_errors.append(str(exc))

        print(
            f"Raw: {raw_count}/{len(successful_ids)} | "
            f"Classified: {classified_count}/{len(successful_ids)}"
        )

        if raw_count >= len(successful_ids) and classified_count >= len(successful_ids):
            break

        time.sleep(POLL_SECONDS)

    observation_duration = time.perf_counter() - poll_start

    print("\nPERSISTENCE RESULTS")
    print(f"Raw indexed         : {raw_count}/{len(successful_ids)}")
    print(f"Classified indexed  : {classified_count}/{len(successful_ids)}")
    print(f"Raw not observed    : {len(successful_ids) - raw_count}")
    print(f"Classified missing : {len(successful_ids) - classified_count}")
    print(f"Observation time   : {observation_duration:.3f} sec")

    result_document = {
        "run_id": RUN_ID,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "action": "login_success",
        "submitted_events": TOTAL_EVENTS,
        "workers": WORKERS,
        "accepted_requests": len(successful),
        "failed_requests": len(failed),
        "generation_duration_seconds": round(generation_duration, 6),
        "api_throughput_events_per_second": round(api_rate, 3),
        "raw_indexed_events": raw_count,
        "classified_indexed_events": classified_count,
        "raw_not_observed_within_window": len(successful_ids) - raw_count,
        "classified_not_observed_within_window": len(successful_ids) - classified_count,
        "persistence_observation_seconds": round(observation_duration, 6),
        "api_failures": failed,
        "opensearch_query_errors": query_errors
    }

    output_dir = Path("performance_results")
    output_dir.mkdir(exist_ok=True)
    output_path = output_dir / f"{RUN_ID}.json"
    output_path.write_text(json.dumps(result_document, indent=2), encoding="utf-8")

    print(f"\nSaved results      : {output_path}")
    print("Note: 'not observed' is not proof of permanent event loss.")

if __name__ == "__main__":
    main()

















