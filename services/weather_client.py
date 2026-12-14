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
