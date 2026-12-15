const map = L.map("map").setView([45.94, 24.97], 7);

L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 18,
  attribution: "&copy; OpenStreetMap",
}).addTo(map);

const zoneLayers = {};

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

function renderZones(zones) {
  zones.forEach((zone) => {
    const existing = zoneLayers[zone.id];
    const radius = (zone.radius_km || 15) * 1000;

    if (existing) {
      existing.setPopupContent(buildPopup(zone));
    } else {
      const circle = L.circle([zone.lat, zone.lon], {
        radius: radius,
        color: "#2563eb",
        fillColor: "#3b82f6",
        fillOpacity: 0.35,
        weight: 2,
      }).addTo(map);

      circle.bindPopup(buildPopup(zone));
      zoneLayers[zone.id] = circle;
    }
  });
}

async function loadZones(force) {
  const url = force ? "/api/map/zones?refresh=1" : "/api/map/zones";
  const res = await fetch(url, { cache: "no-store" });
  const data = await res.json();
  renderZones(data.zones || []);
}

loadZones(false);
