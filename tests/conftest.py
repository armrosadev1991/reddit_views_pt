"""
Shared pytest fixtures for the energy monitoring test suite.

SparkSession is session-scoped (created once per test run) because
spinning up a local Spark context is expensive. Tests should not
modify global Spark state.
"""

import os
from datetime import datetime, timezone
from decimal import Decimal

import pytest

os.environ.setdefault("DATA_ROOT", "/tmp/test_energy_data")
os.environ.setdefault("CHECKPOINT_ROOT", "/tmp/test_energy_checkpoints")


@pytest.fixture(scope="session")
def spark():
    from pyspark.sql import SparkSession

    session = (
        SparkSession.builder.master("local[1]")
        .appName("energy-monitor-tests")
        .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
        .config(
            "spark.sql.catalog.spark_catalog",
            "org.apache.spark.sql.delta.catalog.DeltaCatalog",
        )
        .config("spark.sql.shuffle.partitions", "2")
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )
    yield session
    session.stop()


@pytest.fixture
def sample_price_event_dict() -> dict:
    return {
        "document_id": "ABCD1234EFGH5678",
        "created_datetime": "2026-04-02T10:00:00Z",
        "period_start": "2026-04-03T00:00:00Z",
        "period_end": "2026-04-03T01:00:00Z",
        "bidding_zone_eic": "10YPT-REN------W",
        "zone_code": "PT",
        "price_amount": 67.43,
        "currency": "EUR",
        "price_measure_unit": "MWh",
        "resolution": "PT60M",
    }


@pytest.fixture
def sample_silver_rows() -> list[dict]:
    base_dt = datetime(2026, 4, 3, 0, 0, 0, tzinfo=timezone.utc)
    rows = []
    for hour in range(4):
        for zone, base_price in (("PT", 65.0), ("ES", 60.0)):
            from datetime import timedelta
            rows.append({
                "event_id": f"{zone}_{hour}",
                "document_id": f"DOC_{zone}",
                "zone_code": zone,
                "bidding_zone_eic": "10YPT-REN------W" if zone == "PT" else "10YES-REE------0",
                "period_start": base_dt + timedelta(hours=hour),
                "period_end": base_dt + timedelta(hours=hour + 1),
                "price_eur_mwh": Decimal(str(base_price + hour * 2)),
                "currency": "EUR",
                "resolution": "PT60M",
                "created_datetime": base_dt,
                "processed_timestamp": base_dt,
                "bronze_ingestion_ts": base_dt,
            })
    return rows
