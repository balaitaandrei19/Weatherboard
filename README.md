# WeatherBoard

Aplicatie web Flask pentru vremea din orasele alese de utilizator: prognoza pe 7 zile, istoric
pe pana la 90 de zile, statistici, predictie locala, alerte personalizate, comparatie intre orase,
harta live a Romaniei si export PDF. Datele vin din [Open-Meteo](https://open-meteo.com/) (gratuit,
fara cheie API) si se salveaza in SQLite, ca aplicatia sa mearga si fara internet.

## Cuprins

- [Functionalitati](#functionalitati)
- [Tehnologii](#tehnologii)
- [Instalare si rulare](#instalare-si-rulare)
- [Configurare](#configurare)
- [Pagini si rute](#pagini-si-rute)
- [Cum functioneaza](#cum-functioneaza)
- [Structura proiectului](#structura-proiectului)
- [Baza de date](#baza-de-date)
- [Teste](#teste)
- [Previzualizare interfata](#previzualizare-interfata)
- [Limitari cunoscute](#limitari-cunoscute)

## Functionalitati

- **Cautare oras** dupa nume, prin API-ul de geocodare Open-Meteo; fara internet, cautarea se face
  in orasele deja salvate.
- **Dashboard oras**:
  - temperatura curenta si indicatori pentru prognoza (minima, maxima, precipitatii totale);
  - grafic cu temperaturile minime si maxime (linii) si precipitatiile (bare), cu zilele de
    prognoza evidentiate;
  - istoric pe 7, 14, 30 sau 90 de zile, cu tabel detaliat;
  - statistici: medie, minima si maxima absoluta, amplitudine termica, total precipitatii.
- **Predictie statistica** a temperaturii medii pe 3 zile, calculata local din istoric si afisata
  langa prognoza oficiala.
- **Conturi** (inregistrare, autentificare) pentru:
  - **orase favorite**, afisate ca scurtaturi pe dashboard;
  - **reguli de alerta** pe oras (ex. „temperatura minima < 0 °C”), evaluate pe prognoza; regulile
    se pot opri, porni sau sterge.
- **Comparatie** intre 2 si 4 orase salvate, pe un interval de date ales: temperatura medie
  (valori sau diferenta fata de primul oras), precipitatii si tabel cu extreme.
- **Raport PDF** cu rezumatul istoricului, prognoza si, pentru utilizatorii cu cel putin doua
  favorite, comparatia intre orasele favorite.
- **Harta live** cu 14 zone din Romania, colorate dupa temperatura, precipitatii sau vant,
  actualizata automat la 60 de secunde, cu clasament si evidentierea alertelor.
- **Mod offline**: daca Open-Meteo nu raspunde, se afiseaza ultimele date salvate, cu un mesaj si
  ora ultimei actualizari.

## Tehnologii

| Parte | Folosit |
|---|---|
| Backend | Python 3, Flask 3.1, Flask-SQLAlchemy 3.1, Flask-Login 0.6 |
| Baza de date | SQLite (implicit), orice baza suportata de SQLAlchemy prin `DATABASE_URL` |
| Date meteo | Open-Meteo: geocodare, prognoza, arhiva istorica (prin `requests`) |
| Interfata | Sabloane Jinja2, Bootstrap si Chart.js incluse local in `static/vendor/` |
| Harta | Leaflet 1.9 si dale OpenStreetMap (incarcate de pe internet) |
| PDF | fpdf2 |

## Instalare si rulare

Ai nevoie de Python 3.10 sau mai nou.

```powershell
git clone https://github.com/balaitaandrei19/Weatherboard.git
cd Weatherboard

python -m venv venv
.\venv\Scripts\Activate.ps1        # Windows (PowerShell)
# source venv/bin/activate         # Linux / macOS

pip install -r requirements.txt
python app.py
```

Deschide http://127.0.0.1:5000. La prima pornire se creeaza automat folderul `instance/` si baza
`instance/weatherboard.db` cu toate tabelele.

Daca PowerShell blocheaza `Activate.ps1`, ruleaza o singura data
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

**Primii pasi in aplicatie:**

1. Cauta un oras din bara de sus (ex. „Brasov”) si apasa „Vezi vremea”.
2. Creeaza un cont din „Autentificare” ca sa poti salva favorite si alerte.
3. Dupa ce ai deschis cel putin doua orase, incearca „Comparare”.
4. „Harta” arata zonele din Romania cu date live.

### Cu Docker

Ai nevoie de [Docker Desktop](https://www.docker.com/products/docker-desktop/) pornit.

```powershell
docker compose up --build -d
```

Aplicatia porneste la http://127.0.0.1:5000, servita de gunicorn. Baza de date sta in volumul
`weatherboard-data`, deci se pastreaza si dupa ce containerul este oprit sau refacut.

| Comanda | Ce face |
|---|---|
| `docker compose logs -f` | Arata jurnalul aplicatiei (iesi cu `Ctrl+C`) |
| `docker compose ps` | Arata daca ruleaza si starea verificarii `/health` |
| `docker compose down` | Opreste si sterge containerul (datele raman) |
| `docker compose down -v` | La fel, dar sterge si baza de date |
| `docker compose up --build -d` | Reconstruieste imaginea dupa ce ai modificat codul |

Pentru o cheie de sesiune proprie, creeaza langa `docker-compose.yml` un fisier `.env` (este in
`.gitignore`) cu linia `SECRET_KEY=o-cheie-lunga-si-aleatoare`.

## Configurare

Setarile sunt in `config.py`; cele marcate cu variabila de mediu pot fi schimbate fara sa editezi
codul.

| Setare | Implicit | Ce face |
|---|---|---|
| `SECRET_KEY` (env) | `dev-secret-weatherboard-2026` | Semneaza sesiunile. **Schimba-l in productie.** |
| `DATABASE_URL` (env) | `sqlite:///instance/weatherboard.db` | Adresa bazei de date |
| `CACHE_TTL_MINUTES` | 60 | Cat timp sunt considerate proaspete datele unui oras |
| `LIVE_TTL_MINUTES` | 5 | Cat timp se pastreaza in memorie datele pentru harta |
| `API_TIMEOUT_SECONDS` | 5 | Dupa cat timp renuntam la o cerere catre Open-Meteo |

Exemplu (PowerShell):

```powershell
$env:SECRET_KEY = "o-cheie-lunga-si-aleatoare"
python app.py
```

## Pagini si rute

### Pagini

| Ruta | Metoda | Descriere | Cont |
|---|---|---|---|
| `/` | GET | Pagina de start; cu `?city_id=<id>&days=7\|14\|30\|90` arata dashboardul orasului | nu |
| `/search?q=<nume>` | GET | Rezultatele cautarii | nu |
| `/city/select` | POST | Salveaza orasul ales din cautare si deschide dashboardul | nu |
| `/compare` | GET | Comparatie; parametri `city_ids` (2-4), `start_date`, `end_date` | nu |
| `/export/pdf?city_id=<id>&days=<n>` | GET | Descarca raportul PDF | nu |
| `/map` | GET | Harta zonelor | nu |
| `/register`, `/login` | GET, POST | Creare cont, autentificare | nu |
| `/logout` | GET | Iesire din cont | da |
| `/favorites/toggle` | POST | Adauga sau scoate orasul de la favorite | da |
| `/alerts/add` | POST | Adauga o regula (`metric`, `operator`, `threshold`) | da |
| `/alerts/<id>/toggle` | POST | Opreste sau porneste o regula proprie | da |
| `/alerts/<id>/delete` | POST | Sterge o regula proprie | da |

### API JSON

| Ruta | Raspuns |
|---|---|
| `GET /health` | `{"status": "ok", "app": "WeatherBoard"}` |
| `GET /api/map/zones` | Date curente pentru toate zonele (`?refresh=1` ocoleste cache-ul) |
| `GET /api/map/zones/<zone_id>` | Detaliile zonei si prognoza pe 7 zile |

Exemplu de raspuns pentru `/api/map/zones`:

```json
{
  "updated_at": "2026-12-15T18:00:00",
  "is_offline": false,
  "zones": [
    {"id": "buc", "name": "Bucuresti", "lat": 44.4268, "lon": 26.1025, "radius_km": 22,
     "temp": 0.5, "precip": 0.0, "wind": 6.5, "time": "2026-12-15T20:00", "alert": false}
  ]
}
```

## Cum functioneaza

### Date si cache

`services/weather_client.py` vorbeste cu Open-Meteo:

- **geocodare**: cauta orase dupa nume;
- **arhiva**: istoricul zilnic pana ieri (minima, maxima, medie, precipitatii);
- **prognoza**: urmatoarele 7 zile, plus vremea curenta.

`get_city_weather(city_id, days_history)` citeste mai intai din SQLite. Cere date noi de la
Open-Meteo doar daca:

- ultima actualizare a orasului e mai veche de `CACHE_TTL_MINUTES`, sau
- datele salvate nu acopera intervalul cerut (ex. ai vazut 30 de zile, acum ceri 90).

Zilele primite se salveaza cu „upsert” (o singura inregistrare pe oras si zi), iar prognoza
pentru o zi este inlocuita de valoarea reala cand ziua intra in arhiva.

### Offline

Daca o cerere catre Open-Meteo esueaza, aplicatia nu se opreste: afiseaza ultimele date salvate,
marcheaza pagina cu „Offline” si arata cand au fost actualizate datele ultima oara. Bootstrap si
Chart.js sunt servite local, deci dashboardul si graficele merg fara internet; harta are nevoie de
internet pentru Leaflet si dale.

### Statistici si alerte

`services/analytics.py`:

- `compute_summary_stats(records)`: medie, minima si maxima absoluta, amplitudine, total
  precipitatii; valorile lipsa sunt ignorate.
- `evaluate_alerts(rules, daily)`: pentru fiecare regula activa intoarce zilele din prognoza in
  care conditia e adevarata (`<`, `<=`, `>`, `>=` fata de prag). Metrici: `temp_min`, `temp_max`,
  `precip_sum`.
- `compare_cities(cities, metric)`: aliniaza seriile pe aceleasi zile si calculeaza diferenta
  fata de primul oras.

### Predictie

`services/prediction.py` estimeaza temperatura medie pentru urmatoarele 3 zile:

```
estimare(ziua k) = medie mobila ponderata (ultimele 7 zile, zilele recente conteaza mai mult)
                 + panta tendintei liniare (ultimele 14 zile) × k
```

E nevoie de cel putin 7 zile de istoric; altfel pagina spune ca nu sunt destule date. Estimarea
este doar orientativa si se afiseaza alaturi de prognoza Open-Meteo pentru comparatie.

### Harta

`data/zones.json` defineste zonele (id, nume, coordonate, raza). `services/live_cache.py` cere
vremea curenta pentru toate zonele intr-o singura cerere si o tine in memorie `LIVE_TTL_MINUTES`.
Browserul (`static/js/map.js`) reincarca datele la fiecare 60 de secunde.

## Structura proiectului

```
Weatherboard/
├── app.py                  # create_app(): configurare, baze de date, login, inregistrare rute
├── config.py               # setari (vezi Configurare)
├── models.py               # User, City, WeatherRecord, AlertRule, tabela favorite_cities
├── preview_ui.py           # previzualizare interfata cu date demo (port 5001)
├── requirements.txt
├── Dockerfile              # imaginea aplicatiei (Python 3.12 + gunicorn)
├── docker-compose.yml      # pornire cu o singura comanda, volum pentru baza de date
├── data/
│   └── zones.json          # zonele afisate pe harta
├── routes/
│   ├── auth.py             # /login, /register, /logout
│   ├── dashboard.py        # /, /search, /compare, /export/pdf, favorite, alerte
│   └── map.py              # /map si API-ul hartii
├── services/
│   ├── weather_client.py   # Open-Meteo + cache in SQLite + mod offline
│   ├── analytics.py        # statistici, alerte, comparatie
│   ├── prediction.py       # predictia temperaturii
│   ├── live_cache.py       # cache in memorie pentru harta
│   ├── zones.py            # citirea zones.json
│   └── pdf_exporter.py     # raportul PDF
├── templates/              # base, index, compare, auth, map, _macros
├── static/
│   ├── css/                # style.css (aplicatie), map.css (harta)
│   ├── js/                 # charts.js (Chart.js), map.js (Leaflet)
│   └── vendor/             # bootstrap.min.css, chart.umd.js
└── tests/
    ├── test_app.py         # rutele aplicatiei reale, Open-Meteo simulat
    ├── test_analytics.py   # statistici si alerte
    ├── test_map.py         # harta si cache-ul live
    └── test_ui.py          # sabloanele (prin preview_ui) si PDF-ul
```

## Baza de date

| Tabel | Ce contine |
|---|---|
| `users` | cont: nume, email, parola (hash), data crearii |
| `cities` | oras: nume, tara, coordonate, ora ultimei actualizari |
| `weather_records` | o zi pentru un oras: minima, maxima, medie, precipitatii, daca e prognoza; unic pe (oras, zi) |
| `alert_rules` | regula unui utilizator pentru un oras: metrica, operator, prag, activa sau nu |
| `favorite_cities` | legatura utilizator ↔ oras favorit |

Tabelele se creeaza automat la pornire (`db.create_all()`). Pentru a porni de la zero, opreste
aplicatia si sterge `instance/weatherboard.db`.

## Teste

```powershell
python -m unittest discover tests
```

Ruleaza testele din `test_app.py`, `test_map.py` si `test_ui.py`. Nu au nevoie de internet:
Open-Meteo este simulat, iar fiecare test din `test_app.py` foloseste o baza de date temporara.

`test_analytics.py` este scris pentru pytest:

```powershell
pip install pytest
python -m pytest -v
```

(`pytest` ruleaza toate testele, inclusiv cele de mai sus.)

## Previzualizare interfata

```powershell
python preview_ui.py
```

Porneste la http://127.0.0.1:5001 o varianta a interfetei cu date generate, fara baza de date si
fara internet. Este utila cand lucrezi la sabloane si CSS; orice cont si parola functioneaza, iar
`&offline=1` in adresa arata mesajul de mod offline. Aplicatia reala ramane `app.py`.

## Limitari cunoscute

- Formularele nu au protectie CSRF.
- Pe harta, regulile `temp_min` / `temp_max` sunt comparate cu temperatura curenta, nu cu
  prognoza zilei.
- Cache-ul hartii este in memoria procesului: se pierde la repornire si nu este impartit intre
  mai multe procese.
- Predictia este un model statistic simplu, nu o prognoza meteo.
- Serverul pornit cu `python app.py` este cel de dezvoltare Flask (`debug=True`), nu pentru
  productie.
