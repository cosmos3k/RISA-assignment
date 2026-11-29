"""AI copilot HTTP API. Same-origin, protected by an optional evaluator access code and a per-client rate limit."""
import hmac

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from .. import config
from ..services import copilot as C

router = APIRouter(prefix="/api/copilot", tags=["copilot"])


def guard(request: Request):
    """Evaluator access protection (set COPILOT_ACCESS_CODE on the server to require a code) + rate limiting."""
    if config.COPILOT_ACCESS_CODE:
        sent = request.headers.get("x-access-code", "")
        if not hmac.compare_digest(sent.encode(), config.COPILOT_ACCESS_CODE.encode()):
            raise HTTPException(401, "Access code required for the AI copilot.")
    fwd = request.headers.get("x-forwarded-for", "")
    client = (fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "local"))
    try:
        C.check_rate(client)
    except C.CopilotError as e:
        raise HTTPException(e.status, e.message, headers={"Retry-After": str(e.retry_after or 60)})


def access_only(request: Request):
    if config.COPILOT_ACCESS_CODE and not hmac.compare_digest(request.headers.get("x-access-code", "").encode(), config.COPILOT_ACCESS_CODE.encode()):
        raise HTTPException(401, "Access code required for the AI copilot.")


class Msg(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: str
    content: str = Field(max_length=4000)


class ChatIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    messages: list[Msg] = Field(min_length=1, max_length=40)


class ConfirmIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    proposal_id: str = Field(min_length=4, max_length=40)
    title: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = Field(None, max_length=2000)
    owner_id: str | None = None
    priority: str | None = Field(None, pattern="^(low|medium|high)$")
    due_date: str | None = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    campaign_id: str | None = None
    opportunity_id: str | None = None


class CancelIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    proposal_id: str = Field(min_length=4, max_length=40)


def _http(e: C.CopilotError):
    return HTTPException(e.status, {"code": e.code, "message": e.message, "retry_after": e.retry_after})


@router.get("/status")
def status():
    """Never reveals the key. The core app works regardless of this."""
    return C.status()


@router.post("/chat", dependencies=[Depends(guard)])
def chat(body: ChatIn):
    try:
        return C.chat([m.model_dump() for m in body.messages])
    except C.CopilotError as e:
        raise _http(e)


@router.post("/tasks/confirm", dependencies=[Depends(access_only)])
def confirm(body: ConfirmIn):
    edits = body.model_dump(exclude_unset=True, exclude={"proposal_id"})
    try:
        return C.confirm_proposal(body.proposal_id, edits)
    except C.CopilotError as e:
        raise _http(e)


@router.post("/tasks/cancel", dependencies=[Depends(access_only)])
def cancel(body: CancelIn):
    return C.cancel_proposal(body.proposal_id)
