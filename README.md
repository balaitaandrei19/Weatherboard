# WeatherBoard

Aplicatie Flask pentru prognoza meteo, istoric si vizualizare pe zone.

## Harta zone (live)

Pagina `/map` afiseaza zonele din `data/zones.json` pe o harta Leaflet cu date curente din Open-Meteo.

- Endpoint date live: `GET /api/map/zones` (parametrul `?refresh=1` forteaza actualizarea cache-ului)
- Detalii si prognoza pe zona: `GET /api/map/zones/<zone_id>`
- Cache scurt pe server: `LIVE_TTL_MINUTES` din `config.py` (implicit 5 minute)
- Actualizare automata in browser prin polling la 60 de secunde
- Selector pentru temperatura, precipitatii si vant, clasament lateral si evidentiere alerte active
