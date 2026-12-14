import requests
from config import Config

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"

DAILY_FIELDS = "temperature_2m_max,temperature_2m_min,temperature_2m_mean,precipitation_sum"


def get_json(url, params):
    resp = requests.get(url, params=params, timeout=Config.API_TIMEOUT_SECONDS)
    resp.raise_for_status()
    return resp.json()
