"""Pure team-formation maths. No database.

Goal: split students into teams so that
  1. every team covers as many of the project's important skills as possible, and
  2. teams are equally strong (small gap between strongest and weakest team average).
Score = coverage_units - spread_points  (higher is better). One coverage unit = 1% of one team's
total skill importance; one spread point = 1 readiness point between the strongest and weakest team.
"""
import random
from statistics import mean

SEED = 42
COVER_LEVEL = 0.60     # proficiency a student needs to count as "covering" a skill
COVER_CONF = 0.30      # ... measured with at least this confidence
MAX_DET_TIME = 6.0    # CP-SAT deterministic-time budget: same input => same answer
MAX_WALL = 20.0        # safety net on slow machines


def covers(P, C):
    return [[bool(P[i][s] >= COVER_LEVEL and C[i][s] >= COVER_CONF) for s in range(len(P[i]))] for i in range(len(P))]


def skill_weights(imp):
    tot = float(sum(imp))
    return [max(1, round(100 * x / tot)) for x in imp]


def team_sizes(n, team_size):
    t = max(1, round(n / team_size))
    q, r = divmod(n, t)
    return [q + 1] * r + [q] * (t - r)          # bigger teams first


def evaluate(assign, sizes, ready, can, w):
    T = len(sizes)
    teams = [[i for i, a in enumerate(assign) if a == t] for t in range(T)]
    avgs = [mean(ready[i] for i in tm) for tm in teams]
    cov = [[any(can[i][s] for i in tm) for s in range(len(w))] for tm in teams]
    cov_units = sum(w[s] for t in range(T) for s in range(len(w)) if cov[t][s])
    spread = max(avgs) - min(avgs)
    return {"teams": teams, "avg": avgs, "covered": cov, "coverage_units": cov_units,
            "coverage_pct": round(100 * cov_units / (T * sum(w)), 1), "spread": round(spread, 2),
            "score": round(cov_units - spread, 4)}


def _valid(assign, avoid, together):
    return (all(assign[i] != assign[j] for i, j in avoid) and all(assign[i] == assign[j] for i, j in together))


def solve_cpsat(ready, can, w, sizes, avoid=(), together=(), hint=None):
    from ortools.sat.python import cp_model
    n, T, S = len(ready), len(sizes), len(w)
    m = cp_model.CpModel()
    x = [[m.NewBoolVar(f"x{i}_{t}") for t in range(T)] for i in range(n)]
    for i in range(n):
        m.AddExactlyOne(x[i])
    for t in range(T):
        m.Add(sum(x[i][t] for i in range(n)) == sizes[t])
    q = min(sizes) * max(sizes)                      # common multiple so averages stay integers
    q = q if q > 0 else 1
    strength = [sum(x[i][t] * ready[i] * (q // sizes[t]) for i in range(n)) for t in range(T)]
    mx, mn = m.NewIntVar(0, 100 * q, "mx"), m.NewIntVar(0, 100 * q, "mn")
    for t in range(T):
        m.Add(mx >= strength[t])
        m.Add(mn <= strength[t])
    cov = [[m.NewBoolVar(f"c{t}_{s}") for s in range(S)] for t in range(T)]
    for t in range(T):
        for s in range(S):
            m.Add(cov[t][s] <= sum(x[i][t] for i in range(n) if can[i][s]))
    for i, j in avoid:
        for t in range(T):
            m.Add(x[i][t] + x[j][t] <= 1)
    for i, j in together:
        for t in range(T):
            m.Add(x[i][t] == x[j][t])
    # Teams of equal size are interchangeable: pin student 0 to the first team of its size class.
    firsts = {0, sizes.index(min(sizes))}
    for t in range(T):
        if t not in firsts:
            m.Add(x[0][t] == 0)
    if hint is not None:                              # warm start: the solver can only improve on this
        for i in range(n):
            for t in range(T):
                m.AddHint(x[i][t], 1 if hint[i] == t else 0)
    m.Maximize(q * sum(w[s] * cov[t][s] for t in range(T) for s in range(S)) - (mx - mn))

    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 1                # single worker + deterministic limit = reproducible
    solver.parameters.random_seed = SEED
    solver.parameters.max_deterministic_time = MAX_DET_TIME
    solver.parameters.max_time_in_seconds = MAX_WALL
    st = solver.Solve(m)
    if st == cp_model.INFEASIBLE:
        return {"status": "infeasible"}
    if st not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return {"status": "unknown"}
    assign = [next(t for t in range(T) if solver.Value(x[i][t])) for i in range(n)]
    return {"status": "optimal" if st == cp_model.OPTIMAL else "good", "assign": assign}


def _anneal(ready, can, w, sizes, avoid, together, seed, iters):
    """Fallback and warm start: snake draft by strength, then simulated annealing over student swaps.
    Swapping keeps every team at its required size. Deterministic for a given seed."""
    import math
    if together:
        return {"status": "unsupported", "message": "The fallback solver cannot keep students together."}
    n, T, S = len(ready), len(sizes), len(w)
    avoid = {(min(i, j), max(i, j)) for i, j in avoid}
    foes = [set() for _ in range(n)]
    for i, j in avoid:
        foes[i].add(j); foes[j].add(i)

    order = sorted(range(n), key=lambda i: -ready[i])
    assign, load = [None] * n, [0] * T
    for i in order:
        for t in sorted(range(T), key=lambda t: (load[t] / sizes[t], t)):
            if load[t] < sizes[t] and not any(assign[j] == t for j in foes[i] if assign[j] is not None):
                assign[i] = t
                load[t] += 1
                break
        else:
            return {"status": "infeasible"}

    sumr = [0.0] * T
    cnt = [[0] * S for _ in range(T)]
    for i, t in enumerate(assign):
        sumr[t] += ready[i]
        for s_ in range(S):
            cnt[t][s_] += can[i][s_]

    def cov_of(c):
        return sum(w[s_] for s_ in range(S) if c[s_] > 0)

    covs = [cov_of(cnt[t]) for t in range(T)]
    avgs = [sumr[t] / sizes[t] for t in range(T)]
    cur = sum(covs) - (max(avgs) - min(avgs))
    best, best_assign = cur, list(assign)
    rng = random.Random(seed)
    t0, t1 = 6.0, 0.05
    for k in range(iters):
        temp = t0 * (t1 / t0) ** (k / iters)
        i, j = rng.randrange(n), rng.randrange(n)
        a, b = assign[i], assign[j]
        if a == b:
            continue
        if any(assign[f] == b and f != j for f in foes[i]) or any(assign[f] == a and f != i for f in foes[j]):
            continue
        ca = [cnt[a][s_] - can[i][s_] + can[j][s_] for s_ in range(S)]
        cb = [cnt[b][s_] - can[j][s_] + can[i][s_] for s_ in range(S)]
        na, nb = cov_of(ca), cov_of(cb)
        ra, rb = (sumr[a] - ready[i] + ready[j]) / sizes[a], (sumr[b] - ready[j] + ready[i]) / sizes[b]
        old_a, old_b = avgs[a], avgs[b]
        avgs[a], avgs[b] = ra, rb
        new = sum(covs) - covs[a] - covs[b] + na + nb - (max(avgs) - min(avgs))
        if new >= cur or rng.random() < math.exp((new - cur) / temp):
            assign[i], assign[j] = b, a
            sumr[a] += ready[j] - ready[i]; sumr[b] += ready[i] - ready[j]
            cnt[a], cnt[b] = ca, cb
            covs[a], covs[b] = na, nb
            cur = new
            if cur > best + 1e-9:
                best, best_assign = cur, list(assign)
        else:
            avgs[a], avgs[b] = old_a, old_b
    return {"status": "heuristic", "assign": best_assign}


def solve_heuristic(ready, can, w, sizes, avoid=(), together=(), restarts=4, iters=120_000):
    """Best of several annealing runs from different seeds (still deterministic)."""
    best = None
    for k in range(restarts):
        r = _anneal(ready, can, w, sizes, avoid, together, SEED + k, iters)
        if "assign" not in r:
            return r
        sc = evaluate(r["assign"], sizes, ready, can, w)["score"]
        if best is None or sc > best[0]:
            best = (sc, r)
    return best[1]


def random_baseline(ready, can, w, sizes, n_runs=200, seed=SEED):
    """What you would get by shuffling students into teams: the yardstick for 'is the solver worth it'."""
    rng = random.Random(seed)
    base = [t for t, s in enumerate(sizes) for _ in range(s)]
    cov, spr = [], []
    for _ in range(n_runs):
        rng.shuffle(base)
        e = evaluate(base, sizes, ready, can, w)
        cov.append(e["coverage_pct"])
        spr.append(e["spread"])
    return {"coverage_pct": round(mean(cov), 1), "spread": round(mean(spr), 2)}


def form_teams(ready, can, w, sizes, avoid=(), together=()):
    avoid, together = set(avoid), set(together)
    h = solve_heuristic(ready, can, w, sizes, avoid, together)
    hint = h.get("assign")
    # The heuristic's team numbers may not match the size order, so re-map teams by size before hinting.
    if hint is not None:
        order = sorted(range(len(sizes)), key=lambda t: -sum(1 for a in hint if a == t))
        remap = {old: new for new, old in enumerate(order)}
        hint = [remap[a] for a in hint]
    r = solve_cpsat(ready, can, w, sizes, avoid, together, hint)
    if r["status"] in ("unknown",) and hint is not None:
        r = {"status": "heuristic", "assign": h["assign"]}
    if "assign" in r and h.get("assign") is not None and r["status"] != "optimal":
        a = evaluate(r["assign"], sizes, ready, can, w)["score"]
        b = evaluate(h["assign"], sizes, ready, can, w)["score"]
        if b > a:
            r = {"status": "good", "assign": h["assign"]}        # never return worse than the fallback
    if "assign" not in r:
        return r
    return {**r, "result": evaluate(r["assign"], sizes, ready, can, w),
            "baseline": random_baseline(ready, can, w, sizes)}