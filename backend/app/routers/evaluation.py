from datetime import date as Date
from typing import Literal, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ..auth.deps import CurrentUser, require_roles
from ..services import evaluation as E

router = APIRouter(prefix="/api/evaluation", tags=["evaluation"])
STAFF = require_roles("faculty", "hod", "admin")


@router.get("/options")
def options(user: CurrentUser = Depends(STAFF)):
    return E.options(user)


@router.get("/interventions")
def list_interventions(user: CurrentUser = Depends(STAFF)):
    return E.list_all(user)


class CreateIn(BaseModel):
    name: str = Field(min_length=3, max_length=120)
    description: Optional[str] = Field(None, max_length=500)
    role_code: str = Field(min_length=1, max_length=60)
    department_id: Optional[int] = None          # admins only; everyone else uses their own department
    starts_on: Optional[Date] = None
    ends_on: Optional[Date] = None


@router.post("/interventions")
def create(body: CreateIn, user: CurrentUser = Depends(STAFF)):
    return E.create(user, body.model_dump(mode="json"))


class MembersIn(BaseModel):
    roll_nos: list[str] = Field(min_length=1, max_length=E.MAX_MEMBERS)
    group: Literal["treatment", "comparison"]


@router.post("/interventions/{iid}/members")
def add_members(iid: int, body: MembersIn, user: CurrentUser = Depends(STAFF)):
    return E.add_members(E.get_for(user, iid), body.roll_nos, body.group)


class SnapshotIn(BaseModel):
    phase: Literal["pre", "post"]


@router.post("/interventions/{iid}/snapshot")
def snapshot(iid: int, body: SnapshotIn, user: CurrentUser = Depends(STAFF)):
    return E.take_snapshot(E.get_for(user, iid), body.phase)


@router.get("/interventions/{iid}/report")
def report(iid: int, user: CurrentUser = Depends(STAFF)):
    return E.report(E.get_for(user, iid))