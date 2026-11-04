"""Pure cohort maths: grouping students and matching peer mentors. No database.

X / P are proficiency matrices (students x skills) on a 0-1 scale, C the matching confidence.
"""
import numpy as np
from scipy.optimize import linear_sum_assignment
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_rand_score, silhouette_score

SEED = 42
MIN_STUDENTS = 12
MIN_SILHOUETTE = 0.30     # calibrated on random vs. clearly grouped data (see check_cohort.py)
MIN_STABILITY = 0.70
N_BOOT = 25


def readiness(P, imp, req):
    """Same formula as the competency engine: sum(imp * min(p / required, 1)) / sum(imp), as 0-100."""
    share = np.minimum(P / np.maximum(req, 1e-9), 1.0)
    return 100.0 * (share * imp).sum(axis=1) / imp.sum()


def cluster_students(X, k_max=5, seed=SEED, n_boot=N_BOOT):
    n = len(X)
    if n < MIN_STUDENTS:
        return {"status": "too_few", "n": n,
                "message": f"Need at least {MIN_STUDENTS} students with enough evidence; have {n}."}
    best = None
    for k in range(2, min(k_max, n // 4) + 1):          # on average >= 4 students per group
        km = KMeans(n_clusters=k, n_init=10, random_state=seed).fit(X)
        if len(set(km.labels_)) < k:
            continue
        sil = float(silhouette_score(X, km.labels_))
        if best is None or sil > best["sil"]:
            best = {"k": k, "sil": sil, "labels": km.labels_}
    if best is None:
        return {"status": "no_structure", "n": n, "message": "No grouping could be fitted."}

    # Stability: refit on random 80% subsamples and compare with the full-data grouping.
    rng = np.random.default_rng(seed)
    aris = []
    for _ in range(n_boot):
        idx = rng.choice(n, size=max(int(0.8 * n), best["k"] * 2), replace=False)
        sub = KMeans(n_clusters=best["k"], n_init=5, random_state=int(rng.integers(1_000_000))).fit(X[idx])
        aris.append(adjusted_rand_score(best["labels"][idx], sub.labels_))
    stability = float(np.mean(aris))

    sizes = np.bincount(best["labels"], minlength=best["k"])
    reliable = best["sil"] >= MIN_SILHOUETTE and stability >= MIN_STABILITY and sizes.min() >= 3
    xy = PCA(n_components=2, random_state=seed).fit(X)
    return {"status": "ok" if reliable else "unreliable", "n": n, "k": best["k"],
            "silhouette": round(best["sil"], 3), "stability": round(stability, 3),
            "labels": best["labels"], "xy": xy.transform(X),
            "explained": [round(float(v), 3) for v in xy.explained_variance_ratio_]}


def match_mentors(P, C, imp, req, mentee_idx, mentor_idx, capacity=2, min_benefit=0.02,
                  need_conf=0.2, mentor_level=0.75, mentor_conf=0.5):
    """Optimal one-mentor-per-mentee assignment with a cap on mentees per mentor (Hungarian algorithm).

    benefit(i, j) = sum over skills s the mentor is genuinely strong in of
                    w_s * min(gap_i_s, P_j_s - P_i_s),  w = importance / total importance
    Only skills where the mentee's weakness is confidently measured count.
    """
    w = imp / imp.sum()
    mentee_idx = [i for i in mentee_idx if i not in set(mentor_idx)]
    B = np.zeros((len(mentee_idx), len(mentor_idx)))
    why = {}
    for a, i in enumerate(mentee_idx):
        gap = np.where(C[i] >= need_conf, np.maximum(0.0, req - P[i]), 0.0)
        for b, j in enumerate(mentor_idx):
            strong = (P[j] >= np.maximum(mentor_level, req)) & (C[j] >= mentor_conf)
            lift = np.minimum(gap, np.maximum(0.0, P[j] - P[i])) * strong
            B[a, b] = float((w * lift).sum())
            if B[a, b] > 0:
                why[(a, b)] = [int(s) for s in np.argsort(-(w * lift)) if lift[s] > 0][:3]
    if not len(mentee_idx) or not len(mentor_idx):
        return {"pairs": [], "unmatched": list(mentee_idx), "total_benefit": 0.0}

    cols = np.repeat(np.arange(len(mentor_idx)), capacity)       # each mentor appears `capacity` times
    rows_, cols_ = linear_sum_assignment(-B[:, cols])
    pairs, matched = [], set()
    for a, c in zip(rows_, cols_):
        b = int(cols[c])
        if B[a, b] >= min_benefit:
            pairs.append({"mentee": mentee_idx[a], "mentor": mentor_idx[b],
                          "benefit": round(float(B[a, b]), 4), "skills": why[(a, b)]})
            matched.add(mentee_idx[a])
    return {"pairs": pairs, "unmatched": [i for i in mentee_idx if i not in matched],
            "total_benefit": round(sum(p["benefit"] for p in pairs), 4)}