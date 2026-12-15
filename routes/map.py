from flask import Blueprint, jsonify, render_template, request
from flask_login import current_user
from models import AlertRule, City
from services.live_cache import get_live_zones
from services.zones import get_zone_by_id
from services.weather_client import get_or_create_city, get_city_weather

map_bp = Blueprint("map", __name__)


def _check_rule(val, operator, threshold):
    if val is None:
        return False
    if operator == "<":
        return val < threshold
    if operator == "<=":
        return val <= threshold
    if operator == ">":
        return val > threshold
    if operator == ">=":
        return val >= threshold
    return False


def _apply_user_alerts(zones):
    if not current_user.is_authenticated:
        return zones

    rules = AlertRule.query.filter_by(user_id=current_user.id, is_active=True).all()
    if not rules:
        return zones

    metric_map = {
        "temp_min": "temp",
        "temp_max": "temp",
        "temp_mean": "temp",
        "temp": "temp",
        "precip_sum": "precip",
        "precip": "precip",
        "wind": "wind",
    }

    city_names = {c.id: c.name.lower() for c in City.query.all()}
    alert_zone_names = set()
    zone_lookup = {z["name"].lower(): z for z in zones}

    for rule in rules:
        cname = city_names.get(rule.city_id)
        if not cname or cname not in zone_lookup:
            continue
        field = metric_map.get(rule.metric)
        if not field:
            continue
        if _check_rule(zone_lookup[cname].get(field), rule.operator, rule.threshold):
            alert_zone_names.add(cname)

    result = []
    for z in zones:
        copy_z = dict(z)
        copy_z["alert"] = z["name"].lower() in alert_zone_names
        result.append(copy_z)
    return result


@map_bp.route("/map")
def map_page():
    return render_template("map.html")


@map_bp.route("/api/map/zones")
def api_map_zones():
    force = request.args.get("refresh") == "1"
    data = dict(get_live_zones(force=force))
    data["zones"] = _apply_user_alerts(data["zones"])
    return jsonify(data)


@map_bp.route("/api/map/zones/<zone_id>")
def api_map_zone_detail(zone_id):
    zone = get_zone_by_id(zone_id)
    if not zone:
        return jsonify({"error": "zone not found"}), 404

    city = get_or_create_city(zone["name"], "Romania", zone["lat"], zone["lon"])
    weather = get_city_weather(city.id, days_history=7)
    return jsonify({
        "zone": zone,
        "city_id": city.id,
        "forecast": weather["forecast"] if weather else [],
        "is_offline": weather["is_offline"] if weather else True,
    })
