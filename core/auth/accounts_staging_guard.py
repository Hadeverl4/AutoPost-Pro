"""Single-process staging safeguards; not suitable for multi-worker production."""
import collections
import threading
import time
from urllib.parse import urlsplit

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse


class AccountsStagingGuard(BaseHTTPMiddleware):
    def __init__(self, app, *, public_origin):
        super().__init__(app)
        parts = urlsplit(public_origin)
        if parts.scheme != "https" or not parts.netloc or parts.path not in ("", "/") or parts.query or parts.fragment:
            raise ValueError("An explicit HTTPS public origin is required.")
        self.origin = public_origin.rstrip("/")
        self.lock = threading.Lock()
        self.attempts = collections.defaultdict(collections.deque)

    async def dispatch(self, request, call_next):
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            if request.headers.get("origin", "") != self.origin:
                return JSONResponse({"detail": "Same-origin request required."}, status_code=403)
        if request.method == "POST" and request.url.path in {"/api/auth/login", "/api/auth/register"}:
            # The tunnel usually presents one loopback peer for every visitor.
            # Limit each account AND total authentication traffic; never trust
            # client-supplied forwarded-IP headers for enforcement.
            endpoint = request.url.path
            account = ""
            try:
                payload = await request.json()
                account = str(payload.get("email", "")).strip().lower()[:255]
            except (ValueError, AttributeError, TypeError):
                pass
            now = time.monotonic()
            with self.lock:
                keys = [(endpoint, "total", "*")]
                if account:
                    keys.append((endpoint, "account", account))
                limits = (120 if endpoint.endswith("login") else 30, 8 if endpoint.endswith("login") else 3)
                for key, limit in zip(keys, limits):
                    queue = self.attempts[key]
                    while queue and now - queue[0] > 900:
                        queue.popleft()
                    if len(queue) >= limit:
                        return JSONResponse({"detail": "Too many authentication requests."},
                                            status_code=429, headers={"Retry-After": "900"})
                for key in keys:
                    self.attempts[key].append(now)
                if len(self.attempts) > 4096:
                    for key in list(self.attempts):
                        if key[1] != "total" and (not self.attempts[key] or now - self.attempts[key][-1] > 900):
                            del self.attempts[key]
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response
