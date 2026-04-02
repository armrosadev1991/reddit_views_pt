"""Unit tests for Silver layer parse + dedup logic."""

import json
from datetime import datetime, timezone

import pytest
from pyspark.sql import functions as F

from src.spark.silver_job import _parse_bronze, _event_id


def _make_bronze_row(zone: str, hour: int, price: float, spark) -> "DataFrame":
    from datetime import timedelta

    period_start = datetime(2026, 4, 3, hour, 0, 0, tzinfo=timezone.utc)
    payload = json.dumps({
        "document_id": f"DOC_{zone}",
        "created_datetime": "2026-04-02T10:00:00Z",
        "period_start": period_start.isoformat(),
        "period_end": (period_start + timedelta(hours=1)).isoformat(),
        "bidding_zone_eic": "10YPT-REN------W" if zone == "PT" else "10YES-REE------0",
        "zone_code": zone,
        "price_amount": price,
        "currency": "EUR",
        "price_measure_unit": "MWh",
        "resolution": "PT60M",
    })
    now = datetime.now(tz=timezone.utc)
    return spark.createDataFrame(
        [(payload, now)],
        schema=["raw_payload", "ingestion_timestamp"],
    )


def test_parse_bronze_returns_typed_columns(spark):
    df = _make_bronze_row("PT", 0, 67.43, spark)
    result = _parse_bronze(df)
    assert "price_eur_mwh" in result.columns
    assert "event_id" in result.columns
    assert "processed_timestamp" in result.columns
    row = result.collect()[0]
    assert row["zone_code"] == "PT"


def test_parse_bronze_filters_null_price(spark):
    from datetime import timedelta

    period_start = datetime(2026, 4, 3, 0, 0, 0, tzinfo=timezone.utc)
    payload = json.dumps({
        "document_id": "BAD",
        "created_datetime": "2026-04-02T10:00:00Z",
        "period_start": period_start.isoformat(),
        "period_end": (period_start + timedelta(hours=1)).isoformat(),
        "bidding_zone_eic": "10YPT-REN------W",
        "zone_code": "PT",
        "price_amount": None,
        "currency": "EUR",
        "price_measure_unit": "MWh",
        "resolution": "PT60M",
    })
    now = datetime.now(tz=timezone.utc)
    df = spark.createDataFrame([(payload, now)], schema=["raw_payload", "ingestion_timestamp"])
    result = _parse_bronze(df)
    assert result.count() == 0


def test_parse_bronze_filters_invalid_zone(spark):
    from datetime import timedelta

    period_start = datetime(2026, 4, 3, 0, 0, 0, tzinfo=timezone.utc)
    payload = json.dumps({
        "document_id": "BAD",
        "created_datetime": "2026-04-02T10:00:00Z",
        "period_start": period_start.isoformat(),
        "period_end": (period_start + timedelta(hours=1)).isoformat(),
        "bidding_zone_eic": "10Y1001A1001A83F",
        "zone_code": "DE",
        "price_amount": 50.0,
        "currency": "EUR",
        "price_measure_unit": "MWh",
        "resolution": "PT60M",
    })
    now = datetime.now(tz=timezone.utc)
    df = spark.createDataFrame([(payload, now)], schema=["raw_payload", "ingestion_timestamp"])
    result = _parse_bronze(df)
    assert result.count() == 0


def test_event_id_is_deterministic(spark):
    df1 = _make_bronze_row("PT", 0, 67.43, spark)
    df2 = _make_bronze_row("PT", 0, 99.99, spark)
    r1 = _parse_bronze(df1).collect()[0]["event_id"]
    r2 = _parse_bronze(df2).collect()[0]["event_id"]
    assert r1 == r2


def test_different_hours_produce_different_event_ids(spark):
    df1 = _make_bronze_row("PT", 0, 67.43, spark)
    df2 = _make_bronze_row("PT", 1, 67.43, spark)
    r1 = _parse_bronze(df1).collect()[0]["event_id"]
    r2 = _parse_bronze(df2).collect()[0]["event_id"]
    assert r1 != r2
