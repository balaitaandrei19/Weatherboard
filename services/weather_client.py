from datetime import date, datetime, timedelta, timezone
import requests
from config import Config
from models import db, City, WeatherRecord

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"

DAILY_FIELDS = "temperature_2m_max,temperature_2m_min,temperature_2m_mean,precipitation_sum"
CURRENT_FIELDS = "temperature_2m,precipitation,wind_speed_10m"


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


def is_cache_valid(city):
    if not city.last_fetched_at:
        return False
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    last_fetched = city.last_fetched_at.replace(tzinfo=None)
    return (now - last_fetched) < timedelta(minutes=Config.CACHE_TTL_MINUTES)


def save_weather_records(city_id, records):
    for item in records:
        existing = WeatherRecord.query.filter_by(
            city_id=city_id,
            record_date=item["record_date"],
        ).first()

        if existing:
            existing.temp_max = item["temp_max"]
            existing.temp_min = item["temp_min"]
            existing.temp_mean = item["temp_mean"]
            existing.precip_sum = item["precip_sum"]
            existing.is_forecast = item["is_forecast"]
        else:
            rec = WeatherRecord(
                city_id=city_id,
                record_date=item["record_date"],
                temp_max=item["temp_max"],
                temp_min=item["temp_min"],
                temp_mean=item["temp_mean"],
                precip_sum=item["precip_sum"],
                is_forecast=item["is_forecast"],
            )
            db.session.add(rec)

    db.session.commit()


def load_cached_records(city_id, start_date):
    rows = (
        WeatherRecord.query.filter(
            WeatherRecord.city_id == city_id,
            WeatherRecord.record_date >= start_date,
        )
        .order_by(WeatherRecord.record_date.asc())
        .all()
    )

    history = []
    forecast = []
    for row in rows:
        entry = {
            "record_date": row.record_date.isoformat(),
            "temp_max": row.temp_max,
            "temp_min": row.temp_min,
            "temp_mean": row.temp_mean,
            "precip_sum": row.precip_sum,
            "is_forecast": row.is_forecast,
        }
        if row.is_forecast:
            forecast.append(entry)
        else:
            history.append(entry)

    return history, forecast


def get_city_weather(city_id, days_history=30):
    city = db.session.get(City, city_id)
    if not city:
        return None

    today = date.today()
    start_date = today - timedelta(days=days_history)
    end_date = today - timedelta(days=1)

    is_offline = False
    history, forecast = load_cached_records(city.id, start_date)

    missing_range = not history or history[0]["record_date"] > start_date.isoformat()

    if not is_cache_valid(city) or missing_range:
        try:
            history_records = fetch_history(
                city.latitude, city.longitude, start_date, end_date
            )
            forecast_records = fetch_forecast(city.latitude, city.longitude, days=7)

            save_weather_records(city.id, history_records + forecast_records)
            city.last_fetched_at = datetime.now(timezone.utc).replace(tzinfo=None)
            db.session.commit()

            history, forecast = load_cached_records(city.id, start_date)
        except requests.RequestException:
            # nu merge reteaua, folosim ultimele date salvate in sqlite
            is_offline = True

    return {
        "city": {
            "id": city.id,
            "name": city.name,
            "country": city.country or "",
            "latitude": city.latitude,
            "longitude": city.longitude,
        },
        "history": history,
        "forecast": forecast,
        "is_offline": is_offline,
        "last_fetched_at": city.last_fetched_at.isoformat() if city.last_fetched_at else None,
    }


def fetch_current_multi(coords):
    if not coords:
        return []

    lats = ",".join(str(c["lat"]) for c in coords)
    lons = ",".join(str(c["lon"]) for c in coords)
    params = {
        "latitude": lats,
        "longitude": lons,
        "current": CURRENT_FIELDS,
        "timezone": "auto",
    }

    data = get_json(FORECAST_URL, params)
    # open-meteo intoarce dict pentru un singur punct si lista pentru mai multe
    items = data if isinstance(data, list) else [data]

    results = []
    for item in items:
        cur = item.get("current", {})
        results.append({
            "temp": cur.get("temperature_2m"),
            "precip": cur.get("precipitation"),
            "wind": cur.get("wind_speed_10m"),
            "time": cur.get("time"),
        })
    return results
