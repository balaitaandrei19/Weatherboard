"""Functii pentru WeatherBoard."""

import operator

OPERATORS = {
    "<": operator.lt,
    "<=": operator.le,
    ">": operator.gt,
    ">=": operator.ge,
}

DATE_KEY = "record_date"


def _day_date(day):
    return day[DATE_KEY] if DATE_KEY in day else day["date"]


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


## E schimbata signatura functiei fata de document. Altfel, folosea Flask, cred. shi idk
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
                    "date": _day_date(day),
                    "metric": rule["metric"],
                    "value": value,
                    "threshold": rule["threshold"],
                })

    return triggered


def compare_cities(cities, metric="temp_mean", start_date=None, end_date=None):
    if not cities:
        return None

    all_dates = set()
    for city in cities:
        for day in city["daily"]:
            all_dates.add(_day_date(day))

    dates = sorted(all_dates)
    if start_date is not None:
        dates = [d for d in dates if d >= start_date]
    if end_date is not None:
        dates = [d for d in dates if d <= end_date]

    reference = None
    result_cities = []

    for index, city in enumerate(cities):
        by_date = {_day_date(day): day.get(metric) for day in city["daily"]}
        values = [by_date.get(d) for d in dates]

        if index == 0:
            reference = values

        differences = [
            round(v - ref, 2) if v is not None and ref is not None else None
            for v, ref in zip(values, reference)
        ]

        result_cities.append({
            "id": city["id"],
            "name": city["name"],
            "values": values,
            "differences": differences,
        })

    return {"metric": metric, "dates": dates, "cities": result_cities}
