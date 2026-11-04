from collections import Counter

import numpy as np
from fastapi import HTTPException

from ..auth.deps import CurrentUser
from ..supabase_client import supabase_admin as sb
from . import cohort_ml as M
from .notify import people_names

MIN_MEAN_CONF = 0.2     # students with less evidence than this are not grouped or matched
MAX_MENTOR_LOAD = 3


def scope(user: CurrentUser, department_id):
    dept = department_id if user.role == "admin" else user.department_id
    if not dept:
        raise HTTPException(400, "department_id is required")
    return dept


def _paged(make_query, page=1000):
    out, start = [], 0
    while True:
        rows = make_query().range(start, start + page - 1).execute().data
        out += rows
        if len(rows) < page:
            return out
        start += page


def load_cohort(dept_id, role_code):
    dcode = sb.table("departments").select("code").eq("id", dept_id).limit(1).execute().data
    if not dcode:
        raise HTTPException(400, "Unknown department")
    role = sb.table("job_roles").select("id,code,name,dept_codes").eq("code", role_code).limit(1).execute().data
    if not role or dcode[0]["code"] not in role[0]["dept_codes"]:
        raise HTTPException(400, "That role is not offered for this department")
    role = role[0]
    reqs = sb.table("role_skills").select("skill_id,importance,required_level").eq("role_id", role["id"]).execute().data
    if not reqs:
        raise HTTPException(400, "This role has no skills defined")
    skill_ids = [r["skill_id"] for r in reqs]
    skills = {s["id"]: s for s in sb.table("skills").select("id,code,name").in_("id", skill_ids).execute().data}
    col = {sid: k for k, sid in enumerate(skill_ids)}

    studs = _paged(lambda: sb.table("students").select("id,roll_no,year").eq("department_id", dept_id).order("id"))
    pos = {s["id"]: k for k, s in enumerate(studs)}
    P = np.full((len(studs), len(skill_ids)), 0.5)      # no evidence: neutral prior with zero confidence
    C = np.zeros((len(studs), len(skill_ids)))
    ids = [s["id"] for s in studs]
    for i in range(0, len(ids), 50):
        rows = (sb.table("student_skill_state").select("student_id,skill_id,proficiency,confidence")
                .in_("student_id", ids[i:i + 50]).in_("skill_id", skill_ids).execute().data)
        for r in rows:
            a, b = pos[r["student_id"]], col[r["skill_id"]]
            P[a, b], C[a, b] = float(r["proficiency"]), float(r["confidence"])
    return {
        "role": {"code": role["code"], "name": role["name"]}, "students": studs,
        "codes": [skills[s]["code"] for s in skill_ids], "names": [skills[s]["name"] for s in skill_ids],
        "imp": np.array([float(r["importance"]) for r in reqs]),
        "req": np.array([float(r["required_level"]) for r in reqs]),
        "P": P, "C": C,
    }


def clusters(dept_id, role_code):
    co = load_cohort(dept_id, role_code)
    n_total = len(co["students"])
    keep = np.where(co["C"].mean(axis=1) >= MIN_MEAN_CONF)[0]
    base = {"role": co["role"], "n_total": n_total, "n_used": int(len(keep)),
            "n_excluded": n_total - int(len(keep)), "groups": [], "points": []}
    if len(keep) == 0:
        return {**base, "status": "too_few", "message": "No student has enough evidence yet."}

    Pk = co["P"][keep]
    res = M.cluster_students(Pk)
    base.update({"status": res["status"], "silhouette": res.get("silhouette"),
                 "stability": res.get("stability"), "k": res.get("k"), "explained": res.get("explained")})
    if res["status"] in ("too_few", "no_structure"):
        return {**base, "message": res["message"]}
    if res["status"] == "unreliable":
        return {**base, "message": "The students do not fall into clearly separate, stable groups, so no groups "
                                   "are shown. That is a real finding, not an error: a single cohort-wide plan "
                                   "fits better than group-specific ones."}

    rd = M.readiness(Pk, co["imp"], co["req"])
    labels, overall = res["labels"], Pk.mean(axis=0)
    order = sorted(range(res["k"]), key=lambda c: -rd[labels == c].mean())        # strongest group first
    letter = {c: chr(65 + n) for n, c in enumerate(order)}
    ids = [co["students"][k]["id"] for k in keep]
    names = people_names(ids)

    groups = []
    for c in order:
        m = labels == c
        diff = Pk[m].mean(axis=0) - overall
        strong = [co["names"][s] for s in np.argsort(-diff) if diff[s] >= 0.08][:3]
        weak = [co["names"][s] for s in np.argsort(diff) if diff[s] <= -0.08][:3]
        members = sorted(({"roll_no": co["students"][keep[j]]["roll_no"], "name": names.get(ids[j]),
                           "readiness": round(float(rd[j]), 1)} for j in np.where(m)[0]),
                         key=lambda x: -x["readiness"])
        groups.append({"id": f"Group {letter[c]}", "size": int(m.sum()),
                       "readiness": round(float(rd[m].mean()), 1),
                       "strengths": strong, "weaknesses": weak, "members": members})
    points = [{"x": round(float(res["xy"][j, 0]), 3), "y": round(float(res["xy"][j, 1]), 3),
               "group": f"Group {letter[labels[j]]}", "roll_no": co["students"][keep[j]]["roll_no"],
               "name": names.get(ids[j])} for j in range(len(keep))]
    return {**base, "groups": groups, "points": points}


def _active_pairs(dept_id):
    return sb.table("mentor_pairs").select("*").eq("department_id", dept_id).eq("status", "active").execute().data


def suggest_mentors(dept_id, role_code, capacity, mentee_below):
    co = load_cohort(dept_id, role_code)
    P, C = co["P"], co["C"]
    rd = M.readiness(P, co["imp"], co["req"])
    conf = C.mean(axis=1)
    active = _active_pairs(dept_id)
    paired_mentees = {p["mentee_id"] for p in active}
    busy_mentors = {p["mentor_id"] for p in active}

    sid = [s["id"] for s in co["students"]]
    mentees = [i for i in range(len(sid)) if conf[i] >= MIN_MEAN_CONF and rd[i] < mentee_below
               and sid[i] not in paired_mentees]
    mset = set(mentees)
    mentors = [i for i in range(len(sid)) if i not in mset and conf[i] >= MIN_MEAN_CONF
               and sid[i] not in busy_mentors and sid[i] not in paired_mentees]
    res = M.match_mentors(P, C, co["imp"], co["req"], mentees, mentors, capacity=capacity)

    names = people_names(sid)

    def person(i):
        s = co["students"][i]
        return {"id": s["id"], "roll_no": s["roll_no"], "name": names.get(s["id"]),
                "year": s["year"], "readiness": round(float(rd[i]), 1)}

    pairs = [{"mentee": person(p["mentee"]), "mentor": person(p["mentor"]), "benefit": p["benefit"],
              "skills": [{"code": co["codes"][s], "name": co["names"][s],
                          "mentee": round(float(P[p["mentee"], s]) * 100), "mentor": round(float(P[p["mentor"], s]) * 100)}
                         for s in p["skills"]]} for p in res["pairs"]]
    return {"role": co["role"], "mentees": len(mentees), "mentors": len(mentors), "pairs": pairs,
            "unmatched": [person(i) for i in res["unmatched"]]}


def confirm_pairs(user: CurrentUser, dept_id, role_code, pairs, consent):
    if not consent:
        raise HTTPException(400, "Confirm that both students in every pair have agreed to take part")
    ids = list({x for p in pairs for x in (p["mentee_id"], p["mentor_id"])})
    rows = sb.table("students").select("id,department_id").in_("id", ids).execute().data
    if len(rows) != len(ids) or any(r["department_id"] != dept_id for r in rows):
        raise HTTPException(400, "Every student must belong to this department")
    if any(p["mentee_id"] == p["mentor_id"] for p in pairs):
        raise HTTPException(400, "A student cannot mentor themselves")
    active = _active_pairs(dept_id)
    taken = {p["mentee_id"] for p in active}
    if any(p["mentee_id"] in taken for p in pairs) or len({p["mentee_id"] for p in pairs}) != len(pairs):
        raise HTTPException(409, "A mentee already has an active mentor (or appears twice)")
    load = Counter(p["mentor_id"] for p in active) + Counter(p["mentor_id"] for p in pairs)
    if any(v > MAX_MENTOR_LOAD for v in load.values()):
        raise HTTPException(400, f"A mentor can have at most {MAX_MENTOR_LOAD} mentees")
    sb.table("mentor_pairs").insert([{
        "department_id": dept_id, "role_code": role_code, "mentee_id": p["mentee_id"],
        "mentor_id": p["mentor_id"], "skill_codes": p.get("skill_codes", []), "created_by": user.id,
    } for p in pairs]).execute()
    return {"created": len(pairs)}


def list_pairs(dept_id):
    rows = _active_pairs(dept_id)
    ids = [x for r in rows for x in (r["mentee_id"], r["mentor_id"])]
    names = people_names(ids)
    rolls = ({s["id"]: s["roll_no"] for s in sb.table("students").select("id,roll_no").in_("id", ids).execute().data}
             if ids else {})
    return [{"id": r["id"], "role_code": r["role_code"], "skills": r["skill_codes"], "created_at": r["created_at"],
             "mentee": names.get(r["mentee_id"]), "mentee_roll": rolls.get(r["mentee_id"]),
             "mentor": names.get(r["mentor_id"]), "mentor_roll": rolls.get(r["mentor_id"])} for r in rows]


def end_pair(dept_id, pair_id):
    rows = sb.table("mentor_pairs").select("id,department_id,status").eq("id", pair_id).limit(1).execute().data
    if not rows or rows[0]["department_id"] != dept_id:
        raise HTTPException(404, "Pairing not found")
    sb.table("mentor_pairs").update({"status": "ended", "ended_at": "now()"}).eq("id", pair_id).execute()
    return {"ok": True}