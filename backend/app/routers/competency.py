from datetime import date as Date
from typing import Literal, Optional
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field

from ..auth.deps import CurrentUser, get_current_user, require_roles
from ..services import competency as C
from ..services import skill_graph as G
from ..services.access import assert_can_view_student
from ..services.analytics import fetch_all
from ..services.notify import notify, people_names
from ..supabase_client import supabase_admin as sb
from ..services import gap_engine as GE
from ..services.gemini import cached_generate

router = APIRouter(prefix="/api/competency", tags=["competency"])
STAFF = ("faculty", "hod", "admin")


def resolve_student(user: CurrentUser, student_id: Optional[UUID]):
    if student_id:
        sid = str(student_id)
    elif user.role == "student":
        sid = user.id
    elif user.role == "parent":
        links = (sb.table("parent_student_link").select("student_id")
                 .eq("parent_id", user.id).limit(1).execute().data)
        if not links:
            raise HTTPException(404, "No child is linked to this account")
        sid = links[0]["student_id"]
    else:
        raise HTTPException(400, "student_id is required")
    rows = (sb.table("students").select("id,roll_no,year,section,department_id,departments(code,name)")
            .eq("id", sid).limit(1).execute().data)
    if not rows:
        raise HTTPException(404, "Student not found")
    assert_can_view_student(user, rows[0])
    return rows[0]


@router.get("/taxonomy")
def taxonomy(user: CurrentUser = Depends(get_current_user)):
    skills = sb.table("skills").select("*").order("id").execute().data
    edges = sb.table("skill_edges").select("prereq_id,skill_id").execute().data
    pairs = [(e["prereq_id"], e["skill_id"]) for e in edges]
    ids = [s["id"] for s in skills]
    try:
        order, depth = G.topo_order(ids, pairs), G.layers(ids, pairs)
    except G.GraphError as e:
        raise HTTPException(500, str(e))
    return {"skills": skills, "edges": edges, "order": order, "layers": depth}


@router.get("/profile")
def profile(student_id: Optional[UUID] = None, user: CurrentUser = Depends(get_current_user)):
    st = resolve_student(user, student_id)
    name = people_names([st["id"]]).get(st["id"])
    return {
        "student": {"id": st["id"], "full_name": name, "roll_no": st["roll_no"], "year": st["year"],
                    "department": st["departments"]},
        **C.build_profile(st["id"], st["departments"]["code"]),
    }


@router.get("/readiness")
def readiness(student_id: Optional[UUID] = None, user: CurrentUser = Depends(get_current_user)):
    st = resolve_student(user, student_id)
    return C.build_readiness(st["id"], st["departments"]["code"])


class EvidenceIn(BaseModel):
    student_id: UUID
    skill_code: str
    source: Literal["coding_assessment", "project_rubric", "faculty_rubric", "certification"]
    raw_score: float = Field(ge=0)
    max_score: float = Field(gt=0, le=1000)
    title: str = Field(min_length=3, max_length=120)
    evidence_date: Date


@router.post("/evidence")
def add_evidence(body: EvidenceIn, user: CurrentUser = Depends(require_roles(*STAFF))):
    st = resolve_student(user, body.student_id)
    if user.role != "admin" and user.department_id != st["department_id"]:
        raise HTTPException(403, "This student belongs to another department")
    if body.raw_score > body.max_score:
        raise HTTPException(400, "Score cannot be higher than the maximum")
    if body.evidence_date > Date.today():
        raise HTTPException(400, "The evidence date cannot be in the future")

    rows = sb.table("skills").select("id,name,dept_codes").eq("code", body.skill_code).limit(1).execute().data
    if not rows:
        raise HTTPException(400, "Unknown skill")
    skill = rows[0]
    if not C.in_scope(skill, st["departments"]["code"]):
        raise HTTPException(400, "This skill does not apply to the student's department")

    sb.table("skill_evidence").insert({
        "student_id": st["id"], "skill_id": skill["id"], "source": body.source,
        "score": round(body.raw_score / body.max_score, 4),
        "raw_score": body.raw_score, "max_score": body.max_score,
        "title": body.title.strip(), "evidence_date": body.evidence_date.isoformat(),
        "recorded_by": user.id,
    }).execute()
    C.recompute_students([st["id"]])
    notify([st["id"]], "New skill evidence recorded", f'{skill["name"]}: {body.title.strip()}',
           "skill_evidence", user.id, "/skills")
    return {"saved": True}


def _recompute(dept_id):
    def build():
        q = sb.table("students").select("id")
        if dept_id:
            q = q.eq("department_id", dept_id)
        return q.order("id")
    C.recompute_students([s["id"] for s in fetch_all(build)])


@router.post("/recompute")
def recompute(bg: BackgroundTasks, user: CurrentUser = Depends(require_roles("hod", "admin"))):
    bg.add_task(_recompute, None if user.role == "admin" else user.department_id)
    return {"started": True}

@router.get("/gaps")
def gaps(role_code: Optional[str] = None, student_id: Optional[UUID] = None,
         user: CurrentUser = Depends(get_current_user)):
    st = resolve_student(user, student_id)
    return GE.analyse(st["id"], st["departments"]["code"], role_code)


@router.get("/graph")
def skill_graph_view(role_code: Optional[str] = None, student_id: Optional[UUID] = None,
                     user: CurrentUser = Depends(get_current_user)):
    st = resolve_student(user, student_id)
    return GE.graph_view(st["id"], st["departments"]["code"], role_code)


class ExplainIn(BaseModel):
    student_id: Optional[UUID] = None
    role_code: Optional[str] = None
    fresh: bool = False


@router.post("/gaps/explain")
def explain_gaps(body: ExplainIn, user: CurrentUser = Depends(get_current_user)):
    st = resolve_student(user, body.student_id)
    res = GE.analyse(st["id"], st["departments"]["code"], body.role_code)
    top = res["ready"][:5]
    if not top:
        raise HTTPException(400, "No gaps to explain: every skill with enough evidence meets this role's requirement.")

    audience = {"student": "the student (address them as 'you')",
                "parent": "the student's parent (refer to 'your child')"
                }.get(user.role, "a faculty advisor (refer to 'the student')")
    payload = {  # no names, emails, roll numbers or free-text evidence titles
        "role": res["role"]["name"], "readiness_pct": res["readiness"],
        "projected_readiness_pct": res["projected_readiness"], "audience": audience,
        "recommendations": [{
            "code": x["code"], "skill": x["name"], "action": x["action"],
            "current_pct": x["current"], "required_pct": x["required"],
            "confidence_pct": x["confidence"], "importance_out_of_5": x["importance"],
            "effort_hours": x["effort_hours"], "unlocks": x["unlocks"],
            "weak_prerequisites": [b["name"] for b in x["blocked_by"]],
            "readiness_gain_points": x["readiness_gain"],
            "evidence": [{"type": e["source"], "score_pct": e["score"]} for e in x["evidence"]],
        } for x in top],
    }
    task = (
        f"Write for {audience}. The ranked skill recommendations below were computed by a deterministic "
        "algorithm. Do not change the order or the numbers. Return JSON with exactly two keys: "
        '"summary" (2 sentences: the overall picture for this job role, encouraging and honest) and '
        '"items" (an array with one object per recommendation, in the same order). Each item has: '
        '"code" (copy exactly), "why" (1 to 2 sentences using only the given numbers; if action is '
        '"diagnostic" explain why measuring first saves effort; if "blocked" name the weak prerequisites), '
        'and "first_step" (one small, concrete, practical thing to do this week; do not name specific '
        "courses, products, websites or people)."
    )
    data, cached = cached_generate("gap_explain", payload, task, user.id, as_json=True, fresh=body.fresh)
    if not isinstance(data, dict):
        raise HTTPException(502, "The AI answer was not in the expected format. Please try again.")
    codes = {x["code"] for x in top}
    data["items"] = [i for i in data.get("items", []) if isinstance(i, dict) and i.get("code") in codes]
    return {"data": data, "cached": cached}