"""
Seeds the learning-activity catalogue. Run from backend/ with the venv active:
    python ../supabase/seed/seed_activities.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "backend"))

from activity_catalog import ASSESS_TEXT, PEER_TEXT, PRACTICE_TEXT, PROJECTS  # noqa: E402
from competency_catalog import SKILLS  # noqa: E402
from app.supabase_client import supabase_admin as sb  # noqa: E402


def insert(table, rows):
    out = []
    for i in range(0, len(rows), 500):
        out += sb.table(table).insert(rows[i:i + 500]).execute().data
    print(f"  {table}: {len(rows)} rows")
    return out


def main():
    if sb.table("learning_activities").select("id").limit(1).execute().data:
        sys.exit("Activities already exist. Run the reset SQL first (see the instructions).")

    sid = {s["code"]: s["id"] for s in sb.table("skills").select("id,code").execute().data}
    scope = {s[0]: s[4] for s in SKILLS}
    if not sid:
        sys.exit("No skills found. Run the Phase 1 seed first.")

    for code, _t, _h, depts, _d, sks in PROJECTS:   # validate before writing anything
        for sk, w in sks:
            if sk not in sid:
                sys.exit(f"Project {code} uses unknown skill {sk}")
            s_depts = scope[sk]
            if s_depts and (depts is None or not set(depts) <= set(s_depts)):
                sys.exit(f"Project {code}: skill {sk} is not available in all of {depts}")
            if not (0 < w <= 1):
                sys.exit(f"Project {code}: bad weight {w}")

    acts, links = [], []   # links hold (activity code, skill code, weight)
    for code, name, _g, cat, depts in SKILLS:
        d = list(depts) if depts else None
        acts += [
            {"code": f"practice_{code}", "title": f"Guided practice: {name}", "kind": "practice",
             "hours": None, "dept_codes": d, "description": PRACTICE_TEXT[cat].format(name=name)},
            {"code": f"peer_{code}", "title": f"Peer study session: {name}", "kind": "peer_session",
             "hours": 2, "dept_codes": d, "description": PEER_TEXT.format(name=name)},
            {"code": f"assess_{code}", "title": f"Diagnostic assessment: {name}", "kind": "assessment",
             "hours": 2, "dept_codes": d, "description": ASSESS_TEXT.format(name=name)},
        ]
        links += [(f"practice_{code}", code, 1), (f"peer_{code}", code, 1), (f"assess_{code}", code, 1)]

    for code, title, hours, depts, desc, sks in PROJECTS:
        acts.append({"code": code, "title": title, "kind": "project", "hours": hours,
                     "dept_codes": depts, "description": desc})
        links += [(code, sk, w) for sk, w in sks]

    print("Inserting catalogue...")
    aid = {a["code"]: a["id"] for a in insert("learning_activities", acts)}
    insert("activity_skills", [{"activity_id": aid[a], "skill_id": sid[s], "weight": w} for a, s, w in links])
    print("\nDONE.")


if __name__ == "__main__":
    main()