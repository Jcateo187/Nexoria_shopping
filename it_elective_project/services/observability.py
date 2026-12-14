"""Structured Observability, Logging Configuration, and Runtime Health Metrics for Nexoria."""

from __future__ import annotations

import datetime
import json
import logging
import os
import sys
import threading
import time
from typing import Any

_START_MONO = time.monotonic()
_START_UTC = datetime.datetime.now(datetime.timezone.utc).isoformat()
_METRICS_LOCK = threading.Lock()
_METRICS: dict[str, int] = {
    "http_requests_total": 0,
    "http_rate_limited_total": 0,
    "ws_connections_total": 0,
    "ws_active": 0,
}
_LOGGING_CONFIGURED = False


class _CompactJsonFormatter(logging.Formatter):
    """Structured single-line JSON log formatter compatible with Render, Docker & Datadog."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        extra_fields = getattr(record, "fields", None)
        if isinstance(extra_fields, dict):
            payload.update(extra_fields)
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_observability_logging() -> logging.Logger:
    """Configure structured stdout logging once for the Nexoria backend."""
    global _LOGGING_CONFIGURED
    logger = logging.getLogger("nexoria")
    if not _LOGGING_CONFIGURED:
        level_name = os.getenv("LOG_LEVEL", "INFO").upper()
        level = getattr(logging, level_name, logging.INFO)
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(_CompactJsonFormatter())
        logger.handlers.clear()
        logger.addHandler(handler)
        logger.setLevel(level)
        logger.propagate = False
        _LOGGING_CONFIGURED = True
    return logger


def log_event(level: str, message: str, **fields: Any) -> None:
    """Emit a structured log record with key-value operational fields."""
    logger = configure_observability_logging()
    log_fn = getattr(logger, level.lower(), logger.info)
    log_fn(message, extra={"fields": fields})


def record_http_request(rate_limited: bool = False) -> None:
    with _METRICS_LOCK:
        _METRICS["http_requests_total"] += 1
        if rate_limited:
            _METRICS["http_rate_limited_total"] += 1


def record_ws_delta(delta: int) -> None:
    with _METRICS_LOCK:
        if delta > 0:
            _METRICS["ws_connections_total"] += delta
        _METRICS["ws_active"] = max(0, _METRICS["ws_active"] + delta)


def build_health_payload(db_ok: bool | None = None, db_latency_ms: float | None = None) -> dict[str, Any]:
    """Build structured JSON payload for `/health` probes (Render, Docker, Caddy, Uptime monitors)."""
    with _METRICS_LOCK:
        snap = dict(_METRICS)
    payload: dict[str, Any] = {
        "status": "ok" if db_ok is not False else "degraded",
        "service": "nexoria-store",
        "started_at": _START_UTC,
        "uptime_seconds": int(time.monotonic() - _START_MONO),
        "env": os.getenv("REFLEX_ENV_MODE", "dev"),
        "redis_configured": bool(os.getenv("REDIS_URL", "").strip()),
        "rls_service_key_configured": bool(os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()),
        "metrics": snap,
    }
    if db_ok is not None:
        payload["database"] = {
            "reachable": db_ok,
            "latency_ms": round(db_latency_ms, 1) if db_latency_ms is not None else None,
        }
    return payload
