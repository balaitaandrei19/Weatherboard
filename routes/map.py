from flask import Blueprint, jsonify, render_template, request
from services.live_cache import get_live_zones

map_bp = Blueprint("map", __name__)


@map_bp.route("/map")
def map_page():
    return render_template("map.html")


@map_bp.route("/api/map/zones")
def api_map_zones():
    force = request.args.get("refresh") == "1"
    data = get_live_zones(force=force)
    return jsonify(data)
