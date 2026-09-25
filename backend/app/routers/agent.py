from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..auth.deps import CurrentUser, get_current_user
from ..services.agent import cancel_action, confirm_action, run_agent
from ..services.gemini import _rate_ok

router = APIRouter(prefix="/api/agent", tags=["agent"])


class Msg(BaseModel):
    role: Literal["user", "assistant"]
    text: str = Field(max_length=4000)


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    history: list[Msg] = Field(default_factory=list, max_length=20)


@router.post("/chat")
def chat(body: ChatIn, user: CurrentUser = Depends(get_current_user)):
    if not _rate_ok(user.id):  # shares the 30-per-hour AI limit with the other AI features
        raise HTTPException(429, "You have reached the AI limit for this hour. Please try again later.")
    return run_agent(user, body.message.strip(), [m.model_dump() for m in body.history])


@router.post("/actions/{action_id}/confirm")
def confirm(action_id: UUID, user: CurrentUser = Depends(get_current_user)):
    return confirm_action(user, action_id)


@router.post("/actions/{action_id}/cancel")
def cancel(action_id: UUID, user: CurrentUser = Depends(get_current_user)):
    return cancel_action(user, action_id)