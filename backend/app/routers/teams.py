from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ..auth.deps import CurrentUser, require_roles
from ..services import cohort as K
from ..services import teams as TS

router = APIRouter(prefix="/api/teams", tags=["teams"])
STAFF = require_roles("faculty", "hod", "admin")


class PlanIn(BaseModel):
    role_code: str = Field(min_length=1, max_length=60)
    department_id: Optional[int] = None
    team_size: int = Field(4, ge=2, le=6)
    year: Optional[int] = Field(None, ge=1, le=4)
    roll_nos: Optional[list[str]] = Field(None, max_length=TS.MAX_STUDENTS)
    avoid: list[list[str]] = Field(default_factory=list, max_length=30)
    together: list[list[str]] = Field(default_factory=list, max_length=30)


@router.post("/plan")
def make_plan(body: PlanIn, user: CurrentUser = Depends(STAFF)):
    return TS.plan(K.scope(user, body.department_id), body.role_code, body.team_size, body.year,
                   body.roll_nos, body.avoid, body.together)


class Member(BaseModel):
    student_id: str
    team: int = Field(ge=0, le=40)


class SaveIn(BaseModel):
    name: str = Field(min_length=3, max_length=80)
    role_code: str = Field(min_length=1, max_length=60)
    department_id: Optional[int] = None
    team_size: int = Field(4, ge=2, le=6)
    year: Optional[int] = None
    assignment: list[Member] = Field(min_length=4, max_length=TS.MAX_STUDENTS)


@router.post("/plans")
def save(body: SaveIn, user: CurrentUser = Depends(STAFF)):
    return TS.save_plan(user, K.scope(user, body.department_id), body.name, body.role_code,
                        body.team_size, body.year, [m.model_dump() for m in body.assignment])


@router.get("/plans")
def plans(department_id: Optional[int] = None, user: CurrentUser = Depends(STAFF)):
    return TS.list_plans(K.scope(user, department_id))