"""DEMO ONLY. Adds fake evidence so the evaluation report has something to show.
Usage (from backend/, venv active):  python demo_eval_effect.py <programme_id>
Treatment members get higher scores than comparison members.
Remove afterwards:  delete from skill_evidence where title like 'DEMO:%';
"""
import random
import sys
from datetime import date

from app.supabase_client import supabase_admin as sb

iid = int(sys.argv[1])
rng = random.Random(7)
iv = sb.table("interventions").select("*").eq("id", iid).limit(1).execute().data[0]
role = sb.table("job_roles").select("id").eq("code", iv["role_code"]).limit(1).execute().data[0]
req = sb.table("role_skills").select("skill_id").eq("role_id", role["id"]).execute().data
members = sb.table("intervention_members").select("student_id,grp").eq("intervention_id", iid).execute().data

rows = []
for m in members:
    mu = 0.78 if m["grp"] == "treatment" else 0.58
    for r in req:
        score = round(min(1.0, max(0.0, rng.gauss(mu, 0.10))), 3)
        rows.append({"student_id": m["student_id"], "skill_id": r["skill_id"], "source": "faculty_rubric",
                     "score": score, "raw_score": round(score * 100, 1), "max_score": 100,
                     "title": "DEMO: simulated post-programme assessment",
                     "evidence_date": date.today().isoformat(), "verified": True})
for i in range(0, len(rows), 200):
    sb.table("skill_evidence").insert(rows[i:i + 200]).execute()
print(f"Inserted {len(rows)} DEMO evidence rows for {len(members)} students.")