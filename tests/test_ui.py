import unittest

from preview_ui import app
from services.pdf_exporter import build_weather_report


class TestPages(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_pages_render(self):
        for url in ["/", "/?city_id=1", "/?city_id=1&offline=1", "/search?q=iasi",
                    "/search?q=xyz", "/compare", "/compare?city_ids=1&city_ids=2",
                    "/login", "/register"]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_chart_data_is_in_page(self):
        html = self.client.get("/?city_id=1").get_data(as_text=True)
        self.assertIn('id="city-data"', html)
        self.assertIn("record_date", html)

    def test_offline_message(self):
        html = self.client.get("/?city_id=1&offline=1").get_data(as_text=True)
        self.assertIn("Nu exista conexiune", html)

    def test_same_city_twice_is_not_compared(self):
        html = self.client.get("/compare?city_ids=1&city_ids=1").get_data(as_text=True)
        self.assertIn("doua orase diferite", html)
        self.assertNotIn('id="compare-data"', html)

    def test_alert_form_only_when_logged_in(self):
        self.assertNotIn("/alerts/add", self.client.get("/?city_id=1").get_data(as_text=True))
        self.client.post("/login")
        self.assertIn("/alerts/add", self.client.get("/?city_id=1").get_data(as_text=True))


class TestPdf(unittest.TestCase):
    def test_diacritics_and_missing_values(self):
        pdf = build_weather_report(
            {"name": "Timișoara", "country": "România"},
            {"avg_temp": None, "min_temp": -3.0, "max_temp": 8.0, "amplitude": 11.0, "total_precip": 0},
            [{"record_date": "2026-12-15", "temp_min": None, "temp_max": 4.0, "precip_sum": None}],
            comparison=[{"name": "Iași", "stats": None}],
        )
        self.assertTrue(pdf.startswith(b"%PDF"))

    def test_without_data(self):
        pdf = build_weather_report({"name": "София", "country": ""}, None, [], is_offline=True,
                                   last_fetched_at="2026-12-15T10:00:00")
        self.assertTrue(pdf.startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main()
