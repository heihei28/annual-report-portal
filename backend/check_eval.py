"""Offline checks for eval_stats. Run: python check_eval.py"""
import random
from app.services import eval_stats as E

def approx(a, b, tol=1e-6): assert abs(a - b) < tol, (a, b)

# Hake gain, hand-computed: 40 -> 70 achieves 30 of the possible 60 = 0.5
approx(E.hake_gain(40, 70), 0.5)
assert E.hake_gain(100, 100) is None
approx(E.hake_gain(50, 40), -0.2)          # losses are negative, not hidden

# Paired summary on a tiny hand-checkable set
pre, post = [40, 50, 60, 70, 80, 30], [50, 60, 70, 80, 90, 40]     # every student +10
s = E.paired_summary(pre, post)
assert s["mean_change"] == 10.0 and s["improved"] == 6 and s["declined"] == 0
assert s["ci95_change"] == [10.0, 10.0]                              # zero variance -> degenerate CI
assert s["t_p"] is None and s["cohens_dz"] is None                   # no variance: refuse to invent a p-value

# Clear effect with noise -> significant, CI above zero, positive effect size
rng = random.Random(1)
pre = [rng.gauss(50, 10) for _ in range(30)]
post = [p + rng.gauss(8, 5) for p in pre]
s = E.paired_summary(pre, post)
assert s["t_p"] < 0.001 and s["ci95_change"][0] > 0 and s["cohens_dz"] > 1
assert 0 < s["hake_gain"] < 1

# No effect -> interval straddles zero
post0 = [p + rng.gauss(0, 5) for p in pre]
s0 = E.paired_summary(pre, post0)
assert s0["ci95_change"][0] < 0 < s0["ci95_change"][1]
v = E.verdict(s0, None, False, 0)
assert v["code"] == "no_clear_change"

# Determinism: same data, same CI
assert E.paired_summary(pre, post)["ci95_change"] == E.paired_summary(pre, post)["ci95_change"]

# Too few students -> no conclusion
assert E.verdict(E.paired_summary([1, 2, 3], [2, 3, 4]), None, False, 0)["code"] == "too_few"

# Comparison: treated +10, comparison +3 -> DiD about 7, verdict improved_vs_comparison
tp = [rng.gauss(50, 8) for _ in range(30)]; tq = [x + rng.gauss(10, 4) for x in tp]
cp = [rng.gauss(50, 8) for _ in range(30)]; cq = [x + rng.gauss(3, 4) for x in cp]
c = E.compare_groups(tp, tq, cp, cq)
assert 4 < c["did"] < 10 and c["ci95_did"][0] > 0 and c["welch_p"] < 0.01
assert E.verdict(E.paired_summary(tp, tq), c, True, 30)["code"] == "improved_vs_comparison"

# Same rise in both groups -> programme gets NO credit (the whole point of a comparison group)
cq2 = [x + rng.gauss(10, 4) for x in cp]
c2 = E.compare_groups(tp, tq, cp, cq2)
assert E.verdict(E.paired_summary(tp, tq), c2, True, 30)["code"] == "inconclusive"

# Uncontrolled rise is labelled uncontrolled, never "worked"
assert E.verdict(E.paired_summary(pre, post), None, False, 0)["code"] == "improved_uncontrolled"

# Regression to the mean is detectable: weakest starters rise most
pre_r = [rng.gauss(50, 15) for _ in range(40)]
post_r = [50 + 0.4 * (p - 50) + rng.gauss(0, 6) for p in pre_r]
assert E.paired_summary(pre_r, post_r)["pre_vs_change_r"] < -0.4
print("All evaluation checks passed.")