import base64
import io
from datetime import date, datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from matplotlib.figure import Figure

from ..supabase_client import supabase_admin as sb
from .dashboard_data import department_dashboard
from .notify import people_names
from .report_config import INSTITUTE_NAME, SECTIONS, TEMPLATES

INDIGO, SKY, GREEN, AMBER, RED = "#4f46e5", "#0ea5e9", "#16a34a", "#d97706", "#dc2626"

env = Environment(
    loader=FileSystemLoader(Path(__file__).resolve().parents[1] / "templates"),
    autoescape=select_autoescape(["html"]),
)
env.filters["paras"] = lambda s: [p.strip() for p in (s or "").split("\n\n") if p.strip()]


def year_range(ay: str):
    start = int(ay[:4])
    return date(start, 6, 1), date(start + 1, 5, 31)


def _n(v):
    return "n/a" if v is None else f"{v}%"


# ---------------- data ----------------
def collect(dept: dict, academic_year: str) -> dict:
    start, end = year_range(academic_year)
    did = dept["id"]
    s, e = start.isoformat(), end.isoformat()
    dash = department_dashboard(dept)

    pubs = (sb.table("research_publications").select("*").eq("department_id", did)
            .gte("published_on", s).lte("published_on", e).order("published_on").execute().data)
    events = (sb.table("events").select("*").eq("department_id", did)
              .gte("held_on", s).lte("held_on", e).order("held_on").execute().data)
    ach = (sb.table("achievements").select("*").eq("department_id", did)
           .gte("achieved_on", s).lte("achieved_on", e).order("achieved_on").execute().data)

    sids = [a["student_id"] for a in ach if a["student_id"]]
    names = people_names(sids)
    rolls = {}
    if sids:
        for st in sb.table("students").select("id,roll_no").in_("id", sids).execute().data:
            rolls[st["id"]] = st["roll_no"]
    achievements = [{**a, "student_name": names.get(a["student_id"], "-"),
                     "roll_no": rolls.get(a["student_id"], "")} for a in ach]

    fac = sb.table("faculty").select("id,designation").eq("department_id", did).execute().data
    fnames = people_names([f["id"] for f in fac])
    faculty = sorted(
        [{"name": fnames.get(f["id"]) or "", "designation": f["designation"] or ""} for f in fac],
        key=lambda f: f["name"])

    alerts = (sb.table("alerts").select("id,status,severity,escalated")
              .eq("department_id", did).limit(1000).execute().data)
    ids = [a["id"] for a in alerts]
    acts = {}
    for i in range(0, len(ids), 100):
        rows = sb.table("alert_actions").select("action_type").in_("alert_id", ids[i:i + 100]).execute().data
        for r in rows:
            acts[r["action_type"]] = acts.get(r["action_type"], 0) + 1
    support = {
        "total": len(alerts),
        "active": sum(1 for a in alerts if a["status"] in ("open", "actioned")),
        "resolved": sum(1 for a in alerts if a["status"] == "resolved"),
        "dismissed": sum(1 for a in alerts if a["status"] == "dismissed"),
        "high": sum(1 for a in alerts if a["severity"] == "high"),
        "escalated": sum(1 for a in alerts if a["escalated"]),
        "student_notices": acts.get("notify_student", 0),
        "parent_notices": acts.get("notify_parent", 0),
        "meetings": acts.get("schedule_meeting", 0),
    }
    return {"dept": dept, "academic_year": academic_year, "dash": dash, "pubs": pubs,
            "events": events, "achievements": achievements, "faculty": faculty, "support": support}


# ---------------- auto text ----------------
def default_text(key: str, c: dict) -> str:
    dept, ay, k = c["dept"], c["academic_year"], c["dash"]["kpis"]

    if key == "overview":
        return (f"The Department of {dept['name']} ({dept['code']}) has {k['students']} students across "
                f"four years of study and {len(c['faculty'])} faculty members, including the Head of "
                f"Department. This report summarises academic performance, student support, research "
                f"output, events and achievements for the academic year {ay}.")

    if key == "academics":
        years = [y for y in c["dash"]["by_year"] if y["avg_pct"] is not None]
        courses = [x for x in c["dash"]["courses"] if x["pass_pct"] is not None]
        parts = [f"Students averaged {_n(k['avg_pct'])} in internal assessments with {_n(k['attendance_pct'])} "
                 f"attendance, and {_n(k['pass_pct'])} of students are clearing every subject."]
        if years:
            b = max(years, key=lambda y: y["avg_pct"])
            parts.append(f"Year {b['year']} recorded the strongest average marks ({b['avg_pct']}%).")
        if courses:
            h = min(courses, key=lambda x: x["pass_pct"])
            parts.append(f"{h['name']} ({h['code']}) had the lowest pass rate at {h['pass_pct']}%.")
        parts.append(f"{k['high_risk']} students are at high risk and {k['medium_risk']} at medium risk.")
        return " ".join(parts)

    if key == "support":
        s = c["support"]
        return (f"The early-warning system flagged {s['total']} students. {s['active']} alerts remain active, "
                f"{s['resolved']} were resolved and {s['dismissed']} dismissed. Faculty advisors notified "
                f"students {s['student_notices']} times, contacted parents {s['parent_notices']} times and "
                f"scheduled {s['meetings']} meetings. {s['escalated']} cases were escalated to the Head of Department.")

    if key == "research":
        p = c["pubs"]
        if not p:
            return "No publications were recorded for this period."
        j = sum(1 for x in p if x["pub_type"] == "journal")
        return (f"Faculty published {len(p)} papers during the year ({j} journal and {len(p) - j} "
                f"conference or other). The full list is given below.")

    if key == "events":
        ev = c["events"]
        if not ev:
            return "No events were recorded for this period."
        total = sum(x["participants"] for x in ev)
        return f"The department organised {len(ev)} events with {total} participants in total."

    if key == "achievements":
        a = c["achievements"]
        if not a:
            return "No student achievements were recorded for this period."
        high = sum(1 for x in a if x["level"] in ("state", "national", "international"))
        return f"{len(a)} student achievements were recorded, {high} of them at state level or above."

    if key == "faculty":
        return f"The department has {len(c['faculty'])} faculty members, listed below."
    return ""


def build_sections(report: dict, stored: dict, c: dict):
    return [{"key": k, "title": SECTIONS[k], "content": (stored.get(k) or "").strip(),
             "default_text": default_text(k, c)} for k in TEMPLATES[report["template"]]["sections"]]


# ---------------- charts (matplotlib, embedded as PNG) ----------------
def _png(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def _clean(ax):
    ax.spines[["top", "right"]].set_visible(False)


def year_chart(by_year):
    fig = Figure(figsize=(7, 3.2))
    ax = fig.subplots()
    w = 0.26
    xs = list(range(len(by_year)))
    for i, (label, key, color) in enumerate([("Avg marks %", "avg_pct", INDIGO),
                                             ("Attendance %", "attendance_pct", SKY),
                                             ("Pass %", "pass_pct", GREEN)]):
        ax.bar([x + (i - 1) * w for x in xs], [r[key] or 0 for r in by_year], w, label=label, color=color)
    ax.set_xticks(xs)
    ax.set_xticklabels([f"Year {r['year']}" for r in by_year])
    ax.set_ylim(0, 100)
    ax.legend(ncol=3, fontsize=8, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.15))
    _clean(ax)
    return _png(fig)


def risk_chart(risk):
    fig = Figure(figsize=(3.4, 3.2))
    ax = fig.subplots()
    vals = [risk["low"], risk["medium"], risk["high"]]
    ax.pie(vals, labels=[f"{n} ({v})" for n, v in zip(["Low", "Medium", "High"], vals)],
           colors=[GREEN, AMBER, RED], wedgeprops={"width": 0.4}, textprops={"fontsize": 8})
    return _png(fig)


def course_chart(courses):
    rows = sorted([c for c in courses if c["pass_pct"] is not None], key=lambda c: c["pass_pct"])[:8]
    fig = Figure(figsize=(7, 3.2))
    ax = fig.subplots()
    ax.barh([c["code"] for c in rows], [c["pass_pct"] for c in rows], color=INDIGO)
    ax.set_xlim(0, 100)
    ax.set_xlabel("Pass %", fontsize=8)
    ax.invert_yaxis()
    _clean(ax)
    return _png(fig)


def marks_chart(bins):
    fig = Figure(figsize=(3.6, 3.0))
    ax = fig.subplots()
    ax.bar([b["label"] for b in bins], [b["count"] for b in bins], color=INDIGO)
    ax.set_ylabel("Students", fontsize=8)
    ax.tick_params(axis="x", labelsize=7)
    _clean(ax)
    return _png(fig)


# ---------------- render ----------------
def render_html(report: dict, dept: dict, stored: dict) -> str:
    c = collect(dept, report["academic_year"])
    sections = build_sections(report, stored, c)
    for s in sections:
        s["text"] = s["content"] or s["default_text"]

    charts = {}
    if any(s["key"] == "academics" for s in sections):
        d = c["dash"]
        charts = {"year": year_chart(d["by_year"]), "risk": risk_chart(d["risk"]),
                  "courses": course_chart(d["courses"]), "marks": marks_chart(d["marks_hist"])}

    return env.get_template("report.html").render(
        institute=INSTITUTE_NAME, title=report["title"], academic_year=report["academic_year"],
        c=c, sections=sections, charts=charts,
        generated=datetime.now().strftime("%d %B %Y"),
    )