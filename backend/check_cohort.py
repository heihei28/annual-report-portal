"""Offline checks for cohort_ml. Run: python check_cohort.py"""
import itertools
import numpy as np
from app.services import cohort_ml as M

rng = np.random.default_rng(0)

# 1. Three clearly different groups of students -> found, reliable, k == 3
centres = np.array([[.85, .85, .30, .30, .30, .30], [.30, .30, .85, .85, .30, .30], [.30, .30, .30, .30, .85, .85]])
X = np.vstack([c + rng.normal(0, .05, (15, 6)) for c in centres]).clip(0, 1)
r = M.cluster_students(X)
assert r["status"] == "ok" and r["k"] == 3, r.get("status")
truth = np.repeat([0, 1, 2], 15)
from sklearn.metrics import adjusted_rand_score
assert adjusted_rand_score(truth, r["labels"]) > 0.95

# 2. Pure noise -> must NOT claim groups (repeat over many seeds to catch false positives)
false_pos = 0
for s in range(30):
    Xn = np.random.default_rng(100 + s).uniform(0.2, 0.9, (40, 8))
    if M.cluster_students(Xn)["status"] == "ok":
        false_pos += 1
assert false_pos <= 1, f"{false_pos}/30 noise datasets were declared grouped"

# 3. Too few students -> refuses
assert M.cluster_students(X[:8])["status"] == "too_few"

# 4. Determinism
assert (M.cluster_students(X)["labels"] == M.cluster_students(X)["labels"]).all()

# 5. Mentor matching
m = 4
imp = np.ones(m); req = np.full(m, .7)
P = np.full((8, m), .5); C = np.full((8, m), .8)
P[0:2, 0] = .9                    # students 0,1 are strong mentors on skill 0
P[2:8, 0] = .3                    # six mentees weak on skill 0
r = M.match_mentors(P, C, imp, req, mentee_idx=list(range(2, 8)), mentor_idx=[0, 1], capacity=2)
assert len(r["pairs"]) == 4 and len(r["unmatched"]) == 2           # 2 mentors x capacity 2
loads = {}
for p in r["pairs"]:
    loads[p["mentor"]] = loads.get(p["mentor"], 0) + 1
    assert p["mentor"] != p["mentee"] and p["skills"] == [0]
assert max(loads.values()) <= 2

# 6. Unassessed weakness is not used (low confidence on the mentee's gap -> no benefit)
C2 = C.copy(); C2[2:8, 0] = 0.05
assert M.match_mentors(P, C2, imp, req, list(range(2, 8)), [0, 1])["pairs"] == []

# 7. A mentor who is not confidently strong is not used
C3 = C.copy(); C3[0:2, 0] = 0.1
assert M.match_mentors(P, C3, imp, req, list(range(2, 8)), [0, 1])["pairs"] == []

# 8. Optimality: Hungarian total equals brute force on a small random instance
rs = np.random.default_rng(5)
P = rs.uniform(.2, 1, (7, 5)); C = np.full((7, 5), .9); imp = rs.uniform(1, 5, 5); req = np.full(5, .7)
mentees, mentors = [0, 1, 2, 3], [4, 5, 6]
res = M.match_mentors(P, C, imp, req, mentees, mentors, capacity=2, min_benefit=0.0)
w = imp / imp.sum()
def ben(i, j):
    strong = (P[j] >= np.maximum(.75, req)) & (C[j] >= .5)
    gap = np.maximum(0, req - P[i])
    return float((w * np.minimum(gap, np.maximum(0, P[j] - P[i])) * strong).sum())
best = max(sum(ben(i, j) for i, j in zip(mentees, combo))
           for combo in itertools.product(mentors, repeat=4) if all(combo.count(j) <= 2 for j in mentors))
assert abs(res["total_benefit"] - best) < 1e-3, (res["total_benefit"], best)

# 9. Readiness formula matches the engine's definition
Pp = np.array([[.5, 1.0]]); assert abs(M.readiness(Pp, np.array([1., 1.]), np.array([1., 1.]))[0] - 75) < 1e-9
print("All cohort checks passed.")