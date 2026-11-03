from ..supabase_client import supabase_admin as sb
from .notify import people_names

STAFF = ("faculty", "hod", "admin")


def _parent_child(parent_id):
    rows = sb.table("parent_student_link").select("student_id").eq("parent_id", parent_id).limit(1).execute().data
    return rows[0]["student_id"] if rows else None


def _visible_departments(user):
    if user.role == "admin":
        return [d["id"] for d in sb.table("departments").select("id").execute().data]
    if user.role in ("hod", "faculty"):
        return [user.department_id]
    sid = user.id if user.role == "student" else _parent_child(user.id)
    if not sid:
        return []
    rows = sb.table("students").select("department_id").eq("id", sid).limit(1).execute().data
    return [rows[0]["department_id"]] if rows else []

def _roadmap_items(user, start, end):
    """Checkpoints (and projects for students/parents) from active roadmaps."""
    if user.role == "student":
        sids = [user.id]
    elif user.role == "parent":
        child = _parent_child(user.id)
        sids = [child] if child else []
    elif user.role == "faculty":
        sids = [s["id"] for s in sb.table("students").select("id").eq("advisor_id", user.id).execute().data]
    else:
        return []
    if not sids:
        return []

    rms = (sb.table("roadmaps").select("id,student_id").in_("student_id", sids)
           .eq("status", "active").execute().data)
    if not rms:
        return []
    owner = {r["id"]: r["student_id"] for r in rms}
    kinds = ["checkpoint"] if user.role == "faculty" else ["checkpoint", "project"]
    rows = (sb.table("roadmap_items").select("id,roadmap_id,kind,title,due_date")
            .in_("roadmap_id", list(owner)).in_("kind", kinds).neq("status", "done")
            .gte("due_date", start).lte("due_date", end).execute().data)

    names = people_names(list(owner.values())) if user.role == "faculty" else {}
    out = []
    for r in rows:
        sid = owner[r["roadmap_id"]]
        if user.role == "faculty":
            title, link = f"Checkpoint: {names.get(sid)}", f"/students/{sid}/roadmap"
        else:
            title, link = r["title"], "/roadmap"
        out.append({"id": f"roadmap-{r['id']}", "type": "roadmap", "title": title,
                    "date": r["due_date"], "link": link})
    return out


def get_range(user, start: str, end: str):
    items = []

    mq = (sb.table("meetings").select("id,student_id,organizer_id,scheduled_at,location,status,alert_id")
          .gte("scheduled_at", f"{start}T00:00:00").lte("scheduled_at", f"{end}T23:59:59")
          .in_("status", ["pending", "accepted"]))
    if user.role == "student":
        mq = mq.eq("student_id", user.id)
    elif user.role == "parent":
        mq = mq.eq("parent_id", user.id)
    elif user.role in STAFF:
        mq = mq.eq("organizer_id", user.id)
    meetings = mq.execute().data

    names = people_names([m["student_id"] for m in meetings] + [m["organizer_id"] for m in meetings])
    for m in meetings:
        who = names.get(m["student_id"]) if user.role in STAFF else names.get(m["organizer_id"])
        items.append({
            "id": f"meeting-{m['id']}", "type": "meeting",
            "title": f"Meeting: {who}" if user.role in STAFF else f"Meeting with {who}",
            "date": m["scheduled_at"][:10], "time": m["scheduled_at"][11:16], "status": m["status"],
            "link": f"/alerts/{m['alert_id']}" if m.get("alert_id") else "/meetings",
        })

    dept_ids = _visible_departments(user)
    if dept_ids:
        for e in (sb.table("events").select("id,name,held_on").in_("department_id", dept_ids)
                  .gte("held_on", start).lte("held_on", end).execute().data):
            items.append({"id": f"event-{e['id']}", "type": "event", "title": e["name"],
                          "date": e["held_on"], "link": None})

        for n in (sb.table("calendar_notes").select("*").in_("department_id", dept_ids)
                  .gte("start_date", start).lte("start_date", end).execute().data):
            items.append({"id": f"note-{n['id']}", "type": n["note_type"], "title": n["title"],
                          "date": n["start_date"], "end_date": n["end_date"], "link": None})

    items += _roadmap_items(user, start, end)
    return items