from collections import defaultdict, deque
from threading import Lock
from time import monotonic
from fastapi import HTTPException, Request
from app.core.config import RATE_LIMIT_PER_MINUTE

_hits: dict[str, deque[float]] = defaultdict(deque)
_lock = Lock()
_last_prune = monotonic()


def _client_key(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
    if forwarded:
        return forwarded
    return request.client.host if request.client else "unknown"


def check_rate_limit(request: Request, limit: int | None = None):
    global _last_prune
    max_hits = limit if limit is not None else RATE_LIMIT_PER_MINUTE
    # Scope buckets per client + endpoint path so browsing GET routes never exhausts POST limits
    key = f"{_client_key(request)}:{request.method}:{request.url.path}"
    now = monotonic()
    with _lock:
        if now - _last_prune > 120:
            stale = [k for k, dq in _hits.items() if not dq or now - dq[-1] > 60]
            for k in stale:
                _hits.pop(k, None)
            _last_prune = now
        q = _hits[key]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= max_hits:
            raise HTTPException(status_code=429, detail="Rate limit exceeded")
        q.append(now)
