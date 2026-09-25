"""
Seed script for the Annual Report Portal.
Run from the backend/ folder with the venv active:
    python ../supabase/seed/seed.py --per-class 30
"""
import argparse
import os
import random
import sys
import time
from datetime import date, timedelta
from pathlib import Path

from dotenv import load_dotenv
from faker import Faker
from supabase import create_client

from catalog import COMMON_Y1, DEPT_COURSES

load_dotenv(Path(__file__).resolve().parents[2] / "backend" / ".env")

PASSWORD = "Test@12345"
DOMAIN = "portal.test"
ACADEMIC_YEAR = "2026-27"
START_YEAR = 2026
DEPARTMENTS = ["CSE", "IT", "EEE", "ECE", "MECH"]
FACULTY_PER_DEPT = 8
DESIGNATIONS = ["Assistant Professor", "Associate Professor", "Professor"]
TERM_START = date(2026, 7, 20)  # a Monday
WEEKS = 9

# (type, name, max_marks, weightage, held_on)
ASSESSMENTS = [
    ("IA1", "Internal Assessment 1", 50, 10, date(2026, 8, 17)),
    ("Assignment", "Assignment 1", 20, 5, date(2026, 9, 4)),
    ("IA2", "Internal Assessment 2", 50, 10, date(2026, 9, 14)),
]

URL = os.getenv("SUPABASE_URL")
KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
if not URL or not KEY:
    sys.exit("Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY in backend/.env")

sb = create_client(URL, KEY)
fake = Faker("en_IN")
Faker.seed(42)
random.seed(42)

created_users = 0


def clip(v, lo, hi):
    return max(lo, min(hi, v))


def phone():
    return f"9{random.randint(10**8, 10**9 - 1)}"


def chunks(rows, size):
    for i in range(0, len(rows), size):
        yield rows[i:i + size]


def bulk_insert(table, rows, size=500):
    out = []
    for part in chunks(rows, size):
        res = sb.table(table).insert(part).execute()
        out.extend(res.data or [])
    print(f"  {table}: {len(rows)} rows")
    return out


def create_user(email, full_name):
    """Creates an auth user (the DB trigger creates the profile). Returns the user id."""
    global created_users
    for attempt in range(3):
        try:
            res = sb.auth.admin.create_user({
                "email": email,
                "password": PASSWORD,
                "email_confirm": True,
                "user_metadata": {"full_name": full_name},
            })
            created_users += 1
            if created_users % 50 == 0:
                print(f"  ...{created_users} users created")
            return res.user.id
        except Exception:
            if attempt == 2:
                raise
            time.sleep(1.5)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-class", type=int, default=30)
    per_class = ap.parse_args().per_class

    existing = (
        sb.table("profiles").select("id", count="exact")
        .like("email", f"%@{DOMAIN}").limit(1).execute()
    )
    if (existing.count or 0) > 0:
        sys.exit("Seed data already exists. Run the reset SQL first (see instructions).")

    dept_ids = {r["code"]: r["id"] for r in sb.table("departments").select("id,code").execute().data}

    profiles, faculty_rows, fac_by_dept = [], [], {}

    def add_profile(uid, email, name, role, dept_id):
        profiles.append({
            "id": uid, "email": email, "full_name": name,
            "role": role, "department_id": dept_id, "phone": phone(),
        })

    # ---------- admin, HoDs, faculty ----------
    print("Creating admin, HoDs and faculty...")
    email = f"admin@{DOMAIN}"
    add_profile(create_user(email, "Institute Admin"), email, "Institute Admin", "admin", None)

    for code in DEPARTMENTS:
        did = dept_ids[code]
        name = f"Dr. {fake.first_name()} {fake.last_name()}"
        email = f"hod.{code.lower()}@{DOMAIN}"
        uid = create_user(email, name)
        add_profile(uid, email, name, "hod", did)
        faculty_rows.append({"id": uid, "employee_id": f"{code}-HOD", "department_id": did,
                             "designation": "Professor & HoD"})

        fac_by_dept[code] = []
        for n in range(1, FACULTY_PER_DEPT + 1):
            name = f"{fake.first_name()} {fake.last_name()}"
            email = f"fac.{code.lower()}{n}@{DOMAIN}"
            uid = create_user(email, name)
            add_profile(uid, email, name, "faculty", did)
            faculty_rows.append({"id": uid, "employee_id": f"{code}-F{n:02d}", "department_id": did,
                                 "designation": random.choice(DESIGNATIONS)})
            fac_by_dept[code].append(uid)

    # ---------- students and parents ----------
    print("Creating students and parents...")
    students, student_rows, link_rows = [], [], []
    for code in DEPARTMENTS:
        did = dept_ids[code]
        for year in range(1, 5):
            batch_start = START_YEAR - (year - 1)
            advisor_idx = year - 1  # faculty n = year advises that year
            for i in range(1, per_class + 1):
                roll = f"{str(batch_start)[2:]}{code}{i:03d}"
                first, last = fake.first_name(), fake.last_name()
                name = f"{first} {last}"
                email = f"{roll.lower()}@{DOMAIN}"

                r = random.random()
                if r < 0.12:
                    kind, ability, attend = "at_risk", random.gauss(42, 8), random.gauss(62, 7)
                elif r < 0.20:
                    kind, ability, attend = "declining", random.gauss(68, 8), random.gauss(80, 6)
                elif r < 0.30:
                    kind, ability, attend = "top", random.gauss(88, 5), random.gauss(94, 3)
                else:
                    kind, ability, attend = "average", random.gauss(70, 10), random.gauss(85, 6)

                uid = create_user(email, name)
                add_profile(uid, email, name, "student", did)
                student_rows.append({
                    "id": uid, "roll_no": roll, "department_id": did, "year": year,
                    "section": "A", "batch": f"{batch_start}-{batch_start + 4}",
                    "advisor_id": fac_by_dept[code][advisor_idx],
                })

                parent_email = None
                if kind in ("at_risk", "declining") or random.random() < 0.3:
                    is_father = random.random() < 0.5
                    pfirst = fake.first_name_male() if is_father else fake.first_name_female()
                    pname = f"{pfirst} {last}"
                    parent_email = f"parent.{roll.lower()}@{DOMAIN}"
                    pid = create_user(parent_email, pname)
                    add_profile(pid, parent_email, pname, "parent", None)
                    link_rows.append({"parent_id": pid, "student_id": uid,
                                      "relation": "father" if is_father else "mother"})

                students.append({
                    "id": uid, "code": code, "year": year, "kind": kind,
                    "ability": ability, "attend": attend, "email": email,
                    "parent_email": parent_email,
                    "advisor_email": f"fac.{code.lower()}{year}@{DOMAIN}",
                })

    # ---------- write identity tables ----------
    print("Saving profiles and identity tables...")
    for part in chunks(profiles, 500):
        sb.table("profiles").upsert(part).execute()
    bulk_insert("faculty", faculty_rows)
    bulk_insert("students", student_rows)
    bulk_insert("parent_student_link", link_rows)

    # ---------- courses and offerings ----------
    print("Creating courses and offerings...")
    course_rows, course_meta = [], []
    for code in DEPARTMENTS:
        for year in range(1, 5):
            sem = 2 * year - 1
            names = COMMON_Y1 if year == 1 else DEPT_COURSES[code][(year - 2) * 5:(year - 1) * 5]
            for idx, cname in enumerate(names, start=1):
                course_rows.append({
                    "code": f"{code}{sem}{idx:02d}", "name": cname,
                    "department_id": dept_ids[code], "semester": sem,
                    "credits": 4 if idx <= 3 else 3,
                })
                course_meta.append((code, year))
    course_id_by_code = {r["code"]: r["id"] for r in bulk_insert("courses", course_rows)}

    offering_rows, counters = [], {c: 0 for c in DEPARTMENTS}
    for crow, (code, year) in zip(course_rows, course_meta):
        fac = fac_by_dept[code][counters[code] % FACULTY_PER_DEPT]
        counters[code] += 1
        offering_rows.append({
            "course_id": course_id_by_code[crow["code"]], "faculty_id": fac,
            "section": "A", "academic_year": ACADEMIC_YEAR,
        })
    offering_id_by_course = {r["course_id"]: r["id"] for r in bulk_insert("course_offerings", offering_rows)}

    class_offerings = {}  # (dept, year) -> [offering ids in course order]
    for crow, (code, year) in zip(course_rows, course_meta):
        oid = offering_id_by_course[course_id_by_code[crow["code"]]]
        class_offerings.setdefault((code, year), []).append(oid)

    # ---------- assessments ----------
    assess_rows = [
        {"offering_id": oid, "type": t, "name": n, "max_marks": mx,
         "weightage": w, "held_on": d.isoformat()}
        for oids in class_offerings.values() for oid in oids
        for (t, n, mx, w, d) in ASSESSMENTS
    ]
    assess_lookup = {(r["offering_id"], r["type"]): r["id"] for r in bulk_insert("assessments", assess_rows)}

    # ---------- enrollments, marks, attendance ----------
    print("Generating marks and attendance...")
    difficulty = {oid: random.gauss(0, 3) for oids in class_offerings.values() for oid in oids}
    enroll_rows, mark_rows, att_rows = [], [], []

    for s in students:
        for k, oid in enumerate(class_offerings[(s["code"], s["year"])]):
            enroll_rows.append({"student_id": s["id"], "offering_id": oid})

            for j, (t, _n, mx, _w, _d) in enumerate(ASSESSMENTS):
                pct = s["ability"] + random.gauss(0, 7) + difficulty[oid]
                if s["kind"] == "declining":
                    pct -= (0, 10, 24)[j]
                pct = clip(pct, 5, 100)
                mark_rows.append({
                    "student_id": s["id"], "assessment_id": assess_lookup[(oid, t)],
                    "score": round(pct / 100 * mx, 1),
                })

            p = clip(s["attend"] + random.gauss(0, 4), 20, 100) / 100
            for w in range(WEEKS):
                for off in (k % 5, (k + 2) % 5):
                    day = TERM_START + timedelta(days=7 * w + off)
                    if random.random() < p:
                        status = "present"
                    else:
                        status = "od" if random.random() < 0.25 else "absent"
                    att_rows.append({"student_id": s["id"], "offering_id": oid,
                                     "date": day.isoformat(), "status": status})

    bulk_insert("enrollments", enroll_rows, 1000)
    bulk_insert("marks", mark_rows, 1000)
    bulk_insert("attendance", att_rows, 1000)

    # ---------- summary ----------
    print("\n" + "=" * 60)
    print(f"DONE. Users created: {created_users}. Password for all: {PASSWORD}")
    print("=" * 60)
    print(f"Admin    : admin@{DOMAIN}")
    print(f"HoD CSE  : hod.cse@{DOMAIN}")
    print(f"Faculty  : fac.cse1@{DOMAIN}")
    risky = next((s for s in students if s["kind"] == "at_risk"), None)
    if risky:
        print(f"At-risk student : {risky['email']}")
        print(f"  its parent    : {risky['parent_email']}")
        print(f"  its advisor   : {risky['advisor_email']}")


if __name__ == "__main__":
    main()