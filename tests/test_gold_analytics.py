"""Unit tests for Gold layer anomaly detection logic."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from pyspark.sql import functions as F
from pyspark.sql.types import DecimalType, StringType, StructField, StructType, TimestampType

from src.spark.gold_job import (
    _apply_anomaly_flags,
    _compute_zscore,
    _window_aggregations,
)


def _make_silver_df(spark, rows: list[dict]):
    schema = StructType([
        StructField("zone_code", StringType()),
        StructField("period_start", TimestampType()),
        StructField("price_eur_mwh", DecimalType(10, 4)),
    ])
    return spark.createDataFrame(
        [(r["zone_code"], r["period_start"], r["price_eur_mwh"]) for r in rows],
        schema=schema,
    )


def _make_windowed_df(spark, rows: list[dict]):
    schema = StructType([
        StructField("window_start", TimestampType()),
        StructField("window_end", TimestampType()),
        StructField("zone_code", StringType()),
        StructField("avg_price_eur_mwh", DecimalType(10, 4)),
        StructField("max_price_eur_mwh", DecimalType(10, 4)),
        StructField("min_price_eur_mwh", DecimalType(10, 4)),
    ])
    return spark.createDataFrame(
        [(r["window_start"], r["window_end"], r["zone_code"],
          r["avg"], r["avg"], r["avg"]) for r in rows],
        schema=schema,
    )


def test_window_aggregations_groups_by_zone(spark):
    base = datetime(2026, 4, 3, 0, 0, tzinfo=timezone.utc)
    rows = [
        {"zone_code": "PT", "period_start": base, "price_eur_mwh": Decimal("60.0")},
        {"zone_code": "PT", "period_start": base + timedelta(minutes=30), "price_eur_mwh": Decimal("70.0")},
        {"zone_code": "ES", "period_start": base, "price_eur_mwh": Decimal("55.0")},
    ]
    df = _make_silver_df(spark, rows)
    result = _window_aggregations(df)
    zones = {r["zone_code"] for r in result.collect()}
    assert zones == {"PT", "ES"}


def test_window_aggregations_avg_is_correct(spark):
    base = datetime(2026, 4, 3, 0, 0, tzinfo=timezone.utc)
    rows = [
        {"zone_code": "PT", "period_start": base, "price_eur_mwh": Decimal("60.0")},
        {"zone_code": "PT", "period_start": base + timedelta(minutes=30), "price_eur_mwh": Decimal("80.0")},
    ]
    df = _make_silver_df(spark, rows)
    result = _window_aggregations(df).filter(F.col("zone_code") == "PT").collect()
    assert float(result[0]["avg_price_eur_mwh"]) == pytest.approx(70.0, abs=0.01)


def test_zscore_spike_detected(spark):
    base = datetime(2026, 4, 3, 0, 0, tzinfo=timezone.utc)
    rows = []
    for h in range(23):
        rows.append({
            "window_start": base + timedelta(hours=h),
            "window_end": base + timedelta(hours=h + 1),
            "zone_code": "PT",
            "avg": Decimal("60.0"),
        })
    rows.append({
        "window_start": base + timedelta(hours=23),
        "window_end": base + timedelta(hours=24),
        "zone_code": "PT",
        "avg": Decimal("200.0"),
    })

    df = _make_windowed_df(spark, rows)
    scored = _compute_zscore(df)
    flagged = _apply_anomaly_flags(scored, zscore_threshold=2.0, spread_threshold=15.0)
    spikes = flagged.filter(F.col("is_price_spike")).collect()
    assert len(spikes) >= 1
    assert spikes[-1]["zone_code"] == "PT"


def test_no_spike_on_normal_prices(spark):
    base = datetime(2026, 4, 3, 0, 0, tzinfo=timezone.utc)
    rows = [
        {"window_start": base + timedelta(hours=h),
         "window_end": base + timedelta(hours=h + 1),
         "zone_code": "PT",
         "avg": Decimal(str(60.0 + h * 0.5))}
        for h in range(10)
    ]
    df = _make_windowed_df(spark, rows)
    scored = _compute_zscore(df)
    flagged = _apply_anomaly_flags(scored, zscore_threshold=2.0, spread_threshold=15.0)
    spikes = flagged.filter(F.col("is_price_spike")).collect()
    assert len(spikes) == 0


def test_spread_alert_fires_when_pt_es_differ_significantly(spark):
    base = datetime(2026, 4, 3, 0, 0, tzinfo=timezone.utc)
    rows = [
        {"window_start": base, "window_end": base + timedelta(hours=1),
         "zone_code": "PT", "avg": Decimal("80.0")},
        {"window_start": base, "window_end": base + timedelta(hours=1),
         "zone_code": "ES", "avg": Decimal("55.0")},
    ]
    df = _make_windowed_df(spark, rows)
    scored = _compute_zscore(df)
    flagged = _apply_anomaly_flags(scored, zscore_threshold=2.0, spread_threshold=15.0)
    alerts = flagged.filter(F.col("is_spread_alert")).collect()
    assert len(alerts) > 0


def test_no_spread_alert_when_prices_close(spark):
    base = datetime(2026, 4, 3, 0, 0, tzinfo=timezone.utc)
    rows = [
        {"window_start": base, "window_end": base + timedelta(hours=1),
         "zone_code": "PT", "avg": Decimal("62.0")},
        {"window_start": base, "window_end": base + timedelta(hours=1),
         "zone_code": "ES", "avg": Decimal("60.0")},
    ]
    df = _make_windowed_df(spark, rows)
    scored = _compute_zscore(df)
    flagged = _apply_anomaly_flags(scored, zscore_threshold=2.0, spread_threshold=15.0)
    alerts = flagged.filter(F.col("is_spread_alert")).collect()
    assert len(alerts) == 0


def test_alert_type_combined(spark):
    base = datetime(2026, 4, 3, 0, 0, tzinfo=timezone.utc)
    rows = []
    for h in range(23):
        rows.append({
            "window_start": base + timedelta(hours=h),
            "window_end": base + timedelta(hours=h + 1),
            "zone_code": "PT", "avg": Decimal("60.0"),
        })
        rows.append({
            "window_start": base + timedelta(hours=h),
            "window_end": base + timedelta(hours=h + 1),
            "zone_code": "ES", "avg": Decimal("59.0"),
        })
    rows.append({
        "window_start": base + timedelta(hours=23),
        "window_end": base + timedelta(hours=24),
        "zone_code": "PT", "avg": Decimal("300.0"),
    })
    rows.append({
        "window_start": base + timedelta(hours=23),
        "window_end": base + timedelta(hours=24),
        "zone_code": "ES", "avg": Decimal("59.0"),
    })

    df = _make_windowed_df(spark, rows)
    scored = _compute_zscore(df)
    flagged = _apply_anomaly_flags(scored, zscore_threshold=2.0, spread_threshold=15.0)
    combined = flagged.filter(F.col("alert_type") == "PRICE_SPIKE,SPREAD_ALERT").collect()
    assert len(combined) >= 1
