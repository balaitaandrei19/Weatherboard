"""Functii pentru WeatherBoard."""

import operator

OPERATORS = {
    "<": operator.lt,
    "<=": operator.le,
    ">": operator.gt,
    ">=": operator.ge,
}

DATE_KEY = "date"


def compute_summary_stats(records):
    if not records:
        return None

    means = [r["temp_mean"] for r in records if r.get("temp_mean") is not None]
    mins = [r["temp_min"] for r in records if r.get("temp_min") is not None]
    maxs = [r["temp_max"] for r in records if r.get("temp_max") is not None]
    precips = [r["precip_sum"] for r in records if r.get("precip_sum") is not None]
    
    avg_temp = sum(means) / len(means) if means else None
    abs_min = min(mins) if mins else None
    abs_max = max(maxs) if maxs else None

    amplitude = None
    if abs_min is not None and abs_max is not None:
        amplitude = abs_max - abs_min

    return {
        "avg_temp": round(avg_temp, 2) if avg_temp is not None else None,
        "min_temp": abs_min,
        "max_temp": abs_max,
        "amplitude": round(amplitude, 2) if amplitude is not None else None,
        "total_precip": round(sum(precips), 2),
    }


def evaluate_alerts(rules, daily):
    triggered = []

    for rule in rules:
        if not rule.get("is_active", True):
            continue

        compare = OPERATORS.get(rule["operator"])
        if compare is None:
            continue

        for day in daily:
            value = day.get(rule["metric"])
            if value is None:
                continue
            if compare(value, rule["threshold"]):
                triggered.append({
                    "rule_id": rule["id"],
                    "date": day[DATE_KEY],
                    "metric": rule["metric"],
                    "value": value,
                    "threshold": rule["threshold"],
                })

    return triggered
