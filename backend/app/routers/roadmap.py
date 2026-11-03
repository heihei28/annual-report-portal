from typing import Literal, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..auth.deps import CurrentUser, get_current_user, require_roles
from ..services import roadmap as R
from ..services.notify import people_names
from ..supabase_client import supabase_admin as sb
from .competency import resolve_student

router = APIRouter(prefix="/api/roadmap", tags=["roadmap"])


@router.get("")
def get_roadmap(student_id: Optional[UUID] = None, user: CurrentUser = Depends(get_current_user)):
    st = resolve_student(user, student_id)
    rm, items = R.get_active(st["id"])
    names = people_names([st["id"]] + ([rm["created_by"]] if rm else []))
    return {
        "student": {"id": st["id"], "full_name": names.get(st["id"]), "roll_no": st["roll_no"]},
        "roadmap": {**rm, "created_by": names.get(rm["created_by"])} if rm else None,
        "items": items,
        "progress": R.progress(items),
    }


class GenerateIn(BaseModel):
    student_id: Optional[UUID] = None
    role_code: str = Field(min_length=1, max_length=60)
    weekly_hours: int = Field(6, ge=2, le=20)
    weeks: int = Field(12, ge=4, le=24)


@router.post("/generate")
def generate(body: GenerateIn,
             user: CurrentUser = Depends(require_roles("student", "faculty", "hod", "admin"))):
    st = resolve_student(user, body.student_id)   # dept / ownership check
    return {"id": R.create_roadmap(user, st, body.role_code, body.weekly_hours, body.weeks)}


class StatusIn(BaseModel):
    status: Literal["todo", "in_progress", "done"]


@router.patch("/items/{item_id}")
def update_item(item_id: int, body: StatusIn, user: CurrentUser = Depends(get_current_user)):
    rows = sb.table("roadmap_items").select("id,roadmap_id").eq("id", item_id).limit(1).execute().data
    if not rows:
        raise HTTPException(404, "Item not found")
    rm = sb.table("roadmaps").select("id,student_id,status").eq("id", rows[0]["roadmap_id"]).limit(1).execute().data[0]
    st = sb.table("students").select("id,department_id").eq("id", rm["student_id"]).limit(1).execute().data[0]
    R.assert_can_edit(user, st)
    if rm["status"] != "active":
        raise HTTPException(400, "This roadmap has been replaced by a newer one")
    R.set_item_status(item_id, body.status)
    return {"status": body.status}