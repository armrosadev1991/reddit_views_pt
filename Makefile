.PHONY: up down restart logs-bronze logs-silver logs-gold logs-simulator \
        query-bronze query-silver query-gold query-alerts \
        kafka-topics kafka-lag test lint clean

DATA_ROOT ?= $(PWD)/data

# ── Docker ────────────────────────────────────────────────────────────────────

up:
	docker compose -f docker/docker-compose.yml up -d --build
	@echo "Waiting for services to start..."
	@sleep 10
	@docker compose -f docker/docker-compose.yml ps

down:
	docker compose -f docker/docker-compose.yml down -v

restart:
	docker compose -f docker/docker-compose.yml restart

# ── Logs ──────────────────────────────────────────────────────────────────────

logs-simulator:
	docker compose -f docker/docker-compose.yml logs -f simulator

logs-bronze:
	docker compose -f docker/docker-compose.yml logs -f bronze-job

logs-silver:
	docker compose -f docker/docker-compose.yml logs -f silver-job

logs-gold:
	docker compose -f docker/docker-compose.yml logs -f gold-job

# ── Kafka ─────────────────────────────────────────────────────────────────────

kafka-topics:
	docker compose -f docker/docker-compose.yml exec kafka \
	  /opt/bitnami/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --list

kafka-lag:
	docker compose -f docker/docker-compose.yml exec kafka \
	  /opt/bitnami/kafka/bin/kafka-consumer-groups.sh \
	  --bootstrap-server localhost:9092 --describe --all-groups

# ── Delta Queries (via spark-sql in Spark master container) ───────────────────

_SPARK_SQL = docker compose -f docker/docker-compose.yml exec spark-master \
  /opt/bitnami/spark/bin/spark-sql \
  --packages io.delta:delta-spark_2.12:3.2.0 \
  --conf spark.sql.extensions=io.delta.sql.DeltaSparkSessionExtension \
  --conf spark.sql.catalog.spark_catalog=org.apache.spark.sql.delta.catalog.DeltaCatalog

query-bronze:
	$(_SPARK_SQL) -e "SELECT COUNT(*) as total, source_zone FROM delta.\`/data/bronze/prices\` GROUP BY source_zone;"

query-silver:
	$(_SPARK_SQL) -e "SELECT zone_code, COUNT(*) as total, ROUND(AVG(price_eur_mwh),2) as avg_eur_mwh FROM delta.\`/data/silver/prices\` GROUP BY zone_code;"

query-gold:
	$(_SPARK_SQL) -e "SELECT zone_code, window_start, ROUND(avg_price_eur_mwh,2) as avg, price_zscore, is_price_spike, alert_type FROM delta.\`/data/gold/price_analytics\` ORDER BY window_start DESC LIMIT 20;"

query-alerts:
	$(_SPARK_SQL) -e "SELECT zone_code, window_start, avg_price_eur_mwh, price_zscore, alert_type FROM delta.\`/data/gold/price_analytics\` WHERE alert_type != 'NONE' ORDER BY window_start DESC;"

# ── Development ───────────────────────────────────────────────────────────────

test:
	pytest tests/ -v

lint:
	ruff check src/ tests/

clean:
	rm -rf data/ checkpoints/ __pycache__ .pytest_cache .mypy_cache
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
