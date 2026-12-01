"""
AICTE Demo Portal Action API.

Receives actions from the demo website and writes realistic
structured AICTE server logs into application.log.
"""

from __future__ import annotations
import os
import threading
import json
import random
import uuid
import queue
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from common.pii_sanitizer import sanitize_value

app = FastAPI(
    title="AICTE Demo Action API",
    description="Bridge between the AICTE demo portal and the log monitoring platform.",
    version="1.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?$|https://class-village-pockets-journey\.trycloudflare\.com$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

LOG_FILE = Path("/var/log/aicte/application.log")
LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

_LOG_FD = os.open(
    str(LOG_FILE),
    os.O_WRONLY | os.O_CREAT | os.O_APPEND,
    0o666,
)

_LOG_QUEUE = queue.Queue(maxsize=10000)


def _log_writer():
    while True:
        try:
            first = _LOG_QUEUE.get()

            batch = [first]

            # Collect additional events for a short batching window.
            deadline = time.monotonic() + 0.01

            while len(batch) < 100 and time.monotonic() < deadline:
                try:
                    batch.append(_LOG_QUEUE.get_nowait())
                except queue.Empty:
                    time.sleep(0.0005)

            data = "".join(
                json.dumps(
                    event,
                    ensure_ascii=False,
                    separators=(",", ":"),
                ) + "\n"
                for event in batch
            )

            os.write(
                _LOG_FD,
                data.encode("utf-8"),
            )

            for _ in batch:
                _LOG_QUEUE.task_done()

        except Exception as exc:
            print(f"Log writer error: {exc}", flush=True)


_LOG_WRITER_THREAD = threading.Thread(
    target=_log_writer,
    name="log-writer",
    daemon=True,
)

_LOG_WRITER_THREAD.start()

class ActionRequest(BaseModel):
    action: str
    data: dict[str, Any] | None = None


def base_log(
    service: str,
    endpoint: str,
    method: str,
    level: str,
    status_code: int,
    message: str,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:

    latency = random.randint(80, 400)

    if level in {"WARNING", "ERROR", "CRITICAL"}:
        latency = random.randint(300, 1200)

    return {
        "timestamp": datetime.now(timezone.utc)
        .isoformat()
        .replace("+00:00", "Z"),

        "uuid": str(uuid.uuid4()),
        "trace_id": uuid.uuid4().hex,
        "request_id": uuid.uuid4().hex,

        "client_ip": f"10.{random.randint(1, 254)}."
                      f"{random.randint(1, 254)}."
                      f"{random.randint(1, 254)}",

        "response_time_ms": latency,
        "latency": latency,

        "status_code": status_code,
        "endpoint": endpoint,
        "method": method,

        "service": service,
        "host": "aicte-demo-portal",
        "container": "aicte-demo-portal",
        "region": "ap-south-1",

        "level": level,
        "message": message,

        "payload": payload or {},
    }


ACTION_MAP = {

    # ---------------------------------------------------------
    # NORMAL APPLICATION EVENTS
    # ---------------------------------------------------------

    "login_success": lambda: base_log(
        "authentication-service",
        "/api/v1/auth/login",
        "POST",
        "INFO",
        200,
        "User authentication successful",
        {
            "username": "student001",
        },
    ),
    "login_failure": lambda: base_log(
        "authentication-service",
        "/api/v1/auth/login",
        "POST",
        "CRITICAL",
        403,
        "Invalid login credentials detected",
        {
            "username": "student001",
            "attempts": 1,
        },
    ),
    "invalid_token": lambda: base_log(
    "authentication-service",
    "/api/v1/auth/validate-token",
    "GET",
    "WARNING",
    401,
    "Invalid or expired authentication token detected",
    {
        "token_status": "invalid",
    },
),

"session_timeout": lambda: base_log(
    "authentication-service",
    "/api/v1/auth/session",
    "POST",
    "WARNING",
    440,
    "User session expired due to inactivity",
    {
        "session_status": "expired",
    },
),

"unauthorized_access": lambda: base_log(
    "authentication-service",
    "/api/v1/auth/access",
    "GET",
    "CRITICAL",
    403,
    "Unauthorized access attempt detected",
    {
        "access_status": "denied",
    },
),
    "profile_update": lambda: base_log(
        "student-portal",
        "/api/v1/students/profile",
        "PUT",
        "INFO",
        200,
        "Student profile updated successfully",
        {
            "student_id": "STU100001",
        },
    ),

    "document_upload": lambda: base_log(
        "document-service",
        "/api/v1/documents/upload",
        "POST",
        "INFO",
        201,
        "Document uploaded successfully",
        {
            "document_id": "DOC100001",
            "document_type": "certificate",
        },
    ),
    "apply_course": lambda: base_log(
    "student-portal",
    "/api/v1/students/apply-course",
    "POST",
    "INFO",
    201,
    "Course application submitted successfully",
    {
         "student_id": "STU100001",
         "course": "Computer Science and Engineering",
    },
    ),

    "download_certificate": lambda: base_log(
        "student-portal",
        "/api/v1/students/certificate",
        "GET",
        "INFO",
        200,
        "Student certificate downloaded successfully",
        {
            "student_id": "STU100001",
            "certificate_type": "academic",
        },
    ),

    "pay_fees": lambda: base_log(
        "payment-gateway",
        "/api/v1/payments/fees",
        "POST",
        "INFO",
        200,
        "Student fee payment completed successfully",
        {
            "student_id": "STU100001",
            "amount": 5000,
            "currency": "INR",
        },
    ),

    "request_pending": lambda: base_log(
        "student-portal",
        "/api/v1/students/requests",
        "GET",
        "WARNING",
        202,
        "Student request is currently pending",
        {
            "student_id": "STU100001",
            "request_status": "pending",
        },
    ),

    "request_submitted": lambda: base_log(
        "student-portal",
        "/api/v1/students/requests",
        "POST",
        "INFO",
        201,
        "Student request submitted successfully",
        {
            "student_id": "STU100001",
            "request_status": "submitted",
        },
    ),

    "payment_success": lambda: base_log(
        "payment-gateway",
        "/api/v1/payments/initiate",
        "POST",
        "INFO",
        200,
        "Payment transaction completed successfully",
        {
            "transaction_id": "TXN100001",
            "amount": 500,
            "currency": "INR",
        },
    ),
    "request_approved": lambda: base_log(
    "approval-workflow-service",
    "/api/v1/approvals/approve",
    "POST",
    "INFO",
    200,
    "Student request approved successfully",
    {
        "student_id": "STU100001",
        "request_id": "REQ100001",
    },
),

"upload_result": lambda: base_log(
    "faculty-verification-engine",
    "/api/v1/faculty/results/upload",
    "POST",
    "INFO",
    201,
    "Student result uploaded successfully",
    {
        "student_id": "STU100001",
        "result_id": "RES100001",
    },
),
    # ---------------------------------------------------------
    # PERFORMANCE EVENTS
    # ---------------------------------------------------------

    "payment_timeout": lambda: base_log(
        "payment-gateway",
        "/api/v1/payments/initiate",
        "POST",
        "ERROR",
        504,
        "Payment gateway request timed out",
        {
            "transaction_id": "TXN100002",
        },
    ),

    "slow_response": lambda: base_log(
        "student-portal",
        "/api/v1/students/profile",
        "GET",
        "WARNING",
        200,
        "Student profile request exceeded latency threshold",
        {
            "response_time_ms": 1450,
        },
    ),

    # ---------------------------------------------------------
    # SECURITY EVENTS
    # ---------------------------------------------------------

    "unauthorized_login": lambda: base_log(
        "authentication-service",
        "/api/v1/auth/login",
        "POST",
        "CRITICAL",
        403,
        "Possible brute force authentication activity detected",
        {
            "attempts": 10,
        },
    ),

    "unauthorized_document": lambda: base_log(
        "document-service",
        "/api/v1/documents/download",
        "GET",
        "WARNING",
        401,
        "Unauthorized document access attempt detected",
        {
            "document_id": "DOC100002",
        },
    ),

    "fraudulent_payment": lambda: base_log(
        "payment-gateway",
        "/api/v1/payments/initiate",
        "POST",
        "CRITICAL",
        503,
        "Potential fraudulent payment activity detected",
        {
            "transaction_id": "TXN100003",
        },
    ),

    # ---------------------------------------------------------
    # SYSTEM FAILURE EVENTS
    # ---------------------------------------------------------

    "database_failure": lambda: base_log(
        "payment-gateway",
        "/api/v1/payments/initiate",
        "POST",
        "ERROR",
        503,
        "Payment database connection failed",
        {},
    ),

    "service_failure": lambda: base_log(
        "document-service",
        "/api/v1/documents/upload",
        "POST",
        "CRITICAL",
        500,
        "Document service dependency is unavailable",
        {},
    ),
    # ---------------------------------------------------------
    # ADDITIONAL DEMO EVENTS
    # ---------------------------------------------------------

    "register": lambda: base_log(
        "authentication-service",
        "/api/v1/auth/register",
        "POST",
        "INFO",
        201,
        "New student account registered successfully",
        {
            "student_id": "STU100002",
            "role": "Student",
        },
    ),

    "document_delete": lambda: base_log(
        "document-service",
        "/api/v1/documents/delete",
        "DELETE",
        "INFO",
        200,
        "Student document deleted successfully",
        {
            "document_id": "DOC100002",
        },
    ),
    "document_download": lambda: base_log(
    "document-service",
    "/api/v1/documents/download",
    "GET",
    "INFO",
    200,
    "Student document downloaded successfully",
    {
        "document_id": "DOC100002",
    },
    ),

    "document_invalid": lambda: base_log(
        "document-service",
        "/api/v1/documents/upload",
        "POST",
        "WARNING",
        400,
        "Invalid document format detected",
        {
            "document_type": "invalid",
            "reason": "Unsupported file format",
        },
    ),

    "verify_student": lambda: base_log(
        "student-portal",
        "/api/v1/students/verify",
        "POST",
        "INFO",
        200,
        "Student identity verified successfully",
        {
            "student_id": "STU100001",
            "verification_status": "verified",
        },
    ),

    "request_rejected": lambda: base_log(
        "student-portal",
        "/api/v1/students/requests",
        "PUT",
        "WARNING",
        403,
        "Student request rejected by faculty",
        {
            "student_id": "STU100001",
            "request_status": "rejected",
        },
    ),

        "generate_audit": lambda: base_log(
        "audit-service",
        "/api/v1/audit/generate",
        "GET",
        "INFO",
        200,
        "Security audit report generated successfully",
        {
            "report_type": "security",
            "generated_by": "admin",
        },
    ),

    "view_reports": lambda: base_log(
        "reporting-service",
        "/api/v1/reports",
        "GET",
        "INFO",
        200,
        "Admin viewed system reports successfully",
        {
            "report_type": "system",
            "viewed_by": "admin",
        },
    ),

    "restart_service": lambda: base_log(
        "system-management-service",
        "/api/v1/system/restart",
        "POST",
        "WARNING",
        202,
        "Service restart request initiated by administrator",
        {
            "service": "aicte-demo-portal",
            "requested_by": "admin",
        },
    ),
}


@app.get("/health")
def health() -> dict[str, str]:
    return {
        "status": "healthy",
        "service": "aicte-action-api",
    }


@app.get("/actions")
def available_actions() -> dict[str, list[str]]:
    return {
        "actions": list(ACTION_MAP.keys())
    }


@app.post("/api/action")
async def execute_action(request: ActionRequest) -> dict[str, Any]:

    action = request.action.strip().lower()

    if action not in ACTION_MAP:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "Unknown action",
                "available_actions": list(ACTION_MAP.keys()),
            },
        )

    log_event = ACTION_MAP[action]()

    if request.data:
        log_event["payload"].update(request.data)
    log_event = sanitize_value(log_event)
    LOG_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )
    _LOG_QUEUE.put(log_event)
    return {
        "status": "accepted",
        "action": action,
        "message": "Demo action generated successfully",
        "event": log_event,
    }





















