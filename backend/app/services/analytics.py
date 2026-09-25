from collections import defaultdict

from ..supabase_client import supabase_admin as sb
from .risk import assess_risk

PASS_PCT = 40


def fetch_all(build, page=1000):
    """Supabase returns max 1000 rows per request. `build` must return a fresh, ordered query."""
    rows, start = [], 0
    while True:
        chunk = build().range(start, start + page - 1).execute().data
        rows.extend(chunk)
        if len(chunk) < page:
            return rows
        start += page


def load_subjects(student_ids):
    """Returns {student_id: {offering_id: subject_dict}} with marks and attendance per subject."""
    if not student_ids:
        return {}

    enr = fetch_all(lambda: sb.table("enrollments")
        .select("student_id,offering_id,course_offerings(id,courses(code,name))")
        .in_("student_id", student_ids)
        .order("student_id").order("offering_id"))
    marks = fetch_all(lambda: sb.table("marks")
        .select("student_id,score,assessments(type,max_marks,held_on,offering_id)")
        .in_("student_id", student_ids).order("id"))
    att = fetch_all(lambda: sb.table("attendance")
        .select("student_id,offering_id,status")
        .in_("student_id", student_ids).order("id"))

    out = defaultdict(dict)
    for e in enr:
        c = e["course_offerings"]["courses"]
        out[e["student_id"]][e["offering_id"]] = {
            "offering_id": e["offering_id"], "code": c["code"], "name": c["name"],
            "present": 0, "total": 0, "marks": [],
        }

    for m in marks:
        a = m["assessments"]
        subj = out[m["student_id"]].get(a["offering_id"])
        if subj is None:
            continue
        score, mx = float(m["score"]), float(a["max_marks"])
        subj["marks"].append({
            "type": a["type"], "held_on": a["held_on"],
            "score": score, "max": mx, "pct": round(score / mx * 100, 1),
        })

    for a in att:
        subj = out[a["student_id"]].get(a["offering_id"])
        if subj is None:
            continue
        subj["total"] += 1
        if a["status"] in ("present", "od"):
            subj["present"] += 1

    for subjects in out.values():
        for s in subjects.values():
            s["marks"].sort(key=lambda x: x["held_on"] or "")
            s["attendance_pct"] = round(100 * s["present"] / s["total"], 1) if s["total"] else None
            s["avg_pct"] = (round(sum(x["pct"] for x in s["marks"]) / len(s["marks"]), 1)
                            if s["marks"] else None)
    return out


def summarise(subjects: dict):
    subs = list(subjects.values())
    present = sum(s["present"] for s in subs)
    total = sum(s["total"] for s in subs)
    att = round(100 * present / total, 1) if total else None

    avgs = [s["avg_pct"] for s in subs if s["avg_pct"] is not None]
    avg = round(sum(avgs) / len(avgs), 1) if avgs else None
    failing = sum(1 for a in avgs if a < PASS_PCT)

    firsts = [s["marks"][0]["pct"] for s in subs if len(s["marks"]) >= 2]
    lasts = [s["marks"][-1]["pct"] for s in subs if len(s["marks"]) >= 2]
    trend = round(sum(lasts) / len(lasts) - sum(firsts) / len(firsts), 1) if firsts else 0.0

    score, level, reasons = assess_risk(att, avg, failing, trend)
    return {
        "attendance_pct": att, "avg_pct": avg, "failing_subjects": failing,
        "trend": trend, "risk_score": score, "risk_level": level, "reasons": reasons,
    }