from datetime import date, timedelta

import pytest

from services.prediction import predict_temperatures


def make_history(values):
    start = date(2026, 12, 1)
    return [
        {"record_date": (start + timedelta(days=i)).isoformat(), "temp_mean": v}
        for i, v in enumerate(values)
    ]


def mean_absolute_error(predicted, actual):
    errors = [abs(p - a) for p, a in zip(predicted, actual)]
    return sum(errors) / len(errors)


def backtest(values, days=3):
    history = make_history(values[:-days])
    predicted = [p["temp_mean"] for p in predict_temperatures(history, days=days)]
    return mean_absolute_error(predicted, values[-days:])


def test_mean_absolute_error():
    assert mean_absolute_error([1, 2], [2, 4]) == 1.5


def test_backtest_constant_series_has_zero_error():
    assert backtest([4.0] * 17) == pytest.approx(0.0)


def test_prediction_on_linear_series():
    result = predict_temperatures(make_history(list(range(14))))

    assert [p["temp_mean"] for p in result] == [12.0, 13.0, 14.0]


def test_backtest_linear_series_lags_by_two_degrees():
    assert backtest(list(range(17))) == pytest.approx(2.0)