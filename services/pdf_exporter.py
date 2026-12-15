"""Generarea raportului meteo in format PDF (fpdf2)."""

import unicodedata
from datetime import datetime

from fpdf import FPDF

STAT_ROWS = [
    ("Temperatura medie", "avg_temp", "°C"),
    ("Minima absoluta", "min_temp", "°C"),
    ("Maxima absoluta", "max_temp", "°C"),
    ("Amplitudine termica", "amplitude", "°C"),
    ("Total precipitatii", "total_precip", "mm"),
]


def _text(value):
    # fonturile standard din PDF nu au ă, ș, ț: "Timișoara" devine "Timisoara"
    decomposed = unicodedata.normalize("NFKD", str(value))
    plain = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return plain.encode("latin-1", "replace").decode("latin-1")


def _val(value, unit=""):
    if value is None:
        return "-"
    return f"{value} {unit}".strip()


def _day(iso):
    return datetime.strptime(str(iso)[:10], "%Y-%m-%d").strftime("%d.%m.%Y")


class _Report(FPDF):
    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", size=8)
        self.set_text_color(91, 100, 114)
        self.cell(0, 8, f"WeatherBoard, date Open-Meteo. Pagina {self.page_no()}", align="C")


def _heading(pdf, text):
    pdf.ln(6)
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 9, _text(text), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=10)


def _table(pdf, header, rows):
    pdf.set_draw_color(209, 213, 219)
    align = ("LEFT",) + ("RIGHT",) * (len(header) - 1)
    with pdf.table(text_align=align, borders_layout="HORIZONTAL_LINES", line_height=7) as table:
        for cells in [header] + rows:
            row = table.row()
            for cell in cells:
                row.cell(_text(cell))


def build_weather_report(city, stats, forecast, days=30, comparison=None,
                         is_offline=False, last_fetched_at=None):
    """Intoarce continutul PDF ca bytes.

    city, forecast: exact ca in rezultatul get_city_weather()
    stats: rezultatul compute_summary_stats() sau None
    comparison: optional, lista de {"name": ..., "stats": ...}
    """
    pdf = _Report()
    pdf.set_auto_page_break(True, margin=20)
    pdf.add_page()

    title = city["name"]
    if city.get("country"):
        title += f", {city['country']}"
    pdf.set_title(_text(f"Raport meteo {title}"))
    pdf.set_font("Helvetica", "B", 20)
    pdf.multi_cell(0, 10, _text(f"Raport meteo: {title}"), new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", size=10)
    pdf.cell(0, 6, f"Generat la {datetime.now().strftime('%d.%m.%Y %H:%M')}", new_x="LMARGIN", new_y="NEXT")
    if is_offline:
        note = "Raport generat offline, din ultimele date salvate"
        if last_fetched_at:
            note += f" ({_day(last_fetched_at)})"
        pdf.cell(0, 6, note + ".", new_x="LMARGIN", new_y="NEXT")

    _heading(pdf, f"Rezumat pentru ultimele {days} zile")
    if stats:
        _table(pdf, ["Indicator", "Valoare"],
               [[label, _val(stats.get(key), unit)] for label, key, unit in STAT_ROWS])
    else:
        pdf.cell(0, 7, "Nu exista istoric salvat.", new_x="LMARGIN", new_y="NEXT")

    _heading(pdf, "Prognoza")
    if forecast:
        _table(pdf, ["Data", "Minima", "Maxima", "Precipitatii"], [
            [_day(d["record_date"]), _val(d["temp_min"], "°C"),
             _val(d["temp_max"], "°C"), _val(d["precip_sum"], "mm")]
            for d in forecast
        ])
    else:
        pdf.cell(0, 7, "Nu exista prognoza salvata.", new_x="LMARGIN", new_y="NEXT")

    if comparison:
        _heading(pdf, "Comparatie intre orase")
        rows = []
        for item in comparison:
            s = item["stats"] or {}
            rows.append([item["name"]] + [_val(s.get(key), unit) for _, key, unit in STAT_ROWS])
        _table(pdf, ["Oras", "Medie", "Minima", "Maxima", "Amplitudine", "Precipitatii"], rows)

    return bytes(pdf.output())
