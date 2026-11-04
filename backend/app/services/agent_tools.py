from datetime import datetime, timedelta, timezone

from ..auth.deps import CurrentUser
from ..supabase_client import supabase_admin as sb
from .analytics import load_subjects, summarise
from .notify import notify, people_names

IST = timezone(timedelta(hours=5, minutes=30))
STAFF = ("faculty", "hod", "admin")
FAMILY = ("student", "parent")
ALL_ROLES = STAFF + FAMILY
MAX_RECIPIENTS = 30

# True: find_student also returns names so the assistant can tell matches apart.
# False: only roll numbers are returned and the assistant asks you for roll numbers.
SHARE_NAMES_IN_SEARCH = True


class ToolError(Exception):
    """A problem the model (and user) should hear about, for example an out-of-scope student."""


# ---------------- helpers ----------------
def _now_iso():
    return datetime.now(timezone.utc).isoformat()


def text_arg(v, label, limit=500):
    s = str(v or "").strip()
    if not s:
        raise ToolError(f"{label} is required")
    if len(s) > limit:
        raise ToolError(f"{label} is longer than {limit} characters")
    return s


def parse_ts(s):
    return datetime.fromisoformat(str(s).replace("Z", "+00:00"))


def when_text(dt):
    return dt.astimezone(IST).strftime("%a %d %b %Y, %I:%M %p IST")


def parse_when(v):
    try:
        dt = datetime.fromisoformat(str(v).strip().replace("Z", "+00:00"))
    except ValueError:
        raise ToolError("scheduled_at must be ISO 8601, for example 2026-09-28T15:00:00+05:30")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=IST)
    now = datetime.now(timezone.utc)
    if dt <= now + timedelta(minutes=5):
        raise ToolError("The meeting time must be in the future")
    if dt > now + timedelta(days=180):
        raise ToolError("The meeting time is too far ahead")
    return dt


def students_by_id(ids):
    ids = list(dict.fromkeys(i for i in ids if i))
    out = {}
    for i in range(0, len(ids), 50):
        rows = (sb.table("students").select("id,roll_no,year,department_id,advisor_id")
                .in_("id", ids[i:i + 50]).execute().data)
        for s in rows:
            out[s["id"]] = s
    return out


def parents_of(student_ids):
    ids = list(dict.fromkeys(student_ids))
    out = {}
    for i in range(0, len(ids), 50):
        rows = (sb.table("parent_student_link").select("parent_id,student_id")
                .in_("student_id", ids[i:i + 50]).execute().data)
        for r in rows:
            out.setdefault(r["student_id"], []).append(r["parent_id"])
    return out


def resolve_students(user: CurrentUser, roll_nos):
    """Roll numbers -> student rows, enforcing the same department rule as the rest of the app."""
    if isinstance(roll_nos, str):
        roll_nos = [roll_nos]
    rolls = list(dict.fromkeys(str(r).strip().upper() for r in (roll_nos or []) if str(r).strip()))
    if not rolls:
        raise ToolError("At least one roll number is needed")
    if len(rolls) > MAX_RECIPIENTS:
        raise ToolError(f"At most {MAX_RECIPIENTS} students at a time")
    rows = (sb.table("students").select("id,roll_no,year,department_id,advisor_id")
            .in_("roll_no", rolls).execute().data)
    found = {r["roll_no"].upper(): r for r in rows}
    missing = [r for r in rolls if r not in found]
    if missing:
        raise ToolError(f"Unknown roll number(s): {', '.join(missing)}")
    for r in found.values():
        if user.role != "admin" and r["department_id"] != user.department_id:
            raise ToolError(f"{r['roll_no']} is outside your department")
    return [found[r] for r in rolls]


def metrics_for(student_id):
    subs = load_subjects([student_id]).get(student_id, {})
    s = summarise(subs)
    weakest = sorted(subs.values(), key=lambda x: x["avg_pct"] if x["avg_pct"] is not None else 101)[:3]
    return {
        "attendance_pct": s["attendance_pct"], "avg_pct": s["avg_pct"],
        "failing_subjects": s["failing_subjects"], "trend_points": s["trend"],
        "risk_level": s["risk_level"], "risk_reasons": s["reasons"],
        "weakest_subjects": [{"subject": x["name"], "avg_pct": x["avg_pct"],
                              "attendance_pct": x["attendance_pct"]} for x in weakest],
    }

def _team_args(user, args):
    if user.role == "admin" or not user.department_id:
        raise ToolError("Team plans from the assistant are for faculty and HoDs. Admins can use the Team builder page.")
    role = text_arg(args.get("role_code"), "role_code", 60)
    try:
        size = int(args.get("team_size") or 4)
        year = int(args["year"]) if args.get("year") else None
    except (TypeError, ValueError):
        raise ToolError("team_size and year must be numbers")
    rolls = args.get("roll_nos") or None
    return role, size, year, rolls


def _make_plan(user, args):
    from fastapi import HTTPException
    from . import teams as TS
    role, size, year, rolls = _team_args(user, args)
    try:
        return TS.plan(user.department_id, role, size, year, rolls), role, size, year
    except HTTPException as e:
        raise ToolError(str(e.detail))


def form_teams_preview(user, args):
    res, _, _, _ = _make_plan(user, args)
    s = res["summary"]
    details = [
        f"{s['students']} students into {s['teams']} teams for {res['role']['name']}",
        f"Skill coverage {s['coverage_pct']}% (random shuffle: {s['baseline']['coverage_pct']}%)",
        f"Strength gap between teams {s['spread']} points (random shuffle: {s['baseline']['spread']})",
    ]
    details += [f"Team {t['no']}: " + ", ".join(m["roll_no"] for m in t["members"]) for t in res["teams"][:12]]
    return {"summary": f"Form {s['teams']} balanced teams and save the plan", "details": details}


def form_teams_execute(user, args):
    from . import teams as TS
    res, role, size, year = _make_plan(user, args)       # re-run at confirm time: same input, same teams
    name = str(args.get("plan_name") or f"Teams for {role}").strip()[:80]
    saved = TS.save_plan(user, user.department_id, name, role, size, year, res["assignment"])
    m = saved["metrics"]
    return f"Saved '{name}': {m['teams']} teams, skill coverage {m['coverage_pct']}%, strength gap {m['spread']} points."


# ---------------- read tools ----------------
def find_student(user, args):
    q = str(args.get("query") or "").strip()
    if len(q) < 2:
        raise ToolError("Give at least 2 characters of a name or roll number")
    cols = "id,roll_no,year,department_id,departments(code)"
    found = {}

    sq = sb.table("students").select(cols).ilike("roll_no", f"%{q}%")
    if user.role != "admin":
        sq = sq.eq("department_id", user.department_id)
    for s in sq.limit(8).execute().data:
        found[s["id"]] = s

    pq = sb.table("profiles").select("id").eq("role", "student").ilike("full_name", f"%{q}%")
    if user.role != "admin":
        pq = pq.eq("department_id", user.department_id)
    ids = [p["id"] for p in pq.limit(8).execute().data]
    if ids:
        for s in sb.table("students").select(cols).in_("id", ids).execute().data:
            found.setdefault(s["id"], s)

    names = people_names(list(found)) if SHARE_NAMES_IN_SEARCH else {}
    matches = []
    for sid, s in list(found.items())[:8]:
        row = {"roll_no": s["roll_no"], "department": s["departments"]["code"], "year": s["year"]}
        if SHARE_NAMES_IN_SEARCH:
            row["name"] = names.get(sid)
        matches.append(row)
    return {"matches": matches, "count": len(matches)}


def get_student_summary(user, args):
    st = resolve_students(user, [args.get("roll_no")])[0]
    alert = (sb.table("alerts").select("id,status,severity,escalated").eq("student_id", st["id"])
             .in_("status", ["open", "actioned"]).limit(1).execute().data)
    has_parent = bool(sb.table("parent_student_link").select("parent_id")
                      .eq("student_id", st["id"]).limit(1).execute().data)
    return {"roll_no": st["roll_no"], "year": st["year"], **metrics_for(st["id"]),
            "active_alert": alert[0] if alert else None, "parent_account_linked": has_parent}


def list_at_risk_students(user, args):
    sev = args.get("severity") or "any"
    scope = args.get("scope") or ("my_advisees" if user.role == "faculty" else "department")
    year = args.get("year")
    try:
        limit = max(1, min(int(args.get("limit") or 10), 15))
    except (TypeError, ValueError):
        limit = 10

    q = (sb.table("alerts").select("id,student_id,severity,risk_score,reasons,metrics,status")
         .in_("status", ["open", "actioned"]))
    if user.role != "admin":
        q = q.eq("department_id", user.department_id)
    if scope == "my_advisees":
        q = q.eq("assigned_to", user.id)
    if sev in ("high", "medium"):
        q = q.eq("severity", sev)
    rows = q.order("risk_score", desc=True).limit(80).execute().data
    if not rows:
        return {"students": [], "note": "No active alerts found. The alert scan may need to be run from the Alerts page."}

    sts = students_by_id([r["student_id"] for r in rows])
    out = []
    for r in rows:
        s = sts.get(r["student_id"])
        if not s or (year and s["year"] != int(year)):
            continue
        out.append({"roll_no": s["roll_no"], "year": s["year"], "alert_id": r["id"],
                    "severity": r["severity"], "risk_score": r["risk_score"],
                    "status": r["status"], "main_reasons": r["reasons"][:2],
                    "attendance_pct": r["metrics"].get("attendance_pct"),
                    "avg_pct": r["metrics"].get("avg_pct")})
        if len(out) >= limit:
            break
    return {"students": out, "scope": scope}


def get_my_meetings(user, args):
    q = sb.table("meetings").select("id,student_id,scheduled_at,location,agenda,status,response_note")
    if user.role == "student":
        q = q.eq("student_id", user.id)
    elif user.role == "parent":
        q = q.eq("parent_id", user.id)
    else:
        q = q.eq("organizer_id", user.id)
    rows = (q.in_("status", ["pending", "accepted", "reschedule_requested"])
            .order("scheduled_at").limit(10).execute().data)
    rolls = students_by_id([r["student_id"] for r in rows]) if user.role in STAFF else {}
    out = []
    for r in rows:
        item = {"meeting_id": r["id"], "when": when_text(parse_ts(r["scheduled_at"])),
                "location": r["location"], "agenda": r["agenda"], "status": r["status"],
                "reply_note": r["response_note"]}
        if rolls:
            item["roll_no"] = rolls[r["student_id"]]["roll_no"]
        out.append(item)
    return {"meetings": out}


def get_my_summary(user, args):
    if user.role == "student":
        ids = [user.id]
    else:
        links = sb.table("parent_student_link").select("student_id").eq("parent_id", user.id).execute().data
        ids = [l["student_id"] for l in links]
    if not ids:
        raise ToolError("No student is linked to this account")
    return {"students": [metrics_for(i) for i in ids[:3]]}


# ---------------- write tools: send_message (staff) ----------------
def send_message_preview(user, args):
    studs = resolve_students(user, args.get("roll_nos"))
    msg = text_arg(args.get("message"), "Message")
    inc = bool(args.get("include_parents"))
    ids = [s["id"] for s in studs]
    names = people_names(ids)
    details = ["Students: " + ", ".join(f"{names.get(s['id'])} ({s['roll_no']})" for s in studs)]
    if inc:
        n = sum(len(v) for v in parents_of(ids).values())
        details.append(f"Also notifying {n} linked parent account(s)")
    details.append(f"Message: {msg}")
    return {"summary": f"Send a message to {len(studs)} student(s)", "details": details}


def send_message_execute(user, args):
    studs = resolve_students(user, args.get("roll_nos"))
    msg = text_arg(args.get("message"), "Message")
    ids = [s["id"] for s in studs]
    me = user.full_name or "Your faculty advisor"
    notify(ids, f"Message from {me}", msg, "faculty_message", user.id)
    text = f"Message sent to {len(ids)} student(s)"
    if args.get("include_parents"):
        pids = list(dict.fromkeys(p for v in parents_of(ids).values() for p in v))
        notify(pids, f"Update from {me}", msg, "faculty_message", user.id)
        text += f" and {len(pids)} parent(s)"
    return text + "."


# ---------------- write tools: schedule_meeting (staff) ----------------
def _meeting_args(user, args):
    st = resolve_students(user, [args.get("roll_no")])[0]
    dt = parse_when(args.get("scheduled_at"))
    loc = str(args.get("location") or "").strip()[:80] or "Faculty cabin"
    agenda = str(args.get("agenda") or "").strip()[:300]
    return st, dt, loc, agenda, bool(args.get("include_parent"))


def schedule_meeting_preview(user, args):
    st, dt, loc, agenda, inc = _meeting_args(user, args)
    name = people_names([st["id"]]).get(st["id"])
    details = [f"Student: {name} ({st['roll_no']})", f"When: {when_text(dt)}", f"Where: {loc}"]
    if agenda:
        details.append(f"Agenda: {agenda}")
    if inc:
        has = bool(parents_of([st["id"]]).get(st["id"]))
        details.append("A linked parent will also be invited" if has
                       else "No parent account is linked, so only the student is invited")
    return {"summary": "Schedule a meeting", "details": details}


def schedule_meeting_execute(user, args):
    st, dt, loc, agenda, inc = _meeting_args(user, args)
    parents = parents_of([st["id"]]).get(st["id"], []) if inc else []
    al = (sb.table("alerts").select("id").eq("student_id", st["id"])
          .in_("status", ["open", "actioned"]).limit(1).execute().data)
    alert_id = al[0]["id"] if al else None

    row = sb.table("meetings").insert({
        "alert_id": alert_id, "organizer_id": user.id, "student_id": st["id"],
        "parent_id": parents[0] if parents else None,
        "scheduled_at": dt.isoformat(), "location": loc, "agenda": agenda or None,
    }).execute().data[0]

    me = user.full_name or "Your faculty advisor"
    notify([st["id"]] + parents[:1], f"Meeting requested by {me}",
           "Open Meetings to see the time and accept or ask for another slot.",
           "meeting_request", user.id, "/meetings", {"meeting_id": row["id"]})

    if alert_id:
        sb.table("alert_actions").insert({
            "alert_id": alert_id, "action_type": "schedule_meeting", "taken_by": user.id,
            "notes": f"Meeting #{row['id']} at {loc} (via assistant)",
        }).execute()
        sb.table("alerts").update({"status": "actioned", "updated_at": _now_iso()}) \
            .eq("id", alert_id).eq("status", "open").execute()
    return f"Meeting scheduled for {when_text(dt)}. The student{' and parent were' if parents else ' was'} notified."


# ---------------- write tools: respond_to_meeting (student / parent) ----------------
def _own_meeting(user, args):
    try:
        mid = int(args.get("meeting_id"))
    except (TypeError, ValueError):
        raise ToolError("meeting_id must be a number")
    rows = sb.table("meetings").select("*").eq("id", mid).limit(1).execute().data
    if not rows or user.id not in (rows[0]["student_id"], rows[0]["parent_id"]):
        raise ToolError("That meeting was not found for your account")
    if rows[0]["status"] not in ("pending", "accepted"):
        raise ToolError("This meeting can no longer be changed")
    resp = args.get("response")
    if resp not in ("accept", "reschedule"):
        raise ToolError("response must be accept or reschedule")
    return rows[0], resp, str(args.get("note") or "").strip()[:300]


def respond_meeting_preview(user, args):
    m, resp, note = _own_meeting(user, args)
    details = [f"When: {when_text(parse_ts(m['scheduled_at']))}", f"Where: {m['location']}"]
    if note:
        details.append(f"Your note: {note}")
    return {"summary": "Accept this meeting" if resp == "accept" else "Ask for another time",
            "details": details}


def respond_meeting_execute(user, args):
    m, resp, note = _own_meeting(user, args)
    new_status = "accepted" if resp == "accept" else "reschedule_requested"
    sb.table("meetings").update({"status": new_status, "response_note": note or None,
                                 "updated_at": _now_iso()}).eq("id", m["id"]).execute()
    who = user.full_name or "The student"
    title = f"{who} accepted the meeting" if resp == "accept" else f"{who} asked for another time"
    notify([m["organizer_id"]], title, note or None, "meeting_response", user.id,
           f"/alerts/{m['alert_id']}" if m["alert_id"] else "/meetings", {"meeting_id": m["id"]})
    return "Meeting accepted." if resp == "accept" else "Your request for another time was sent."


# ---------------- write tools: message_advisor (student / parent) ----------------
def _advisor_target(user):
    if user.role == "student":
        sid = user.id
    else:
        l = sb.table("parent_student_link").select("student_id").eq("parent_id", user.id).limit(1).execute().data
        if not l:
            raise ToolError("No student is linked to this account")
        sid = l[0]["student_id"]
    st = sb.table("students").select("id,roll_no,advisor_id").eq("id", sid).limit(1).execute().data
    if not st or not st[0]["advisor_id"]:
        raise ToolError("No faculty advisor is assigned yet")
    return st[0]


def message_advisor_preview(user, args):
    st = _advisor_target(user)
    msg = text_arg(args.get("message"), "Message")
    adv = people_names([st["advisor_id"]]).get(st["advisor_id"])
    return {"summary": "Send a message to your faculty advisor",
            "details": [f"To: {adv}", f"Message: {msg}"]}


def message_advisor_execute(user, args):
    st = _advisor_target(user)
    msg = text_arg(args.get("message"), "Message")
    who = user.full_name or user.role
    title = f"Message from {who}" if user.role == "student" else f"Message from parent of {st['roll_no']}"
    notify([st["advisor_id"]], title, msg, "advisee_message", user.id, "/alerts")
    return "Your advisor has been notified."


# ---------------- registry ----------------
def _obj(props, required=()):
    d = {"type": "OBJECT", "properties": props}
    if required:
        d["required"] = list(required)
    return d


def _s(desc, enum=None):
    d = {"type": "STRING", "description": desc}
    if enum:
        d["enum"] = enum
    return d



TOOLS = {
    "find_student": {
        "roles": STAFF, "write": False, "run": find_student,
        "desc": "Search students in the user's scope by name or part of a roll number. Returns roll numbers.",
        "params": _obj({"query": _s("A student name or part of a roll number")}, ["query"]),
    },
    "get_student_summary": {
        "roles": STAFF, "write": False, "run": get_student_summary,
        "desc": "Get attendance, marks, risk level, reasons, weakest subjects and alert status for one student.",
        "params": _obj({"roll_no": _s("Exact roll number, for example 26CSE009")}, ["roll_no"]),
    },
    "list_at_risk_students": {
        "roles": STAFF, "write": False, "run": list_at_risk_students,
        "desc": "List students with active risk alerts, highest risk first.",
        "params": _obj({
            "severity": _s("Which alerts to include", ["high", "medium", "any"]),
            "scope": _s("my_advisees = students assigned to this user; department = the whole department",
                        ["my_advisees", "department"]),
            "year": {"type": "INTEGER", "description": "Only this year of study (1 to 4)"},
            "limit": {"type": "INTEGER", "description": "Maximum number of results, up to 15"},
        }),
    },
    "get_my_meetings": {
        "roles": ALL_ROLES, "write": False, "run": get_my_meetings,
        "desc": "List the user's upcoming or open meetings, with their meeting ids.",
        "params": _obj({}),
    },
    "get_my_summary": {
        "roles": FAMILY, "write": False, "run": get_my_summary,
        "desc": "Get attendance, marks, risk level and weakest subjects for the student (or the parent's child).",
        "params": _obj({}),
    },
    "send_message": {
        "roles": STAFF, "write": True, "preview": send_message_preview, "execute": send_message_execute,
        "desc": "Prepare an in-app message to one or more students, optionally also to their parents. "
                "This creates a confirmation card and does not send until the user confirms.",
        "params": _obj({
            "roll_nos": {"type": "ARRAY", "items": {"type": "STRING"}, "description": "Roll numbers of the students"},
            "message": _s("The message text, under 80 words, warm and non-judgmental"),
            "include_parents": {"type": "BOOLEAN", "description": "Also notify linked parents"},
        }, ["roll_nos", "message"]),
    },
    "schedule_meeting": {
        "roles": STAFF, "write": True, "preview": schedule_meeting_preview, "execute": schedule_meeting_execute,
        "desc": "Prepare a meeting request with one student. This creates a confirmation card and does not "
                "schedule anything until the user confirms.",
        "params": _obj({
            "roll_no": _s("The student's roll number"),
            "scheduled_at": _s("Date and time in ISO 8601 with the +05:30 offset, e.g. 2026-09-28T15:00:00+05:30"),
            "location": _s("Where to meet, default Faculty cabin"),
            "agenda": _s("Short agenda (optional)"),
            "include_parent": {"type": "BOOLEAN", "description": "Also invite a linked parent"},
        }, ["roll_no", "scheduled_at"]),
    },
    "respond_to_meeting": {
        "roles": FAMILY, "write": True, "preview": respond_meeting_preview, "execute": respond_meeting_execute,
        "desc": "Prepare a reply to a meeting request: accept it or ask for another time. "
                "This creates a confirmation card and does not send until the user confirms.",
        "params": _obj({
            "meeting_id": {"type": "INTEGER", "description": "Meeting id from get_my_meetings"},
            "response": _s("accept or reschedule", ["accept", "reschedule"]),
            "note": _s("Optional short note to the faculty"),
        }, ["meeting_id", "response"]),
    },
    "message_advisor": {
        "roles": FAMILY, "write": True, "preview": message_advisor_preview, "execute": message_advisor_execute,
        "desc": "Prepare a message to the student's faculty advisor. This creates a confirmation card and "
                "does not send until the user confirms.",
        "params": _obj({"message": _s("The message, under 80 words, in the user's own voice")}, ["message"]),
    },
    "form_teams": {
        "roles": ("faculty", "hod"), "write": True, "preview": form_teams_preview, "execute": form_teams_execute,
        "desc": "Prepare balanced project teams for students in the user's department, so that each team covers the "
                "skills of a target job role and teams are equally strong. This creates a confirmation card and does "
                "not save anything until the user confirms.",
        "params": _obj({
            "role_code": _s("Target job role code, e.g. software_developer"),
            "team_size": {"type": "INTEGER", "description": "Preferred team size from 2 to 6, default 4"},
            "year": {"type": "INTEGER", "description": "Only students of this year (1-4), optional"},
            "roll_nos": {"type": "ARRAY", "items": {"type": "STRING"},
                         "description": "Only these roll numbers, optional; default is everyone with enough evidence"},
            "plan_name": _s("A short name for the saved plan, optional"),
        }, ["role_code"]),
    },
}


def declarations(role):
    from google.genai import types

    out = []
    for name, t in TOOLS.items():
        if role not in t["roles"]:
            continue
        kw = {"name": name, "description": t["desc"]}
        if t["params"].get("properties"):
            kw["parameters"] = types.Schema.model_validate(t["params"])
        out.append(types.FunctionDeclaration(**kw))
    return out


def _log_read(user, name, args):
    try:
        sb.table("agent_actions").insert({
            "user_id": user.id, "kind": "read", "tool": name, "args": args,
            "summary": name, "status": "executed",
        }).execute()
    except Exception:
        pass  # logging must never break a chat


def dispatch(user: CurrentUser, name: str, args: dict):
    """Runs one tool call. Returns (result_for_model, confirmation_card_or_None)."""
    t = TOOLS.get(name)
    if not t or user.role not in t["roles"]:
        return {"error": "That tool is not available for this user."}, None
    try:
        if t["write"]:
            pv = t["preview"](user, args)
            row = sb.table("agent_actions").insert({
                "user_id": user.id, "kind": "write", "tool": name, "args": args,
                "summary": pv["summary"], "details": pv["details"],
            }).execute().data[0]
            card = {"id": row["id"], "tool": name, "summary": pv["summary"], "details": pv["details"]}
            return ({"status": "awaiting_user_confirmation",
                     "note": "A confirmation card was shown. Nothing has been done yet."}, card)
        result = t["run"](user, args)
        _log_read(user, name, args)
        return result, None
    except ToolError as e:
        return {"error": str(e)}, None
    except Exception as e:
        print(f"[agent] tool {name} failed: {e!r}")
        return {"error": "The tool failed unexpectedly."}, None


def execute_action(user: CurrentUser, row: dict) -> str:
    t = TOOLS.get(row["tool"])
    if not t or not t["write"] or user.role not in t["roles"]:
        raise ToolError("This action is not allowed for your role")
    return t["execute"](user, row["args"])  # re-validates scope at execution time