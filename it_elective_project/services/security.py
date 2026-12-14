"""Nexoria Security Layer: PBKDF2 Password Hashing, Injection Guards, Rate Limiting & ASGI Middleware.

Zero external dependencies beyond Python stdlib and Starlette (bundled with Reflex).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import threading
import time
from collections import deque
from typing import Any

from it_elective_project.services.observability import (
    build_health_payload,
    configure_observability_logging,
    log_event,
    record_http_request,
    record_ws_delta,
)

# Strict safe character patterns (prevents PostgREST filter / SQLi syntax injection)
SAFE_USERNAME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]{2,19}$")
SAFE_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
FORBIDDEN_FILTER_CHARS = set(",();'\"\\*%\r\n\t ")

LEGACY_PASSWORD_SALT = "it_elective_reflex_2026"
PBKDF2_SCHEME = "pbkdf2_sha256"
PBKDF2_ITERATIONS = 310_000  # OWASP-recommended PBKDF2-HMAC-SHA256 strength (fast on 1-worker Render)


# ---------------------------------------------------------------------------
# 1. Password Hashing (Salted PBKDF2-HMAC-SHA256 + Transparent Legacy Upgrade)
# ---------------------------------------------------------------------------


def hash_password_legacy(password: str) -> str:
    """Legacy static-salt SHA-256 hash kept strictly for verifying pre-existing accounts."""
    return hashlib.sha256(f"{LEGACY_PASSWORD_SALT}:{password}".encode("utf-8")).hexdigest()


def hash_password_secure(password: str) -> str:
    """Hash a password with PBKDF2-HMAC-SHA256 and a unique 16-byte cryptographic salt."""
    salt_hex = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt_hex),
        PBKDF2_ITERATIONS,
    )
    return f"{PBKDF2_SCHEME}${PBKDF2_ITERATIONS}${salt_hex}${dk.hex()}"


def verify_password_secure(password: str, stored_hash: str) -> bool:
    """Constant-time verification supporting both PBKDF2-HMAC-SHA256 and legacy SHA-256."""
    if not password or not stored_hash:
        return False
    if stored_hash.startswith(f"{PBKDF2_SCHEME}$"):
        parts = stored_hash.split("$")
        if len(parts) != 4:
            return False
        _, iter_str, salt_hex, expected_hex = parts
        try:
            iterations = int(iter_str)
            salt_bytes = bytes.fromhex(salt_hex)
            if iterations < 10_000 or iterations > 2_000_000:
                return False
        except ValueError:
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_bytes, iterations)
        return secrets.compare_digest(dk.hex(), expected_hex)

    # Fallback: legacy SHA-256 hash comparison in constant time
    legacy_candidate = hash_password_legacy(password)
    return secrets.compare_digest(legacy_candidate, stored_hash)


def needs_password_rehash(stored_hash: str) -> bool:
    """Return True if an existing account still uses the legacy SHA-256 format."""
    return not stored_hash.startswith(f"{PBKDF2_SCHEME}$")


# ---------------------------------------------------------------------------
# 2. Strict Login Identifier Sanitizer (Blocks SQLi & PostgREST Filter Injection)
# ---------------------------------------------------------------------------


def sanitize_login_identifier(raw: str) -> tuple[str, str]:
    """Validate and classify a login identifier without allowing PostgREST/SQL injection chars.

    Returns `(kind, normalized_value)` where `kind` is `"email"`, `"username"`, or `""` if invalid.
    """
    cleaned = str(raw or "").strip().lower()
    if not cleaned or len(cleaned) > 120:
        return "", ""
    if any(ch in FORBIDDEN_FILTER_CHARS for ch in cleaned):
        return "", ""
    if "@" in cleaned:
        if ".." in cleaned or not SAFE_EMAIL_RE.match(cleaned):
            return "", ""
        return "email", cleaned
    if not SAFE_USERNAME_RE.match(cleaned):
        return "", ""
    return "username", cleaned


# ---------------------------------------------------------------------------
# 3. Thread-Safe Sliding-Window Rate Limiter & Lockout Manager
# ---------------------------------------------------------------------------


class SlidingWindowLimiter:
    """Memory-bounded sliding-window rate limiter with automatic lockout and eviction."""

    def __init__(
        self,
        max_attempts: int,
        window_seconds: int,
        lockout_seconds: int = 0,
        max_tracked_keys: int = 5000,
    ) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self.lockout_seconds = lockout_seconds or window_seconds
        self.max_tracked_keys = max_tracked_keys
        self._lock = threading.Lock()
        self._events: dict[str, deque[float]] = {}
        self._locked_until: dict[str, float] = {}

    def _prune_unlocked(self, now: float) -> None:
        if len(self._events) <= self.max_tracked_keys and len(self._locked_until) <= self.max_tracked_keys:
            return
        cutoff = now - self.window_seconds
        stale_keys = [k for k, dq in self._events.items() if not dq or dq[-1] < cutoff]
        for k in stale_keys:
            self._events.pop(k, None)
        expired_locks = [k for k, until in self._locked_until.items() if until <= now]
        for k in expired_locks:
            self._locked_until.pop(k, None)
        # Hard cap safeguard against IP-spray memory exhaustion
        if len(self._events) > self.max_tracked_keys:
            for k in list(self._events.keys())[: len(self._events) - self.max_tracked_keys // 2]:
                self._events.pop(k, None)

    def check(self, key: str) -> tuple[bool, int]:
        """Check whether `key` is allowed. Returns `(allowed, retry_after_seconds)`."""
        if not key:
            return True, 0
        now = time.monotonic()
        with self._lock:
            until = self._locked_until.get(key, 0.0)
            if until > now:
                return False, max(1, int(until - now))
            elif until:
                self._locked_until.pop(key, None)

            dq = self._events.get(key)
            if not dq:
                return True, 0
            cutoff = now - self.window_seconds
            while dq and dq[0] < cutoff:
                dq.popleft()
            if len(dq) >= self.max_attempts:
                retry = max(1, int(dq[0] + self.window_seconds - now))
                return False, retry
            return True, 0

    def record(self, key: str) -> tuple[bool, int]:
        """Record an attempt/failure and lock out if threshold is reached. Returns `(allowed, retry_after)`."""
        if not key:
            return True, 0
        now = time.monotonic()
        with self._lock:
            self._prune_unlocked(now)
            until = self._locked_until.get(key, 0.0)
            if until > now:
                return False, max(1, int(until - now))
            dq = self._events.setdefault(key, deque())
            cutoff = now - self.window_seconds
            while dq and dq[0] < cutoff:
                dq.popleft()
            dq.append(now)
            if len(dq) >= self.max_attempts:
                self._locked_until[key] = now + self.lockout_seconds
                return False, self.lockout_seconds
            return True, 0

    def hit(self, key: str) -> tuple[bool, int]:
        """Check and consume 1 request slot atomically (for HTTP/API/action throttling)."""
        if not key:
            return True, 0
        now = time.monotonic()
        with self._lock:
            self._prune_unlocked(now)
            until = self._locked_until.get(key, 0.0)
            if until > now:
                return False, max(1, int(until - now))
            dq = self._events.setdefault(key, deque())
            cutoff = now - self.window_seconds
            while dq and dq[0] < cutoff:
                dq.popleft()
            if len(dq) >= self.max_attempts:
                retry = max(1, int(dq[0] + self.window_seconds - now))
                return False, retry
            dq.append(now)
            return True, 0

    def reset(self, key: str) -> None:
        if not key:
            return
        with self._lock:
            self._events.pop(key, None)
            self._locked_until.pop(key, None)


def format_retry_duration(seconds: int) -> str:
    secs = max(1, int(seconds))
    mins, rem = divmod(secs, 60)
    if mins > 0:
        return f"{mins}m {rem}s" if rem else f"{mins}m"
    return f"{secs}s"


# Named application-layer limiters
LOGIN_FAILURE_LIMITER = SlidingWindowLimiter(max_attempts=5, window_seconds=300, lockout_seconds=300)
ADMIN_PIN_FAILURE_LIMITER = SlidingWindowLimiter(max_attempts=5, window_seconds=600, lockout_seconds=600)
REGISTER_RATE_LIMITER = SlidingWindowLimiter(max_attempts=5, window_seconds=900, lockout_seconds=900)
CHECKOUT_RATE_LIMITER = SlidingWindowLimiter(max_attempts=8, window_seconds=300, lockout_seconds=300)

# Network/ASGI anti-flood limiters (per client IP)
HTTP_DYNAMIC_LIMITER = SlidingWindowLimiter(max_attempts=120, window_seconds=60)
HTTP_STATIC_LIMITER = SlidingWindowLimiter(max_attempts=360, window_seconds=60)
WS_CONNECT_LIMITER = SlidingWindowLimiter(max_attempts=30, window_seconds=60)

MAX_HTTP_BODY_BYTES = 3 * 1024 * 1024  # 3 MB cap (allows product image uploads, blocks payload bombs)
MAX_CONCURRENT_WS_PER_IP = 15

STATIC_PATH_PREFIXES = ("/assets/", "/_next/", "/favicon", "/robots.txt", "/sitemap")
STATIC_EXTENSIONS = (".js", ".css", ".png", ".jpg", ".jpeg", ".webp", ".svg", ".ico", ".woff", ".woff2")


# ---------------------------------------------------------------------------
# 4. Pure ASGI Anti-Flood & Security Headers Middleware
# ---------------------------------------------------------------------------


def _extract_client_ip(scope: dict[str, Any]) -> str:
    headers = dict(scope.get("headers") or [])
    xff = headers.get(b"x-forwarded-for", b"").decode("latin-1", errors="ignore").strip()
    if xff:
        first_ip = xff.split(",")[0].strip()
        if first_ip:
            return first_ip[:64]
    real_ip = headers.get(b"x-real-ip", b"").decode("latin-1", errors="ignore").strip()
    if real_ip:
        return real_ip[:64]
    client = scope.get("client")
    if client and len(client) >= 1 and client[0]:
        return str(client[0])[:64]
    return "unknown"


def _is_https_scope(scope: dict[str, Any]) -> bool:
    if scope.get("scheme") == "https":
        return True
    headers = dict(scope.get("headers") or [])
    proto = headers.get(b"x-forwarded-proto", b"").decode("latin-1", errors="ignore").strip().lower()
    return proto == "https"


class SecurityAndRateLimitMiddleware:
    """Pure ASGI middleware enforcing per-IP anti-flood limits, body caps, and security headers."""

    def __init__(self, app: Any) -> None:
        self.app = app
        self._ws_lock = threading.Lock()
        self._active_ws_by_ip: dict[str, int] = {}
        configure_observability_logging()

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        scope_type = scope.get("type")
        if scope_type == "http":
            await self._handle_http(scope, receive, send)
            return
        if scope_type == "websocket":
            await self._handle_websocket(scope, receive, send)
            return
        await self.app(scope, receive, send)

    async def _send_plain_error(
        self, send: Any, status: int, body: bytes, extra_headers: list[tuple[bytes, bytes]] | None = None
    ) -> None:
        headers: list[tuple[bytes, bytes]] = [
            (b"content-type", b"text/plain; charset=utf-8"),
            (b"content-length", str(len(body)).encode("ascii")),
            (b"x-content-type-options", b"nosniff"),
            (b"x-frame-options", b"DENY"),
        ]
        if extra_headers:
            headers.extend(extra_headers)
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})

    async def _send_json(self, send: Any, status: int, data: dict[str, Any]) -> None:
        body = json.dumps(data).encode("utf-8")
        headers: list[tuple[bytes, bytes]] = [
            (b"content-type", b"application/json; charset=utf-8"),
            (b"content-length", str(len(body)).encode("ascii")),
            (b"cache-control", b"no-store"),
            (b"x-content-type-options", b"nosniff"),
            (b"x-frame-options", b"DENY"),
        ]
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})

    async def _handle_http(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        t0 = time.monotonic()
        ip = _extract_client_ip(scope)
        path = str(scope.get("path") or "/")
        method = str(scope.get("method") or "GET").upper()

        # 0. Dedicated `/health` observability endpoint (Render, Docker HEALTHCHECK, Caddy)
        if path in ("/health", "/healthz") and method in ("GET", "HEAD"):
            qs = (scope.get("query_string") or b"").decode("latin-1", errors="ignore")
            if "deep=1" in qs:
                from it_elective_project.services.supabase_client import probe_supabase_health_async

                db_ok, db_ms = await probe_supabase_health_async()
                payload = build_health_payload(db_ok=db_ok, db_latency_ms=db_ms)
                await self._send_json(send, 200 if db_ok else 503, payload)
            else:
                await self._send_json(send, 200, build_health_payload())
            return

        is_static = path.startswith(STATIC_PATH_PREFIXES) or path.lower().endswith(STATIC_EXTENSIONS)

        # 1. Per-IP sliding-window rate limit
        limiter = HTTP_STATIC_LIMITER if is_static else HTTP_DYNAMIC_LIMITER
        allowed, retry_after = limiter.hit(ip)
        if not allowed:
            record_http_request(rate_limited=True)
            log_event("warning", "http_rate_limited", ip=ip, method=method, path=path, retry_after=retry_after)
            await self._send_plain_error(
                send,
                429,
                b"Too many requests. Please slow down and try again shortly.",
                [(b"retry-after", str(retry_after).encode("ascii"))],
            )
            return

        record_http_request(rate_limited=False)

        # 2. Content-Length guard against oversized HTTP body bombs
        headers_map = dict(scope.get("headers") or [])
        cl_raw = headers_map.get(b"content-length", b"").decode("latin-1", errors="ignore").strip()
        if cl_raw.isdigit() and int(cl_raw) > MAX_HTTP_BODY_BYTES:
            log_event("warning", "http_payload_rejected", ip=ip, method=method, path=path, bytes=int(cl_raw))
            await self._send_plain_error(send, 413, b"Request payload too large.")
            return

        is_https = _is_https_scope(scope)
        captured_status = 200

        async def send_with_security_headers(message: dict[str, Any]) -> None:
            nonlocal captured_status
            if message.get("type") == "http.response.start":
                captured_status = int(message.get("status", 200))
                resp_headers = list(message.get("headers") or [])
                existing_names = {h[0].lower() for h in resp_headers}
                defaults: list[tuple[bytes, bytes]] = [
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"strict-origin-when-cross-origin"),
                    (b"permissions-policy", b"camera=(), microphone=(), geolocation=(self)"),
                    (b"x-xss-protection", b"1; mode=block"),
                ]
                if is_https:
                    defaults.append(
                        (b"strict-transport-security", b"max-age=31536000; includeSubDomains")
                    )
                for h_name, h_val in defaults:
                    if h_name not in existing_names:
                        resp_headers.append((h_name, h_val))
                message = {**message, "headers": resp_headers}
            await send(message)

        await self.app(scope, receive, send_with_security_headers)
        if not is_static and path != "/ping":
            elapsed_ms = round((time.monotonic() - t0) * 1000.0, 1)
            log_event(
                "warning" if captured_status >= 400 else "info",
                "http_request",
                method=method,
                path=path,
                status=captured_status,
                latency_ms=elapsed_ms,
                ip=ip,
            )

    async def _handle_websocket(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        ip = _extract_client_ip(scope)
        allowed, _ = WS_CONNECT_LIMITER.hit(ip)
        if not allowed:
            log_event("warning", "ws_rate_limited", ip=ip)
            await send({"type": "websocket.close", "code": 1008})
            return

        with self._ws_lock:
            cur = self._active_ws_by_ip.get(ip, 0)
            if cur >= MAX_CONCURRENT_WS_PER_IP:
                over_limit = True
            else:
                self._active_ws_by_ip[ip] = cur + 1
                over_limit = False

        if over_limit:
            log_event("warning", "ws_concurrency_exceeded", ip=ip, limit=MAX_CONCURRENT_WS_PER_IP)
            await send({"type": "websocket.close", "code": 1008})
            return

        record_ws_delta(1)
        try:
            await self.app(scope, receive, send)
        finally:
            record_ws_delta(-1)
            with self._ws_lock:
                rem = self._active_ws_by_ip.get(ip, 1) - 1
                if rem <= 0:
                    self._active_ws_by_ip.pop(ip, None)
                else:
                    self._active_ws_by_ip[ip] = rem
