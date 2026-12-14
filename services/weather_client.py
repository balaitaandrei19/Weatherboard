from datetime import date
import requests
from config import Config
from models import db, City

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"

DAILY_FIELDS = "temperature_2m_max,temperature_2m_min,temperature_2m_mean,precipitation_sum"


def get_json(url, params):
    resp = requests.get(url, params=params, timeout=Config.API_TIMEOUT_SECONDS)
    resp.raise_for_status()
    return resp.json()


def search_city(query, limit=5):
    query = query.strip()
    if not query:
        return []

    params = {
        "name": query,
        "count": limit,
        "language": "en",
        "format": "json",
    }

    try:
        data = get_json(GEOCODING_URL, params)
        results = []
        for item in data.get("results", []):
            results.append({
                "name": item.get("name", ""),
                "country": item.get("country", ""),
                "latitude": item["latitude"],
                "longitude": item["longitude"],
                "is_offline": False,
            })
        return results
    except requests.RequestException:
        # fallback offline din baza de date locala
        cities = City.query.filter(City.name.ilike(f"%{query}%")).limit(limit).all()
        return [
            {
                "id": c.id,
                "name": c.name,
                "country": c.country or "",
                "latitude": c.latitude,
                "longitude": c.longitude,
                "is_offline": True,
            }
            for c in cities
        ]


def get_or_create_city(name, country, latitude, longitude):
    city = City.query.filter_by(name=name, country=country).first()
    if city:
        return city

    city = City(
        name=name,
        country=country,
        latitude=latitude,
        longitude=longitude,
    )
    db.session.add(city)
    db.session.commit()
    return city


def parse_daily_data(data, is_forecast=False):
    daily = data.get("daily", {})
    dates = daily.get("time", [])
    tmax_list = daily.get("temperature_2m_max", [])
    tmin_list = daily.get("temperature_2m_min", [])
    tmean_list = daily.get("temperature_2m_mean", [])
    precip_list = daily.get("precipitation_sum", [])

    records = []
    for i in range(len(dates)):
        tmax = tmax_list[i] if i < len(tmax_list) else None
        tmin = tmin_list[i] if i < len(tmin_list) else None
        tmean = tmean_list[i] if i < len(tmean_list) else None
        precip = precip_list[i] if i < len(precip_list) else None

        if tmean is None and tmax is not None and tmin is not None:
            tmean = round((tmax + tmin) / 2, 2)

        records.append({
            "record_date": date.fromisoformat(dates[i]),
            "temp_max": tmax,
            "temp_min": tmin,
            "temp_mean": tmean,
            "precip_sum": precip,
            "is_forecast": is_forecast,
        })

    return records


def fetch_forecast(latitude, longitude, days=7):
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "daily": DAILY_FIELDS,
        "forecast_days": days,
        "timezone": "auto",
    }
    data = get_json(FORECAST_URL, params)
    return parse_daily_data(data, is_forecast=True)


def fetch_history(latitude, longitude, start_date, end_date):
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "daily": DAILY_FIELDS,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "timezone": "auto",
    }
    data = get_json(ARCHIVE_URL, params)
    return parse_daily_data(data, is_forecast=False)
