from collections import defaultdict
from datetime import date, datetime, timezone

from ..supabase_client import supabase_admin as sb
from .analytics import fetch_all, load_subjects

ALGO_VERSION = "v1"
HALF_LIFE_DAYS = 180
PRIOR_A = PRIOR_B = 1.0     # weak prior centred on 0.5
CONF_K = 2.0                # confidence = W / (W + K)
ACADEMIC_RELIABILITY = 0.9
ATTENDANCE_RELIABILITY = 0.6
RELIABILITY = {
    "coding_assessment": 0.9, "project_rubric": 0.75, "faculty_rubric": 0.7,
    "peer_review": 0.5, "certification": 0.6, "self_report": 0.2,
}
GROUP_ORDER = ["Core Fundamentals", "Applied Technical", "Tools & Systems", "Problem Solving",
               "Communication", "Teamwork & Leadership", "Work Habits"]


def _d(v):
    try:
        return date.fromisoformat(str(v)[:10]) if v else None
    except ValueError:
        return None


def decay(d, today):
    if d is None:
        return 1.0
    return 0.5 ** (max((today - d).days, 0) / HALF_LIFE_DAYS)


def in_scope(skill, dept_code):
    return not skill["dept_codes"] or dept_code in skill["dept_codes"]


def estimate(items):
    W = sum(i["w"] for i in items)
    S = sum(i["w"] * i["score"] for i in items)
    return (S + PRIOR_A) / (W + PRIOR_A + PRIOR_B), W / (W + CONF_K), W


# ---------------- recompute ----------------
def recompute_students(student_ids):
    """Rebuilds student_skill_state for the given students. Safe to call repeatedly."""
    if not student_ids:
        return 0
    skills = sb.table("skills").select("id,code,name,dept_codes").execute().data
    by_id = {s["id"]: s for s in skills}
    time_skill = next((s["id"] for s in skills if s["code"] == "time_mgmt"), None)

    cmap = defaultdict(list)
    for r in fetch_all(lambda: sb.table("course_skill_map").select("course_id,skill_id,weight")
                       .order("course_id").order("skill_id")):
        cmap[r["course_id"]].append((r["skill_id"], float(r["weight"])))
    code_to_course = {c["code"]: c["id"] for c in sb.table("courses").select("id,code").execute().data}
    dept_code = {d["id"]: d["code"] for d in sb.table("departments").select("id,code").execute().data}

    today = date.today()
    now = datetime.now(timezone.utc).isoformat()
    written = 0

    for i in range(0, len(student_ids), 40):
        chunk = student_ids[i:i + 40]
        studs = {s["id"]: s for s in
                 sb.table("students").select("id,department_id").in_("id", chunk).execute().data}
        subjects = load_subjects(chunk)
        ledger = defaultdict(list)
        for e in fetch_all(lambda: sb.table("skill_evidence").select("*")
                           .in_("student_id", chunk).order("id")):
            if e["verified"]:
                ledger[e["student_id"]].append(e)

        rows = []
        for sid in chunk:
            st = studs.get(sid)
            if not st:
                continue
            dc = dept_code[st["department_id"]]
            per = defaultdict(list)
            present = total = 0

            for sub in subjects.get(sid, {}).values():
                present += sub["present"]
                total += sub["total"]
                for skill_id, rel in cmap.get(code_to_course.get(sub["code"]), []):
                    if not in_scope(by_id[skill_id], dc):
                        continue
                    for m in sub["marks"]:
                        per[skill_id].append({
                            "w": ACADEMIC_RELIABILITY * rel * decay(_d(m["held_on"]), today),
                            "score": m["pct"] / 100, "source": "academic", "date": m["held_on"],
                            "label": f'{m["type"]} - {sub["name"]} ({m["pct"]}%)',
                        })

            if time_skill and total and in_scope(by_id[time_skill], dc):
                att = round(100 * present / total, 1)
                per[time_skill].append({"w": ATTENDANCE_RELIABILITY, "score": att / 100,
                                        "source": "attendance", "date": None,
                                        "label": f"Overall attendance ({att}%)"})

            for e in ledger.get(sid, []):
                sk = by_id.get(e["skill_id"])
                if not sk or not in_scope(sk, dc):
                    continue
                per[e["skill_id"]].append({
                    "w": RELIABILITY.get(e["source"], 0.3) * decay(_d(e["evidence_date"]), today),
                    "score": float(e["score"]), "source": e["source"], "date": e["evidence_date"],
                    "label": e["title"],
                })

            for skill_id, items in per.items():
                p, c, W = estimate(items)
                items.sort(key=lambda x: -x["w"])
                dates = [it["date"] for it in items if it["date"]]
                rows.append({
                    "student_id": sid, "skill_id": skill_id,
                    "proficiency": round(p, 4), "confidence": round(c, 4),
                    "evidence_count": len(items),
                    "last_evidence_at": max(dates) if dates else None,
                    "trace": {
                        "total_weight": round(W, 3), "n": len(items),
                        "top": [{"label": it["label"], "source": it["source"],
                                 "score": round(it["score"] * 100, 1), "weight": round(it["w"], 3),
                                 "date": it["date"]} for it in items[:6]],
                        "params": {"half_life_days": HALF_LIFE_DAYS, "prior": [PRIOR_A, PRIOR_B],
                                   "conf_k": CONF_K},
                    },
                    "algo_version": ALGO_VERSION, "updated_at": now,
                })

        for j in range(0, len(rows), 500):
            sb.table("student_skill_state").upsert(rows[j:j + 500],
                                                   on_conflict="student_id,skill_id").execute()
        written += len(rows)
    return written


# ---------------- read models ----------------
def build_profile(student_id, dept_code):
    skills = [s for s in sb.table("skills").select("*").execute().data if in_scope(s, dept_code)]
    states = {r["skill_id"]: r for r in sb.table("student_skill_state").select("*")
              .eq("student_id", student_id).execute().data}

    rows, groups = [], defaultdict(list)
    for s in sorted(skills, key=lambda x: (GROUP_ORDER.index(x["skill_group"])
                                           if x["skill_group"] in GROUP_ORDER else 99, x["name"])):
        st = states.get(s["id"])
        rows.append({
            "code": s["code"], "name": s["name"], "group": s["skill_group"], "category": s["category"],
            "proficiency": round(float(st["proficiency"]) * 100, 1) if st else None,
            "confidence": round(float(st["confidence"]) * 100, 1) if st else None,
            "evidence_count": st["evidence_count"] if st else 0,
            "last_evidence_at": st["last_evidence_at"] if st else None,
            "trace": st["trace"] if st else None,
        })
        if st:
            groups[s["skill_group"]].append(float(st["proficiency"]) * 100)

    totals = defaultdict(int)
    for s in skills:
        totals[s["skill_group"]] += 1
    radar = [{"group": g, "score": round(sum(groups[g]) / len(groups[g]), 1) if groups[g] else 0,
              "assessed": len(groups[g]), "total": totals[g]}
             for g in GROUP_ORDER if totals[g]]
    return {"radar": radar, "skills": rows}


def build_readiness(student_id, dept_code):
    states = {r["skill_id"]: r for r in sb.table("student_skill_state").select("*")
              .eq("student_id", student_id).execute().data}
    skills = {s["id"]: s for s in sb.table("skills").select("id,code,name").execute().data}
    roles = [r for r in sb.table("job_roles").select("*").order("id").execute().data
             if dept_code in r["dept_codes"]]
    reqs = (sb.table("role_skills").select("*").in_("role_id", [r["id"] for r in roles]).execute().data
            if roles else [])

    out = []
    for role in roles:
        mine = [x for x in reqs if x["role_id"] == role["id"]]
        total_imp = sum(x["importance"] for x in mine) or 1
        acc = conf = 0.0
        rows = []
        for x in mine:
            st = states.get(x["skill_id"])
            p = float(st["proficiency"]) if st else 0.5   # no evidence: neutral prior, zero confidence
            c = float(st["confidence"]) if st else 0.0
            L = float(x["required_level"])
            acc += x["importance"] * min(p / L, 1)
            conf += x["importance"] * c
            status = ("unassessed" if c < 0.2 else "met" if p >= L
                      else "close" if p >= 0.85 * L else "gap")
            rows.append({
                "code": skills[x["skill_id"]]["code"], "name": skills[x["skill_id"]]["name"],
                "required": round(L * 100), "proficiency": round(p * 100, 1),
                "confidence": round(c * 100, 1), "importance": x["importance"],
                "gap": round(max(0.0, L - p) * 100, 1), "status": status,
            })
        rows.sort(key=lambda r: -(r["importance"] * r["gap"]))
        out.append({"role_code": role["code"], "role_name": role["name"],
                    "readiness": round(100 * acc / total_imp, 1),
                    "confidence": round(100 * conf / total_imp, 1), "skills": rows})
    return out