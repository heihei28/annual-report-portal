from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..auth.deps import CurrentUser, get_current_user, require_roles
from ..services.access import assert_can_view_student
from ..services.analytics import load_subjects, summarise
from ..services.dashboard_data import department_dashboard
from ..services.gemini import cached_generate
from ..services.report_config import SECTIONS, TEMPLATES
from ..services.report_data import collect
from ..supabase_client import supabase_admin as sb
from .alerts import load_alert
from .reports import load_report, pick_dept

router = APIRouter(prefix="/api/ai", tags=["ai"])
STAFF = ("faculty", "hod", "admin")


# ---------------- department insights ----------------
class DeptIn(BaseModel):
    dept: Optional[str] = None
    year: Optional[int] = None
    fresh: bool = False


@router.post("/dept-insights")
def dept_insights(body: DeptIn, user: CurrentUser = Depends(require_roles("hod", "admin"))):
    dept = pick_dept(user, body.dept)
    year = body.year if body.year in (1, 2, 3, 4) else None
    d = department_dashboard(dept, year)

    lows = sorted([c for c in d["courses"] if c["pass_pct"] is not None], key=lambda c: c["pass_pct"])[:5]
    payload = {
        "department": dept["name"],
        "scope": f"Year {year}" if year else "All years",
        "kpis": d["kpis"],
        "by_year": [{k: y[k] for k in ("year", "students", "avg_pct", "attendance_pct", "pass_pct", "high_risk")}
                    for y in d["by_year"]],
        "lowest_pass_subjects": [{"subject": c["name"], "year": c["year"], "avg_pct": c["avg_pct"],
                                  "pass_pct": c["pass_pct"], "attendance_pct": c["attendance_pct"]} for c in lows],
        "assessment_trend": [{"assessment": t["type"], "avg_pct": t["avg_pct"]} for t in d["assessment_trend"]],
    }
    task = (
        "You advise a Head of Department. Analyse the data and return JSON with exactly these keys: "
        '"headline" (one sentence), "observations" (3 to 4 short strings citing numbers from the data), '
        '"possible_causes" (2 to 3 short strings, phrased as hypotheses not facts), '
        '"actions" (3 short, concrete recommended actions).'
    )
    data, cached = cached_generate("dept_insights", payload, task, user.id, as_json=True, fresh=body.fresh)
    return {"data": data, "cached": cached}


# ---------------- alert explanation ----------------
class AlertIn(BaseModel):
    alert_id: int
    fresh: bool = False


@router.post("/alert")
def alert_ai(body: AlertIn, user: CurrentUser = Depends(require_roles(*STAFF))):
    a = load_alert(body.alert_id, user)
    sid = a["student_id"]
    subs = load_subjects([sid]).get(sid, {})
    weakest = sorted(subs.values(), key=lambda s: s["avg_pct"] if s["avg_pct"] is not None else 101)[:4]
    taken = [x["action_type"] for x in
             sb.table("alert_actions").select("action_type").eq("alert_id", a["id"]).execute().data]
    has_parent = bool(sb.table("parent_student_link").select("parent_id").eq("student_id", sid).limit(1).execute().data)

    payload = {  # no names, emails or roll numbers
        "severity": a["severity"], "risk_score": a["risk_score"], "reasons": a["reasons"], "metrics": a["metrics"],
        "weakest_subjects": [{"subject": s["name"], "avg_pct": s["avg_pct"], "attendance_pct": s["attendance_pct"],
                              "assessments": [{"type": m["type"], "pct": m["pct"]} for m in s["marks"]]}
                             for s in weakest],
        "actions_already_taken": taken, "parent_account_linked": has_parent,
    }
    task = (
        "You help a faculty advisor support a struggling student. Return JSON with exactly these keys: "
        '"summary" (2 sentences on what the data shows), '
        '"likely_factors" (2 to 3 short strings, phrased as possibilities to discuss, not conclusions), '
        '"interventions" (3 to 4 short, practical steps the advisor can take, in priority order), '
        '"student_message" (a warm, non-judgmental message to the student under 60 words that invites them '
        'to meet the advisor; do not use a name or greeting name), '
        '"parent_message" (a polite message to the parent under 60 words asking them to get in touch with the '
        'advisor; do not use names). Do not mention scores as threats.'
    )
    data, cached = cached_generate("alert", payload, task, user.id, as_json=True, fresh=body.fresh)
    return {"data": data, "cached": cached}


# ---------------- student recommendations ----------------
class StudentIn(BaseModel):
    student_id: Optional[UUID] = None
    fresh: bool = False


@router.post("/student")
def student_ai(body: StudentIn, user: CurrentUser = Depends(get_current_user)):
    if body.student_id:
        sid = str(body.student_id)
    elif user.role == "student":
        sid = user.id
    elif user.role == "parent":
        links = sb.table("parent_student_link").select("student_id").eq("parent_id", user.id).limit(1).execute().data
        if not links:
            raise HTTPException(404, "No child is linked to this account")
        sid = links[0]["student_id"]
    else:
        raise HTTPException(400, "student_id is required")

    rows = sb.table("students").select("id,department_id,year").eq("id", sid).limit(1).execute().data
    if not rows:
        raise HTTPException(404, "Student not found")
    assert_can_view_student(user, rows[0])

    subs = load_subjects([sid]).get(sid, {})
    s = summarise(subs)
    audience = {"student": "the student (address them as 'you')",
                "parent": "the student's parent (refer to 'your child')"}.get(user.role, "a faculty advisor (refer to 'the student')")
    payload = {
        "year_of_study": rows[0]["year"], "overall": s,
        "subjects": [{"subject": x["name"], "avg_pct": x["avg_pct"], "attendance_pct": x["attendance_pct"],
                      "assessments": [{"type": m["type"], "pct": m["pct"]} for m in x["marks"]]}
                     for x in sorted(subs.values(), key=lambda x: x["code"])],
        "audience": audience,
    }
    task = (
        f"Write for {audience}. Return JSON with exactly these keys: "
        '"summary" (2 sentences, encouraging and honest), "strengths" (1 to 3 short strings), '
        '"focus_areas" (2 to 4 short strings naming specific subjects or habits from the data), '
        '"plan" (4 short, concrete weekly steps). Use only the data given.'
    )
    data, cached = cached_generate("student", payload, task, user.id, as_json=True, fresh=body.fresh)
    return {"data": data, "cached": cached}


# ---------------- report section drafting ----------------
class SectionIn(BaseModel):
    report_id: int
    key: str
    fresh: bool = True


def section_facts(key: str, c: dict) -> dict:
    k = c["dash"]["kpis"]
    if key == "overview":
        return {"department": c["dept"]["name"], "students": k["students"], "faculty": len(c["faculty"]),
                "courses": len(c["dash"]["courses"]), "attendance_pct": k["attendance_pct"]}
    if key == "academics":
        lows = sorted([x for x in c["dash"]["courses"] if x["pass_pct"] is not None], key=lambda x: x["pass_pct"])[:4]
        return {"kpis": k, "by_year": [{q: y[q] for q in ("year", "avg_pct", "attendance_pct", "pass_pct")}
                                       for y in c["dash"]["by_year"]],
                "lowest_pass_subjects": [{"subject": x["name"], "pass_pct": x["pass_pct"]} for x in lows]}
    if key == "support":
        return c["support"]
    if key == "research":
        return {"count": len(c["pubs"]),
                "journal": sum(1 for p in c["pubs"] if p["pub_type"] == "journal"),
                "venues": sorted({p["venue"] for p in c["pubs"] if p["venue"]}),
                "titles": [p["title"] for p in c["pubs"][:10]]}
    if key == "events":
        return {"events": [{"name": e["name"], "type": e["event_type"], "participants": e["participants"]}
                           for e in c["events"]]}
    if key == "achievements":
        return {"count": len(c["achievements"]),
                "items": [{"title": a["title"], "category": a["category"], "level": a["level"]}
                          for a in c["achievements"][:15]]}
    if key == "faculty":
        counts: dict = {}
        for f in c["faculty"]:
            counts[f["designation"] or "Other"] = counts.get(f["designation"] or "Other", 0) + 1
        return {"total": len(c["faculty"]), "by_designation": counts}
    return {}


@router.post("/report-section")
def report_section(body: SectionIn, user: CurrentUser = Depends(require_roles("hod", "admin"))):
    r, dept = load_report(body.report_id, user)
    if r["status"] != "draft":
        raise HTTPException(400, "Only draft reports can be edited")
    if body.key not in TEMPLATES[r["template"]]["sections"]:
        raise HTTPException(400, "This section is not part of the template")

    c = collect(dept, r["academic_year"])
    payload = {"section": SECTIONS[body.key], "academic_year": r["academic_year"],
               "department": dept["name"], "facts": section_facts(body.key, c)}
    task = (
        "Write the text for one section of a college department's annual report. Formal, third person, "
        "past or present tense as suitable, 110 to 170 words, in 1 or 2 paragraphs separated by a blank line. "
        "Use only the facts given, mention key numbers, and do not invent achievements or plans. "
        "Plain text only: no headings, bullets, markdown or quotation marks around the text."
    )
    text, cached = cached_generate("report_section", payload, task, user.id, as_json=False, fresh=body.fresh)
    return {"data": {"text": text}, "cached": cached}