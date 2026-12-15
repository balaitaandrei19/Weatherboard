"""Predictie statistica simpla a temperaturii medii, calculata local din istoric.

Estimarea pentru ziua k dupa ultima zi de istoric este:
    medie mobila ponderata (ultimele WINDOW zile, zilele recente cantaresc mai mult)
    + panta tendintei liniare (ultimele TREND_DAYS zile) * k
"""

from datetime import date, timedelta

WINDOW = 7
TREND_DAYS = 14
MIN_DAYS = 7


def weighted_moving_average(values):
    weights = range(1, len(values) + 1)
    return sum(w * v for w, v in zip(weights, values)) / sum(weights)


def linear_trend(values):
    """Panta dreptei celor mai mici patrate prin (0, v0), (1, v1), ..."""
    n = len(values)
    if n < 2:
        return 0.0
    mean_x = (n - 1) / 2
    mean_y = sum(values) / n
    num = sum((x - mean_x) * (y - mean_y) for x, y in enumerate(values))
    den = sum((x - mean_x) ** 2 for x in range(n))
    return num / den


def predict_temperatures(history, days=3):
    """history: lista de zile ca in get_city_weather()["history"], in ordine cronologica.

    Intoarce [{"record_date": "YYYY-MM-DD", "temp_mean": float}] pentru zilele
    de dupa ultima zi de istoric, sau [] daca nu sunt destule date.
    """
    points = [d for d in history if d.get("temp_mean") is not None]
    if len(points) < MIN_DAYS:
        return []

    values = [d["temp_mean"] for d in points]
    base = weighted_moving_average(values[-WINDOW:])
    slope = linear_trend(values[-TREND_DAYS:])
    last_day = date.fromisoformat(str(points[-1]["record_date"])[:10])

    return [
        {
            "record_date": (last_day + timedelta(days=k)).isoformat(),
            "temp_mean": round(base + slope * k, 1),
        }
        for k in range(1, days + 1)
    ]
