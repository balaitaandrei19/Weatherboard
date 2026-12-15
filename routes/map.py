from flask import Blueprint, jsonify, render_template, request
from services.live_cache import get_live_zones
from services.zones import get_zone_by_id
from services.weather_client import get_or_create_city, get_city_weather

map_bp = Blueprint("map", __name__)


@map_bp.route("/map")
def map_page():
    return render_template("map.html")


@map_bp.route("/api/map/zones")
def api_map_zones():
    force = request.args.get("refresh") == "1"
    data = get_live_zones(force=force)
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
