from datetime import date as Date
from typing import Literal, Optional

from fastapi import (APIRouter, BackgroundTasks, Depends, File, Form, HTTPException,
                     Query, UploadFile)
from pydantic import BaseModel, Field

from ..auth.deps import CurrentUser, require_roles
from ..services import dashboard_data
from ..services.alert_engine import scan
from ..services.analytics import fetch_all
from ..services.ingest import (MAX_BYTES, load_offering_for_edit, parse_upload, require_columns,
                               roster, validate_attendance, validate_marks)
from ..services.notify import people_names
from ..supabase_client import supabase_admin as sb

router = APIRouter(prefix="/api/ingest", tags=["ingest"])
STAFF = ("faculty", "hod", "admin")


def load_assessment(aid: int):
    rows = sb.table("assessments").select("*").eq("id", aid).limit(1).execute().data
    if not rows:
        raise HTTPException(404, "Assessment not found")
    return rows[0]


def upsert(table, rows, conflict):
    for i in range(0, len(rows), 500):
        sb.table(table).upsert(rows[i:i + 500], on_conflict=conflict).execute()


def finish(bg: BackgroundTasks, user, off, kind, source, filename, total, imported):
    """After any write: fresh dashboards, an audit row, and an alert re-scan for the department."""
    dashboard_data.clear_dept_cache(off["dept_id"])
    sb.table("import_jobs").insert({
        "user_id": user.id, "department_id": off["dept_id"], "kind": kind, "source": source,
        "label": f'{off["code"]} · {off["name"]}', "filename": filename,
        "total_rows": total, "imported_rows": imported, "error_rows": total - imported,
    }).execute()
    bg.add_task(scan, off["dept_id"])


# ---------- lookups ----------
@router.get("/offerings/{oid}/roster")
def get_roster(oid: int, user: CurrentUser = Depends(require_roles(*STAFF))):
    load_offering_for_edit(user, oid)
    return roster(oid)


@router.get("/offerings/{oid}/assessments")
def list_assessments(oid: int, user: CurrentUser = Depends(require_roles(*STAFF))):
    load_offering_for_edit(user, oid)
    return (sb.table("assessments").select("id,type,name,max_marks,weightage,held_on")
            .eq("offering_id", oid).order("held_on").order("id").execute().data)


class AssessmentIn(BaseModel):
    type: str = Field(min_length=1, max_length=30)
    name: Optional[str] = Field(None, max_length=80)
    max_marks: float = Field(gt=0, le=1000)
    weightage: float = Field(0, ge=0, le=100)
    held_on: Date


@router.post("/offerings/{oid}/assessments")
def create_assessment(oid: int, body: AssessmentIn,
                      user: CurrentUser = Depends(require_roles(*STAFF))):
    load_offering_for_edit(user, oid)
    t = body.type.strip()
    dup = (sb.table("assessments").select("id").eq("offering_id", oid)
           .ilike("type", t).limit(1).execute().data)
    if dup:
        raise HTTPException(400, f"This class already has an assessment called {t}")
    return sb.table("assessments").insert({
        "offering_id": oid, "type": t, "name": (body.name or "").strip() or t,
        "max_marks": body.max_marks, "weightage": body.weightage,
        "held_on": body.held_on.isoformat(),
    }).execute().data[0]


# ---------- manual marks ----------
@router.get("/assessments/{aid}/sheet")
def marks_sheet(aid: int, user: CurrentUser = Depends(require_roles(*STAFF))):
    a = load_assessment(aid)
    load_offering_for_edit(user, a["offering_id"])
    existing = {m["student_id"]: m["score"] for m in fetch_all(
        lambda: sb.table("marks").select("student_id,score").eq("assessment_id", aid).order("id"))}
    return {
        "assessment": {k: a[k] for k in ("id", "type", "name", "max_marks", "weightage", "held_on")},
        "students": [{**s, "score": existing.get(s["student_id"])} for s in roster(a["offering_id"])],
    }


class MarkEntry(BaseModel):
    student_id: str
    score: Optional[float] = None


class MarksIn(BaseModel):
    entries: list[MarkEntry]


@router.put("/assessments/{aid}/marks")
def save_marks(aid: int, body: MarksIn, bg: BackgroundTasks,
               user: CurrentUser = Depends(require_roles(*STAFF))):
    a = load_assessment(aid)
    off = load_offering_for_edit(user, a["offering_id"])
    enrolled = {r["student_id"] for r in roster(off["id"])}
    mx = float(a["max_marks"])

    rows, problems = [], []
    for e in body.entries:
        if e.score is None:
            continue
        if e.student_id not in enrolled:
            problems.append("a student is not enrolled in this class")
        elif not (0 <= e.score <= mx):
            problems.append(f"score {e.score:g} is outside 0 to {mx:g}")
        else:
            rows.append({"student_id": e.student_id, "assessment_id": aid, "score": round(e.score, 2)})
    if problems:
        raise HTTPException(400, "; ".join(problems[:3]))
    if not rows:
        raise HTTPException(400, "Enter at least one score")

    upsert("marks", rows, "student_id,assessment_id")
    finish(bg, user, off, "marks", "manual", None, len(rows), len(rows))
    return {"saved": len(rows)}


# ---------- manual attendance ----------
@router.get("/offerings/{oid}/attendance-sheet")
def attendance_sheet(oid: int, day: Date = Query(..., alias="date"),
                     user: CurrentUser = Depends(require_roles(*STAFF))):
    load_offering_for_edit(user, oid)
    existing = {r["student_id"]: r["status"] for r in
                sb.table("attendance").select("student_id,status")
                .eq("offering_id", oid).eq("date", day.isoformat()).execute().data}
    return {"date": day.isoformat(),
            "students": [{**s, "status": existing.get(s["student_id"])} for s in roster(oid)]}


class AttEntry(BaseModel):
    student_id: str
    status: Literal["present", "absent", "od"]


class AttIn(BaseModel):
    date: Date
    entries: list[AttEntry]


@router.put("/offerings/{oid}/attendance")
def save_attendance(oid: int, body: AttIn, bg: BackgroundTasks,
                    user: CurrentUser = Depends(require_roles(*STAFF))):
    off = load_offering_for_edit(user, oid)
    if body.date > Date.today():
        raise HTTPException(400, "You cannot mark attendance for a future date")
    enrolled = {r["student_id"] for r in roster(oid)}
    rows = [{"student_id": e.student_id, "offering_id": oid,
             "date": body.date.isoformat(), "status": e.status}
            for e in body.entries if e.student_id in enrolled]
    if not rows:
        raise HTTPException(400, "No valid entries to save")
    upsert("attendance", rows, "student_id,offering_id,date")
    finish(bg, user, off, "attendance", "manual", None, len(rows), len(rows))
    return {"saved": len(rows)}


# ---------- bulk upload (preview, then commit) ----------
@router.post("/upload")
def upload(bg: BackgroundTasks,
           kind: Literal["marks", "attendance"] = Form(...),
           mode: Literal["preview", "commit"] = Form(...),
           offering_id: int = Form(...),
           assessment_id: Optional[int] = Form(None),
           file: UploadFile = File(...),
           user: CurrentUser = Depends(require_roles(*STAFF))):
    off = load_offering_for_edit(user, offering_id)
    header, rows = parse_upload(file.filename, file.file.read(MAX_BYTES + 1))
    lookup = {r["roll_no"].upper(): r for r in roster(offering_id)}

    if kind == "marks":
        if assessment_id is None:
            raise HTTPException(400, "Choose an assessment first")
        a = load_assessment(assessment_id)
        if a["offering_id"] != offering_id:
            raise HTTPException(400, "That assessment does not belong to this class")
        require_columns(header, ["roll_no", "score"])
        valid, errors = validate_marks(rows, lookup, float(a["max_marks"]))
        have = {m["student_id"] for m in fetch_all(
            lambda: sb.table("marks").select("student_id").eq("assessment_id", assessment_id).order("id"))}
        will_update = sum(1 for v in valid if v["student_id"] in have)
        sample = [{"roll_no": v["roll_no"], "name": v["name"], "score": v["score"]} for v in valid[:8]]
    else:
        require_columns(header, ["roll_no", "date", "status"])
        valid, errors = validate_attendance(rows, lookup, Date.today())
        days = sorted({v["date"] for v in valid})
        have = set()
        if days:
            for r in fetch_all(lambda: sb.table("attendance").select("student_id,date")
                               .eq("offering_id", offering_id).in_("date", days).order("id")):
                have.add((r["student_id"], r["date"]))
        will_update = sum(1 for v in valid if (v["student_id"], v["date"]) in have)
        sample = [{"roll_no": v["roll_no"], "name": v["name"], "date": v["date"], "status": v["status"]}
                  for v in valid[:8]]

    result = {
        "mode": mode, "total": len(rows), "valid": len(valid),
        "will_update": will_update, "will_create": len(valid) - will_update,
        "error_count": len(errors), "errors": errors[:100], "sample": sample,
    }

    if mode == "commit":
        if not valid:
            raise HTTPException(400, "There are no valid rows to import")
        if kind == "marks":
            upsert("marks", [{"student_id": v["student_id"], "assessment_id": assessment_id,
                              "score": v["score"]} for v in valid], "student_id,assessment_id")
        else:
            upsert("attendance", [{"student_id": v["student_id"], "offering_id": offering_id,
                                   "date": v["date"], "status": v["status"]} for v in valid],
                   "student_id,offering_id,date")
        finish(bg, user, off, kind, "file", file.filename, len(rows), len(valid))
        result["imported"] = len(valid)
        result["skipped"] = len(errors)
    return result


@router.get("/history")
def history(user: CurrentUser = Depends(require_roles(*STAFF))):
    q = sb.table("import_jobs").select("*")
    if user.role == "faculty":
        q = q.eq("user_id", user.id)
    elif user.role == "hod":
        q = q.eq("department_id", user.department_id)
    rows = q.order("created_at", desc=True).limit(15).execute().data
    nm = people_names([r["user_id"] for r in rows])
    return [{**r, "user_name": nm.get(r["user_id"])} for r in rows]