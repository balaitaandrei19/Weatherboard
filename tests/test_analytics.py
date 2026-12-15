from services.analytics import compute_summary_stats, evaluate_alerts, compare_cities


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


def make_city(city_id, name, temps):
    return {
        "id": city_id,
        "name": name,
        "daily": [{"record_date": d, "temp_mean": t} for d, t in temps],
    }


def test_compare_empty_list_returns_none():
    assert compare_cities([], "temp_mean") is None


def test_compare_reference_is_zero_and_missing_day_stays_none():
    cities = [
        make_city(1, "Bucuresti", [("2026-12-18", 3.0), ("2026-12-19", 4.0)]),
        make_city(2, "Cluj", [("2026-12-18", 0.5)]),
    ]
    result = compare_cities(cities, "temp_mean")

    assert result["dates"] == ["2026-12-18", "2026-12-19"]
    assert result["cities"][0]["differences"] == [0.0, 0.0]
    assert result["cities"][1]["values"] == [0.5, None]
    assert result["cities"][1]["differences"] == [-2.5, None]


def test_compare_other_metric():
    cities = [
        {"id": 1, "name": "A", "daily": [
            {"record_date": "2026-12-18", "precip_sum": 1.0},
            {"record_date": "2026-12-19", "precip_sum": 0.0},
        ]},
        {"id": 2, "name": "B", "daily": [
            {"record_date": "2026-12-18", "precip_sum": 3.5},
            {"record_date": "2026-12-19", "precip_sum": 2.0},
        ]},
    ]
    result = compare_cities(cities, "precip_sum")

    assert result["metric"] == "precip_sum"
    assert result["cities"][1]["values"] == [3.5, 2.0]
    assert result["cities"][1]["differences"] == [2.5, 2.0]


def test_compare_three_cities_against_the_first():
    cities = [
        make_city(1, "A", [("2026-12-18", 3.0), ("2026-12-19", 4.0)]),
        make_city(2, "B", [("2026-12-18", 1.0), ("2026-12-19", 6.0)]),
        make_city(3, "C", [("2026-12-18", 5.0), ("2026-12-19", 4.0)]),
    ]
    result = compare_cities(cities, "temp_mean")

    assert [c["name"] for c in result["cities"]] == ["A", "B", "C"]
    assert result["cities"][1]["differences"] == [-2.0, 2.0]
    assert result["cities"][2]["differences"] == [2.0, 0.0]


def test_compare_merges_and_sorts_dates():
    cities = [
        make_city(1, "A", [("2026-12-19", 4.0)]),
        make_city(2, "B", [("2026-12-18", 1.0)]),
    ]
    result = compare_cities(cities, "temp_mean")

    assert result["dates"] == ["2026-12-18", "2026-12-19"]
    assert result["cities"][0]["values"] == [None, 4.0]
    assert result["cities"][1]["values"] == [1.0, None]


def make_range_cities():
    return [
        make_city(1, "A", [("2026-12-18", 1.0), ("2026-12-19", 2.0), ("2026-12-20", 3.0)]),
        make_city(2, "B", [("2026-12-18", 2.0), ("2026-12-19", 4.0), ("2026-12-20", 6.0)]),
    ]


def test_compare_start_date_drops_earlier_days():
    result = compare_cities(make_range_cities(), "temp_mean", start_date="2026-12-19")

    assert result["dates"] == ["2026-12-19", "2026-12-20"]
    assert result["cities"][1]["values"] == [4.0, 6.0]
    assert result["cities"][1]["differences"] == [2.0, 3.0]


def test_compare_end_date_drops_later_days():
    result = compare_cities(make_range_cities(), "temp_mean", end_date="2026-12-19")

    assert result["dates"] == ["2026-12-18", "2026-12-19"]
    assert result["cities"][1]["differences"] == [1.0, 2.0]


def test_compare_start_and_end_date_together():
    result = compare_cities(
        make_range_cities(), "temp_mean",
        start_date="2026-12-19", end_date="2026-12-19",
    )

    assert result["dates"] == ["2026-12-19"]
    assert result["cities"][1]["differences"] == [2.0]


def test_compare_range_with_no_days_gives_empty_lists():
    result = compare_cities(make_range_cities(), "temp_mean", start_date="2027-01-01")

    assert result["dates"] == []
    assert result["cities"][0]["values"] == []


def test_compare_missing_reference_value_gives_none_difference():
    cities = [
        make_city(1, "A", [("2026-12-18", None), ("2026-12-19", 4.0)]),
        make_city(2, "B", [("2026-12-18", 2.0), ("2026-12-19", 5.0)]),
    ]
    result = compare_cities(cities, "temp_mean")

    assert result["cities"][0]["differences"] == [None, 0.0]
    assert result["cities"][1]["values"] == [2.0, 5.0]
    assert result["cities"][1]["differences"] == [None, 1.0]


def test_compare_unknown_metric_gives_none_values():
    cities = [
        make_city(1, "A", [("2026-12-18", 3.0), ("2026-12-19", 4.0)]),
        make_city(2, "B", [("2026-12-18", 1.0), ("2026-12-19", 2.0)]),
    ]
    result = compare_cities(cities, "wind")

    assert result["cities"][0]["values"] == [None, None]
    assert result["cities"][1]["differences"] == [None, None]