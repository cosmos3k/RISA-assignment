"""Evaluator access protection for a public deployment.

If ACCESS_CODE is set on the server:
  * every write request (POST/PUT/PATCH/DELETE under /api/) needs the header  X-Access-Code: <code>
  * the AI copilot chat / task-confirm endpoints need it too
  * GET requests (all dashboards) stay open, so evaluators can browse without a code and enter it once to edit.
If ACCESS_CODE is empty (local development) nothing is restricted.
Pure calculators that never store anything (POST /api/planner/calc) are exempt.
"""
import hmac
import time
from collections import deque

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from .. import config

router = APIRouter(prefix="/api/access", tags=["access"])
WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
EXEMPT_WRITES = {"/api/planner/calc", "/api/copilot/tasks/cancel"}  # cancel only discards an unsaved proposal
_writes: dict[str, deque] = {}
WRITES_PER_MINUTE = 120


def code_ok(request: Request) -> bool:
    if not config.ACCESS_CODE:
        return True
    return hmac.compare_digest(request.headers.get("x-access-code", "").encode(), config.ACCESS_CODE.encode())


def client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "local")


async def write_guard(request: Request, call_next):
    path = request.url.path
    if request.method in WRITE_METHODS and path.startswith("/api/") and path not in EXEMPT_WRITES:
        if not code_ok(request):
            return JSONResponse({"detail": {"code": "access_required", "message": "This deployment is read-only until you enter the evaluator access code (top-right of the app)."}}, status_code=401)
        if config.ACCESS_CODE:  # throttle only on a protected (public) deployment; local development is unrestricted
            now, q = time.time(), _writes.setdefault(client_ip(request), deque())
            while q and now - q[0] > 60:
                q.popleft()
            if len(q) >= WRITES_PER_MINUTE:
                return JSONResponse({"detail": "Too many changes in a short time. Please wait a minute."}, status_code=429, headers={"Retry-After": "60"})
            q.append(now)
    return await call_next(request)


@router.get("/status")
def status(request: Request):
    """Tells the UI whether editing is locked and whether the browser's stored code is accepted. Never reveals the code."""
    return {"write_protected": bool(config.ACCESS_CODE), "authorized": code_ok(request)}


@router.post("/verify")
def verify(request: Request):
    """Lets the UI validate a code before storing it (POST so it passes through the same guard)."""
    return {"ok": True}
