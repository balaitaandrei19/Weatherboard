// Graficele Chart.js pentru index.html si compare.html.
// Datele vin din pagina, din <script type="application/json"> completat cu | tojson.

const LUNI = ["ian", "feb", "mar", "apr", "mai", "iun", "iul", "aug", "sep", "oct", "nov", "dec"];
const COLORS = { max: "#dc2626", min: "#2563eb", precip: "#0d9488" };
// ordinea e fixa: primul oras (referinta) e mereu albastru
const CITY_COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600"];
const GRID = "#e7e7e7";
const INK = "#5b6472";

Chart.defaults.font.family = "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif";
Chart.defaults.color = INK;
Chart.defaults.maintainAspectRatio = false;
Chart.defaults.interaction = { mode: "index", intersect: false };
Chart.defaults.plugins.legend.position = "bottom";
Chart.defaults.plugins.legend.labels.usePointStyle = true;

// "2026-12-15" -> "15 dec"
function formatDay(iso) {
  const [, month, day] = iso.split("-");
  return `${Number(day)} ${LUNI[Number(month) - 1]}`;
}

function readData(id) {
  const el = document.getElementById(id);
  return el ? JSON.parse(el.textContent) : null;
}

function tooltipLabel(unit, signed) {
  return (ctx) => {
    const v = ctx.parsed.y;
    if (v === null) return `${ctx.dataset.label}: -`;
    const sign = signed && v > 0 ? "+" : "";
    return `${ctx.dataset.label}: ${sign}${v} ${unit || ctx.dataset.unit}`;
  };
}

// linie verticala la ziua de sub cursor
const crosshair = {
  id: "crosshair",
  afterDatasetsDraw(chart) {
    const active = chart.tooltip && chart.tooltip.getActiveElements();
    if (!active || !active.length) return;
    const { ctx, chartArea } = chart;
    const x = active[0].element.x;
    ctx.save();
    ctx.strokeStyle = "#9ca3af";
    ctx.beginPath();
    ctx.moveTo(x, chartArea.top);
    ctx.lineTo(x, chartArea.bottom);
    ctx.stroke();
    ctx.restore();
  },
};

// fundal gri si eticheta pentru zilele de prognoza
const forecastZone = {
  id: "forecastZone",
  beforeDatasetsDraw(chart, args, opts) {
    const first = opts.firstIndex;
    if (first === undefined || first < 0) return;
    const { ctx, chartArea, scales } = chart;
    let x = chartArea.left;
    if (first > 0) {
      x = (scales.x.getPixelForValue(first - 1) + scales.x.getPixelForValue(first)) / 2;
    }
    ctx.save();
    ctx.fillStyle = "rgba(17, 24, 39, 0.045)";
    ctx.fillRect(x, chartArea.top, chartArea.right - x, chartArea.bottom - chartArea.top);
    ctx.fillStyle = INK;
    ctx.font = `12px ${Chart.defaults.font.family}`;
    ctx.textBaseline = "top";
    const label = "Prognoza";
    // pe ecrane inguste zona e mai mica decat textul
    const labelX = Math.min(x + 6, chartArea.right - ctx.measureText(label).width - 2);
    ctx.fillText(label, labelX, chartArea.top + 5);
    ctx.restore();
  },
};

function lineDataset(label, data, color, extra) {
  return {
    type: "line",
    label,
    data,
    borderColor: color,
    backgroundColor: color,
    borderWidth: 2,
    pointRadius: 0,
    pointHoverRadius: 5,
    pointStyle: "line",
    // curba trece prin valori fara sa urce peste ele
    cubicInterpolationMode: "monotone",
    ...extra,
  };
}

function barDataset(label, data, color, extra) {
  return {
    type: "bar",
    label,
    data,
    backgroundColor: color,
    borderRadius: 3,
    maxBarThickness: 24,
    pointStyle: "rect",
    ...extra,
  };
}

const dayAxis = {
  grid: { display: false },
  ticks: { maxRotation: 0, autoSkipPadding: 16 },
};

// Dashboard: linii pentru temperaturi sus, bare pentru precipitatii jos.
// Cele doua axe sunt asezate una sub alta (stack), ca °C si mm sa nu se suprapuna.
function drawCityChart(days) {
  const firstForecast = days.findIndex((d) => d.is_forecast);
  const dashed = {
    yAxisID: "temp",
    unit: "°C",
    segment: {
      borderDash: (ctx) =>
        firstForecast >= 0 && ctx.p1DataIndex >= firstForecast ? [6, 4] : undefined,
    },
  };

  return new Chart(document.getElementById("city-chart"), {
    data: {
      labels: days.map((d) => formatDay(d.record_date)),
      datasets: [
        lineDataset("Maxima", days.map((d) => d.temp_max), COLORS.max, dashed),
        lineDataset("Minima", days.map((d) => d.temp_min), COLORS.min, dashed),
        barDataset("Precipitatii", days.map((d) => d.precip_sum), COLORS.precip, {
          yAxisID: "precip",
          unit: "mm",
        }),
      ],
    },
    options: {
      scales: {
        x: dayAxis,
        precip: {
          stack: "y",
          stackWeight: 1,
          beginAtZero: true,
          suggestedMax: 5,
          title: { display: true, text: "mm" },
          grid: { color: GRID },
          ticks: { maxTicksLimit: 4 },
        },
        temp: {
          stack: "y",
          stackWeight: 3,
          offset: true,
          title: { display: true, text: "°C" },
          grid: { color: GRID },
        },
      },
      plugins: {
        forecastZone: { firstIndex: firstForecast },
        tooltip: { callbacks: { label: tooltipLabel() } },
      },
    },
    plugins: [forecastZone, crosshair],
  });
}

// Comparare: cate o serie pentru fiecare oras, din rezultatul compare_cities()
function drawCompareChart(canvasId, comparison, makeDataset, unit) {
  return new Chart(document.getElementById(canvasId), {
    data: {
      labels: comparison.dates.map(formatDay),
      datasets: comparison.cities.map((c, i) => makeDataset(c.name, c.values, CITY_COLORS[i])),
    },
    options: {
      scales: {
        x: dayAxis,
        y: { title: { display: true, text: unit }, grid: { color: GRID }, ticks: { maxTicksLimit: 7 } },
      },
      plugins: { tooltip: { callbacks: { label: tooltipLabel(unit) } } },
    },
    plugins: [crosshair],
  });
}

// butoanele "Valori" / "Diferenta fata de ..."
function setupToggle(chart, comparison) {
  const buttons = document.querySelectorAll(".toggle button");
  buttons.forEach((btn) => {
    btn.addEventListener("click", () => {
      const mode = btn.dataset.mode;
      buttons.forEach((b) => {
        b.classList.toggle("active", b === btn);
        b.setAttribute("aria-pressed", String(b === btn));
      });
      chart.data.datasets.forEach((ds, i) => {
        ds.data = comparison.cities[i][mode];
      });
      chart.options.plugins.tooltip.callbacks.label = tooltipLabel("°C", mode === "differences");
      chart.update();
    });
  });
}

const cityDays = readData("city-data");
if (cityDays) drawCityChart(cityDays);

const compareData = readData("compare-data");
if (compareData) {
  const tempChart = drawCompareChart("compare-temp", compareData.temp, lineDataset, "°C");
  drawCompareChart("compare-precip", compareData.precip, barDataset, "mm");
  setupToggle(tempChart, compareData.temp);
}
