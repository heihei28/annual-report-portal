from fastapi import HTTPException

from ..supabase_client import supabase_admin as sb
from . import skill_graph as G
from .competency import in_scope

BETA = 0.5             # weight of downstream (unlock) value
ALPHA = 0.5            # how strongly effort discounts priority
LOW_CONF = 0.2         # below this, the gap is an estimate -> assess first
WEAK_PREREQ = 0.5      # a confidently-weak prerequisite blocks what depends on it
SUPPORT_TARGET = 0.6   # level a prerequisite should reach to build on it
GAP_MIN = 0.03         # ignore gaps smaller than 3 points
DEFAULT_HOURS = 20
MAX_READY, MAX_BLOCKED = 12, 8


def _pc(states, skill_id):
    st = states.get(skill_id)
    if not st:
        return 0.5, 0.0            # no evidence: neutral prior, zero confidence
    return float(st["proficiency"]), float(st["confidence"])


def _load(student_id, dept_code, role_code):
    skills = {s["id"]: s for s in sb.table("skills").select("*").execute().data
              if in_scope(s, dept_code)}
    edges = [(e["prereq_id"], e["skill_id"]) for e in
             sb.table("skill_edges").select("prereq_id,skill_id").execute().data
             if e["prereq_id"] in skills and e["skill_id"] in skills]
    states = {r["skill_id"]: r for r in sb.table("student_skill_state").select("*")
              .eq("student_id", student_id).execute().data}
    roles = [r for r in sb.table("job_roles").select("*").order("id").execute().data
             if dept_code in r["dept_codes"]]
    if not roles:
        raise HTTPException(404, "No job roles are defined for this department")
    role = next((r for r in roles if r["code"] == role_code), None) if role_code else roles[0]
    if role is None:
        raise HTTPException(404, "That role does not exist for this department")
    reqs = {x["skill_id"]: x for x in sb.table("role_skills").select("*")
            .eq("role_id", role["id"]).execute().data if x["skill_id"] in skills}
    return skills, edges, states, role, reqs


def _why(it, unlocks, blockers):
    n = it["name"]
    if it["action"] == "blocked":
        pre = ", ".join(f'{b["name"]} ({b["current"]}%)' for b in blockers)
        return (f"{n} builds on {pre}, which is currently below {int(WEAK_PREREQ * 100)}%. "
                f"Strengthen that first, and {n} will be much easier to learn.")
    if it["action"] == "diagnostic":
        return (f"There is not enough evidence about {n} yet (confidence {it['confidence']}%), so this "
                f"{it['gap']}-point gap is only an estimate. A short diagnostic assessment will show "
                "whether it is a real gap before any study time is spent.")
    if it["in_role"]:
        text = (f"{n} is at {it['current']}% against the {it['required']}% this role requires "
                f"(importance {int(it['importance'])}/5), a gap of {it['gap']} points.")
        if unlocks:
            text += f" It also supports {', '.join(unlocks)}."
    else:
        text = (f"{n} is not listed for this role, but it is a prerequisite for "
                f"{', '.join(unlocks) or 'other skills'}, and your level ({it['current']}%) is below the "
                f"{it['required']}% needed to build on it.")
    if it["readiness_gain"] > 0:
        text += f" Closing the gap adds about {it['readiness_gain']} points to role readiness."
    return text


def analyse(student_id, dept_code, role_code=None, full=False):
    skills, edges, states, role, reqs = _load(student_id, dept_code, role_code)
    names = {i: s["name"] for i, s in skills.items()}
    cur = {i: _pc(states, i) for i in skills}
    imp = {i: float(x["importance"]) for i, x in reqs.items()}
    lvl = {i: float(x["required_level"]) for i, x in reqs.items()}
    total_imp = sum(imp.values()) or 1.0

    def met_share(i):
        return min(cur[i][0] / lvl[i], 1.0)

    readiness = 100 * sum(imp[i] * met_share(i) for i in reqs) / total_imp
    role_gap = {i: max(0.0, lvl[i] - cur[i][0]) for i in reqs}
    gap_ids = {i for i, g in role_gap.items() if g >= GAP_MIN}

    def is_weak(i):
        p, c = cur[i]
        return c >= LOW_CONF and p < WEAK_PREREQ

    weak_anc = {i: {a for a in G.prerequisite_closure(i, edges) if is_weak(a)} for i in gap_ids}
    supporting = set().union(*weak_anc.values()) - gap_ids

    items = []
    for i in gap_ids | supporting:
        p, c = cur[i]
        in_role = i in reqs
        target = lvl[i] if i in gap_ids else (max(lvl[i], SUPPORT_TARGET) if in_role else SUPPORT_TARGET)
        gap = max(0.0, target - p)
        weight = imp.get(i, 0.0)

        desc = G.descendant_closure(i, edges) & gap_ids
        down = sum(imp[d] * role_gap[d] for d in desc)
        hours = skills[i].get("effort_hours") or DEFAULT_HOURS
        effort = hours * min(max(gap / 0.4, 0.5), 2.0)
        direct = weight * gap
        raw = (direct + BETA * down) / (effort ** ALPHA)

        blockers = sorted((a for a in G.prerequisite_closure(i, edges) if is_weak(a)),
                          key=lambda a: cur[a][0])
        action = "blocked" if blockers else ("diagnostic" if c < LOW_CONF else "learn")
        unlocks = [names[d] for d in sorted(desc, key=lambda d: -imp[d] * role_gap[d])][:4]
        gain = imp[i] * (1 - met_share(i)) / total_imp * 100 if i in gap_ids else 0.0
        trace = (states.get(i) or {}).get("trace") or {}

        it = {
            "code": skills[i]["code"], "name": names[i], "group": skills[i]["skill_group"],
            "action": action, "_raw": raw, "in_role": in_role,
            "current": round(p * 100, 1), "required": round(target * 100), "gap": round(gap * 100, 1),
            "confidence": round(c * 100, 1), "importance": weight,
            "effort_hours": round(effort), "direct_value": round(direct, 2),
            "downstream_value": round(down, 2), "unlocks": unlocks,
            "blocked_by": [{"code": skills[a]["code"], "name": names[a],
                            "current": round(cur[a][0] * 100, 1)} for a in blockers],
            "readiness_gain": round(gain, 1),
            "evidence": [{"label": t["label"], "source": t["source"], "score": t["score"], "date": t["date"]}
                         for t in (trace.get("top") or [])[:3]],
        }
        it["why"] = _why(it, unlocks, it["blocked_by"])
        items.append(it)

    top_raw = max((x["_raw"] for x in items), default=0) or 1.0
    for x in items:
        x["score"] = round(100 * x.pop("_raw") / top_raw, 1)

    ready = sorted((x for x in items if x["action"] != "blocked"), key=lambda x: (-x["score"], x["name"]))
    blocked = sorted((x for x in items if x["action"] == "blocked"), key=lambda x: (-x["score"], x["name"]))
    top3 = ready[:3]
    return {
        "role": {"code": role["code"], "name": role["name"]},
        "readiness": round(readiness, 1),
        "projected_readiness": round(min(100.0, readiness + sum(x["readiness_gain"] for x in top3)), 1),
        "projected_from": [x["name"] for x in top3],
        "ready": ready if full else ready[:MAX_READY],
        "blocked": blocked if full else blocked[:MAX_BLOCKED],
        "params": {"beta": BETA, "alpha": ALPHA, "low_conf": LOW_CONF,
                   "weak_prereq": WEAK_PREREQ, "support_target": SUPPORT_TARGET},
    }


def graph_view(student_id, dept_code, role_code=None):
    """Role skills plus all of their prerequisites, laid out by prerequisite depth."""
    skills, edges, states, role, reqs = _load(student_id, dept_code, role_code)
    keep = set(reqs)
    for i in list(reqs):
        keep |= G.prerequisite_closure(i, edges)
    sub = [(a, b) for a, b in edges if a in keep and b in keep]
    depth = G.layers(list(keep), sub)

    nodes, counter = [], {}
    for i in sorted(keep, key=lambda x: (depth[x], skills[x]["name"])):
        p, c = _pc(states, i)
        in_role = i in reqs
        L = float(reqs[i]["required_level"]) if in_role else None
        if c < LOW_CONF:
            status = "unassessed"
        elif in_role:
            status = "met" if p >= L else ("close" if p >= 0.85 * L else "gap")
        else:
            status = "support_ok" if p >= SUPPORT_TARGET else "support_weak"
        idx = counter.get(depth[i], 0)
        counter[depth[i]] = idx + 1
        nodes.append({
            "code": skills[i]["code"], "name": skills[i]["name"], "layer": depth[i], "index": idx,
            "in_role": in_role, "importance": reqs[i]["importance"] if in_role else None,
            "required": round(L * 100) if L is not None else None,
            "proficiency": round(p * 100, 1), "confidence": round(c * 100, 1), "status": status,
        })
    code = {i: skills[i]["code"] for i in keep}
    return {
        "role": {"code": role["code"], "name": role["name"]},
        "nodes": nodes,
        "edges": [{"source": code[a], "target": code[b]} for a, b in sub],
        "max_layer": max(depth.values(), default=0),
        "max_index": max(counter.values(), default=1) - 1,
    }