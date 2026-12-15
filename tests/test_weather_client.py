import os
import tempfile
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch

import pytest
import requests

from app import create_app
from models import db, City, WeatherRecord
from services import weather_client


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def make_record(day, is_forecast):
    return {
        "record_date": day,
        "temp_max": 5.0,
        "temp_min": 1.0,
        "temp_mean": 3.0,
        "precip_sum": 0.0,
        "is_forecast": is_forecast,
    }


def fake_daily(start, count):
    days = [start + timedelta(days=i) for i in range(count)]
    return {"daily": {
        "time": [d.isoformat() for d in days],
        "temperature_2m_max": [6.0] * count,
        "temperature_2m_min": [0.0] * count,
        "temperature_2m_mean": [3.0] * count,
        "precipitation_sum": [1.0] * count,
    }}


def fake_open_meteo(url, params):
    if url == weather_client.ARCHIVE_URL:
        start = date.fromisoformat(params["start_date"])
        end = date.fromisoformat(params["end_date"])
        return fake_daily(start, (end - start).days + 1)
    return fake_daily(date.today(), params["forecast_days"])


def add_city(name="Brasov", last_fetched_at=None):
    city = City(name=name, country="Romania", latitude=45.64,
                longitude=25.59, last_fetched_at=last_fetched_at)
    db.session.add(city)
    db.session.commit()
    return city


@pytest.fixture
def app_ctx():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": f"sqlite:///{path}"})
    with app.app_context():
        yield
        db.session.remove()
        db.engine.dispose()
    os.remove(path)


def test_parse_daily_data_computes_missing_mean():
    data = {"daily": {
        "time": ["2026-12-18"],
        "temperature_2m_max": [10.0],
        "temperature_2m_min": [2.0],
        "temperature_2m_mean": [None],
        "precipitation_sum": [0.5],
    }}
    record = weather_client.parse_daily_data(data, is_forecast=True)[0]

    assert record["temp_mean"] == 6.0
    assert record["record_date"] == date(2026, 12, 18)
    assert record["is_forecast"] is True


def test_parse_daily_data_keeps_none_for_missing_values():
    data = {"daily": {"time": ["2026-12-18"]}}
    record = weather_client.parse_daily_data(data)[0]

    assert record["temp_max"] is None
    assert record["temp_mean"] is None
    assert record["precip_sum"] is None


def test_cache_is_valid_when_fetched_recently():
    city = SimpleNamespace(last_fetched_at=utc_now() - timedelta(minutes=5))
    assert weather_client.is_cache_valid(city) is True


def test_cache_is_expired_after_ttl():
    city = SimpleNamespace(last_fetched_at=utc_now() - timedelta(minutes=120))
    assert weather_client.is_cache_valid(city) is False


def test_cache_is_invalid_when_never_fetched():
    city = SimpleNamespace(last_fetched_at=None)
    assert weather_client.is_cache_valid(city) is False


def test_search_city_online_returns_results():
    fake = {"results": [{"name": "Brasov", "country": "Romania",
                         "latitude": 45.64, "longitude": 25.59}]}
    with patch("services.weather_client.get_json", return_value=fake):
        results = weather_client.search_city("Brasov")

    assert results == [{"name": "Brasov", "country": "Romania",
                        "latitude": 45.64, "longitude": 25.59, "is_offline": False}]


def test_search_city_empty_query_does_not_call_api():
    with patch("services.weather_client.get_json") as mock_get:
        assert weather_client.search_city("   ") == []
    mock_get.assert_not_called()


def test_search_city_without_network_uses_saved_cities(app_ctx):
    add_city("Brasov")
    add_city("Cluj-Napoca")
    with patch("services.weather_client.get_json",
               side_effect=requests.ConnectionError("offline")):
        results = weather_client.search_city("bras")

    assert [r["name"] for r in results] == ["Brasov"]
    assert results[0]["is_offline"] is True


def test_get_or_create_city_reuses_existing(app_ctx):
    first = weather_client.get_or_create_city("Brasov", "Romania", 45.64, 25.59)
    second = weather_client.get_or_create_city("Brasov", "Romania", 45.64, 25.59)

    assert first.id == second.id
    assert City.query.count() == 1


def test_save_weather_records_upserts_without_duplicates(app_ctx):
    city = add_city()
    day = date(2026, 12, 18)
    weather_client.save_weather_records(city.id, [make_record(day, True)])

    updated = dict(make_record(day, False), temp_max=9.0)
    weather_client.save_weather_records(city.id, [updated])

    rows = WeatherRecord.query.filter_by(city_id=city.id).all()
    assert len(rows) == 1
    assert rows[0].temp_max == 9.0
    assert rows[0].is_forecast is False


def test_unknown_city_returns_none(app_ctx):
    assert weather_client.get_city_weather(999) is None


def test_valid_cache_makes_no_api_call(app_ctx):
    today = date.today()
    city = add_city(last_fetched_at=utc_now())
    weather_client.save_weather_records(city.id, [
        make_record(today - timedelta(days=30), False),
        make_record(today + timedelta(days=1), True),
    ])

    with patch("services.weather_client.get_json") as mock_get:
        result = weather_client.get_city_weather(city.id, days_history=30)

    mock_get.assert_not_called()
    assert result["is_offline"] is False
    assert len(result["history"]) == 1
    assert len(result["forecast"]) == 1


def test_expired_cache_fetches_and_saves(app_ctx):
    old = utc_now() - timedelta(minutes=120)
    city = add_city(last_fetched_at=old)

    with patch("services.weather_client.get_json",
               side_effect=fake_open_meteo) as mock_get:
        result = weather_client.get_city_weather(city.id, days_history=30)

    assert mock_get.call_count == 2
    assert result["is_offline"] is False
    assert len(result["history"]) == 30
    assert len(result["forecast"]) == 7
    assert datetime.fromisoformat(result["last_fetched_at"]) > old


def test_wider_range_refetches_even_with_fresh_cache(app_ctx):
    today = date.today()
    city = add_city(last_fetched_at=utc_now())
    weather_client.save_weather_records(
        city.id, [make_record(today - timedelta(days=30), False)])

    with patch("services.weather_client.get_json",
               side_effect=fake_open_meteo) as mock_get:
        result = weather_client.get_city_weather(city.id, days_history=90)

    assert mock_get.call_count == 2
    assert len(result["history"]) == 90


def test_network_error_returns_saved_data_as_offline(app_ctx):
    today = date.today()
    city = add_city(last_fetched_at=utc_now() - timedelta(minutes=120))
    weather_client.save_weather_records(city.id, [
        make_record(today - timedelta(days=30), False),
        make_record(today + timedelta(days=1), True),
    ])

    with patch("services.weather_client.get_json",
               side_effect=requests.ConnectionError("offline")):
        result = weather_client.get_city_weather(city.id, days_history=30)

    assert result["is_offline"] is True
    assert len(result["history"]) == 1
    assert len(result["forecast"]) == 1


def test_network_error_without_saved_data_gives_empty_lists(app_ctx):
    city = add_city()

    with patch("services.weather_client.get_json",
               side_effect=requests.ConnectionError("offline")):
        result = weather_client.get_city_weather(city.id, days_history=30)

    assert result["is_offline"] is True
    assert result["history"] == []
    assert result["forecast"] == []
    assert result["last_fetched_at"] is None
