from datetime import date as Date
from typing import Literal, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ..auth.deps import CurrentUser, require_roles
from ..services import kanban as K

router = APIRouter(prefix="/api/kanban", tags=["kanban"])
STAFF = ("faculty", "hod", "admin")


@router.get("/boards")
def boards(user: CurrentUser = Depends(require_roles(*STAFF))):
    return K.list_boards(user)


@router.get("/boards/{board_id}")
def board(board_id: int, user: CurrentUser = Depends(require_roles(*STAFF))):
    return K.board_detail(user, board_id)


@router.get("/boards/{board_id}/assignees")
def assignees(board_id: int, user: CurrentUser = Depends(require_roles(*STAFF))):
    b = K.load_board(user, board_id)
    return K.assignable_users(user, b)


class CardIn(BaseModel):
    column_id: int
    title: str = Field(min_length=1, max_length=140)
    description: Optional[str] = Field(None, max_length=500)
    assignee_id: Optional[str] = None
    due_date: Optional[Date] = None
    priority: Literal["low", "normal", "high"] = "normal"
    source: Literal["manual", "alert", "report"] = "manual"
    link: Optional[str] = None


def _dump(body: BaseModel):
    d = body.model_dump()
    if d.get("due_date"):
        d["due_date"] = d["due_date"].isoformat()
    return d


@router.post("/boards/{board_id}/cards")
def create_card(board_id: int, body: CardIn, user: CurrentUser = Depends(require_roles(*STAFF))):
    return K.create_card(user, board_id, _dump(body))


class MoveIn(BaseModel):
    column_id: Optional[int] = None
    position: int


@router.patch("/cards/{card_id}/move")
def move(card_id: int, body: MoveIn, user: CurrentUser = Depends(require_roles(*STAFF))):
    return K.move_card(user, card_id, body.column_id, body.position)


class UpdateIn(BaseModel):
    title: Optional[str] = Field(None, max_length=140)
    description: Optional[str] = Field(None, max_length=500)
    assignee_id: Optional[str] = None
    due_date: Optional[Date] = None
    priority: Optional[Literal["low", "normal", "high"]] = None


@router.patch("/cards/{card_id}")
def update(card_id: int, body: UpdateIn, user: CurrentUser = Depends(require_roles(*STAFF))):
    return K.update_card(user, card_id, _dump(body))


@router.delete("/cards/{card_id}")
def delete(card_id: int, user: CurrentUser = Depends(require_roles(*STAFF))):
    return K.delete_card(user, card_id)


class QuickTaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=140)
    due_date: Optional[Date] = None
    link: Optional[str] = None
    description: Optional[str] = Field(None, max_length=500)
    source: Literal["manual", "alert", "report"] = "manual"


@router.post("/quick-task")
def quick_task(body: QuickTaskIn, user: CurrentUser = Depends(require_roles(*STAFF))):
    d = _dump(body)
    return K.quick_task(user, d["title"], d.get("due_date"), d.get("link"), d.get("description"), d["source"])