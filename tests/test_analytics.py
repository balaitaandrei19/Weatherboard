from services.analytics import compute_summary_stats


def test_empty_list_returns_none():
    assert compute_summary_stats([]) is None


def test_basic_stats():
    records = [
        {"temp_max": 10, "temp_min": 0, "temp_mean": 5, "precip_sum": 1.0},
        {"temp_max": 20, "temp_min": 4, "temp_mean": 12, "precip_sum": 2.5},
    ]
    stats = compute_summary_stats(records)
    assert stats["avg_temp"] == 8.5
    assert stats["min_temp"] == 0
    assert stats["max_temp"] == 20
    assert stats["amplitude"] == 20
    assert stats["total_precip"] == 3.5


def test_ignores_none_values():
    records = [
        {"temp_max": 10, "temp_min": 0, "temp_mean": 5, "precip_sum": None},
        {"temp_max": None, "temp_min": None, "temp_mean": None, "precip_sum": 2.0},
    ]
    stats = compute_summary_stats(records)
    assert stats["avg_temp"] == 5
    assert stats["max_temp"] == 10
    assert stats["total_precip"] == 2.0
