"""Bitácora de auditoría estructurada en JSONL con redacción automática de PII."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

_PII_PATTERNS = [
    ("CURP", re.compile(r"\b[A-Z]{4}\d{6}[HM][A-Z]{5}[A-Z0-9]\d\b", re.IGNORECASE)),
    ("RFC", re.compile(r"\b[A-Z&Ñ]{3,4}\d{6}[A-Z0-9]{3}\b", re.IGNORECASE)),
    ("EMAIL", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")),
]


def _sanitize_obj(value: Any) -> Any:
    if isinstance(value, str):
        clean = value
        for label, pat in _PII_PATTERNS:
            clean = pat.sub(f"[{label}_REDACTADO]", clean)
        return clean
    if isinstance(value, dict):
        return {k: _sanitize_obj(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_sanitize_obj(v) for v in value]
    return value


class StructuredAuditLogger:
    """Persiste eventos JSONL sin PII para auditoría soberana local."""

    def __init__(self, log_path: Path) -> None:
        self.log_path = log_path
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, event: Dict[str, Any]) -> Dict[str, Any]:
        record = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            **_sanitize_obj(event),
        }
        with open(self.log_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        return record
