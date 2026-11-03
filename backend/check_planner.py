"""Offline checks for the roadmap planner. Run from backend/ with the venv active:  python check_planner.py"""
from datetime import date

from app.services import roadmap_planner as P


def item(code, action, score, hours, cur=40.0, req=70):
    return {"code": code, "name": code.upper(), "action": action, "score": score, "effort_hours": hours,
            "current": cur, "required": req, "gap": req - cur, "readiness_gain": 3.0, "importance": 4.0,
            "unlocks": [], "blocked_by": [], "why": "test", "in_role": True}


items = [item("a", "learn", 100, 14), item("b", "blocked", 80, 12), item("c", "learn", 60, 6),
         item("d", "learn", 50, 10), item("e", "diagnostic", 30, 0)]
deps = {"b": {"a"}}                                   # b needs a first
catalogue = {"projects": [{"code": "proj1", "title": "Joint project", "hours": 8, "description": "",
                           "skills": [{"code": "c", "weight": 0.5}, {"code": "d", "weight": 0.5}]}],
             "by_skill": {}}

for weekly, weeks in [(6, 12), (4, 8), (10, 6)]:
    plan = P.build_plan(items, catalogue, deps, weekly, weeks, date(2026, 11, 9))
    per_week = {}
    for it in plan["items"]:
        per_week[it["week"]] = per_week.get(it["week"], 0) + it["hours"]
    assert all(h <= weekly for h in per_week.values()), f"over budget: {per_week}"

    last_a = max(it["week"] for it in plan["items"]
                 if it["kind"] in ("practice", "peer_session") and it["skills"][0]["code"] == "a")
    b_weeks = [it["week"] for it in plan["items"]
               if it["kind"] == "practice" and it["skills"][0]["code"] == "b"]
    if b_weeks:
        assert min(b_weeks) > last_a, "blocked skill started before its prerequisite finished"
    assert any(it["kind"] == "assessment" for it in plan["items"]), "diagnostic missing"
    assert any(it["kind"] == "checkpoint" for it in plan["items"]), "checkpoint missing"
    assert [i["seq"] for i in plan["items"]] == list(range(1, len(plan["items"]) + 1))
    print(f"{weekly} h/week x {weeks} weeks -> {len(plan['items'])} items, "
          f"{plan['summary']['planned_hours']} h, projects {plan['summary']['projects']}, "
          f"did not fit: {[o['title'] for o in plan['overflow']]}")

print("All planner checks passed")