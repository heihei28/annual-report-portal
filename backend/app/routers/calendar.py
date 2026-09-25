from datetime import date as Date
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from ..auth.deps import CurrentUser, get_current_user, require_roles
from ..services.calendar_service import get_range
from ..supabase_client import supabase_admin as sb

router = APIRouter(prefix="/api/calendar", tags=["calendar"])


@router.get("")
def calendar_range(start: Date = Query(...), end: Date = Query(...),
                   user: CurrentUser = Depends(get_current_user)):
    if (end - start).days > 120:
        raise HTTPException(400, "Range too large (max about 4 months)")
    return get_range(user, start.isoformat(), end.isoformat())


class NoteIn(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    note_type: Literal["exam", "deadline", "holiday", "other"] = "other"
    start_date: Date
    end_date: Optional[Date] = None
    description: Optional[str] = Field(None, max_length=500)
    department: Optional[str] = None


@router.post("/notes")
def create_note(body: NoteIn, user: CurrentUser = Depends(require_roles("hod", "admin"))):
    if user.role == "hod":
        did = user.department_id
    else:
        if not body.department:
            raise HTTPException(400, "Choose a department")
        rows = sb.table("departments").select("id").eq("code", body.department.upper()).limit(1).execute().data
        if not rows:
            raise HTTPException(404, "Department not found")
        did = rows[0]["id"]
    if body.end_date and body.end_date < body.start_date:
        raise HTTPException(400, "End date must be on or after the start date")
    return sb.table("calendar_notes").insert({
        "department_id": did, "title": body.title.strip(), "note_type": body.note_type,
        "start_date": body.start_date.isoformat(),
        "end_date": body.end_date.isoformat() if body.end_date else None,
        "description": (body.description or "").strip() or None, "created_by": user.id,
    }).execute().data[0]


@router.delete("/notes/{note_id}")
def delete_note(note_id: int, user: CurrentUser = Depends(require_roles("hod", "admin"))):
    rows = sb.table("calendar_notes").select("id,department_id").eq("id", note_id).limit(1).execute().data
    if not rows:
        raise HTTPException(404, "Not found")
    if user.role != "admin" and rows[0]["department_id"] != user.department_id:
        raise HTTPException(403, "This entry belongs to another department")
    sb.table("calendar_notes").delete().eq("id", note_id).execute()
    return {"deleted": True}