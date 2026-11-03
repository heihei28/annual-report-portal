from datetime import date, datetime, timezone

from fastapi import HTTPException

from ..auth.deps import CurrentUser
from ..supabase_client import supabase_admin as sb
from . import gap_engine as GE
from . import roadmap_planner as P
from . import skill_graph as G
from .kanban import quick_task
from .notify import notify, people_names


def assert_can_edit(user: CurrentUser, student: dict):
    """The backend bypasses RLS, so the write rule is repeated here. Parents are read-only."""
    if user.role == "admin":
        return
    if user.role == "student" and user.id == student["id"]:
        return
    if user.role in ("faculty", "hod") and user.department_id == student["department_id"]:
        return
    raise HTTPException(403, "You cannot change this roadmap")


def _catalogue(dept_code, code_by_id):
    acts = sb.table("learning_activities").select("*").execute().data
    links = sb.table("activity_skills").select("activity_id,skill_id,weight").execute().data
    skills_of = {}
    for l in links:
        c = code_by_id.get(l["skill_id"])
        if c:
            skills_of.setdefault(l["activity_id"], []).append({"code": c, "weight": float(l["weight"])})

    by_skill, projects, id_by_code = {}, [], {}
    for a in acts:
        if a["dept_codes"] and dept_code not in a["dept_codes"]:
            continue
        id_by_code[a["code"]] = a["id"]
        entry = {"code": a["code"], "title": a["title"], "description": a["description"],
                 "hours": a["hours"], "skills": skills_of.get(a["id"], [])}
        if a["kind"] == "project":
            projects.append(entry)
        else:
            for s in entry["skills"]:
                by_skill.setdefault(s["code"], {})[a["kind"]] = entry
    return {"projects": projects, "by_skill": by_skill}, id_by_code


def get_active(student_id):
    rows = (sb.table("roadmaps").select("*").eq("student_id", student_id)
            .eq("status", "active").limit(1).execute().data)
    if not rows:
        return None, []
    rm = rows[0]
    items = (sb.table("roadmap_items").select("*").eq("roadmap_id", rm["id"])
             .order("week").order("seq").execute().data)
    return rm, items


def progress(items):
    total = sum(float(i["hours"]) for i in items)
    done = sum(float(i["hours"]) for i in items if i["status"] == "done")
    return {"hours_total": round(total, 1), "hours_done": round(done, 1),
            "items_total": len(items), "items_done": sum(1 for i in items if i["status"] == "done"),
            "pct": round(100 * done / total, 1) if total else 0}


def create_roadmap(user: CurrentUser, student: dict, role_code: str, weekly_hours: int, weeks: int):
    sid = student["id"]
    dept = student["departments"]["code"]

    res = GE.analyse(sid, dept, role_code, full=True)
    items = res["ready"] + res["blocked"]
    if not items:
        raise HTTPException(400, "There is nothing to plan: every skill with enough evidence already "
                                 "meets this role's requirement.")

    sk = sb.table("skills").select("id,code").execute().data
    code_by_id = {s["id"]: s["code"] for s in sk}
    id_by_code = {s["code"]: s["id"] for s in sk}
    edges = [(e["prereq_id"], e["skill_id"]) for e in
             sb.table("skill_edges").select("prereq_id,skill_id").execute().data]
    learn_codes = {x["code"] for x in items if x["action"] in ("learn", "blocked")}
    deps = {c: {code_by_id[a] for a in G.prerequisite_closure(id_by_code[c], edges)} & learn_codes
            for c in learn_codes}

    catalogue, activity_id = _catalogue(dept, code_by_id)
    start = date.today()
    plan = P.build_plan(items, catalogue, deps, weekly_hours, weeks, start)

    sb.table("roadmaps").update({"status": "archived"}).eq("student_id", sid).eq("status", "active").execute()
    rm = sb.table("roadmaps").insert({
        "student_id": sid, "role_code": res["role"]["code"], "role_name": res["role"]["name"],
        "weekly_hours": weekly_hours, "horizon_weeks": weeks, "start_date": start.isoformat(),
        "readiness_start": res["readiness"], "readiness_projected": res["projected_readiness"],
        "summary": {**plan["summary"], "overflow": plan["overflow"]},
        "algo_version": P.ALGO_VERSION, "created_by": user.id,
    }).execute().data[0]

    rows = [{
        "roadmap_id": rm["id"], "seq": i["seq"], "week": i["week"], "kind": i["kind"],
        "title": i["title"], "description": i["description"], "hours": i["hours"],
        "skills": i["skills"], "activity_id": activity_id.get(i["activity_code"]),
        "milestone": i["milestone"], "due_date": i["due_date"], "rationale": i["rationale"],
    } for i in plan["items"]]
    for k in range(0, len(rows), 200):
        sb.table("roadmap_items").insert(rows[k:k + 200]).execute()

    _announce(user, student, res["role"]["name"], weekly_hours, plan)
    return rm["id"]


def _announce(user, student, role_name, weekly_hours, plan):
    """Notifications and the advisor's Kanban card. Never allowed to break roadmap creation."""
    try:
        sid = student["id"]
        sname = people_names([sid]).get(sid) or "A student"
        adv_rows = sb.table("students").select("advisor_id").eq("id", sid).limit(1).execute().data
        advisor = adv_rows[0]["advisor_id"] if adv_rows else None

        if user.id != sid:
            notify([sid], "Your learning roadmap is ready",
                   f"A {role_name} roadmap was prepared for you ({weekly_hours} h/week).",
                   "roadmap", user.id, "/roadmap")
        if advisor and advisor != user.id:
            notify([advisor], f"{sname} has a new learning roadmap", f"Target role: {role_name}.",
                   "roadmap", user.id, f"/students/{sid}/roadmap")
        if advisor:
            prof = (sb.table("profiles").select("id,email,full_name,role,department_id,status")
                    .eq("id", advisor).limit(1).execute().data)
            if prof:
                first = next((i for i in plan["items"] if i["kind"] == "checkpoint"), None)
                quick_task(CurrentUser(**prof[0]),
                           f"Roadmap checkpoint: {sname} ({student['roll_no']})",
                           first["due_date"] if first else None, f"/students/{sid}/roadmap",
                           f"{role_name} roadmap, {weekly_hours} h/week. Review progress at the first checkpoint.",
                           "roadmap")
    except Exception as e:  # noqa: BLE001
        print(f"[roadmap] announce failed: {e!r}")


def set_item_status(item_id: int, status: str):
    sb.table("roadmap_items").update({
        "status": status,
        "completed_at": datetime.now(timezone.utc).isoformat() if status == "done" else None,
    }).eq("id", item_id).execute()