"""Optional bearer token and a per-client limit for the assistant endpoint."""

from __future__ import annotations

import hmac
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

from etl.config import settings


def require_token(request: Request) -> None:
    """Open when API_AUTH_TOKEN is empty (local use); otherwise every data route needs it."""
    if not settings.api_auth_token:
        return
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    valid = scheme.lower() == "bearer" and hmac.compare_digest(
        token.encode(), settings.api_auth_token.encode()
    )
    if not valid:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "A valid bearer token is required",
            headers={"WWW-Authenticate": "Bearer"},
        )


class RateLimiter:
    """Sliding window per client address. Protects the paid API from loops."""

    def __init__(self, limit: int = 20, window: float = 60) -> None:
        self.limit, self.window = limit, window
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def __call__(self, request: Request) -> None:
        client = request.client.host if request.client else "unknown"
        now = time.monotonic()
        with self._lock:
            hits = self._hits[client]
            while hits and hits[0] <= now - self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                raise HTTPException(
                    status.HTTP_429_TOO_MANY_REQUESTS,
                    f"Limit of {self.limit} questions per minute reached. Try again shortly.",
                    headers={"Retry-After": str(int(self.window))},
                )
            hits.append(now)


assistant_limit = RateLimiter()
