from datetime import datetime, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, Field

from ..auth.deps import CurrentUser, require_roles
from ..services.notify import notify
from ..services.pdf import html_to_pdf
from ..services.report_config import ACADEMIC_YEARS, SECTIONS, TEMPLATES
from ..services.report_data import build_sections, collect, render_html
from ..supabase_client import supabase_admin as sb

router = APIRouter(prefix="/api/reports", tags=["reports"])
ALLOWED = ("hod", "admin")


def _now():
    return datetime.now(timezone.utc).isoformat()


def pick_dept(user: CurrentUser, code: Optional[str]):
    q = sb.table("departments").select("id,code,name")
    if user.role == "hod":
        q = q.eq("id", user.department_id)
    else:
        if not code:
            raise HTTPException(400, "Choose a department")
        q = q.eq("code", code.upper())
    rows = q.limit(1).execute().data
    if not rows:
        raise HTTPException(404, "Department not found")
    return rows[0]


def load_report(rid: int, user: CurrentUser):
    rows = sb.table("reports").select("*").eq("id", rid).limit(1).execute().data
    if not rows:
        raise HTTPException(404, "Report not found")
    r = rows[0]
    if user.role != "admin" and r["department_id"] != user.department_id:
        raise HTTPException(403, "This report belongs to another department")
    dept = sb.table("departments").select("id,code,name").eq("id", r["department_id"]).limit(1).execute().data[0]
    return r, dept


def stored_content(rid: int) -> dict:
    rows = sb.table("report_sections").select("key,content").eq("report_id", rid).execute().data
    return {x["key"]: x["content"] for x in rows}


@router.get("/meta")
def meta(user: CurrentUser = Depends(require_roles(*ALLOWED))):
    depts = []
    if user.role == "admin":
        depts = [d["code"] for d in sb.table("departments").select("code").order("id").execute().data]
    return {
        "templates": [{"key": k, "label": v["label"], "sections": [SECTIONS[s] for s in v["sections"]]}
                      for k, v in TEMPLATES.items()],
        "years": ACADEMIC_YEARS, "departments": depts,
    }


@router.get("")
def list_reports(user: CurrentUser = Depends(require_roles(*ALLOWED))):
    q = sb.table("reports").select("*,departments(code,name)")
    if user.role == "hod":
        q = q.eq("department_id", user.department_id)
    rows = q.order("updated_at", desc=True).limit(100).execute().data
    return [{**{k: v for k, v in r.items() if k != "departments"}, "department": r["departments"]}
            for r in rows]


class CreateIn(BaseModel):
    academic_year: str
    template: str
    department: Optional[str] = None
    title: Optional[str] = Field(None, max_length=120)


@router.post("")
def create_report(body: CreateIn, user: CurrentUser = Depends(require_roles(*ALLOWED))):
    if body.academic_year not in ACADEMIC_YEARS:
        raise HTTPException(400, "Unsupported academic year")
    if body.template not in TEMPLATES:
        raise HTTPException(400, "Unknown template")
    dept = pick_dept(user, body.department)

    dup = (sb.table("reports").select("id").eq("department_id", dept["id"])
           .eq("academic_year", body.academic_year).limit(1).execute().data)
    if dup:
        raise HTTPException(400, f"A report for {dept['code']} {body.academic_year} already exists")

    title = (body.title or "").strip() or f"{dept['code']} Annual Report {body.academic_year}"
    r = sb.table("reports").insert({
        "department_id": dept["id"], "academic_year": body.academic_year,
        "template": body.template, "title": title, "created_by": user.id,
    }).execute().data[0]
    sb.table("report_sections").insert(
        [{"report_id": r["id"], "key": k, "content": ""} for k in TEMPLATES[body.template]["sections"]]
    ).execute()
    return {"id": r["id"]}


@router.get("/{rid}")
def get_report(rid: int, user: CurrentUser = Depends(require_roles(*ALLOWED))):
    r, dept = load_report(rid, user)
    c = collect(dept, r["academic_year"])
    secs = build_sections(r, stored_content(rid), c)
    return {"report": {**r, "department": {"code": dept["code"], "name": dept["name"]}}, "sections": secs}


class SectionIn(BaseModel):
    content: str = Field("", max_length=6000)


@router.put("/{rid}/sections/{key}")
def save_section(rid: int, key: str, body: SectionIn,
                 user: CurrentUser = Depends(require_roles(*ALLOWED))):
    r, _ = load_report(rid, user)
    if r["status"] != "draft":
        raise HTTPException(400, "Only draft reports can be edited")
    if key not in TEMPLATES[r["template"]]["sections"]:
        raise HTTPException(400, "This section is not part of the template")
    sb.table("report_sections").upsert({
        "report_id": rid, "key": key, "content": body.content.strip(),
        "updated_by": user.id, "updated_at": _now(),
    }, on_conflict="report_id,key").execute()
    sb.table("reports").update({"updated_at": _now()}).eq("id", rid).execute()
    return {"saved": True}


class StatusIn(BaseModel):
    status: Literal["draft", "submitted", "approved"]


@router.patch("/{rid}/status")
def set_status(rid: int, body: StatusIn, user: CurrentUser = Depends(require_roles(*ALLOWED))):
    r, dept = load_report(rid, user)
    cur, new = r["status"], body.status
    moves = {("draft", "submitted"), ("submitted", "draft")}
    if user.role == "admin":
        moves |= {("submitted", "approved"), ("approved", "draft")}
    if (cur, new) not in moves:
        raise HTTPException(400, f"You cannot move a report from {cur} to {new}")

    sb.table("reports").update({"status": new, "updated_at": _now()}).eq("id", rid).execute()
    link = f"/reports/{rid}"

    if new == "submitted":
        admins = [p["id"] for p in sb.table("profiles").select("id").eq("role", "admin").execute().data]
        notify(admins, f"Report submitted: {r['title']}",
               f"{user.full_name or 'A HoD'} submitted the {dept['code']} report for approval.",
               "report_submitted", user.id, link)
    elif user.role == "admin":
        hods = [p["id"] for p in sb.table("profiles").select("id").eq("role", "hod")
                .eq("department_id", r["department_id"]).execute().data]
        verb = {"approved": "approved", "draft": "returned for changes"}[new]
        notify(hods + [r["created_by"]], f"Report {verb}: {r['title']}",
               f"The admin {verb} this report.", "report_reviewed", user.id, link)
    return {"status": new}


@router.get("/{rid}/html", response_class=HTMLResponse)
def report_html(rid: int, user: CurrentUser = Depends(require_roles(*ALLOWED))):
    r, dept = load_report(rid, user)
    return HTMLResponse(render_html(r, dept, stored_content(rid)))


@router.get("/{rid}/pdf")
def report_pdf(rid: int, user: CurrentUser = Depends(require_roles(*ALLOWED))):
    r, dept = load_report(rid, user)
    pdf = html_to_pdf(render_html(r, dept, stored_content(rid)))
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="report-{rid}.pdf"'})