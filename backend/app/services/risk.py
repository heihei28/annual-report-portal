def assess_risk(att, avg, failing, trend):
    """att/avg are percentages (or None), failing = failing subject count,
    trend = change in marks % from first to latest assessment."""
    score, reasons = 0, []

    if att is not None:
        if att < 65:
            score += 3
            reasons.append(f"Attendance is very low ({att}%)")
        elif att < 75:
            score += 2
            reasons.append(f"Attendance is below 75% ({att}%)")
        elif att < 85:
            score += 1
            reasons.append(f"Attendance is borderline ({att}%)")

    if avg is not None:
        if avg < 40:
            score += 3
            reasons.append(f"Average internal marks are failing level ({avg}%)")
        elif avg < 50:
            score += 2
            reasons.append(f"Average internal marks are low ({avg}%)")
        elif avg < 60:
            score += 1
            reasons.append(f"Average internal marks are below 60% ({avg}%)")

    if failing >= 2:
        score += 2
        reasons.append(f"Failing in {failing} subjects")
    elif failing == 1:
        score += 1
        reasons.append("Failing in 1 subject")

    if trend <= -15:
        score += 2
        reasons.append(f"Marks dropped sharply ({trend} points)")
    elif trend <= -8:
        score += 1
        reasons.append(f"Marks are declining ({trend} points)")

    level = "high" if score >= 5 else "medium" if score >= 3 else "low"
    return score, level, reasons