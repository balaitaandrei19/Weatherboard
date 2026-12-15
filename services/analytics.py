"""Functii pentru WeatherBoard."""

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
