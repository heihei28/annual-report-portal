from datetime import datetime, timezone

from ..supabase_client import supabase_admin as sb
from .analytics import fetch_all, load_subjects, summarise
from .notify import notify


def _now():
    return datetime.now(timezone.utc).isoformat()


def scan(dept_id=None):
    """Recompute risk for students (one department, or all if dept_id is None).
    Creates alerts for medium/high risk, refreshes existing ones,
    and auto-resolves alerts whose risk dropped back to low."""

    def build_students():
        q = sb.table("students").select("id,department_id,advisor_id")
        if dept_id:
            q = q.eq("department_id", dept_id)
        return q.order("id")

    students = fetch_all(build_students)

    subjects = {}
    ids = [s["id"] for s in students]
    for i in range(0, len(ids), 40):
        subjects.update(load_subjects(ids[i:i + 40]))

    def build_active():
        q = sb.table("alerts").select("id,student_id,severity").in_("status", ["open", "actioned"])
        if dept_id:
            q = q.eq("department_id", dept_id)
        return q.order("id")

    active = {a["student_id"]: a for a in fetch_all(build_active)}

    new_rows, updated, resolved = [], 0, 0
    for s in students:
        m = summarise(subjects.get(s["id"], {}))
        cur = active.get(s["id"])

        if m["risk_level"] == "low":
            if cur:
                sb.table("alerts").update({"status": "resolved", "updated_at": _now()}) \
                    .eq("id", cur["id"]).execute()
                sb.table("alert_actions").insert({
                    "alert_id": cur["id"], "action_type": "auto_resolved",
                    "notes": "Risk level returned to low.",
                }).execute()
                resolved += 1
            continue

        fields = {
            "severity": m["risk_level"], "risk_score": m["risk_score"], "reasons": m["reasons"],
            "metrics": {k: m[k] for k in ("attendance_pct", "avg_pct", "failing_subjects", "trend")},
            "updated_at": _now(),
        }
        if cur:
            sb.table("alerts").update(fields).eq("id", cur["id"]).execute()
            updated += 1
        else:
            new_rows.append({**fields, "student_id": s["id"],
                             "department_id": s["department_id"], "assigned_to": s["advisor_id"]})

    created = []
    for i in range(0, len(new_rows), 200):
        created += sb.table("alerts").insert(new_rows[i:i + 200]).execute().data

    per_advisor = {}
    for a in created:
        if a["assigned_to"]:
            per_advisor.setdefault(a["assigned_to"], []).append(a)
    for advisor, items in per_advisor.items():
        high = sum(1 for a in items if a["severity"] == "high")
        notify([advisor], f"{len(items)} new student alert(s)",
               f"{high} high risk. Review them and choose actions.", "alert_new", link="/alerts")

    return {"scanned": len(students), "created": len(created), "updated": updated, "resolved": resolved}