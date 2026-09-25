from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from ..auth.deps import CurrentUser, get_current_user, require_roles
from ..services.access import assert_can_view_student
from ..services.analytics import fetch_all, load_subjects, summarise
from ..supabase_client import supabase_admin as sb

router = APIRouter(prefix="/api", tags=["academics"])
STAFF = ("faculty", "hod", "admin")

OFFERING_SELECT = (
    "id,section,academic_year,faculty_id,"
    "courses!inner(code,name,semester,department_id,departments(code))"
)


def offering_dict(r, enrolled=None):
    c = r["courses"]
    return {
        "id": r["id"], "course_code": c["code"], "course_name": c["name"],
        "semester": c["semester"], "department": c["departments"]["code"],
        "section": r["section"], "academic_year": r["academic_year"], "enrolled": enrolled,
    }


@router.get("/faculty/offerings")
def my_offerings(user: CurrentUser = Depends(require_roles(*STAFF))):
    q = sb.table("course_offerings").select(OFFERING_SELECT)
    if user.role == "faculty":
        q = q.eq("faculty_id", user.id)
    elif user.role == "hod":
        q = q.eq("courses.department_id", user.department_id)
    rows = q.order("id").execute().data

    ids = [r["id"] for r in rows]
    counts = {}
    if ids:
        enr = fetch_all(lambda: sb.table("enrollments").select("offering_id,student_id")
                        .in_("offering_id", ids).order("offering_id").order("student_id"))
        for e in enr:
            counts[e["offering_id"]] = counts.get(e["offering_id"], 0) + 1
    return [offering_dict(r, counts.get(r["id"], 0)) for r in rows]


@router.get("/offerings/{offering_id}/students")
def class_students(offering_id: int, user: CurrentUser = Depends(require_roles(*STAFF))):
    rows = (sb.table("course_offerings").select(OFFERING_SELECT)
            .eq("id", offering_id).limit(1).execute().data)
    if not rows:
        raise HTTPException(404, "Class not found")
    off = rows[0]
    if user.role != "admin" and user.department_id != off["courses"]["department_id"]:
        raise HTTPException(403, "This class belongs to another department")

    enr = sb.table("enrollments").select("student_id").eq("offering_id", offering_id).execute().data
    ids = [e["student_id"] for e in enr]
    students, profs = [], {}
    if ids:
        students = sb.table("students").select("id,roll_no,year,section").in_("id", ids).execute().data
        profs = {p["id"]: p for p in
                 sb.table("profiles").select("id,full_name").in_("id", ids).execute().data}

    subjects = load_subjects(ids)
    out = []
    for s in students:
        subs = subjects.get(s["id"], {})
        summ = summarise(subs)
        this = subs.get(offering_id, {})
        out.append({
            "id": s["id"], "roll_no": s["roll_no"], "full_name": profs[s["id"]]["full_name"],
            "year": s["year"], "section": s["section"],
            "attendance_pct": summ["attendance_pct"], "avg_pct": summ["avg_pct"],
            "risk_level": summ["risk_level"], "risk_score": summ["risk_score"],
            "subject_attendance_pct": this.get("attendance_pct"),
            "subject_avg_pct": this.get("avg_pct"),
        })
    out.sort(key=lambda r: (-r["risk_score"], r["roll_no"]))
    return {"offering": offering_dict(off, len(ids)), "students": out}


@router.get("/students/{student_id}")
def student_profile(student_id: UUID, user: CurrentUser = Depends(get_current_user)):
    sid = str(student_id)
    rows = (sb.table("students")
            .select("id,roll_no,department_id,year,section,batch,advisor_id,departments(code,name)")
            .eq("id", sid).limit(1).execute().data)
    if not rows:
        raise HTTPException(404, "Student not found")
    st = rows[0]
    assert_can_view_student(user, st)

    person = sb.table("profiles").select("full_name,email").eq("id", sid).limit(1).execute().data[0]
    advisor = None
    if st["advisor_id"]:
        a = sb.table("profiles").select("full_name").eq("id", st["advisor_id"]).limit(1).execute().data
        advisor = a[0]["full_name"] if a else None

    subs = load_subjects([sid]).get(sid, {})
    return {
        "id": sid, "full_name": person["full_name"], "email": person["email"],
        "roll_no": st["roll_no"], "department": st["departments"],
        "year": st["year"], "section": st["section"], "batch": st["batch"],
        "advisor": advisor,
        "summary": summarise(subs),
        "subjects": sorted(subs.values(), key=lambda s: s["code"]),
    }