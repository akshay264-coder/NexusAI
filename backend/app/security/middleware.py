import json
import logging
import time
import uuid
from collections import defaultdict, deque
from typing import Deque, Dict
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from backend.app.core.config import settings

logger = logging.getLogger("nexusai.access")
if not logger.handlers:
    handler = logging.StreamHandler()
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


class SecurityAndObservabilityMiddleware(BaseHTTPMiddleware):
    """Applies request IDs, structured JSON logging, rate limiting, size checks, and HTTP security headers."""

    def __init__(self, app):
        super().__init__(app)
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id
        t0 = time.perf_counter()

        # 1. Request Size Guard
        content_len = request.headers.get("content-length")
        if content_len:
            try:
                if int(content_len) > settings.MAX_REQUEST_SIZE_BYTES:
                    return Response(
                        content=json.dumps({"detail": "Request payload exceeds maximum limit."}),
                        status_code=413,
                        media_type="application/json",
                        headers={"X-Request-ID": request_id},
                    )
            except ValueError:
                pass

        # 2. Sliding-Window Rate Limiting (skip health readiness endpoints)
        path = request.url.path
        if not path.endswith("/health") and not path.endswith("/health/ready"):
            client_ip = request.client.host if request.client else "unknown"
            now = time.time()
            window = self._hits[client_ip]
            while window and now - window[0] > 60.0:
                window.popleft()
            if len(window) >= settings.RATE_LIMIT_REQUESTS_PER_MINUTE:
                return Response(
                    content=json.dumps({"detail": "Rate limit exceeded. Retry shortly."}),
                    status_code=429,
                    media_type="application/json",
                    headers={"X-Request-ID": request_id, "Retry-After": "60"},
                )
            window.append(now)

        # 3. Execute request
        response = await call_next(request)
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)

        # 4. Security Headers & Correlation Headers
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Process-Time-Ms"] = str(elapsed_ms)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if "/auth/" in path:
            response.headers["Cache-Control"] = "no-store"

        # 5. Structured JSON Access Log (never log passwords, tokens, or request bodies)
        log_record = {
            "event": "http_request",
            "request_id": request_id,
            "method": request.method,
            "path": path,
            "status_code": response.status_code,
            "latency_ms": elapsed_ms,
        }
        logger.info(json.dumps(log_record))
        return response
