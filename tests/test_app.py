"""Teste pentru aplicatia reala (app.py), cu Open-Meteo simulat: nu au nevoie de internet."""

import os
import tempfile
import unittest
from datetime import date, timedelta
from unittest.mock import patch

import requests

from app import create_app
from models import db, City
from services import weather_client
from services.prediction import predict_temperatures


def fake_daily(start, count, base=2.0):
    days = [start + timedelta(days=i) for i in range(count)]
    return {"daily": {
        "time": [d.isoformat() for d in days],
        "temperature_2m_max": [base + 4 + i % 3 for i in range(count)],
        "temperature_2m_min": [base - 4 - i % 2 for i in range(count)],
        "temperature_2m_mean": [base + (i % 5) / 2 for i in range(count)],
        "precipitation_sum": [float(i % 4) for i in range(count)],
    }}


def fake_open_meteo(url, params):
    if url == weather_client.GEOCODING_URL:
        return {"results": [{"name": "Brasov", "country": "Romania",
                             "latitude": 45.64, "longitude": 25.59}]}
    if url == weather_client.ARCHIVE_URL:
        start = date.fromisoformat(params["start_date"])
        end = date.fromisoformat(params["end_date"])
        return fake_daily(start, (end - start).days + 1)
    if "current" in params:
        return {"current": {"temperature_2m": 1.5, "precipitation": 0.0,
                            "wind_speed_10m": 5.0, "time": "2026-12-15T12:00"}}
    return fake_daily(date.today(), params.get("forecast_days", 7), base=-1.0)


def no_network(url, params):
    raise requests.ConnectionError("offline")


class AppTestCase(unittest.TestCase):
    def setUp(self):
        fd, self.db_path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.app = create_app({
            "TESTING": True,
            "WTF_CSRF_ENABLED": False,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{self.db_path}",
        })
        self.client = self.app.test_client()
        self.network = patch("services.weather_client.get_json", side_effect=fake_open_meteo)
        self.get_json = self.network.start()

    def tearDown(self):
        self.network.stop()
        with self.app.app_context():
            db.session.remove()
            db.engine.dispose()
        os.remove(self.db_path)

    def add_city(self, name="Brasov", lat=45.64, lon=25.59):
        r = self.client.post("/city/select", data={
            "name": name, "country": "Romania", "latitude": lat, "longitude": lon})
        self.assertEqual(r.status_code, 302)
        return int(r.headers["Location"].split("city_id=")[1])

    def register(self, username="ana", password="secret1"):
        return self.client.post("/register", data={
            "username": username, "email": f"{username}@example.com", "password": password})

    def html(self, url):
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200, url)
        return r.get_data(as_text=True)


class TestPages(AppTestCase):
    def test_home_and_map_links_work(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/map").status_code, 200)
        self.assertIn('href="/map"', self.html("/"))

    def test_search_shows_results(self):
        html = self.html("/search?q=Brasov")
        self.assertIn("Brasov", html)
        self.assertIn("/city/select", html)

    def test_dashboard_has_chart_stats_and_prediction(self):
        city_id = self.add_city()
        html = self.html(f"/?city_id={city_id}")
        self.assertIn('id="city-data"', html)
        self.assertIn("Temperatura acum", html)
        self.assertIn("Estimare medie", html)
        self.assertIn("Tabel istoric (30 zile)", html)

    def test_longer_range_refetches_history(self):
        city_id = self.add_city()
        self.html(f"/?city_id={city_id}")
        self.assertIn("Tabel istoric (90 zile)", self.html(f"/?city_id={city_id}&days=90"))

    def test_unknown_city_is_404(self):
        self.assertEqual(self.client.get("/?city_id=999").status_code, 404)

    def test_offline_uses_saved_data(self):
        city_id = self.add_city()
        self.html(f"/?city_id={city_id}")
        with self.app.app_context():
            db.session.get(City, city_id).last_fetched_at = None  # cache expirat
            db.session.commit()
        self.get_json.side_effect = no_network
        html = self.html(f"/?city_id={city_id}")
        self.assertIn("Nu exista conexiune", html)
        self.assertIn('id="city-data"', html)

    def test_compare_two_cities(self):
        a = self.add_city("Brasov")
        b = self.add_city("Cluj-Napoca", 46.77, 23.62)
        html = self.html(f"/compare?city_ids={a}&city_ids={b}")
        self.assertIn('id="compare-data"', html)
        self.assertIn("Extreme si totaluri", html)

    def test_compare_same_city_twice(self):
        a = self.add_city()
        self.add_city("Cluj-Napoca", 46.77, 23.62)
        html = self.html(f"/compare?city_ids={a}&city_ids={a}")
        self.assertIn("doua orase diferite", html)
        self.assertNotIn('id="compare-data"', html)

    def test_pdf_export(self):
        city_id = self.add_city()
        r = self.client.get(f"/export/pdf?city_id={city_id}")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.data.startswith(b"%PDF"))


class TestAccounts(AppTestCase):
    def test_register_login_logout(self):
        self.assertEqual(self.register().status_code, 302)
        self.assertIn("ana", self.html("/"))
        self.client.get("/logout")
        r = self.client.post("/login", data={"username": "ana", "password": "gresit"})
        self.assertIn("gresita", r.get_data(as_text=True))
        r = self.client.post("/login", data={"username": "ana", "password": "secret1"})
        self.assertEqual(r.status_code, 302)

    def test_duplicate_username_and_short_password(self):
        self.register()
        self.client.get("/logout")
        self.assertIn("deja folosit", self.register().get_data(as_text=True))
        self.assertIn("cel putin", self.register("ion", "123").get_data(as_text=True))

    def test_login_ignores_external_next(self):
        self.register()
        self.client.get("/logout")
        r = self.client.post("/login?next=//evil.example", data={"username": "ana", "password": "secret1"})
        self.assertEqual(r.headers["Location"], "/")

    def test_favorites_and_alerts_need_login(self):
        city_id = self.add_city()
        r = self.client.post("/favorites/toggle", data={"city_id": city_id})
        self.assertIn("/login", r.headers["Location"])
        r = self.client.post("/alerts/add", data={"city_id": city_id, "metric": "temp_min",
                                                  "operator": "<", "threshold": "0"})
        self.assertIn("/login", r.headers["Location"])

    def test_favorite_toggle(self):
        city_id = self.add_city()
        self.register()
        self.client.post("/favorites/toggle", data={"city_id": city_id})
        self.assertIn("Scoate de la favorite", self.html(f"/?city_id={city_id}"))
        self.client.post("/favorites/toggle", data={"city_id": city_id})
        self.assertIn("Adauga la favorite", self.html(f"/?city_id={city_id}"))

    def test_alert_rule_triggers_and_can_be_turned_off(self):
        city_id = self.add_city()
        self.register()
        self.client.post("/alerts/add", data={"city_id": city_id, "metric": "temp_min",
                                              "operator": "<", "threshold": "100"})
        self.assertIn("Alerte active", self.html(f"/?city_id={city_id}"))
        self.client.post("/alerts/1/toggle")
        self.assertNotIn("Alerte active", self.html(f"/?city_id={city_id}"))
        self.client.post("/alerts/1/delete")
        self.assertIn("Nu ai nicio regula", self.html(f"/?city_id={city_id}"))

    def test_invalid_alert_is_rejected(self):
        city_id = self.add_city()
        self.register()
        self.client.post("/alerts/add", data={"city_id": city_id, "metric": "wind",
                                              "operator": "<", "threshold": "1"})
        self.assertIn("nu este valida", self.html(f"/?city_id={city_id}"))

    def test_cannot_change_someone_elses_alert(self):
        city_id = self.add_city()
        self.register("ana")
        self.client.post("/alerts/add", data={"city_id": city_id, "metric": "temp_min",
                                              "operator": "<", "threshold": "0"})
        self.client.get("/logout")
        self.register("ion")
        self.assertEqual(self.client.post("/alerts/1/delete").status_code, 404)


class TestPrediction(unittest.TestCase):
    def days(self, values):
        start = date(2026, 12, 1)
        return [{"record_date": (start + timedelta(days=i)).isoformat(), "temp_mean": v}
                for i, v in enumerate(values)]

    def test_not_enough_history(self):
        self.assertEqual(predict_temperatures(self.days([1, 2, 3])), [])

    def test_constant_series_stays_constant(self):
        result = predict_temperatures(self.days([4.0] * 10))
        self.assertEqual([p["temp_mean"] for p in result], [4.0, 4.0, 4.0])
        self.assertEqual(result[0]["record_date"], "2026-12-11")

    def test_rising_trend_keeps_rising(self):
        result = predict_temperatures(self.days(list(range(14))))
        values = [p["temp_mean"] for p in result]
        self.assertTrue(values[0] < values[1] < values[2])

    def test_missing_values_are_skipped(self):
        result = predict_temperatures(self.days([None, 2, 2, 2, 2, 2, 2, 2, None]))
        self.assertEqual(len(result), 3)


if __name__ == "__main__":
    unittest.main()
