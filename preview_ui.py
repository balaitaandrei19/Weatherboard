"""Previzualizarea interfetei cu DATE DEMO, fara baza de date si fara internet.

    python preview_ui.py      ->  http://127.0.0.1:5001

Serveste doar la dezvoltarea sabloanelor; aplicatia reala ramane app.py.
Rutele de aici arata si ce variabile primeste fiecare sablon, asa ca pot fi
luate drept model pentru routes/dashboard.py si routes/auth.py:

  /            index.html    city, history, forecast, is_offline, last_fetched_at
                             (din get_city_weather), stats, days, current_temp,
                             prediction, alert_rules, triggered_alerts,
                             favorites, is_favorite
  /search      index.html    query, search_results (din search_city)
  /compare     compare.html  cities, selected_ids, start_date, end_date,
                             temp, precip (din compare_cities), summary
  /login, /register          auth.html cu mode="login" / "register"
  /export/pdf                build_weather_report()

Formulare POST: /city/select, /favorites/toggle, /alerts/add,
/alerts/<id>/toggle, /alerts/<id>/delete
"""

import math
import operator
from datetime import date, datetime, timedelta, timezone

from flask import Flask, Response, flash, redirect, render_template, request
from flask_login import LoginManager, UserMixin, login_user, logout_user

from services.pdf_exporter import build_weather_report

app = Flask(__name__)
app.jinja_env.globals["csrf_token"] = lambda: ""
app.secret_key = "doar-pentru-preview"
login_manager = LoginManager(app)


class DemoUser(UserMixin):
    id = "1"
    username = "demo"


@login_manager.user_loader
def load_user(user_id):
    return DemoUser()


CITIES = [
    {"id": 1, "name": "Bucuresti", "country": "Romania", "latitude": 44.4268, "longitude": 26.1025, "base": 3.0},
    {"id": 2, "name": "Cluj-Napoca", "country": "Romania", "latitude": 46.7712, "longitude": 23.6236, "base": -0.5},
    {"id": 3, "name": "Iasi", "country": "Romania", "latitude": 47.1585, "longitude": 27.6014, "base": 0.8},
    {"id": 4, "name": "Constanta", "country": "Romania", "latitude": 44.1598, "longitude": 28.6348, "base": 6.0},
]
OPERATORS = {"<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge}
rules = [{"id": 1, "city_id": 1, "metric": "temp_min", "operator": "<", "threshold": 0.0, "is_active": True}]


# --- date demo, in acelasi format ca serviciile reale ---

def demo_day(city, day):
    n = day.toordinal()
    mean = city["base"] + 4 * math.sin(n / 5 + city["id"] / 3) + 2 * math.sin(n * 1.7 + city["id"])
    rain = max(0.0, 9 * math.sin(n * 0.9 + city["id"]) - 4)
    return {
        "record_date": day.isoformat(),
        "temp_max": round(mean + 3.6, 1),
        "temp_min": round(mean - 3.4, 1),
        "temp_mean": round(mean, 1),
        "precip_sum": round(rain, 1),
        "is_forecast": day >= date.today(),
    }


def demo_weather(city, days):
    today = date.today()
    return {
        "city": city,
        "history": [demo_day(city, today - timedelta(days=i)) for i in range(days, 0, -1)],
        "forecast": [demo_day(city, today + timedelta(days=i)) for i in range(7)],
        "is_offline": request.args.get("offline") == "1",
        "last_fetched_at": datetime.now(timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds"),
    }


def demo_stats(records):
    if not records:
        return None
    low = min(r["temp_min"] for r in records)
    high = max(r["temp_max"] for r in records)
    return {
        "avg_temp": round(sum(r["temp_mean"] for r in records) / len(records), 2),
        "min_temp": low,
        "max_temp": high,
        "amplitude": round(high - low, 2),
        "total_precip": round(sum(r["precip_sum"] for r in records), 2),
    }


def demo_compare(series, metric):
    ref = [r[metric] for r in series[0][1]]
    return {
        "metric": metric,
        "dates": [r["record_date"] for r in series[0][1]],
        "cities": [{
            "id": city["id"],
            "name": city["name"],
            "values": [r[metric] for r in records],
            "differences": [round(r[metric] - x, 2) for r, x in zip(records, ref)],
        } for city, records in series],
    }


def find_city(city_id):
    return next((c for c in CITIES if c["id"] == city_id), None)


def back(city_id):
    return redirect(f"/?city_id={city_id}")


# --- pagini ---

@app.route("/")
def index():
    city = find_city(request.args.get("city_id", type=int))
    if not city:
        return render_template("index.html", favorites=CITIES[:3])

    days = request.args.get("days", 30, type=int)
    weather = demo_weather(city, days)
    city_rules = [r for r in rules if r["city_id"] == city["id"]]
    triggered = [
        {"rule_id": r["id"], "date": d["record_date"], "metric": r["metric"],
         "value": d[r["metric"]], "threshold": r["threshold"]}
        for r in city_rules if r["is_active"]
        for d in weather["forecast"] if OPERATORS[r["operator"]](d[r["metric"]], r["threshold"])
    ]
    return render_template(
        "index.html",
        **weather,
        days=days,
        stats=demo_stats(weather["history"]),
        current_temp=None if weather["is_offline"] else weather["forecast"][0]["temp_mean"],
        prediction=[{"record_date": d["record_date"], "temp_mean": round(d["temp_mean"] + 0.7, 1)}
                    for d in weather["forecast"][:3]],
        alert_rules=city_rules,
        triggered_alerts=triggered,
        favorites=CITIES[:3],
        is_favorite=city["id"] <= 3,
    )


@app.route("/search")
def search():
    query = request.args.get("q", "").strip()
    found = [c for c in CITIES if query.lower() in c["name"].lower()]
    return render_template("index.html", query=query, search_results=found)


@app.route("/compare")
def compare():
    ids = [int(i) for i in request.args.getlist("city_ids") if i.isdigit()]
    ids = list(dict.fromkeys(ids))[:4]
    chosen = [c for c in map(find_city, ids) if c]
    start = request.args.get("start_date") or (date.today() - timedelta(days=30)).isoformat()
    end = request.args.get("end_date") or (date.today() - timedelta(days=1)).isoformat()
    context = {"cities": CITIES, "selected_ids": ids, "start_date": start, "end_date": end}

    if len(chosen) >= 2:
        series = [(c, [r for r in demo_weather(c, 90)["history"] if start <= r["record_date"] <= end])
                  for c in chosen]
        context["temp"] = demo_compare(series, "temp_mean")
        context["precip"] = demo_compare(series, "precip_sum")
        context["summary"] = [{"name": c["name"], "stats": demo_stats(r)} for c, r in series]
    elif ids:
        flash("Alege cel putin doua orase diferite.", "warning")
    return render_template("compare.html", **context)


@app.route("/export/pdf")
def export_pdf():
    city = find_city(request.args.get("city_id", type=int)) or CITIES[0]
    days = request.args.get("days", 30, type=int)
    weather = demo_weather(city, days)
    pdf = build_weather_report(
        city, demo_stats(weather["history"]), weather["forecast"], days=days,
        comparison=[{"name": c["name"], "stats": demo_stats(demo_weather(c, days)["history"])} for c in CITIES],
    )
    return Response(pdf, mimetype="application/pdf",
                    headers={"Content-Disposition": f"attachment; filename=raport_{city['id']}.pdf"})


@app.route("/login", methods=["GET", "POST"])
@app.route("/register", methods=["GET", "POST"])
def auth():
    if request.method == "POST":
        login_user(DemoUser())
        return back(1)
    return render_template("auth.html", mode=request.path.strip("/"))


@app.route("/logout")
def logout():
    logout_user()
    return redirect("/")


# --- formulare ---

@app.route("/city/select", methods=["POST"])
def select_city():
    return back(next((c["id"] for c in CITIES if c["name"] == request.form["name"]), 1))


@app.route("/favorites/toggle", methods=["POST"])
def toggle_favorite():
    flash("In preview, favoritele nu se salveaza.", "info")
    return back(request.form["city_id"])


@app.route("/alerts/add", methods=["POST"])
def add_alert():
    rules.append({
        "id": max((r["id"] for r in rules), default=0) + 1,
        "city_id": int(request.form["city_id"]),
        "metric": request.form["metric"],
        "operator": request.form["operator"],
        "threshold": float(request.form["threshold"]),
        "is_active": True,
    })
    return back(request.form["city_id"])


@app.route("/alerts/<int:rule_id>/<action>", methods=["POST"])
def change_alert(rule_id, action):
    rule = next((r for r in rules if r["id"] == rule_id), None)
    if not rule:
        return back(1)
    if action == "delete":
        rules.remove(rule)
    else:
        rule["is_active"] = not rule["is_active"]
    return back(rule["city_id"])


if __name__ == "__main__":
    app.run(debug=True, port=5001)
