import time
import uuid
from collections import defaultdict, deque
from typing import Deque, Dict
from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware


class SecurityHeadersAndTraceMiddleware(BaseHTTPMiddleware):
    """
    Attaches correlation IDs (X-Request-ID), execution timing (X-Process-Time-Ms),
    and production OWASP security response headers to every HTTP response.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        req_id = request.headers.get("X-Request-ID") or f"fg-req-{uuid.uuid4().hex[:12]}"
        request.state.request_id = req_id
        start_time = time.perf_counter()

        response: Response = await call_next(request)

        elapsed_ms = (time.perf_counter() - start_time) * 1000.0
        response.headers["X-Request-ID"] = req_id
        response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.2f}"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        return response


class SlidingWindowRateLimitMiddleware(BaseHTTPMiddleware):
    """
    In-memory sliding-window rate limiter protecting authentication and external
    developer endpoints against brute-force and automated flood attacks.
    """

    def __init__(self, app, max_requests: int = 180, window_seconds: int = 60):
        super().__init__(app)
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._buckets: Dict[str, Deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next) -> Response:
        path = request.url.path
        if path.startswith("/api/v1/auth/") or path.startswith("/api/v1/developer/"):
            client_ip = request.client.host if request.client else "127.0.0.1"
            api_key = request.headers.get("X-API-Key", "")
            bucket_key = f"{client_ip}:{api_key[:16]}:{path}"

            now = time.time()
            dq = self._buckets[bucket_key]
            while dq and dq[0] < now - self.window_seconds:
                dq.popleft()

            if len(dq) >= self.max_requests:
                return JSONResponse(
                    status_code=429,
                    content={
                        "detail": "Rate limit exceeded. Please throttle requests and retry shortly.",
                        "retry_after_seconds": self.window_seconds,
                    },
                    headers={
                        "Retry-After": str(self.window_seconds),
                        "X-RateLimit-Limit": str(self.max_requests),
                        "X-RateLimit-Remaining": "0",
                    },
                )

            dq.append(now)
            remaining = max(0, self.max_requests - len(dq))
            response = await call_next(request)
            response.headers["X-RateLimit-Limit"] = str(self.max_requests)
            response.headers["X-RateLimit-Remaining"] = str(remaining)
            return response

        return await call_next(request)
