from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from ..auth.deps import CurrentUser, require_roles
from ..services import cohort as K

router = APIRouter(prefix="/api/cohort", tags=["cohort"])
STAFF = require_roles("faculty", "hod", "admin")


@router.get("/clusters")
def clusters(role_code: str, department_id: Optional[int] = None, user: CurrentUser = Depends(STAFF)):
    return K.clusters(K.scope(user, department_id), role_code)


@router.get("/mentors/suggest")
def suggest(role_code: str, department_id: Optional[int] = None,
            capacity: int = Query(2, ge=1, le=3), mentee_below: int = Query(60, ge=10, le=95),
            user: CurrentUser = Depends(STAFF)):
    return K.suggest_mentors(K.scope(user, department_id), role_code, capacity, mentee_below)


class PairIn(BaseModel):
    mentee_id: str
    mentor_id: str
    skill_codes: list[str] = []


class ConfirmIn(BaseModel):
    role_code: str
    department_id: Optional[int] = None
    pairs: list[PairIn] = Field(min_length=1, max_length=40)
    consent_confirmed: bool


@router.post("/mentors/confirm")
def confirm(body: ConfirmIn, user: CurrentUser = Depends(STAFF)):
    return K.confirm_pairs(user, K.scope(user, body.department_id), body.role_code,
                           [p.model_dump() for p in body.pairs], body.consent_confirmed)


@router.get("/mentors/pairs")
def pairs(department_id: Optional[int] = None, user: CurrentUser = Depends(STAFF)):
    return K.list_pairs(K.scope(user, department_id))


@router.post("/mentors/pairs/{pair_id}/end")
def end(pair_id: int, department_id: Optional[int] = None, user: CurrentUser = Depends(STAFF)):
    return K.end_pair(K.scope(user, department_id), pair_id)