"""
Seeds the skill taxonomy, role requirements, course->skill map and SYNTHETIC evidence,
then computes every student's skill state.
Run from backend/ with the venv active:   python ../supabase/seed/seed_competency.py
"""
import random
import sys
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "backend"))

from competency_catalog import COURSE_RULES, EDGES, ROLES, SKILLS  # noqa: E402
from app.services import skill_graph as G  # noqa: E402
from app.services.analytics import fetch_all  # noqa: E402
from app.services.competency import recompute_students  # noqa: E402
from app.supabase_client import supabase_admin as sb  # noqa: E402

random.seed(7)
TODAY = date.today()
MAX_BY_SOURCE = {"coding_assessment": 100, "project_rubric": 5, "faculty_rubric": 5,
                 "peer_review": 5, "certification": 100}

TECH = {  # which skills get coding / project / lab evidence in each department
    "CSE": dict(coding=["prog_fund", "data_structures", "algorithms", "oop", "databases"],
                project=["sw_eng", "web_dev", "ml", "databases"], lab=["operating_systems", "networks"]),
    "IT": dict(coding=["prog_fund", "data_structures", "algorithms", "oop", "databases"],
               project=["sw_eng", "web_dev", "ml", "cloud"], lab=["operating_systems", "networks"]),
    "EEE": dict(coding=[], project=["circuits", "power_electronics", "control_systems", "microcontrollers"],
                lab=["electrical_machines", "instrumentation", "analog_elec"]),
    "ECE": dict(coding=[], project=["digital_design", "embedded", "vlsi", "analog_elec"],
                lab=["signals", "dsp", "comm_systems"]),
    "MECH": dict(coding=[], project=["machine_design", "cad_cam", "fea", "manufacturing"],
                 lab=["thermo", "fluids", "strength"]),
}
NAME = {s[0]: s[1] for s in SKILLS}


def clip(v, lo=0.05, hi=0.98):
    return max(lo, min(hi, v))


def chunks(rows, n):
    for i in range(0, len(rows), n):
        yield rows[i:i + n]


def insert(table, rows):
    out = []
    for part in chunks(rows, 500):
        out += sb.table(table).insert(part).execute().data
    print(f"  {table}: {len(rows)} rows")
    return out


def main():
    if sb.table("skills").select("id").limit(1).execute().data:
        sys.exit("Competency data already exists. Run the reset SQL first (see the instructions).")

    codes = [s[0] for s in SKILLS]
    try:
        G.topo_order(codes, EDGES)
    except G.GraphError as e:
        sys.exit(f"Bad skill graph: {e}")
    scope = {s[0]: s[4] for s in SKILLS}
    for rc, _n, depts, reqs in ROLES:
        for sk, _l, _i in reqs:
            if sk not in scope:
                sys.exit(f"Role {rc} uses unknown skill {sk}")
            if scope[sk] and not set(depts) <= set(scope[sk]):
                sys.exit(f"Role {rc}: skill {sk} is not available in all of {depts}")

    print("Inserting taxonomy...")
    sid = {r["code"]: r["id"] for r in insert("skills", [
        {"code": c, "name": n, "skill_group": g, "category": cat, "dept_codes": list(d) if d else None}
        for c, n, g, cat, d in SKILLS])}
    insert("skill_edges", [{"prereq_id": sid[a], "skill_id": sid[b]} for a, b in EDGES])
    rid = {r["code"]: r["id"] for r in insert("job_roles", [
        {"code": c, "name": n, "dept_codes": d} for c, n, d, _ in ROLES])}
    insert("role_skills", [{"role_id": rid[rc], "skill_id": sid[sk], "required_level": lvl, "importance": imp}
                           for rc, _n, _d, reqs in ROLES for sk, lvl, imp in reqs])

    print("Mapping courses to skills...")
    courses = sb.table("courses").select("id,code,name").execute().data
    cmap, unmapped = [], []
    for c in courses:
        best = {}
        for kw, items in COURSE_RULES:
            if kw in c["name"].lower():
                for sk, w in items:
                    best[sk] = max(best.get(sk, 0), w)
        if not best:
            unmapped.append(c["name"])
        cmap += [{"course_id": c["id"], "skill_id": sid[sk], "weight": w} for sk, w in best.items()]
    insert("course_skill_map", cmap)
    if unmapped:
        print("  WARNING, courses with no skill mapping:", sorted(set(unmapped)))

    print("Generating synthetic evidence...")
    dept_code = {d["id"]: d["code"] for d in sb.table("departments").select("id,code").execute().data}
    students = fetch_all(lambda: sb.table("students").select("id,year,department_id").order("id"))
    sums = {}
    for m in fetch_all(lambda: sb.table("marks").select("student_id,score,assessments(max_marks)").order("id")):
        sums.setdefault(m["student_id"], []).append(float(m["score"]) / float(m["assessments"]["max_marks"]) * 100)
    avg = {k: sum(v) / len(v) for k, v in sums.items()}

    rows = []

    def ev(student, skill, source, score, title):
        mx = MAX_BY_SOURCE[source]
        raw = round(clip(score) * mx, 1)
        rows.append({"student_id": student, "skill_id": sid[skill], "source": source,
                     "score": round(raw / mx, 4), "raw_score": raw, "max_score": mx, "title": title,
                     "evidence_date": (TODAY - timedelta(days=random.randint(10, 240))).isoformat()})

    for s in students:
        dc, year = dept_code[s["department_id"]], s["year"]
        base = avg.get(s["id"], 60) / 100
        soft = clip(random.gauss(0.62, 0.15) + 0.25 * (base - 0.65))   # soft skills are not just marks
        cfg = TECH[dc]
        pool = ([("coding_assessment", k) for k in cfg["coding"]] + [("project_rubric", k) for k in cfg["project"]]
                + [("faculty_rubric", k) for k in cfg["lab"]])
        for source, skill in random.sample(pool, min({1: 1, 2: 2, 3: 4, 4: 5}[year], len(pool))):
            label = {"coding_assessment": "Coding test", "project_rubric": "Project rubric",
                     "faculty_rubric": "Lab rubric"}[source]
            ev(s["id"], skill, source, base + random.gauss(0, 0.08), f"{label}: {NAME[skill]}")
        if random.random() < 0.25:
            skill = random.choice([k for _s, k in pool])
            ev(s["id"], skill, "certification", random.uniform(0.75, 0.95), f"Certification: {NAME[skill]}")
        if year >= 2:
            ev(s["id"], "comm_verbal", "faculty_rubric", soft + random.gauss(0, 0.08), "Seminar presentation rubric")
            ev(s["id"], "comm_written", "faculty_rubric", soft + random.gauss(0, 0.08), "Technical report rubric")
            ev(s["id"], "teamwork", "peer_review", soft + random.gauss(0, 0.1), "Peer review summary (team project)")
        if year >= 3:
            ev(s["id"], "teamwork", "peer_review", soft + random.gauss(0, 0.1), "Peer review summary (capstone team)")
            ev(s["id"], "learning_agility", "faculty_rubric", soft + random.gauss(0, 0.1), "Self-learning assignment rubric")
            ev(s["id"], "problem_solving", "coding_assessment" if dc in ("CSE", "IT") else "faculty_rubric",
               base + random.gauss(0, 0.1), "Problem-solving assessment")
            if random.random() < 0.6:
                ev(s["id"], "leadership", "peer_review", soft + random.gauss(0, 0.12), "Team lead peer rating")
    insert("skill_evidence", rows)

    print("Computing skill states (this takes a minute or two)...")
    total = 0
    for did, code in dept_code.items():
        ids = [s["id"] for s in students if s["department_id"] == did]
        n = recompute_students(ids)
        total += n
        print(f"  {code}: {len(ids)} students, {n} skill states")
    print(f"\nDONE. {total} skill states written.")


if __name__ == "__main__":
    main()