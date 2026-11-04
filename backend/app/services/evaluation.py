from datetime import datetime, timezone
from statistics import mean

from fastapi import HTTPException

from ..auth.deps import CurrentUser
from ..supabase_client import supabase_admin as sb
from . import competency as C
from . import eval_stats as S
from .notify import people_names

MAX_MEMBERS = 40   # snapshots recompute every member's skills one by one; keep requests short


def options(user: CurrentUser):
    depts = sb.table("departments").select("id,code").order("id").execute().data
    roles = sb.table("job_roles").select("code,name,dept_codes").order("id").execute().data
    if user.role != "admin":
        mine = next((d for d in depts if d["id"] == user.department_id), None)
        depts = [mine] if mine else []
        roles = [r for r in roles if mine and mine["code"] in r["dept_codes"]]
    return {"departments": depts, "roles": roles}


def _dept_code(department_id):
    rows = sb.table("departments").select("code").eq("id", department_id).limit(1).execute().data
    if not rows:
        raise HTTPException(400, "Unknown department")
    return rows[0]["code"]


def get_for(user: CurrentUser, iid: int):
    rows = sb.table("interventions").select("*").eq("id", iid).limit(1).execute().data
    # 404 (not 403) for other departments, so existence is not revealed
    if not rows or (user.role != "admin" and rows[0]["department_id"] != user.department_id):
        raise HTTPException(404, "Programme not found")
    return rows[0]


def list_all(user: CurrentUser):
    q = sb.table("interventions").select("*").order("id", desc=True)
    if user.role != "admin":
        q = q.eq("department_id", user.department_id)
    ivs = q.execute().data
    if not ivs:
        return []
    ids = [i["id"] for i in ivs]
    mem = sb.table("intervention_members").select("intervention_id").in_("intervention_id", ids).execute().data
    snaps = (sb.table("intervention_snapshots").select("intervention_id,phase")
             .in_("intervention_id", ids).execute().data)
    for i in ivs:
        i["members"] = sum(1 for m in mem if m["intervention_id"] == i["id"])
        i["pre"] = sum(1 for s in snaps if s["intervention_id"] == i["id"] and s["phase"] == "pre")
        i["post"] = sum(1 for s in snaps if s["intervention_id"] == i["id"] and s["phase"] == "post")
    return ivs


def create(user: CurrentUser, b: dict):
    dept_id = b.get("department_id") if user.role == "admin" else user.department_id
    if not dept_id:
        raise HTTPException(400, "A department is required")
    dcode = _dept_code(dept_id)
    role = sb.table("job_roles").select("code,dept_codes").eq("code", b["role_code"]).limit(1).execute().data
    if not role or dcode not in role[0]["dept_codes"]:
        raise HTTPException(400, "That role is not offered for this department")
    return sb.table("interventions").insert({
        "department_id": dept_id, "name": b["name"], "description": b.get("description"),
        "role_code": b["role_code"], "starts_on": b.get("starts_on"), "ends_on": b.get("ends_on"),
        "created_by": user.id,
    }).execute().data[0]


def add_members(iv: dict, roll_nos, group: str):
    if iv["status"] != "planned":
        raise HTTPException(409, "Members can only be added before the 'before' snapshot is taken. "
                                 "Create a new programme to include different students.")
    rolls = list(dict.fromkeys(r.strip().upper() for r in roll_nos if r and r.strip()))
    if not rolls:
        raise HTTPException(400, "Enter at least one roll number")
    studs = sb.table("students").select("id,roll_no,department_id").in_("roll_no", rolls).execute().data
    found = {s["roll_no"].upper(): s for s in studs}
    missing = [r for r in rolls if r not in found]
    if missing:
        raise HTTPException(400, f"Unknown roll number(s): {', '.join(missing)}")
    wrong = [r for r, s in found.items() if s["department_id"] != iv["department_id"]]
    if wrong:
        raise HTTPException(400, f"Not in this programme's department: {', '.join(wrong)}")

    current = {m["student_id"] for m in
               sb.table("intervention_members").select("student_id").eq("intervention_id", iv["id"]).execute().data}
    total = len(current | {s["id"] for s in found.values()})
    if total > MAX_MEMBERS:
        raise HTTPException(400, f"A programme can have at most {MAX_MEMBERS} students (this would make {total})")

    sb.table("intervention_members").upsert(
        [{"intervention_id": iv["id"], "student_id": s["id"], "grp": group} for s in found.values()],
        on_conflict="intervention_id,student_id").execute()
    return {"added": len(found), "total": total}


def take_snapshot(iv: dict, phase: str):
    members = sb.table("intervention_members").select("student_id").eq("intervention_id", iv["id"]).execute().data
    if not members:
        raise HTTPException(400, "Add students first")
    existing = (sb.table("intervention_snapshots").select("student_id,phase")
                .eq("intervention_id", iv["id"]).execute().data)
    has_pre = {e["student_id"] for e in existing if e["phase"] == "pre"}
    has_post = any(e["phase"] == "post" for e in existing)
    if phase == "pre" and has_post:
        raise HTTPException(409, "The 'after' snapshot already exists, so the 'before' snapshot is locked")
    if phase == "post" and not has_pre:
        raise HTTPException(409, "Take the 'before' snapshot first")

    ids = [m["student_id"] for m in members]
    dcode = _dept_code(iv["department_id"])
    C.recompute_students(ids)                      # make sure skill state reflects all evidence up to now
    now = datetime.now(timezone.utc).isoformat()
    rows, no_before, no_role = [], 0, 0
    for sid in ids:                                # sequential on purpose: the shared client is not thread-safe
        if phase == "post" and sid not in has_pre:
            no_before += 1
            continue
        r = next((x for x in C.build_readiness(sid, dcode) if x["role_code"] == iv["role_code"]), None)
        if r is None:
            no_role += 1
            continue
        rows.append({"intervention_id": iv["id"], "student_id": sid, "phase": phase,
                     "readiness": r["readiness"], "confidence": r["confidence"],
                     "skills": {s["code"]: s["proficiency"] for s in r["skills"]}, "taken_at": now})
    if rows:
        sb.table("intervention_snapshots").upsert(rows, on_conflict="intervention_id,student_id,phase").execute()
    sb.table("interventions").update({"status": "running" if phase == "pre" else "closed"}).eq("id", iv["id"]).execute()
    return {"phase": phase, "saved": len(rows), "skipped_no_before": no_before, "skipped_no_role": no_role}


def report(iv: dict):
    members = sb.table("intervention_members").select("student_id,grp").eq("intervention_id", iv["id"]).execute().data
    ids = [m["student_id"] for m in members]
    snaps = sb.table("intervention_snapshots").select("*").eq("intervention_id", iv["id"]).execute().data
    by = {}
    for s in snaps:
        by.setdefault(s["student_id"], {})[s["phase"]] = s
    rolls = ({s["id"]: s["roll_no"] for s in sb.table("students").select("id,roll_no").in_("id", ids).execute().data}
             if ids else {})
    names = people_names(ids)

    rows, excluded = [], []
    for m in members:
        sid = m["student_id"]
        pair = by.get(sid, {})
        if "pre" in pair and "post" in pair:
            a, b = float(pair["pre"]["readiness"]), float(pair["post"]["readiness"])
            g = S.hake_gain(a, b)
            rows.append({"roll_no": rolls.get(sid), "name": names.get(sid), "group": m["grp"],
                         "pre": a, "post": b, "change": round(b - a, 1),
                         "gain": None if g is None else round(g, 3),
                         "pre_conf": float(pair["pre"]["confidence"]), "post_conf": float(pair["post"]["confidence"]),
                         "_skills": (pair["pre"]["skills"], pair["post"]["skills"])})
        else:
            excluded.append(rolls.get(sid))

    T = [r for r in rows if r["group"] == "treatment"]
    G = [r for r in rows if r["group"] == "comparison"]
    t = S.paired_summary([r["pre"] for r in T], [r["post"] for r in T])
    c = S.paired_summary([r["pre"] for r in G], [r["post"] for r in G]) if G else None
    comp = (S.compare_groups([r["pre"] for r in T], [r["post"] for r in T],
                             [r["pre"] for r in G], [r["post"] for r in G])
            if len(T) >= 2 and len(G) >= 2 else None)
    v = S.verdict(t, comp, bool(G), len(G))

    skill_name = {s["code"]: s["name"] for s in sb.table("skills").select("code,name").execute().data}
    acc = {}
    for r in T:
        before, after = r["_skills"]
        for code, p0 in before.items():
            if code in after:
                acc.setdefault(code, []).append((float(p0), float(after[code])))
    skill_rows = sorted(
        ({"code": k, "name": skill_name.get(k, k), "pre": round(mean(x[0] for x in v_), 1),
          "post": round(mean(x[1] for x in v_), 1),
          "change": round(mean(x[1] - x[0] for x in v_), 1)} for k, v_ in acc.items()),
        key=lambda x: -x["change"])

    conf = None
    warnings = []
    if T:
        conf = {"pre": round(mean(r["pre_conf"] for r in T), 1), "post": round(mean(r["post_conf"] for r in T), 1)}
        if conf["post"] - conf["pre"] >= 10:
            warnings.append(f"Evidence confidence rose from {conf['pre']}% to {conf['post']}%. Skills with no "
                            "evidence are counted at a neutral 50%, so part of the change may be better "
                            "measurement rather than learning.")
    if not G:
        warnings.append("There is no comparison group, so this cannot separate the programme's effect from "
                        "ordinary learning during the same period.")
    elif len(G) < S.MIN_N:
        warnings.append(f"The comparison group has only {len(G)} students with both scores, which is too few "
                        "to compare against.")
    if comp and abs(comp["baseline_gap"]) >= 5:
        warnings.append(f"The groups started {abs(comp['baseline_gap'])} points apart, which makes the "
                        "comparison less fair.")
    if t.get("pre_vs_change_r") is not None and t["pre_vs_change_r"] <= -0.5:
        warnings.append("Students who started lowest improved the most. Some of this is regression to the "
                        "mean (low scores drift up by chance), not just the programme.")
    if excluded:
        warnings.append(f"{len(excluded)} student(s) lack a before or after score and are excluded: "
                        f"{', '.join(x for x in excluded if x)}.")

    for r in rows:
        r.pop("_skills")
    return {"programme": {k: iv[k] for k in ("id", "name", "description", "role_code", "status",
                                             "starts_on", "ends_on")},
            "treatment": t, "comparison_group": c, "comparison": comp, "verdict": v,
            "skills": skill_rows, "confidence": conf, "warnings": warnings, "students": rows}