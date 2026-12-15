const map = L.map("map").setView([45.94, 24.97], 7);

L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 18,
  attribution: "&copy; OpenStreetMap",
}).addTo(map);

const zoneLayers = {};
let currentMetric = "temp";
let lastZones = [];

function getColorForMetric(zone, metric) {
  const val = zone[metric];
  if (val === null || val === undefined) {
    return "#6b7280";
  }

  if (metric === "temp") {
    if (val <= -5) return "#1d4ed8";
    if (val <= 2) return "#3b82f6";
    if (val <= 10) return "#10b981";
    if (val <= 20) return "#f59e0b";
    return "#dc2626";
  }

  if (metric === "precip") {
    if (val <= 0) return "#9ca3af";
    if (val <= 1) return "#60a5fa";
    if (val <= 5) return "#2563eb";
    return "#1e3a8a";
  }

  // wind km/h
  if (val < 10) return "#10b981";
  if (val < 25) return "#f59e0b";
  if (val < 40) return "#f97316";
  return "#dc2626";
}

function updateLegend() {
  const legend = document.getElementById("legend");
  if (!legend) return;

  const scales = {
    temp: [
      ["#1d4ed8", "≤ -5 °C"],
      ["#3b82f6", "-4 .. 2 °C"],
      ["#10b981", "3 .. 10 °C"],
      ["#f59e0b", "11 .. 20 °C"],
      ["#dc2626", "> 20 °C"],
    ],
    precip: [
      ["#9ca3af", "0 mm"],
      ["#60a5fa", "0.1 .. 1 mm"],
      ["#2563eb", "1 .. 5 mm"],
      ["#1e3a8a", "> 5 mm"],
    ],
    wind: [
      ["#10b981", "< 10 km/h"],
      ["#f59e0b", "10 .. 25 km/h"],
      ["#f97316", "25 .. 40 km/h"],
      ["#dc2626", "≥ 40 km/h"],
    ],
  };

  const rows = scales[currentMetric] || [];
  legend.innerHTML = rows
    .map(
      ([color, label]) =>
        `<div class="legend-row"><span class="legend-swatch" style="background:${color}"></span><span>${label}</span></div>`
    )
    .join("");
}

function formatValue(val, unit) {
  if (val === null || val === undefined) {
    return "-";
  }
  return `${val} ${unit}`;
}

function buildPopup(zone) {
  return `
    <strong>${zone.name}</strong><br>
    Temp: ${formatValue(zone.temp, "°C")}<br>
    Precipitatii: ${formatValue(zone.precip, "mm")}<br>
    Vant: ${formatValue(zone.wind, "km/h")}
  `;
}

async function showZoneDetails(zone) {
  const panel = document.getElementById("zone-details");
  if (!panel) return;

  panel.innerHTML = `
    <h3>${zone.name}</h3>
    <div class="stat-grid">
      <div class="stat-box">
        <div class="stat-label">Temp</div>
        <div class="stat-val">${formatValue(zone.temp, "°C")}</div>
      </div>
      <div class="stat-box">
        <div class="stat-label">Precip</div>
        <div class="stat-val">${formatValue(zone.precip, "mm")}</div>
      </div>
      <div class="stat-box">
        <div class="stat-label">Vant</div>
        <div class="stat-val">${formatValue(zone.wind, "km/h")}</div>
      </div>
    </div>
    <p class="muted">Se incarca prognoza...</p>
  `;

  try {
    const res = await fetch(`/api/map/zones/${zone.id}`, { cache: "no-store" });
    if (!res.ok) throw new Error("detail error");
    const data = await res.json();
    const rows = (data.forecast || [])
      .map(
        (d) => `
        <div class="forecast-row">
          <span>${d.record_date}</span>
          <span>${formatValue(d.temp_min, "°")} / ${formatValue(d.temp_max, "°C")}</span>
          <span>${formatValue(d.precip_sum, "mm")}</span>
        </div>`
      )
      .join("");

    panel.innerHTML = `
      <h3>${zone.name}</h3>
      <div class="stat-grid">
        <div class="stat-box">
          <div class="stat-label">Temp</div>
          <div class="stat-val">${formatValue(zone.temp, "°C")}</div>
        </div>
        <div class="stat-box">
          <div class="stat-label">Precip</div>
          <div class="stat-val">${formatValue(zone.precip, "mm")}</div>
        </div>
        <div class="stat-box">
          <div class="stat-label">Vant</div>
          <div class="stat-val">${formatValue(zone.wind, "km/h")}</div>
        </div>
      </div>
      <div class="forecast-list">${rows || '<p class="muted">Fara date de prognoza.</p>'}</div>
      <a class="btn-link" href="/?city_id=${data.city_id}">Deschide dashboard</a>
    `;
  } catch (err) {
    panel.querySelector(".muted").textContent = "Nu s-a putut incarca prognoza.";
  }
}

function renderRanking(zones) {
  const list = document.getElementById("zone-ranking");
  const select = document.getElementById("rank-sort");
  if (!list) return;

  if (!zones.length) {
    list.innerHTML = '<p class="muted">Fara date disponibile.</p>';
    return;
  }

  const mode = select ? select.value : "temp_desc";
  const sorted = [...zones].sort((a, b) => {
    if (mode === "temp_asc") return (a.temp ?? 999) - (b.temp ?? 999);
    if (mode === "precip_desc") return (b.precip ?? -1) - (a.precip ?? -1);
    return (b.temp ?? -999) - (a.temp ?? -999);
  });

  list.innerHTML = "";
  sorted.forEach((zone) => {
    const val =
      mode === "precip_desc"
        ? formatValue(zone.precip, "mm")
        : formatValue(zone.temp, "°C");

    const row = document.createElement("div");
    row.className = "rank-item";
    const alertTag = zone.alert ? '<span class="alert-badge">ALERTA</span>' : "";
    row.innerHTML = `<span>${zone.name}${alertTag}</span><strong>${val}</strong>`;
    row.addEventListener("click", () => {
      map.setView([zone.lat, zone.lon], 9);
      const circle = zoneLayers[zone.id];
      if (circle) circle.openPopup();
      showZoneDetails(zone);
    });
    list.appendChild(row);
  });
}

function renderZones(zones) {
  lastZones = zones;
  zones.forEach((zone) => {
    const existing = zoneLayers[zone.id];
    const radius = (zone.radius_km || 15) * 1000;
    const color = getColorForMetric(zone, currentMetric);

    const circleStyle = {
      color: zone.alert ? "#dc2626" : color,
      fillColor: color,
      fillOpacity: 0.35,
      weight: zone.alert ? 3 : 2,
      className: zone.alert ? "zone-alert-circle" : "",
    };

    if (existing) {
      existing.setStyle(circleStyle);
      const el = existing.getElement();
      if (el) el.classList.toggle("zone-alert-circle", Boolean(zone.alert));
      existing.setPopupContent(buildPopup(zone));
    } else {
      const circle = L.circle([zone.lat, zone.lon], {
        radius: radius,
        ...circleStyle,
      }).addTo(map);

      circle.bindPopup(buildPopup(zone));
      circle.on("click", () => {
        const latest = lastZones.find((z) => z.id === zone.id) || zone;
        showZoneDetails(latest);
      });
      zoneLayers[zone.id] = circle;
    }
  });
  renderRanking(zones);
}

const rankSelect = document.getElementById("rank-sort");
if (rankSelect) {
  rankSelect.addEventListener("change", () => renderRanking(lastZones));
}

document.querySelectorAll(".metric-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".metric-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    currentMetric = btn.dataset.metric;
    updateLegend();
    renderZones(lastZones);
  });
});

updateLegend();

const POLL_MS = 60000;

function setStatus(isOffline, updatedAt) {
  const chip = document.getElementById("status-chip");
  const ts = document.getElementById("updated-at");

  if (chip) {
    chip.className = "chip " + (isOffline ? "chip-offline" : "chip-online");
    chip.textContent = isOffline ? "Offline" : "Online";
  }

  if (ts) {
    if (updatedAt) {
      const timePart = updatedAt.split("T")[1] || updatedAt;
      ts.textContent = "actualizat la " + timePart.slice(0, 5);
    } else {
      ts.textContent = "";
    }
  }
}

async function loadZones(force) {
  const url = force ? "/api/map/zones?refresh=1" : "/api/map/zones";
  try {
    const res = await fetch(url, { cache: "no-store" });
    if (!res.ok) throw new Error("http error");
    const data = await res.json();
    renderZones(data.zones || []);
    setStatus(Boolean(data.is_offline), data.updated_at);
  } catch (err) {
    setStatus(true, null);
  }
}

const refreshBtn = document.getElementById("refresh-btn");
if (refreshBtn) {
  refreshBtn.addEventListener("click", () => loadZones(true));
}

loadZones(false);
setInterval(() => loadZones(false), POLL_MS);
