import heapq
from datetime import timedelta

ALGO_VERSION = "r1"
PEER_MIN_PRACTICE = 8     # practice of at least this many hours also gets a peer session
PEER_HOURS = 2
DIAG_HOURS = 2
MAX_DIAG = 6
CHECK_HOURS = 1
CHECK_EVERY = 3           # weeks between reassessment checkpoints
SKILL_WEEK_CAP = 0.6      # one task takes at most this share of a week's hours
MAX_PROJECTS = 3
PROJECT_SHARE = 0.4       # projects may use at most this share of total learning hours
MIN_PROJECT_FIT = 0.5     # a project must credit at least this share of its own hours


def pick_projects(learn, projects):
    """Greedy weighted set cover. Each round picks the project crediting the most
    priority-weighted hours per project hour. Credited hours leave the skill's practice need."""
    need = {x["code"]: float(x["effort_hours"]) for x in learn}
    prio = {x["code"]: float(x["score"]) for x in learn}
    budget = PROJECT_SHARE * sum(need.values())
    spent, chosen, pool = 0.0, [], list(projects)

    while pool and len(chosen) < MAX_PROJECTS:
        best = None
        for p in pool:
            if spent + p["hours"] > budget:
                continue
            credit = {}
            for s in p["skills"]:
                n = need.get(s["code"], 0.0)
                if n >= 1:
                    credit[s["code"]] = min(n, p["hours"] * s["weight"])
            if sum(credit.values()) < MIN_PROJECT_FIT * p["hours"]:
                continue
            ratio = sum(prio[c] * h for c, h in credit.items()) / p["hours"]
            if best is None or ratio > best[0]:
                best = (ratio, p, credit)
        if best is None:
            break
        _, p, credit = best
        for c, h in credit.items():
            need[c] -= h
        spent += p["hours"]
        chosen.append({"activity": p, "credit": credit})
        pool.remove(p)
    return chosen, need


def checkpoint_weeks(weeks):
    return sorted(set(range(CHECK_EVERY, weeks + 1, CHECK_EVERY)) | {weeks})


def schedule(tasks, weekly_hours, weeks):
    """tasks: {id: {"hours": int, "prio": float, "deps": set(ids), "title": str}}.
    Week by week, pops the highest-priority READY task from a max-heap and gives it hours.
    A task becomes ready the week after its last prerequisite finishes.
    Returns (placements, finished_week_by_task, unfinished_hours_by_task)."""
    children = {t: [] for t in tasks}
    pending = {}
    for tid, t in tasks.items():
        pending[tid] = len(t["deps"])
        for d in t["deps"]:
            children[d].append(tid)

    def key(tid):
        return (-tasks[tid]["prio"], tasks[tid]["title"], tid)

    heap = [key(t) for t in tasks if pending[t] == 0]
    heapq.heapify(heap)
    remaining = {t: tasks[t]["hours"] for t in tasks}
    cws = set(checkpoint_weeks(weeks))
    cap = max(1, round(SKILL_WEEK_CAP * weekly_hours))
    placements, finished = [], {}

    for w in range(1, weeks + 1):
        budget = max(weekly_hours - (CHECK_HOURS if w in cws else 0), 0)
        carry, done_now = [], []
        while budget > 0 and heap:
            tid = heapq.heappop(heap)[2]
            give = min(budget, remaining[tid], cap)
            remaining[tid] -= give
            budget -= give
            final = remaining[tid] == 0
            placements.append({"week": w, "task": tid, "hours": give, "final": final})
            (done_now if final else carry).append(tid)
        for tid in carry:
            heapq.heappush(heap, key(tid))
        for tid in done_now:
            finished[tid] = w
            for c in children[tid]:
                pending[c] -= 1
                if pending[c] == 0:
                    heapq.heappush(heap, key(c))   # available from next week

    return placements, finished, {t: h for t, h in remaining.items() if h > 0}


def _rationale(m, by_code):
    kind = m["kind"]
    if kind == "project":
        credit = m["credit"]
        return {
            "why": (f"One project that exercises {len(credit)} of your gap skills at once, replacing about "
                    f"{round(sum(credit.values()))} hours of separate practice."),
            "covers": [{"skill": by_code[c]["name"], "hours": round(h, 1)} for c, h in credit.items()],
        }
    x = by_code[m["skills"][0]]
    if kind == "practice":
        return {
            "why": x["why"], "priority": x["score"], "current": x["current"], "target": x["required"],
            "gap": x["gap"], "readiness_gain": x["readiness_gain"], "unlocks": x["unlocks"],
            "blocked_by": [b["name"] for b in x["blocked_by"]],
            "hours_credited_to_projects": m.get("credited", 0),
        }
    if kind == "peer_session":
        return {"why": ("Explaining what you practised to a peer, and fixing each other's mistakes, "
                        "consolidates the skill before the checkpoint.")}
    return {"why": x["why"], "priority": x["score"]}   # diagnostic assessment


def build_plan(items, catalogue, deps_by_code, weekly_hours, weeks, start):
    """items: gap items from gap_engine.analyse(full=True).
    catalogue: {"projects": [...], "by_skill": {code: {kind: activity}}}.
    deps_by_code: {skill code: set of prerequisite codes that are also being planned}."""
    learn = [x for x in items if x["action"] in ("learn", "blocked")]
    diag_all = sorted((x for x in items if x["action"] == "diagnostic"),
                      key=lambda x: (-x["score"], x["name"]))
    diag, diag_skipped = diag_all[:MAX_DIAG], diag_all[MAX_DIAG:]
    by_code = {x["code"]: x for x in items}
    by_skill = catalogue.get("by_skill", {})

    def act(code, kind):
        return by_skill.get(code, {}).get(kind)

    chosen, need_left = pick_projects(learn, catalogue.get("projects", []))
    tasks, meta, practice, finish = {}, {}, {}, {}

    # practice (+ peer session) for every skill that needs study
    for x in learn:
        c = x["code"]
        hrs = max(1, int(round(need_left[c])))            # at least 1 h of foundation practice
        peer_h = PEER_HOURS if hrs >= PEER_MIN_PRACTICE else 0
        a = act(c, "practice")
        pid = f"P:{c}"
        tasks[pid] = {"hours": hrs - peer_h, "prio": x["score"], "deps": set(),
                      "title": a["title"] if a else f"Practice: {x['name']}"}
        meta[pid] = {"kind": "practice", "skills": [c], "activity": a,
                     "credited": round(x["effort_hours"] - need_left[c], 1)}
        practice[c] = pid
        finish[c] = pid
        if peer_h:
            qid, a2 = f"S:{c}", act(c, "peer_session")
            tasks[qid] = {"hours": peer_h, "prio": x["score"], "deps": {pid},
                          "title": a2["title"] if a2 else f"Peer study session: {x['name']}"}
            meta[qid] = {"kind": "peer_session", "skills": [c], "activity": a2}
            finish[c] = qid

    # a skill's practice waits for the final task of each prerequisite skill
    for x in learn:
        c = x["code"]
        for r in deps_by_code.get(c, ()):
            if r in finish and r != c:
                tasks[practice[c]]["deps"].add(finish[r])

    # projects come after the practice of every skill they cover
    for ch in chosen:
        p, covered = ch["activity"], set(ch["credit"])
        deps = set()
        for c in covered:
            deps.add(practice[c])
            for r in deps_by_code.get(c, ()):
                if r in finish and r not in covered:
                    deps.add(finish[r])
        jid = f"J:{p['code']}"
        tasks[jid] = {"hours": p["hours"], "prio": max(by_code[c]["score"] for c in covered),
                      "deps": deps, "title": p["title"]}
        meta[jid] = {"kind": "project", "skills": sorted(covered), "activity": p, "credit": ch["credit"]}

    # diagnostic assessments for skills without enough evidence
    for x in diag:
        c, a = x["code"], act(x["code"], "assessment")
        aid = f"A:{c}"
        tasks[aid] = {"hours": DIAG_HOURS, "prio": x["score"], "deps": set(),
                      "title": a["title"] if a else f"Diagnostic assessment: {x['name']}"}
        meta[aid] = {"kind": "assessment", "skills": [c], "activity": a}

    placements, finished, left = schedule(tasks, weekly_hours, weeks)

    # reassessment checkpoints: every skill is assessed at the first checkpoint after it finishes
    assessed, check_of, checkpoints = set(), {}, []
    codes = sorted((x["code"] for x in learn), key=lambda c: by_code[c]["name"])
    for cw in checkpoint_weeks(weeks):
        due = [c for c in codes if finished.get(finish[c], 10 ** 6) <= cw and c not in assessed]
        if due:
            assessed.update(due)
            for c in due:
                check_of[c] = cw
            checkpoints.append((cw, due))

    parts_total, seen, out = {}, {}, []
    for pl in placements:
        parts_total[pl["task"]] = parts_total.get(pl["task"], 0) + 1

    for pl in placements:
        tid = pl["task"]
        m = meta[tid]
        seen[tid] = seen.get(tid, 0) + 1
        n = parts_total[tid]
        title = tasks[tid]["title"] + (f" (part {seen[tid]} of {n})" if n > 1 else "")
        skills = [{"code": c, "name": by_code[c]["name"], "baseline": by_code[c]["current"],
                   "target": by_code[c]["required"]} for c in m["skills"]]
        milestone = None
        c0 = m["skills"][0]
        if (pl["final"] and m["kind"] in ("practice", "peer_session")
                and tid == finish.get(c0) and c0 in check_of):
            x = by_code[c0]
            milestone = (f"Milestone: reach {x['required']}% in {x['name']} (now {x['current']}%), "
                         f"measured at the week-{check_of[c0]} checkpoint.")
        out.append({
            "task": tid, "week": pl["week"], "kind": m["kind"], "title": title,
            "description": (m["activity"] or {}).get("description"),
            "activity_code": (m["activity"] or {}).get("code"),
            "hours": pl["hours"], "skills": skills, "milestone": milestone,
            "rationale": _rationale(m, by_code),
        })

    for cw, due in checkpoints:
        names = ", ".join(by_code[c]["name"] for c in due)
        out.append({
            "task": f"C:{cw}", "week": cw, "kind": "checkpoint",
            "title": f"Reassessment checkpoint (week {cw})",
            "description": (f"Retake a short assessment for: {names}. Ask your faculty to record the result "
                            "as skill evidence so your readiness updates."),
            "activity_code": None, "hours": CHECK_HOURS, "milestone": None,
            "skills": [{"code": c, "name": by_code[c]["name"], "baseline": by_code[c]["current"],
                        "target": by_code[c]["required"]} for c in due],
            "rationale": {"why": "A measured checkpoint shows whether the practice worked before more time is spent."},
        })

    out.sort(key=lambda i: (i["week"], 1 if i["kind"] == "checkpoint" else 0))   # stable
    for n, it in enumerate(out, start=1):
        it["seq"] = n
        it["due_date"] = (start + timedelta(days=7 * it["week"] - 1)).isoformat()

    return {
        "items": out,
        "overflow": [{"title": tasks[t]["title"], "hours_left": h} for t, h in left.items()],
        "summary": {
            "planned_hours": sum(i["hours"] for i in out),
            "weeks_used": max((i["week"] for i in out if i["kind"] != "checkpoint"), default=0),
            "projects": [c["activity"]["title"] for c in chosen],
            "project_hours_saved": round(sum(sum(c["credit"].values()) for c in chosen)),
            "diagnostics_skipped": [x["name"] for x in diag_skipped],
            "skills_planned": len(learn), "skills_to_assess": len(diag),
        },
    }