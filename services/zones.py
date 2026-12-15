import json
import os
from config import BASE_DIR

ZONES_FILE = os.path.join(BASE_DIR, "data", "zones.json")


def load_zones():
    with open(ZONES_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def get_zone_by_id(zone_id):
    for zone in load_zones():
        if zone["id"] == zone_id:
            return zone
    return None
