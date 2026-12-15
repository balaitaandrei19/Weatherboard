from datetime import datetime, timedelta, timezone
import requests
from config import Config
from services.zones import load_zones
from services.weather_client import fetch_current_multi

_cache = {
    "updated_at": None,
    "zones": [],
}


def _now_iso():
    return datetime.now(timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds")


def _is_fresh():
    if not _cache["updated_at"] or not _cache["zones"]:
        return False
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    last = datetime.fromisoformat(_cache["updated_at"])
    return (now - last) < timedelta(minutes=Config.LIVE_TTL_MINUTES)


def get_live_zones(force=False):
    if not force and _is_fresh():
        return {
            "updated_at": _cache["updated_at"],
            "is_offline": False,
            "zones": _cache["zones"],
        }

    zones = load_zones()
    try:
        current_list = fetch_current_multi(zones)
        merged = []
        for i, z in enumerate(zones):
            cur = current_list[i] if i < len(current_list) else {}
            merged.append({
                "id": z["id"],
                "name": z["name"],
                "lat": z["lat"],
                "lon": z["lon"],
                "radius_km": z.get("radius_km", 15),
                "temp": cur.get("temp"),
                "precip": cur.get("precip"),
                "wind": cur.get("wind"),
                "time": cur.get("time"),
                "alert": False,
            })

        _cache["updated_at"] = _now_iso()
        _cache["zones"] = merged
        return {
            "updated_at": _cache["updated_at"],
            "is_offline": False,
            "zones": merged,
        }
    except requests.RequestException:
        return {
            "updated_at": _cache["updated_at"],
            "is_offline": True,
            "zones": _cache["zones"],
        }


def clear_live_cache():
    _cache["updated_at"] = None
    _cache["zones"] = []
