.PHONY: up down restart logs-bronze logs-silver logs-gold logs-simulator \
        query-bronze query-silver query-gold query-alerts \
        kafka-topics kafka-lag test lint clean \
        deploy-up deploy-down deploy-restart deploy-logs health

DATA_ROOT ?= $(PWD)/data

DC_LOCAL := docker compose -f docker/docker-compose.yml --env-file .env --profile local
DC_PROD  := docker compose -f docker/docker-compose.yml -f docker/docker-compose.prod.yml --env-file .env

# ── Local development (includes Streamlit) ───────────────────────────────────

up:
	$(DC_LOCAL) up -d --build
	@echo "Waiting for services to start..."
	@sleep 10
	@$(DC_LOCAL) ps

down:
	$(DC_LOCAL) down -v

restart:
	$(DC_LOCAL) restart

# ── Production deployment (Caddy + locked-down ports, no Streamlit) ─────────

deploy-up:
	@test -f .env || (echo ".env missing — copy .env.example and fill it in" && exit 1)
	@grep -q '^PUBLIC_HOSTNAME=' .env || (echo "PUBLIC_HOSTNAME missing from .env" && exit 1)
	@grep -q '^ADMIN_PASSWORD_HASH=' .env || (echo "ADMIN_PASSWORD_HASH missing from .env" && exit 1)
	$(DC_PROD) up -d --build
	@echo "Waiting for services to start..."
	@sleep 10
	@$(DC_PROD) ps

deploy-down:
	$(DC_PROD) down

deploy-restart:
	$(DC_PROD) restart

deploy-logs:
	$(DC_PROD) logs -f --tail=50

# ── Health check (works against either local or prod) ────────────────────────

health:
	@printf '\n\033[1m── Container status ──\033[0m\n'
	@docker compose -f docker/docker-compose.yml --env-file .env ps --format 'table {{.Name}}\t{{.Status}}'
	@printf '\n\033[1m── API health ──\033[0m\n'
	@curl -sf http://localhost:8000/api/health 2>/dev/null | (command -v jq >/dev/null && jq) || echo "API unreachable on localhost:8000 (in prod this is internal-only — try via your public host)"
	@printf '\n\033[1m── Kafka topics ──\033[0m\n'
	@docker exec kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --list 2>/dev/null | grep energy.prices || echo "kafka not reachable"
	@printf '\n\033[1m── Gold table — rows per zone ──\033[0m\n'
	@curl -sf 'http://localhost:8000/api/prices?limit=10000' -o /tmp/_em_health.json 2>/dev/null && python3 deploy/health_stats.py /tmp/_em_health.json || echo "API unreachable — cannot read Gold counts"
	@printf '\n'

# ── Logs ──────────────────────────────────────────────────────────────────────

logs-simulator:
	docker compose -f docker/docker-compose.yml --env-file .env logs -f simulator

logs-bronze:
	docker compose -f docker/docker-compose.yml --env-file .env logs -f bronze-job

logs-silver:
	docker compose -f docker/docker-compose.yml --env-file .env logs -f silver-job

logs-gold:
	docker compose -f docker/docker-compose.yml --env-file .env logs -f gold-job

# ── Kafka ─────────────────────────────────────────────────────────────────────

kafka-topics:
	docker compose -f docker/docker-compose.yml --env-file .env exec kafka \
	  /opt/bitnami/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --list

kafka-lag:
	docker compose -f docker/docker-compose.yml --env-file .env exec kafka \
	  /opt/bitnami/kafka/bin/kafka-consumer-groups.sh \
	  --bootstrap-server localhost:9092 --describe --all-groups

# ── Delta Queries (via spark-sql in Spark master container) ───────────────────

_SPARK_SQL = docker compose -f docker/docker-compose.yml --env-file .env exec spark-master \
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
