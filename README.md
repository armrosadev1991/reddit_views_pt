# Real-Time Energy Market Monitoring System (ENTSO-E)

A locally-runnable, event-driven Lakehouse pipeline for monitoring ENTSO-E
day-ahead electricity prices for Portugal and Spain.

## Stack

| Component | Technology |
|-----------|------------|
| Event bus | Apache Kafka 3.7 (KRaft — no Zookeeper) |
| Stream processing | Apache Spark 3.5 Structured Streaming |
| Storage format | Delta Lake 3.2 |
| Orchestration | Docker Compose |
| Data simulation | Python 3.11 + Pydantic |

## Architecture

```
[Python Simulator]
  ├─ energy.prices.PT  (Kafka topic)
  └─ energy.prices.ES  (Kafka topic)
         │
         ▼
[Spark Structured Streaming]
  ├─ Bronze → /data/bronze/prices      (raw JSON landing)
  ├─ Silver → /data/silver/prices      (typed, deduped)
  └─ Gold   → /data/gold/price_analytics (z-score + alerts)
```

## Quickstart

```bash
# Start all services
make up

# Watch simulator publishing events
make logs-simulator

# Watch Bronze job landing data
make logs-bronze

# Query each layer
make query-bronze
make query-silver
make query-gold

# Show active anomaly alerts only
make query-alerts

# Tear down (removes volumes)
make down
```

## What to observe

| URL / Command | What you see |
|---------------|-------------|
| `http://localhost:8081` | Spark Master UI — running jobs, workers |
| `make logs-simulator` | Batch published every 10s (48 events: 24h × PT + ES) |
| `make logs-bronze` | Spark micro-batch progress (rows landed) |
| `make query-silver` | Row counts + avg price per zone |
| `make query-alerts` | Rows where `alert_type != 'NONE'` (spikes + spread) |
| `make kafka-topics` | Lists `energy.prices.PT` and `energy.prices.ES` |
| `make kafka-lag` | Consumer group lag per topic |

## Project Structure

```
├── docker/
│   ├── docker-compose.yml       # 7 services: kafka, kafka-init, spark-master,
│   │                            #   spark-worker, bronze-job, silver-job, gold-job, simulator
│   ├── kafka/kafka.env          # Kafka KRaft config
│   └── spark/
│       ├── Dockerfile           # bitnami/spark:3.5.1 + delta-spark
│       └── spark-defaults.conf  # Delta extension config
├── src/
│   ├── simulator/
│   │   ├── models.py            # Pydantic PriceEvent
│   │   ├── producer.py          # SimulatorProducer (swap for live API later)
│   │   └── main.py
│   └── spark/
│       ├── schemas.py           # StructType for all layers
│       ├── session.py           # SparkSession factory
│       ├── bronze_job.py        # Kafka → Delta /data/bronze/prices
│       ├── silver_job.py        # Bronze → Silver (MERGE dedup)
│       ├── gold_job.py          # Silver → Gold (z-score + spread alerts)
│       └── catalog_setup.py     # Inspect Delta tables (describe + row counts)
├── tests/
│   ├── conftest.py
│   ├── test_models.py
│   ├── test_silver_transforms.py
│   └── test_gold_analytics.py
├── Makefile
└── pyproject.toml
```

## Data Flow

```
Simulator → Kafka → Bronze (raw JSON) → Silver (clean) → Gold (analytics)
               ↕                ↕               ↕               ↕
          9092/TCP        /data/bronze    /data/silver    /data/gold
                          Delta table     Delta table     Delta table
```

## Anomaly Detection

| Alert | Logic |
|-------|-------|
| `PRICE_SPIKE` | Rolling 24h z-score: `abs(zscore) > 2.0` |
| `SPREAD_ALERT` | PT vs ES price spread: `|PT - ES| > 15 EUR/MWh` |
| `PRICE_SPIKE,SPREAD_ALERT` | Both conditions true simultaneously |

## Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `SIMULATION_INTERVAL_SECONDS` | `10` | Seconds between simulator batches |
| `SPIKE_PROBABILITY` | `0.05` | Probability of injecting a price spike |
| `PRICE_SPIKE_ZSCORE_THRESHOLD` | `2.0` | z-score threshold for spike alerts |
| `SPREAD_ALERT_THRESHOLD_EUR` | `15.0` | PT-ES spread alert (EUR/MWh) |

## Connecting to the Live ENTSO-E API

When your token is ready:
1. Implement `ENTSOEApiProducer(BaseProducer)` in `src/simulator/producer.py`
2. Swap it in `src/simulator/main.py`
3. Add `ENTSOE_API_TOKEN` via `.env` (gitignored)

No changes needed to the Spark jobs or Delta schemas.

## Running Tests

```bash
pip install -e ".[dev,spark]"
make test
```

## System Requirements

- Docker Desktop with ≥ 8 GB RAM allocated
- macOS (Apple Silicon supported) / Linux



