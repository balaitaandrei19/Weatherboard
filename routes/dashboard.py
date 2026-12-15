"""Paginile principale: dashboard oras, cautare, favorite, alerte, comparare, PDF.

Sabloanele (index.html, compare.html) primesc aceleasi variabile ca in preview_ui.py,
doar ca aici datele vin din Open-Meteo / SQLite prin services/.
"""

from datetime import date, timedelta

import requests
from flask import Blueprint, Response, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from models import db, AlertRule, City
from services.analytics import OPERATORS, compare_cities, compute_summary_stats, evaluate_alerts
from services.pdf_exporter import build_weather_report
from services.prediction import predict_temperatures
from services.weather_client import (
    fetch_current_multi,
    get_city_weather,
    get_or_create_city,
    search_city,
)

dashboard_bp = Blueprint("dashboard", __name__)

HISTORY_RANGES = (7, 14, 30, 90)
DEFAULT_DAYS = 30
ALERT_METRICS = ("temp_min", "temp_max", "precip_sum")
MAX_COMPARE_CITIES = 4
MAX_COMPARE_DAYS = 366



def _city_page(city_id, days=None):
    return redirect(url_for("dashboard.index", city_id=city_id, days=days))


def _get_city_or_404(city_id):
    city = db.session.get(City, city_id) if city_id is not None else None
    if city is None:
        abort(404)
    return city


def _days_arg():
    days = request.args.get("days", DEFAULT_DAYS, type=int)
    return days if days in HISTORY_RANGES else DEFAULT_DAYS


def _favorites():
    if not current_user.is_authenticated:
        return []
    return current_user.favorites.order_by(City.name).all()


def _is_favorite(city_id):
    if not current_user.is_authenticated:
        return False
    return current_user.favorites.filter(City.id == city_id).first() is not None


def _split_days(weather):
    """Istoric = zile trecute, prognoza = azi si dupa (fara prognoze vechi ramase in cache)."""
    today = date.today().isoformat()
    history = [d for d in weather["history"] if d["record_date"] < today]
    forecast = [d for d in weather["forecast"] if d["record_date"] >= today]
    return history, forecast


def _last_fetched(weather):
    value = weather["last_fetched_at"]
    return value[:19] if value else None


def _current_temp(city):
    try:
        current = fetch_current_multi([{"lat": city.latitude, "lon": city.longitude}])
    except requests.RequestException:
        return None
    return current[0]["temp"] if current else None


def _rule_dict(rule):
    return {
        "id": rule.id,
        "metric": rule.metric,
        "operator": rule.operator,
        "threshold": rule.threshold,
        "is_active": rule.is_active,
    }


def _user_rule_or_404(rule_id):
    return AlertRule.query.filter_by(id=rule_id, user_id=current_user.id).first_or_404()


def _parse_date(value, default):
    if not value:
        return default
    try:
        return date.fromisoformat(value)
    except ValueError:
        flash(f"Data „{value}” nu este valida.", "warning")
        return default



@dashboard_bp.route("/")
def index():
    favorites = _favorites()
    city_id = request.args.get("city_id", type=int)
    if city_id is None:
        return render_template("index.html", favorites=favorites)

    city = _get_city_or_404(city_id)
    days = _days_arg()
    weather = get_city_weather(city.id, days_history=days)
    history, forecast = _split_days(weather)

    alert_rules = []
    triggered = []
    if current_user.is_authenticated:
        alert_rules = (
            AlertRule.query.filter_by(user_id=current_user.id, city_id=city.id)
            .order_by(AlertRule.id)
            .all()
        )
        triggered = evaluate_alerts([_rule_dict(r) for r in alert_rules], forecast)

    return render_template(
        "index.html",
        city=weather["city"],
        history=history,
        forecast=forecast,
        is_offline=weather["is_offline"],
        last_fetched_at=_last_fetched(weather),
        days=days,
        stats=compute_summary_stats(history),
        current_temp=None if weather["is_offline"] else _current_temp(city),
        prediction=predict_temperatures(history),
        alert_rules=alert_rules,
        triggered_alerts=triggered,
        favorites=favorites,
        is_favorite=_is_favorite(city.id),
    )


@dashboard_bp.route("/search")
def search():
    query = request.args.get("q", "").strip()
    results = search_city(query) if query else []
    return render_template(
        "index.html", query=query, search_results=results, favorites=_favorites()
    )


@dashboard_bp.route("/city/select", methods=["POST"])
def select_city():
    name = request.form.get("name", "").strip()
    country = request.form.get("country", "").strip()
    try:
        latitude = float(request.form["latitude"])
        longitude = float(request.form["longitude"])
    except (KeyError, ValueError):
        name = ""

    if not name:
        flash("Orasul ales nu este valid. Cauta-l din nou.", "warning")
        return redirect(url_for("dashboard.index"))

    city = get_or_create_city(name, country, latitude, longitude)
    return _city_page(city.id)


@dashboard_bp.route("/favorites/toggle", methods=["POST"])
@login_required
def toggle_favorite():
    city = _get_city_or_404(request.form.get("city_id", type=int))
    if _is_favorite(city.id):
        current_user.favorites.remove(city)
        flash(f"{city.name} a fost scos de la favorite.", "info")
    else:
        current_user.favorites.append(city)
        flash(f"{city.name} a fost adaugat la favorite.", "success")
    db.session.commit()
    return _city_page(city.id)


@dashboard_bp.route("/alerts/add", methods=["POST"])
@login_required
def add_alert():
    city = _get_city_or_404(request.form.get("city_id", type=int))
    metric = request.form.get("metric")
    op = request.form.get("operator")
    try:
        threshold = float(request.form.get("threshold", ""))
    except ValueError:
        threshold = None

    if metric not in ALERT_METRICS or op not in OPERATORS or threshold is None:
        flash("Regula de alerta nu este valida.", "warning")
        return _city_page(city.id)

    db.session.add(AlertRule(
        user_id=current_user.id,
        city_id=city.id,
        metric=metric,
        operator=op,
        threshold=threshold,
    ))
    db.session.commit()
    return _city_page(city.id)


@dashboard_bp.route("/alerts/<int:rule_id>/toggle", methods=["POST"])
@login_required
def toggle_alert(rule_id):
    rule = _user_rule_or_404(rule_id)
    rule.is_active = not rule.is_active
    db.session.commit()
    return _city_page(rule.city_id)


@dashboard_bp.route("/alerts/<int:rule_id>/delete", methods=["POST"])
@login_required
def delete_alert(rule_id):
    rule = _user_rule_or_404(rule_id)
    city_id = rule.city_id
    db.session.delete(rule)
    db.session.commit()
    return _city_page(city_id)


@dashboard_bp.route("/compare")
def compare():
    cities = City.query.order_by(City.name).all()
    ids = [int(i) for i in request.args.getlist("city_ids") if i.isdigit()]
    ids = list(dict.fromkeys(ids))[:MAX_COMPARE_CITIES]

    yesterday = date.today() - timedelta(days=1)
    start = _parse_date(request.args.get("start_date"), yesterday - timedelta(days=29))
    end = min(_parse_date(request.args.get("end_date"), yesterday), yesterday)
    if start > end:
        start, end = end, start
    if (end - start).days > MAX_COMPARE_DAYS:
        start = end - timedelta(days=MAX_COMPARE_DAYS)
        flash(f"Intervalul a fost limitat la {MAX_COMPARE_DAYS} de zile.", "info")

    context = {
        "cities": cities,
        "selected_ids": ids,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
    }

    chosen = [c for c in (db.session.get(City, i) for i in ids) if c]
    if len(chosen) >= 2:
        days_history = (date.today() - start).days
        series = []
        is_offline = False
        for city in chosen:
            weather = get_city_weather(city.id, days_history=days_history)
            is_offline = is_offline or weather["is_offline"]
            daily = [
                d for d in weather["history"]
                if context["start_date"] <= d["record_date"] <= context["end_date"]
            ]
            series.append({"id": city.id, "name": city.name, "daily": daily})

        context["temp"] = compare_cities(series, "temp_mean")
        context["precip"] = compare_cities(series, "precip_sum")
        context["summary"] = [
            {"name": s["name"], "stats": compute_summary_stats(s["daily"])} for s in series
        ]
        context["is_offline"] = is_offline
    elif ids:
        flash("Alege cel putin doua orase diferite.", "warning")

    return render_template("compare.html", **context)


@dashboard_bp.route("/export/pdf")
def export_pdf():
    city = _get_city_or_404(request.args.get("city_id", type=int))
    days = _days_arg()
    weather = get_city_weather(city.id, days_history=days)
    history, forecast = _split_days(weather)

    comparison = None
    favorites = _favorites()
    if len(favorites) >= 2:
        comparison = []
        for fav in favorites:
            fav_history, _ = _split_days(get_city_weather(fav.id, days_history=days))
            comparison.append({"name": fav.name, "stats": compute_summary_stats(fav_history)})

    pdf = build_weather_report(
        weather["city"],
        compute_summary_stats(history),
        forecast,
        days=days,
        comparison=comparison,
        is_offline=weather["is_offline"],
        last_fetched_at=weather["last_fetched_at"],
    )
    return Response(
        pdf,
        mimetype="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=raport_{city.id}.pdf"},
    )
