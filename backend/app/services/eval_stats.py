"""Pure statistics for pre/post evaluation. No database, no network: easy to test.

Scores are readiness / proficiency percentages on a 0-100 scale.
"""
import math
import random
import warnings
from statistics import mean, stdev

from scipy import stats

MIN_N = 5            # below this we refuse to draw a conclusion
BOOT = 2000          # bootstrap resamples
SEED = 42            # fixed so the same data always gives the same report


def hake_gain(pre: float, post: float):
    """Normalised gain: the share of the *possible* improvement that was achieved.
    Undefined when the student started at 100."""
    if pre >= 100:
        return None
    return (post - pre) / (100 - pre)


def _boot_ci(values, stat=mean, seed=SEED, n_boot=BOOT):
    if len(values) < 2:
        return None
    rng = random.Random(seed)
    n = len(values)
    est = sorted(stat([values[rng.randrange(n)] for _ in range(n)]) for _ in range(n_boot))
    return [round(est[int(0.025 * n_boot)], 2), round(est[int(0.975 * n_boot) - 1], 2)]


def _boot_diff_ci(a, b, seed=SEED, n_boot=BOOT):
    """CI for mean(a) - mean(b), resampling each group separately."""
    if len(a) < 2 or len(b) < 2:
        return None
    rng = random.Random(seed)
    na, nb = len(a), len(b)
    est = sorted(
        mean([a[rng.randrange(na)] for _ in range(na)]) - mean([b[rng.randrange(nb)] for _ in range(nb)])
        for _ in range(n_boot)
    )
    return [round(est[int(0.025 * n_boot)], 2), round(est[int(0.975 * n_boot) - 1], 2)]


def _num(x, nd=4):
    return None if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))) else round(float(x), nd)


def paired_summary(pre, post):
    """One group, before vs after."""
    n = len(pre)
    out = {"n": n}
    if n == 0:
        return out
    diff = [b - a for a, b in zip(pre, post)]
    out.update({
        "mean_pre": round(mean(pre), 2), "mean_post": round(mean(post), 2),
        "mean_change": round(mean(diff), 2),
        "sd_change": round(stdev(diff), 2) if n > 1 else None,
        "improved": sum(1 for d in diff if d > 0),
        "unchanged": sum(1 for d in diff if d == 0),
        "declined": sum(1 for d in diff if d < 0),
        "ci95_change": _boot_ci(diff),
    })
    # Class-average normalised gain (Hake): ratio of averages, the standard definition.
    mp, mq = mean(pre), mean(post)
    out["hake_gain"] = _num((mq - mp) / (100 - mp)) if mp < 100 else None
    gains = [g for g in (hake_gain(a, b) for a, b in zip(pre, post)) if g is not None]
    out["median_student_gain"] = _num(sorted(gains)[len(gains) // 2]) if gains else None

    if n >= 2:
        sd = stdev(diff)
        out["cohens_dz"] = _num(mean(diff) / sd, 3) if sd > 0 else None   # effect size for paired data
        if sd > 0:
            t = stats.ttest_rel(post, pre)
            out["t_p"] = _num(t.pvalue, 5)
        else:
            out["t_p"] = None
        nonzero = [d for d in diff if d != 0]
        if len(nonzero) >= 6:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                out["wilcoxon_p"] = _num(stats.wilcoxon(nonzero).pvalue, 5)
        else:
            out["wilcoxon_p"] = None
    # Regression to the mean: low starters tend to rise by chance alone.
    if n >= 8 and stdev(pre) > 0 and stdev(diff) > 0:
        r = stats.pearsonr(pre, diff)
        out["pre_vs_change_r"] = _num(r.statistic, 3)
    return out


def compare_groups(t_pre, t_post, c_pre, c_post):
    """Difference-in-differences: did the treated group improve MORE than the comparison group?"""
    td = [b - a for a, b in zip(t_pre, t_post)]
    cd = [b - a for a, b in zip(c_pre, c_post)]
    out = {
        "treatment_change": round(mean(td), 2), "comparison_change": round(mean(cd), 2),
        "did": round(mean(td) - mean(cd), 2),
        "ci95_did": _boot_diff_ci(td, cd),
        "baseline_gap": round(mean(t_pre) - mean(c_pre), 2),   # groups that start unequal are harder to compare
    }
    if len(td) > 1 and len(cd) > 1 and (stdev(td) > 0 or stdev(cd) > 0):
        out["welch_p"] = _num(stats.ttest_ind(td, cd, equal_var=False).pvalue, 5)
        pooled = math.sqrt(((len(td) - 1) * stdev(td) ** 2 + (len(cd) - 1) * stdev(cd) ** 2) / (len(td) + len(cd) - 2))
        out["cohens_d"] = _num((mean(td) - mean(cd)) / pooled, 3) if pooled > 0 else None
    else:
        out["welch_p"] = out["cohens_d"] = None
    return out


def verdict(treat, comp_result, has_comparison, comparison_n):
    """Plain-language conclusion chosen by fixed rules (the AI never decides this)."""
    n = treat.get("n", 0)
    if n < MIN_N:
        return {"code": "too_few", "text": f"Only {n} students have both a before and an after score. "
                                           f"At least {MIN_N} are needed before any conclusion is drawn."}
    ci = treat.get("ci95_change")
    if has_comparison and comparison_n >= MIN_N and comp_result:
        lo, hi = comp_result["ci95_did"] or [None, None]
        if lo is None:
            return {"code": "inconclusive", "text": "The comparison could not be evaluated."}
        if lo > 0:
            return {"code": "improved_vs_comparison",
                    "text": "The group that followed the programme improved more than the comparison group, "
                            "and the 95% interval stays above zero."}
        if hi < 0:
            return {"code": "worse_than_comparison",
                    "text": "The programme group improved LESS than the comparison group."}
        return {"code": "inconclusive",
                "text": "The programme group did better or worse than the comparison group by an amount "
                        "that could be chance (the 95% interval includes zero)."}
    if ci and ci[0] > 0:
        return {"code": "improved_uncontrolled",
                "text": "Scores rose and the 95% interval stays above zero, but there is no comparison group, "
                        "so the rise could also come from ordinary semester learning or regression to the mean."}
    if ci and ci[1] < 0:
        return {"code": "declined", "text": "Average scores fell."}
    return {"code": "no_clear_change", "text": "No clear change: the 95% interval includes zero."}