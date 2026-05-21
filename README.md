# Real-Time Energy Market Monitoring System (ENTSO-E)

A locally-runnable, event-driven Lakehouse pipeline + React dashboard for
monitoring **live ENTSO-E day-ahead electricity prices** across seven
European bidding zones, with on-line anomaly detection and a generation-mix
view backed by the ENTSO-E Transparency Platform.

## Covered bidding zones

| Code    | Market               | ENTSO-E EIC          |
|---------|----------------------|----------------------|
| `PT`    | Portugal             | `10YPT-REN------W`   |
| `ES`    | Spain                | `10YES-REE------0`   |
| `FR`    | France               | `10YFR-RTE------C`   |
| `DE_LU` | Germany–Luxembourg   | `10Y1001A1001A82H`   |
| `IT_N`  | Italy (North)        | `10Y1001A1001A73I`   |
| `NL`    | Netherlands          | `10YNL----------L`   |
| `BE`    | Belgium              | `10YBE----------2`   |

The list lives in [`src/zones.py`](src/zones.py) (Python) and
[`web/src/lib/zones.ts`](web/src/lib/zones.ts) (TypeScript) — adding a
zone is a 2-line change in each.

## Stack

| Layer | Technology |
|-------|------------|
| Event bus | Apache Kafka 3.7 (KRaft — no Zookeeper) |
| Stream processing | Apache Spark 3.5 Structured Streaming |
| Storage format | Delta Lake 3.2 |
| Backend API | FastAPI + Uvicorn (HTTP + WebSocket) |
| Frontend | Vite + React 18 + TypeScript + Tailwind + Recharts |
| Map | react-simple-maps (world-atlas TopoJSON) |
| Legacy dashboard | Streamlit + Altair (kept for reference) |
| Producer | ENTSO-E REST API (A44 + A75), with Pydantic-validated JSON to Kafka |
| Orchestration | Docker Compose (9 services) |

## Architecture

```
                       ┌──────────────────────────────────────┐
                       │  ENTSO-E Transparency Platform API   │
                       └─────────┬────────────────────┬───────┘
                  A44 day-ahead  │                    │  A75 generation per type
                                 ▼                    │
                       [Producer (src/simulator)]     │
                                 │                    │
              energy.prices.{PT, ES, FR, DE_LU,       │
                            IT_N, NL, BE}             │
                                 │                    │
                          [Apache Kafka]              │
                                 │                    │
                    ┌────────────┴────────────┐       │
                    ▼                         ▼       │
            [Bronze job]              (any consumer)  │
                /data/bronze/prices    (Kafka UI etc) │
                    │                                 │
                    ▼                                 │
            [Silver job]                              │
                /data/silver/prices                   │
                    │                                 │
                    ▼                                 │
            [Gold job — z-score + PT/ES spread]       │
                /data/gold/price_analytics            │
                    │                                 │
       ┌────────────┴─────────────┐                   │
       ▼                          ▼                   │
[FastAPI /api/prices]      [Streamlit dashboard]      │
       │                                              │
       ├── WebSocket /ws/prices ─► React dashboard ◄──┘
       └── HTTP /api/{prices,generation,zones,...}
```

Spark Bronze subscribes via `subscribePattern = energy\.prices\..*`, so
new zones are picked up automatically once their topic is created and the
producer starts publishing to it.

## Quickstart

You need a free ENTSO-E Transparency Platform security token
(<https://transparency.entsoe.eu>). Put it in `.env` at the repo root:

```bash
echo 'ENTSOE_SECURITY_TOKEN=<your-token>' > .env
```

Then:

```bash
make up                  # build images + start all 9 services
make logs-simulator      # confirm "entsoe_batch_published events=N zones=7"
```

Open the dashboards:

| URL | What |
|---|---|
| **http://localhost:5173** | **React dashboard (the new one)** |
| http://localhost:8000/docs | FastAPI auto-generated API docs |
| http://localhost:8000/api/health | Backend health |
| http://localhost:8501 | Streamlit dashboard (legacy reference) |
| http://localhost:8080 | Kafka UI (topic browser + lag) |
| http://localhost:4040–4042 | Spark UIs (Bronze / Silver / Gold) |

To tear down: `make down` (preserves Delta tables on host) or
`make down -v && rm -rf data checkpoints` for a full reset.

### Deploying to the public internet

There's a full step-by-step guide for putting this on a Hetzner VM
behind HTTPS in [`deploy/README.md`](deploy/README.md). Short version:

```bash
# On a fresh Ubuntu 22.04+ VM:
curl -fsSL https://raw.githubusercontent.com/<you>/<repo>/main/deploy/setup-vm.sh | sudo bash

# Then, as the 'energy' user:
git clone <repo> ~/app && cd ~/app
cp .env.example .env && nano .env   # fill in PUBLIC_HOSTNAME + ADMIN_PASSWORD_HASH
make deploy-up
make health
```

The production overlay
([`docker/docker-compose.prod.yml`](docker/docker-compose.prod.yml)) adds
Caddy in front for auto-TLS, removes host-port exposure for everything
except 80/443, locks admin UIs behind basic auth or SSH tunnel, and
does **not** deploy the legacy Streamlit dashboard.

## The React dashboard

```
http://localhost:5173

Overview
├── KPI strip — alerts · PT/ES spread · renewable share · CO₂ intensity
├── Zone strip — 7 compact cards, one per market, with current price
├── Europe map — 7 countries highlighted (IT-N shows all of Italy)
├── Recent prices — multi-line, live over WebSocket
├── Generation-mix donuts — one per zone
├── Renewable share — multi-zone area chart over the last 24 h
└── Recent anomaly alerts table

Prices
├── ZoneFilter pills — multi-select any subset of the 7 zones
├── KPIs — cheapest / priciest by mean, PT/ES spread, alert count
├── Hourly price line (one line per selected zone)
├── Hour-of-day profile + price-band histogram, side-by-side
├── Day × hour heatmaps — one per zone
├── PT − ES spread bars with ±€15 threshold lines
└── Filterable alerts table (zone × alert type)

Generation Mix
├── Europe-wide KPIs — total MW, weighted renewable %, weighted CO₂
├── Per-zone snapshot grid — 7 compact cards (MW / renew% / CO₂)
├── 7 donuts (current generation mix by category)
├── Multi-zone renewable share over time
├── Multi-zone CO₂ intensity over time
└── Zone deep-dive — pick one zone → stacked area + sources bar chart
```

Live updates flow over a **WebSocket** at `/ws/prices` that streams new
Gold rows as they're written. A 30-second HTTP polling fallback kicks in
if the socket drops. The "Live" pill in the sidebar reflects the
connection state.

## Anomaly Detection (Gold job)

| Alert | Logic |
|-------|-------|
| `PRICE_SPIKE`    | Per-zone rolling 24h z-score: `abs(zscore) > 2.0` |
| `SPREAD_ALERT`   | Cross-zone PT vs ES spread: `|PT − ES| > €15/MWh` (graceful NULL for other zones) |
| `PRICE_SPIKE,SPREAD_ALERT` | Both conditions true simultaneously |

The Z-score check runs per zone, so all 7 markets get spike detection;
the spread alert is currently the Iberian PT↔ES pair only.

## Project layout

```
real_time_energy_monitoring/
├── docker/
│   ├── docker-compose.yml             # 9 services
│   ├── api/Dockerfile                 # FastAPI + Uvicorn
│   ├── web/{Dockerfile,nginx.conf}    # Vite build → nginx with API + WS proxy
│   ├── dashboard/Dockerfile           # Streamlit (legacy)
│   ├── spark/{Dockerfile,spark-defaults.conf}
│   └── kafka/kafka.env
├── src/
│   ├── zones.py                       # ⭐ Central zone registry (Python)
│   ├── simulator/
│   │   ├── models.py                  # Pydantic PriceEvent
│   │   ├── producer.py                # ENTSOEApiProducer + SimulatorProducer
│   │   └── main.py                    # Entrypoint (PRODUCER_MODE switch)
│   ├── spark/
│   │   ├── bronze_job.py              # Kafka subscribePattern → Bronze Delta
│   │   ├── silver_job.py              # Bronze → Silver (MERGE dedup)
│   │   ├── gold_job.py                # Silver → Gold (z-score + PT/ES spread)
│   │   ├── schemas.py
│   │   ├── session.py
│   │   └── catalog_setup.py
│   ├── api/                           # FastAPI backend
│   │   ├── main.py                    # app + WebSocket endpoint + /api/zones
│   │   ├── config.py
│   │   ├── schemas.py                 # Pydantic response models
│   │   ├── ws.py                      # WS hub + background pusher
│   │   ├── routers/{prices,generation}.py
│   │   └── services/{gold,entsoe}.py
│   └── dashboard/                     # Streamlit (legacy)
│       ├── app.py
│       ├── pages/{1_⚡_Prices,2_🔋_Generation_Mix}.py
│       └── ...
├── web/                               # Vite + React + TypeScript
│   ├── src/
│   │   ├── lib/                       # zones, types, api, ws, format helpers
│   │   ├── components/                # AppShell, EuropeMap, ZoneStrip, charts/
│   │   └── routes/                    # Overview, Prices, GenerationMix
│   ├── package.json
│   ├── vite.config.ts
│   ├── tailwind.config.ts
│   └── tsconfig.json
├── tests/
│   ├── test_models.py
│   ├── test_silver_transforms.py
│   └── test_gold_analytics.py
├── Makefile
└── pyproject.toml
```

## Make targets

```bash
make up                  # build all 9 services + start in background
make down                # stop + remove containers (Delta tables persist on host)
make restart             # restart all services

make logs-simulator      # tail producer
make logs-bronze         # tail Bronze Spark job
make logs-silver
make logs-gold

make query-bronze        # row count per zone in Bronze Delta
make query-silver        # avg price per zone in Silver
make query-gold          # last 20 Gold rows incl. z-scores
make query-alerts        # all rows where alert_type != 'NONE'

make kafka-topics        # list Kafka topics
make kafka-lag           # consumer group lag

make test                # pytest
make lint                # ruff
make clean               # wipe data/, checkpoints/, caches
```

## Configuration

All via `.env` at the repo root (gitignored). The Makefile loads it with
`docker compose --env-file .env`.

| Variable | Default | Used by | Description |
|----------|---------|---------|-------------|
| `ENTSOE_SECURITY_TOKEN` | _(required)_ | producer, api, dashboard | ENTSO-E API token |
| `PRODUCER_MODE` | `entsoe` | producer | `entsoe` (real API) or `simulator` (synthetic) |
| `SIMULATION_INTERVAL_SECONDS` | `10` | producer | Loop sleep between API checks |
| `SPIKE_PROBABILITY` | `0.05` | simulator only | Probability of injecting a synthetic spike |
| `PRICE_SPIKE_ZSCORE_THRESHOLD` | `2.0` | gold-job | z-score threshold for spike alerts |
| `SPREAD_ALERT_THRESHOLD_EUR` | `15.0` | gold-job | PT-ES spread alert threshold |
| `WS_POLL_SECONDS` | `5` | api | How often the WS pusher checks Gold for new rows |
| `CORS_ORIGINS` | `*` | api | CORS allow-list |

## Live API surface

| Method | Path | Returns |
|--------|------|---------|
| GET    | `/api/health` | Server time, Gold path, token-configured flag |
| GET    | `/api/zones`  | The registered bidding zones (code, EIC, color, country ID) |
| GET    | `/api/prices?zone=…&limit=…` | Gold price points, latest-per-zone snapshot, alert summary |
| GET    | `/api/prices/alerts` | Alert-only rows (filterable by zone) |
| GET    | `/api/generation?hours_back=N` | Live ENTSO-E A75 generation across all zones + derived renewable share + CO₂ intensity |
| GET    | `/api/generation/meta` | PSR-type label map + CO₂ factors |
| WS     | `/ws/prices` | Server pushes new Gold rows as they're written |

OpenAPI / Swagger UI: <http://localhost:8000/docs>.

## Adding another zone

1. Append a `Zone(...)` row to [`src/zones.py`](src/zones.py).
2. Mirror it in [`web/src/lib/zones.ts`](web/src/lib/zones.ts) (use a colour
   not yet in the palette).
3. Add the short code to the loop in `kafka-init`'s entrypoint in
   [`docker/docker-compose.yml`](docker/docker-compose.yml).
4. `make down -v && rm -rf data checkpoints && make up`.

The Spark jobs pick up new topics automatically (Bronze uses
`subscribePattern`). For the React map to highlight the new country, make
sure its `countryId` is the correct ISO-numeric code used by
`world-atlas/countries-110m.json`.

## Caveats

- **Day-ahead auction timing.** ENTSO-E publishes D+1 prices for most
  zones around 13:00 CET. Before that the API returns empty results for
  D+1 — the producer mitigates by fetching a 3-day window (D−1, D, D+1)
  on each call so the dashboard always has data to show.
- **IT-North country shape.** The Italian "North" bidding zone is just
  the upper half of the country, but the world-atlas TopoJSON only has
  country-level borders, so the map highlights the whole of Italy.
- **PT-ES spread is the only cross-zone alert.** Generalising to a
  pairwise spread matrix (21 pairs across 7 zones) is a separate feature.
- **The Streamlit dashboard is unchanged** and still works against the
  pipeline, but its `_zone_scale()` and `entsoe_client.py` were left
  pinned to PT/ES — new zones will show in tables but won't get proper
  colours there. Use the React dashboard for full multi-zone views.

## System Requirements

- Docker Desktop with ≥ 8 GB RAM allocated
- macOS (Apple Silicon supported) / Linux
