from services.analytics import compute_summary_stats, evaluate_alerts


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


def make_rule(operator="<", threshold=0, metric="temp_min", is_active=True):
    return {
        "id": 1,
        "metric": metric,
        "operator": operator,
        "threshold": threshold,
        "is_active": is_active,
    }


def test_alert_fires_below_threshold():
    days = [
        {"date": "2026-12-18", "temp_min": -2.1},
        {"date": "2026-12-19", "temp_min": 3.5},
    ]
    result = evaluate_alerts([make_rule()], days)
    assert len(result) == 1
    assert result[0]["date"] == "2026-12-18"
    assert result[0]["value"] == -2.1


def test_value_equal_to_threshold():
    days = [{"date": "2026-12-19", "temp_min": 0}]

    assert evaluate_alerts([make_rule(operator="<")], days) == []
    assert len(evaluate_alerts([make_rule(operator="<=")], days)) == 1


def test_inactive_rule_is_ignored():
    days = [{"date": "2026-12-18", "temp_min": -5}]
    assert evaluate_alerts([make_rule(is_active=False)], days) == []


def test_missing_value_is_skipped():
    days = [{"date": "2026-12-18", "temp_min": None}]
    assert evaluate_alerts([make_rule()], days) == []


def test_unknown_operator_is_skipped():
    days = [{"date": "2026-12-18", "temp_min": -5}]
    assert evaluate_alerts([make_rule(operator="!=")], days) == []