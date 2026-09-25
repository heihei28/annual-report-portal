from datetime import datetime, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..auth.deps import CurrentUser, require_roles
from ..services.alert_engine import scan
from ..services.notify import notify, people_names
from ..supabase_client import supabase_admin as sb
from .meetings import enrich_meetings

router = APIRouter(prefix="/api", tags=["alerts"])
STAFF = ("faculty", "hod", "admin")


def load_alert(alert_id: int, user: CurrentUser):
    rows = sb.table("alerts").select("*").eq("id", alert_id).limit(1).execute().data
    if not rows:
        raise HTTPException(404, "Alert not found")
    a = rows[0]
    if user.role != "admin" and user.department_id != a["department_id"]:
        raise HTTPException(403, "This alert belongs to another department")
    return a


@router.post("/alerts/scan")
def run_scan(user: CurrentUser = Depends(require_roles(*STAFF))):
    return scan(None if user.role == "admin" else user.department_id)


@router.get("/alerts")
def list_alerts(status: str = "active", scope: str = "mine",
                user: CurrentUser = Depends(require_roles(*STAFF))):
    q = sb.table("alerts").select("*")
    if user.role != "admin":
        q = q.eq("department_id", user.department_id)
    if user.role == "faculty" and scope == "mine":
        q = q.eq("assigned_to", user.id)
    if status == "active":
        q = q.in_("status", ["open", "actioned"])
    elif status != "all":
        q = q.eq("status", status)
    rows = q.order("risk_score", desc=True).limit(200).execute().data

    ids = [r["student_id"] for r in rows]
    st = {}
    for i in range(0, len(ids), 50):
        for s in sb.table("students").select("id,roll_no,year").in_("id", ids[i:i + 50]).execute().data:
            st[s["id"]] = s
    nm = people_names(ids + [r["assigned_to"] for r in rows])
    return [{**r, "roll_no": st[r["student_id"]]["roll_no"], "year": st[r["student_id"]]["year"],
             "student_name": nm.get(r["student_id"]), "assigned_name": nm.get(r["assigned_to"])}
            for r in rows]


@router.get("/alerts/{alert_id}")
def alert_detail(alert_id: int, user: CurrentUser = Depends(require_roles(*STAFF))):
    a = load_alert(alert_id, user)
    sid = a["student_id"]
    st = sb.table("students").select("roll_no,year,section").eq("id", sid).limit(1).execute().data[0]
    parents = sb.table("parent_student_link").select("parent_id").eq("student_id", sid).execute().data
    actions = (sb.table("alert_actions").select("*").eq("alert_id", alert_id)
               .order("created_at", desc=True).execute().data)
    meetings = (sb.table("meetings").select("*").eq("alert_id", alert_id)
                .order("created_at", desc=True).execute().data)
    nm = people_names([sid, a["assigned_to"]] + [x["taken_by"] for x in actions])
    return {
        "alert": {**a, "roll_no": st["roll_no"], "year": st["year"],
                  "student_name": nm.get(sid), "assigned_name": nm.get(a["assigned_to"])},
        "has_parent": len(parents) > 0,
        "actions": [{**x, "actor_name": nm.get(x["taken_by"])} for x in actions],
        "meetings": enrich_meetings(meetings),
    }


class MeetingIn(BaseModel):
    scheduled_at: datetime
    location: str = "Faculty cabin"
    agenda: Optional[str] = None


class ActionIn(BaseModel):
    actions: list[Literal["notify_student", "notify_parent", "schedule_meeting",
                          "escalate", "resolve", "dismiss"]]
    note: Optional[str] = None
    meeting: Optional[MeetingIn] = None


@router.post("/alerts/{alert_id}/actions")
def take_actions(alert_id: int, body: ActionIn,
                 user: CurrentUser = Depends(require_roles(*STAFF))):
    a = load_alert(alert_id, user)
    acts = set(body.actions)
    if not acts:
        raise HTTPException(400, "Choose at least one action")
    if "schedule_meeting" in acts and body.meeting is None:
        raise HTTPException(400, "Meeting details are required")
    if {"resolve", "dismiss"} <= acts:
        raise HTTPException(400, "Choose either resolve or dismiss, not both")

    sid = a["student_id"]
    sname = people_names([sid]).get(sid, "the student")
    parents = [l["parent_id"] for l in
               sb.table("parent_student_link").select("parent_id").eq("student_id", sid).execute().data]
    note = (body.note or "").strip()
    me = user.full_name or "Your faculty advisor"
    done, skipped = [], []

    def log(kind, notes=None):
        sb.table("alert_actions").insert({
            "alert_id": alert_id, "action_type": kind,
            "taken_by": user.id, "notes": notes or note or None,
        }).execute()

    if "notify_student" in acts:
        notify([sid], f"Message from {me}",
               note or "Your recent attendance and marks need attention. Please get in touch with me.",
               "alert_message", user.id, "/meetings", {"alert_id": alert_id})
        log("notify_student")
        done.append("Student notified")

    if "notify_parent" in acts:
        if parents:
            notify(parents, f"Update about {sname}",
                   note or f"{sname}'s attendance and marks need attention. Please contact {me}.",
                   "alert_message", user.id, "/meetings", {"alert_id": alert_id})
            log("notify_parent")
            done.append("Parent notified")
        else:
            skipped.append("No parent account is linked to this student")

    if "schedule_meeting" in acts:
        m = body.meeting
        include_parent = "notify_parent" in acts and bool(parents)
        row = sb.table("meetings").insert({
            "alert_id": alert_id, "organizer_id": user.id, "student_id": sid,
            "parent_id": parents[0] if include_parent else None,
            "scheduled_at": m.scheduled_at.isoformat(), "location": m.location,
            "agenda": m.agenda or note or None,
        }).execute().data[0]
        notify([sid] + ([parents[0]] if include_parent else []),
               f"Meeting requested by {me}",
               "Open Meetings to see the time and accept or ask for another slot.",
               "meeting_request", user.id, "/meetings", {"meeting_id": row["id"]})
        log("schedule_meeting", f"Meeting #{row['id']} at {m.location}")
        done.append("Meeting scheduled")

    if "escalate" in acts:
        if user.role == "hod":
            skipped.append("You are the HoD, so there is nobody to escalate to")
        else:
            hods = [p["id"] for p in sb.table("profiles").select("id")
                    .eq("role", "hod").eq("department_id", a["department_id"]).execute().data]
            notify(hods, f"Escalated alert: {sname}",
                   note or "Faculty escalated this alert for HoD attention.",
                   "alert_escalated", user.id, f"/alerts/{alert_id}")
            sb.table("alerts").update({"escalated": True}).eq("id", alert_id).execute()
            log("escalate")
            done.append("Escalated to HoD")

    new_status = a["status"]
    if "resolve" in acts:
        new_status = "resolved"
        log("resolve")
        done.append("Marked resolved")
    elif "dismiss" in acts:
        new_status = "dismissed"
        log("dismiss")
        done.append("Dismissed")
    elif done:
        new_status = "actioned"

    sb.table("alerts").update({
        "status": new_status, "updated_at": datetime.now(timezone.utc).isoformat(),
    }).eq("id", alert_id).execute()

    return {"done": done, "skipped": skipped, "status": new_status}