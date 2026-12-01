
"""Shared PII sanitization for the AICTE log monitoring pipeline."""

from __future__ import annotations

import re
from typing import Any


def sanitize_text(value: str) -> str:
    """Mask supported sensitive values in text."""

    if not value:
        return value

    sanitized = value

    # Email: preserve domain.
    def mask_email(match: re.Match[str]) -> str:
        username = match.group(1)
        domain = match.group(2)

        if len(username) <= 2:
            masked = "*" * len(username)
        else:
            masked = username[0] + "*" * (len(username) - 2) + username[-1]

        return f"{masked}@{domain}"

    sanitized = re.sub(
        r"(?<![A-Za-z0-9._%+*-])([A-Za-z0-9._%+-]+)@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b",
        mask_email,
        sanitized,
    )

    # PAN.
    sanitized = re.sub(
        r"\b[A-Z]{5}\d{4}[A-Z]\b",
        lambda m: "XXXXX" + m.group(0)[5:],
        sanitized,
    )

    # Student identifier.
    def mask_student_id(match: re.Match[str]) -> str:
        identifier = match.group(0)
        return identifier[:3] + "*" * (len(identifier) - 5) + identifier[-2:]

    sanitized = re.sub(
        r"\b(?:STU\d{4,}|\d{5}[A-Z]{2,4}\d{4})\b",
        mask_student_id,
        sanitized,
        flags=re.IGNORECASE,
    )

    # Phone numbers: preserve the final four digits.
    def mask_phone(match: re.Match[str]) -> str:
        digits = re.sub(r"\D", "", match.group(0))
        if len(digits) < 7:
            return match.group(0)
        return "*" * (len(digits) - 4) + digits[-4:]

    sanitized = re.sub(
        r"(?<!\w)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\w)",
        mask_phone,
        sanitized,
    )
    
    # Aadhaar: preserve only the last four digits.
    def mask_aadhaar(match: re.Match[str]) -> str:
        digits = re.sub(r"\D", "", match.group(0))
        return "*" * (len(digits) - 4) + digits[-4:]

    sanitized = re.sub(
        r"(?<![A-Za-z0-9])(?:\d{4}[ -]?){2}\d{4}(?![A-Za-z0-9])",
        mask_aadhaar,
        sanitized,
    )

    # IPv4 addresses: preserve the first two octets.
    sanitized = re.sub(
        r"\b(?:\d{1,3}\.){3}\d{1,3}\b",
        lambda m: ".".join(m.group(0).split(".")[:2]) + ".*.*",
        sanitized,
    )

    return sanitized



def sanitize_value(value: Any) -> Any:
    """Recursively sanitize strings while preserving correlation identifiers."""

    correlation_fields = {
        "uuid",
        "trace_id",
        "request_id",
    }

    if isinstance(value, str):
        return sanitize_text(value)

    if isinstance(value, dict):
        sanitized = {}

        for key, item in value.items():
            if isinstance(key, str) and key.lower() in correlation_fields:
                sanitized[key] = item
            else:
                sanitized[key] = sanitize_value(item)

        return sanitized

    if isinstance(value, list):
        return [sanitize_value(item) for item in value]

    if isinstance(value, tuple):
        return tuple(sanitize_value(item) for item in value)

    return value
