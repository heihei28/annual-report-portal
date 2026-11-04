from fastapi import HTTPException

from ..auth.deps import CurrentUser
from ..supabase_client import supabase_admin as sb
from . import cohort as K
from . import cohort_ml as CM
from . import team_ml as TM
from .notify import people_names

MAX_STUDENTS = 60      # solving time grows quickly; Render's free tier is slow
STATUS_TEXT = {"optimal": "Best possible arrangement (proven)",
               "good": "Best arrangement found within the time budget",
               "heuristic": "Best arrangement found by the fast search"}


def _pairs(raw, idx, label):
    out = []
    for p in raw or []:
        if len(p) != 2:
            raise HTTPException(400, f"Each '{label}' entry needs exactly two roll numbers")
        a, b = (str(x).strip().upper() for x in p)
        if a == b:
            raise HTTPException(400, f"'{label}': {a} is paired with themselves")
        if a not in idx or b not in idx:
            raise HTTPException(400, f"'{label}': {a} or {b} is not among the students being grouped "
                                     "(unknown roll number, other department or year, or too little evidence)")
        out.append((idx[a], idx[b]))
    return out


def _prepare(co, global_idx):
    P, C = co["P"][global_idx], co["C"][global_idx]
    ready = [int(round(v)) for v in CM.readiness(P, co["imp"], co["req"])]
    return ready, TM.covers(P.tolist(), C.tolist()), TM.skill_weights(co["imp"].tolist())


def plan(dept_id, role_code, team_size=4, year=None, roll_nos=None, avoid=None, together=None):
    if not 2 <= team_size <= 6:
        raise HTTPException(400, "Team size must be between 2 and 6")
    co = K.load_cohort(dept_id, role_code)
    studs = co["students"]
    conf = co["C"].mean(axis=1)
    pos = {s["roll_no"].upper(): i for i, s in enumerate(studs)}

    if roll_nos:
        cand = []
        for r in dict.fromkeys(str(x).strip().upper() for x in roll_nos if str(x).strip()):
            if r not in pos:
                raise HTTPException(400, f"{r} is not a student of this department")
            cand.append(pos[r])
    else:
        cand = list(range(len(studs)))
    if year:
        cand = [i for i in cand if studs[i]["year"] == year]
    chosen = [i for i in cand if conf[i] >= K.MIN_MEAN_CONF]
    excluded = len(cand) - len(chosen)
    n = len(chosen)
    if n > MAX_STUDENTS:
        raise HTTPException(400, f"{n} students selected; at most {MAX_STUDENTS} per run. Filter by year or paste roll numbers.")
    sizes = TM.team_sizes(n, team_size) if n else []
    if n < 4 or len(sizes) < 2 or min(sizes) < 2:
        raise HTTPException(400, f"Only {n} students have enough evidence (need enough for at least two teams of {team_size}). "
                                 f"{excluded} were left out for having almost no evidence.")

    idx = {studs[g]["roll_no"].upper(): l for l, g in enumerate(chosen)}
    avoid_p, tog_p = _pairs(avoid, idx, "keep apart"), _pairs(together, idx, "keep together")
    ready, can, w = _prepare(co, chosen)
    out = TM.form_teams(ready, can, w, sizes, avoid_p, tog_p)
    if out["status"] == "infeasible":
        raise HTTPException(422, "These rules cannot all be met with the chosen team size (for example a keep-together "
                                 "group larger than a team, or keep-apart rules that leave no valid arrangement).")
    if "assign" not in out:
        raise HTTPException(422, out.get("message") or "No valid team arrangement was found.")

    res, base = out["result"], out["baseline"]
    names = people_names([studs[g]["id"] for g in chosen])
    sk = co["names"]
    teams = []
    for t, members in enumerate(res["teams"]):
        teams.append({
            "no": t + 1, "size": len(members), "avg_readiness": round(res["avg"][t], 1),
            "covered": [sk[s] for s in range(len(w)) if res["covered"][t][s]],
            "missing": [sk[s] for s in range(len(w)) if not res["covered"][t][s]],
            "members": [{"student_id": studs[chosen[l]]["id"], "roll_no": studs[chosen[l]]["roll_no"],
                         "name": names.get(studs[chosen[l]]["id"]), "year": studs[chosen[l]]["year"],
                         "readiness": ready[l], "covers": [sk[s] for s in range(len(w)) if can[l][s]]}
                        for l in members],
        })
    return {
        "role": co["role"], "status": out["status"], "status_text": STATUS_TEXT.get(out["status"], out["status"]),
        "summary": {"students": n, "teams": len(sizes), "excluded": excluded,
                    "coverage_pct": res["coverage_pct"], "spread": res["spread"], "baseline": base},
        "teams": teams,
        "assignment": [{"student_id": studs[chosen[l]]["id"], "team": out["assign"][l]} for l in range(n)],
    }


def save_plan(user: CurrentUser, dept_id, name, role_code, team_size, year, assignment):
    """Never trusts the client's numbers: membership is re-checked and the metrics are recomputed here."""
    co = K.load_cohort(dept_id, role_code)
    pos = {s["id"]: i for i, s in enumerate(co["students"])}
    ids = [a["student_id"] for a in assignment]
    if len(set(ids)) != len(ids) or any(i not in pos for i in ids):
        raise HTTPException(400, "Every student must appear once and belong to this department")
    assign = [int(a["team"]) for a in assignment]
    T = len(set(assign))
    if sorted(set(assign)) != list(range(T)) or T < 2:
        raise HTTPException(400, "Team numbers must run 0, 1, 2, ... with at least two teams")
    sizes = [assign.count(t) for t in range(T)]
    if max(sizes) - min(sizes) > 1:
        raise HTTPException(400, "Teams must differ in size by at most one student")
    ready, can, w = _prepare(co, [pos[i] for i in ids])
    m = TM.evaluate(assign, sizes, ready, can, w)
    metrics = {"coverage_pct": m["coverage_pct"], "spread": m["spread"], "students": len(ids), "teams": T}
    row = sb.table("team_plans").insert({
        "department_id": dept_id, "name": name, "role_code": role_code, "created_by": user.id,
        "params": {"team_size": team_size, "year": year}, "metrics": metrics,
    }).execute().data[0]
    sb.table("team_members").insert([{"plan_id": row["id"], "team_no": t, "student_id": i}
                                     for i, t in zip(ids, assign)]).execute()
    return {"id": row["id"], "metrics": metrics}


def list_plans(dept_id):
    plans = (sb.table("team_plans").select("*").eq("department_id", dept_id)
             .order("id", desc=True).limit(20).execute().data)
    if not plans:
        return []
    pids = [p["id"] for p in plans]
    mem = sb.table("team_members").select("plan_id,team_no,student_id").in_("plan_id", pids).execute().data
    sids = [m["student_id"] for m in mem]
    names = people_names(sids)
    rolls = {}
    for i in range(0, len(sids), 50):
        for s in sb.table("students").select("id,roll_no").in_("id", sids[i:i + 50]).execute().data:
            rolls[s["id"]] = s["roll_no"]
    out = []
    for p in plans:
        teams = {}
        for m in mem:
            if m["plan_id"] == p["id"]:
                teams.setdefault(m["team_no"], []).append(f"{rolls.get(m['student_id'])} {names.get(m['student_id']) or ''}".strip())
        out.append({"id": p["id"], "name": p["name"], "role_code": p["role_code"], "metrics": p["metrics"],
                    "created_at": p["created_at"],
                    "teams": [{"no": t + 1, "members": sorted(v)} for t, v in sorted(teams.items())]})
    return out