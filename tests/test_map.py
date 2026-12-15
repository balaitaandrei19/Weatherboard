import unittest
from unittest.mock import patch

from services import weather_client
from services import live_cache


class TestMapServices(unittest.TestCase):
    def setUp(self):
        live_cache.clear_live_cache()

    @patch("services.weather_client.get_json")
    def test_fetch_current_multi_list(self, mock_get):
        mock_get.return_value = [
            {"current": {"temperature_2m": 3.5, "precipitation": 0.0, "wind_speed_10m": 12.0, "time": "2026-12-15T12:00"}},
            {"current": {"temperature_2m": -1.0, "precipitation": 2.4, "wind_speed_10m": 18.5, "time": "2026-12-15T12:00"}},
        ]
        coords = [
            {"lat": 44.43, "lon": 26.10},
            {"lat": 46.77, "lon": 23.62},
        ]
        result = weather_client.fetch_current_multi(coords)
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["temp"], 3.5)
        self.assertEqual(result[1]["precip"], 2.4)

    @patch("services.weather_client.get_json")
    def test_fetch_current_multi_single(self, mock_get):
        mock_get.return_value = {
            "current": {"temperature_2m": 5.0, "precipitation": 0.2, "wind_speed_10m": 8.0, "time": "2026-12-15T12:00"}
        }
        result = weather_client.fetch_current_multi([{"lat": 44.43, "lon": 26.10}])
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["wind"], 8.0)

    @patch("services.live_cache.fetch_current_multi")
    @patch("services.live_cache.load_zones")
    def test_live_cache_uses_cached_values(self, mock_zones, mock_fetch):
        mock_zones.return_value = [{"id": "buc", "name": "Bucuresti", "lat": 44.43, "lon": 26.10, "radius_km": 20}]
        mock_fetch.return_value = [{"temp": 4.2, "precip": 0.0, "wind": 10.0, "time": "2026-12-15T12:00"}]

        first = live_cache.get_live_zones()
        second = live_cache.get_live_zones()

        self.assertFalse(first["is_offline"])
        self.assertEqual(second["zones"][0]["temp"], 4.2)
        self.assertEqual(mock_fetch.call_count, 1)


if __name__ == "__main__":
    unittest.main()
