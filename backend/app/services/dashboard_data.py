import time
from collections import defaultdict
from datetime import datetime, timezone

from ..supabase_client import supabase_admin as sb
from .access import assert_can_view_student
from .analytics import PASS_PCT, fetch_all, load_subjects, summarise

_CACHE: dict = {}
TTL = 120  # seconds
def clear_dept_cache(dept_id=None):
    """Called after data changes so dashboards show fresh numbers."""
    if dept_id is None:
        _CACHE.clear()
    else:
        _CACHE.pop(dept_id, None)

MARKS_BINS = [("<40", 0, 40), ("40-50", 40, 50), ("50-60", 50, 60), ("60-70", 60, 70),
              ("70-80", 70, 80), ("80-90", 90 - 10, 90), ("90+", 90, 101)]
ATT_BINS = [("<65", 0, 65), ("65-75", 65, 75), ("75-85", 75, 85), ("85-95", 85, 95), ("95+", 95, 101)]


def mean(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 1) if xs else None


def histogram(values, bins):
    out = [{"label": lab, "count": 0} for lab, _, _ in bins]
    for v in values:
        if v is None:
            continue
        for i, (_, lo, hi) in enumerate(bins):
            if lo <= v < hi:
                out[i]["count"] += 1
                break
    return out


def risk_counts(records):
    c = {"low": 0, "medium": 0, "high": 0}
    for r in records:
        c[r["summary"]["risk_level"]] += 1
    return c


def kpis(records):
    rc = risk_counts(records)
    scored = [r for r in records if r["summary"]["avg_pct"] is not None]
    passed = sum(1 for r in scored if r["summary"]["failing_subjects"] == 0)
    return {
        "students": len(records),
        "avg_pct": mean([r["summary"]["avg_pct"] for r in records]),
        "attendance_pct": mean([r["summary"]["attendance_pct"] for r in records]),
        "pass_pct": round(100 * passed / len(scored), 1) if scored else None,
        "high_risk": rc["high"], "medium_risk": rc["medium"], "low_risk": rc["low"],
        "failing_subject_total": sum(r["summary"]["failing_subjects"] for r in records),
    }


def type_averages(subject_maps):
    """Average % per assessment type, ordered by the date it was held."""
    acc = {}
    for subs in subject_maps:
        for s in subs.values():
            for m in s["marks"]:
                a = acc.setdefault(m["type"], {"vals": [], "date": None})
                a["vals"].append(m["pct"])
                d = m["held_on"]
                if d and (a["date"] is None or d < a["date"]):
                    a["date"] = d
    rows = [{"type": t, "avg_pct": round(sum(a["vals"]) / len(a["vals"]), 1), "date": a["date"]}
            for t, a in acc.items()]
    return sorted(rows, key=lambda r: r["date"] or "")


def student_row(r):
    s = r["summary"]
    return {"id": r["id"], "name": r["name"], "roll_no": r["roll_no"], "year": r["year"],
            "risk_level": s["risk_level"], "risk_score": s["risk_score"],
            "attendance_pct": s["attendance_pct"], "avg_pct": s["avg_pct"]}


def get_dept_data(dept_id: int) -> dict:
    hit = _CACHE.get(dept_id)
    if hit and time.time() - hit[0] < TTL:
        return hit[1]

    students = fetch_all(lambda: sb.table("students").select("id,roll_no,year,section")
                         .eq("department_id", dept_id).order("id"))
    ids = [s["id"] for s in students]

    names = {}
    for i in range(0, len(ids), 50):
        for p in sb.table("profiles").select("id,full_name").in_("id", ids[i:i + 50]).execute().data:
            names[p["id"]] = p["full_name"]

    subjects = {}
    for i in range(0, len(ids), 40):
        subjects.update(load_subjects(ids[i:i + 40]))

    offs = (sb.table("course_offerings")
            .select("id,faculty_id,courses!inner(code,name,semester,department_id)")
            .eq("courses.department_id", dept_id).order("id").execute().data)
    offerings = {
        o["id"]: {"id": o["id"], "faculty_id": o["faculty_id"], "code": o["courses"]["code"],
                  "name": o["courses"]["name"], "year": (o["courses"]["semester"] + 1) // 2}
        for o in offs
    }

    records = []
    for s in students:
        subs = subjects.get(s["id"], {})
        records.append({**s, "name": names.get(s["id"]), "summary": summarise(subs), "subjects": subs})

    data = {"records": records, "offerings": offerings}
    _CACHE[dept_id] = (time.time(), data)
    return data


def department_dashboard(dept: dict, year=None):
    d = get_dept_data(dept["id"])
    everyone = d["records"]
    rec = [r for r in everyone if year is None or r["year"] == year]

    by_year = [{"year": y, **kpis([r for r in everyone if r["year"] == y])} for y in (1, 2, 3, 4)]

    stats = defaultdict(lambda: {"marks": [], "att": [], "pass": 0, "n": 0})
    for r in rec:
        for oid, sub in r["subjects"].items():
            st = stats[oid]
            if sub["avg_pct"] is not None:
                st["marks"].append(sub["avg_pct"])
                st["n"] += 1
                if sub["avg_pct"] >= PASS_PCT:
                    st["pass"] += 1
            if sub["attendance_pct"] is not None:
                st["att"].append(sub["attendance_pct"])

    courses = []
    for oid, st in stats.items():
        o = d["offerings"].get(oid)
        if not o:
            continue
        courses.append({
            "offering_id": oid, "code": o["code"], "name": o["name"], "year": o["year"],
            "avg_pct": mean(st["marks"]), "attendance_pct": mean(st["att"]),
            "pass_pct": round(100 * st["pass"] / st["n"], 1) if st["n"] else None,
            "students": st["n"],
        })
    courses.sort(key=lambda c: c["code"])

    by_risk = sorted(rec, key=lambda r: -r["summary"]["risk_score"])
    by_marks = sorted([r for r in rec if r["summary"]["avg_pct"] is not None],
                      key=lambda r: -r["summary"]["avg_pct"])
    return {
        "department": dept, "year": year, "kpis": kpis(rec), "by_year": by_year,
        "risk": risk_counts(rec),
        "marks_hist": histogram([r["summary"]["avg_pct"] for r in rec], MARKS_BINS),
        "att_hist": histogram([r["summary"]["attendance_pct"] for r in rec], ATT_BINS),
        "courses": courses,
        "assessment_trend": type_averages([r["subjects"] for r in rec]),
        "at_risk": [student_row(r) for r in by_risk[:8] if r["summary"]["risk_level"] != "low"],
        "top": [student_row(r) for r in by_marks[:5]],
    }


def institute_dashboard(depts):
    out, allrec = [], []
    for dept in depts:
        recs = get_dept_data(dept["id"])["records"]
        allrec += recs
        out.append({"code": dept["code"], "name": dept["name"], **kpis(recs)})
    return {"departments": out, "totals": kpis(allrec)}


def faculty_dashboard(user_id: str, dept_id: int):
    d = get_dept_data(dept_id)
    mine = sorted((o for o in d["offerings"].values() if o["faculty_id"] == user_id),
                  key=lambda o: o["code"])
    classes, taught, tot_valid, tot_pass, all_marks = [], {}, 0, 0, []

    for o in mine:
        oid = o["id"]
        enrolled = [r for r in d["records"] if oid in r["subjects"]]
        for r in enrolled:
            taught[r["id"]] = r
        marks = [r["subjects"][oid]["avg_pct"] for r in enrolled]
        valid = [m for m in marks if m is not None]
        all_marks += valid
        tot_valid += len(valid)
        tot_pass += sum(1 for m in valid if m >= PASS_PCT)
        classes.append({
            "offering_id": oid, "code": o["code"], "name": o["name"], "year": o["year"],
            "students": len(enrolled), "avg_pct": mean(marks),
            "attendance_pct": mean([r["subjects"][oid]["attendance_pct"] for r in enrolled]),
            "pass_pct": round(100 * sum(1 for m in valid if m >= PASS_PCT) / len(valid), 1) if valid else None,
            **risk_counts(enrolled),
        })

    alerts = (sb.table("alerts").select("id").eq("assigned_to", user_id)
              .in_("status", ["open", "actioned"]).execute().data)
    now = datetime.now(timezone.utc).isoformat()
    meetings = (sb.table("meetings").select("id").eq("organizer_id", user_id)
                .in_("status", ["pending", "accepted"]).gte("scheduled_at", now).execute().data)

    return {
        "kpis": {
            "classes": len(classes), "students": len(taught), "avg_pct": mean(all_marks),
            "pass_pct": round(100 * tot_pass / tot_valid, 1) if tot_valid else None,
            "high_risk": risk_counts(list(taught.values()))["high"],
            "open_alerts": len(alerts), "upcoming_meetings": len(meetings),
        },
        "classes": classes,
    }


def student_dashboard(user, sid: str):
    rows = (sb.table("students")
            .select("id,roll_no,department_id,year,section,departments(code,name)")
            .eq("id", sid).limit(1).execute().data)
    if not rows:
        from fastapi import HTTPException
        raise HTTPException(404, "Student not found")
    st = rows[0]
    assert_can_view_student(user, st)

    person = sb.table("profiles").select("full_name").eq("id", sid).limit(1).execute().data[0]
    subs = load_subjects([sid]).get(sid, {})

    d = get_dept_data(st["department_id"])
    peers = [r for r in d["records"] if r["year"] == st["year"]]
    cm, ca = defaultdict(list), defaultdict(list)
    for r in peers:
        for oid, s in r["subjects"].items():
            if s["avg_pct"] is not None:
                cm[oid].append(s["avg_pct"])
            if s["attendance_pct"] is not None:
                ca[oid].append(s["attendance_pct"])

    subjects = [{
        "offering_id": s["offering_id"], "code": s["code"], "name": s["name"],
        "attendance_pct": s["attendance_pct"], "avg_pct": s["avg_pct"],
        "class_avg_pct": mean(cm[s["offering_id"]]),
        "class_attendance_pct": mean(ca[s["offering_id"]]),
    } for s in sorted(subs.values(), key=lambda s: s["code"])]

    mine = type_averages([subs])
    cls = {r["type"]: r["avg_pct"] for r in type_averages([r["subjects"] for r in peers])}
    trend = [{"type": r["type"], "you": r["avg_pct"], "class_avg": cls.get(r["type"])} for r in mine]

    now = datetime.now(timezone.utc).isoformat()
    meetings = (sb.table("meetings").select("id,scheduled_at,location,status")
                .eq("student_id", sid).in_("status", ["pending", "accepted"])
                .gte("scheduled_at", now).order("scheduled_at").limit(3).execute().data)

    return {
        "student": {"id": sid, "full_name": person["full_name"], "roll_no": st["roll_no"],
                    "year": st["year"], "section": st["section"], "department": st["departments"]},
        "summary": summarise(subs), "subjects": subjects, "trend": trend,
        "upcoming_meetings": meetings,
    }
