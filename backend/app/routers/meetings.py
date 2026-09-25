from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..auth.deps import CurrentUser, get_current_user
from ..services.notify import notify, people_names
from ..supabase_client import supabase_admin as sb
from datetime import datetime, timezone

router = APIRouter(prefix="/api", tags=["meetings"])


def enrich_meetings(rows):
    nm = people_names([r["student_id"] for r in rows] + [r["organizer_id"] for r in rows])
    return [{**r, "student_name": nm.get(r["student_id"]),
             "organizer_name": nm.get(r["organizer_id"])} for r in rows]


def get_meeting(meeting_id: int):
    rows = sb.table("meetings").select("*").eq("id", meeting_id).limit(1).execute().data
    if not rows:
        raise HTTPException(404, "Meeting not found")
    return rows[0]


@router.get("/meetings")
def list_meetings(user: CurrentUser = Depends(get_current_user)):
    q = sb.table("meetings").select("*")
    if user.role == "student":
        q = q.eq("student_id", user.id)
    elif user.role == "parent":
        q = q.eq("parent_id", user.id)
    elif user.role in ("faculty", "hod"):
        q = q.eq("organizer_id", user.id)
    rows = q.order("scheduled_at").limit(200).execute().data
    return enrich_meetings(rows)


class RespondIn(BaseModel):
    response: Literal["accept", "reschedule"]
    note: Optional[str] = None


@router.patch("/meetings/{meeting_id}/respond")
def respond(meeting_id: int, body: RespondIn, user: CurrentUser = Depends(get_current_user)):
    m = get_meeting(meeting_id)
    if user.id not in (m["student_id"], m["parent_id"]):
        raise HTTPException(403, "This meeting is not yours")
    if m["status"] not in ("pending", "accepted"):
        raise HTTPException(400, "This meeting can no longer be changed")

    new_status = "accepted" if body.response == "accept" else "reschedule_requested"
    sb.table("meetings").update({
        "status": new_status, "response_note": body.note,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }).eq("id", meeting_id).execute()

    who = user.full_name or "The student"
    title = f"{who} accepted the meeting" if new_status == "accepted" \
        else f"{who} asked for another time"
    notify([m["organizer_id"]], title, body.note, "meeting_response", user.id,
           f"/alerts/{m['alert_id']}" if m["alert_id"] else "/meetings",
           {"meeting_id": meeting_id})
    return {"status": new_status}


@router.patch("/meetings/{meeting_id}/complete")
def complete(meeting_id: int, user: CurrentUser = Depends(get_current_user)):
    m = get_meeting(meeting_id)
    if user.role != "admin" and user.id != m["organizer_id"]:
        raise HTTPException(403, "Only the organiser can complete this meeting")
    sb.table("meetings").update({
        "status": "completed", "updated_at": datetime.now(timezone.utc).isoformat(),
    }).eq("id", meeting_id).execute()
    return {"status": "completed"}