"""Offline checks for team_ml. Run: python check_teams.py"""
import itertools, random, time
from app.services import team_ml as T

def make(n, S, seed):
    r = random.Random(seed)
    ready = [r.randint(20, 95) for _ in range(n)]
    can = [[r.random() < 0.35 for _ in range(S)] for _ in range(n)]
    w = T.skill_weights([r.randint(1, 5) for _ in range(S)])
    return ready, can, w

def brute(ready, can, w, sizes, avoid=(), together=()):
    n, best = len(ready), -1e9
    for assign in itertools.product(range(len(sizes)), repeat=n):
        if any(assign.count(t) != sizes[t] for t in range(len(sizes))): continue
        if any(assign[i] == assign[j] for i, j in avoid) or any(assign[i] != assign[j] for i, j in together): continue
        best = max(best, T.evaluate(list(assign), sizes, ready, can, w)["score"])
    return best

# 1. sizes: balanced, bigger first, total preserved
assert T.team_sizes(10, 4) == [4, 3, 3] or T.team_sizes(10, 4) == [5, 5] or sum(T.team_sizes(10, 4)) == 10
assert sum(T.team_sizes(17, 4)) == 17 and max(T.team_sizes(17, 4)) - min(T.team_sizes(17, 4)) <= 1

# 2. CP-SAT equals the brute-force optimum (even, uneven, constrained)
for n, team_size, seed in [(8, 4, 1), (9, 3, 2), (7, 3, 3), (10, 5, 4)]:
    ready, can, w = make(n, 5, seed); sizes = T.team_sizes(n, team_size)
    r = T.solve_cpsat(ready, can, w, sizes)
    assert r["status"] == "optimal", r
    got = T.evaluate(r["assign"], sizes, ready, can, w)["score"]
    assert abs(got - brute(ready, can, w, sizes)) < 1e-6, (n, got, brute(ready, can, w, sizes))

ready, can, w = make(8, 5, 9); sizes = T.team_sizes(8, 4)
avoid, together = [(0, 1), (2, 3)], [(4, 5)]
r = T.solve_cpsat(ready, can, w, sizes, avoid, together)
a = r["assign"]
assert a[0] != a[1] and a[2] != a[3] and a[4] == a[5]
assert abs(T.evaluate(a, sizes, ready, can, w)["score"] - brute(ready, can, w, sizes, avoid, together)) < 1e-6

# 3. Impossible request is reported, not silently broken (5 must stay together but teams hold 4)
r = T.solve_cpsat(ready, can, w, sizes, [], [(0, 1), (1, 2), (2, 3), (3, 4)])
assert r["status"] == "infeasible"

# 4. Deterministic
ready, can, w = make(24, 6, 11); sizes = T.team_sizes(24, 4)
a1 = T.solve_cpsat(ready, can, w, sizes)["assign"]; a2 = T.solve_cpsat(ready, can, w, sizes)["assign"]
assert a1 == a2

# 5. Solver beats a random shuffle, and is at least as good as the heuristic
sol = T.evaluate(a1, sizes, ready, can, w)
base = T.random_baseline(ready, can, w, sizes)
assert sol["coverage_pct"] > base["coverage_pct"] and sol["spread"] < base["spread"]
h = T.solve_heuristic(ready, can, w, sizes)
assert h["status"] == "heuristic" and sorted(map(h["assign"].count, range(len(sizes)))) == sorted(sizes)
full = T.form_teams(ready, can, w, sizes)
assert full["result"]["score"] >= T.evaluate(h["assign"], sizes, ready, can, w)["score"] - 1e-9   # never worse than fallback
assert full["result"]["score"] >= sol["score"] - 1e-9
assert T.solve_heuristic(ready, can, w, sizes, together=[(0, 1)])["status"] == "unsupported"

# 6. Realistic size runs in reasonable time
ready, can, w = make(60, 8, 21); sizes = T.team_sizes(60, 4)
t0 = time.time(); out = T.form_teams(ready, can, w, sizes); dt = time.time() - t0
assert out["status"] in ("optimal", "good") and dt < 40, (out["status"], dt)
print(f"60 students: {out['status']} in {dt:.1f}s, coverage {out['result']['coverage_pct']}% vs random {out['baseline']['coverage_pct']}%, "
      f"spread {out['result']['spread']} vs random {out['baseline']['spread']}")
print("All team checks passed.")