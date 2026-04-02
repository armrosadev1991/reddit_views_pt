"""
Spark StructType definitions for all three Lakehouse layers.

Keep schema definitions centralised here so all jobs share the same types.
"""

from pyspark.sql.types import (
    BooleanType,
    DecimalType,
    IntegerType,
    LongType,
    StringType,
    StructField,
    StructType,
    TimestampType,
)

PRICE_EVENT_SCHEMA = StructType([
    StructField("document_id", StringType(), nullable=False),
    StructField("created_datetime", TimestampType(), nullable=False),
    StructField("period_start", TimestampType(), nullable=False),
    StructField("period_end", TimestampType(), nullable=False),
    StructField("bidding_zone_eic", StringType(), nullable=False),
    StructField("zone_code", StringType(), nullable=False),
    StructField("price_amount", DecimalType(10, 4), nullable=False),
    StructField("currency", StringType(), nullable=True),
    StructField("price_measure_unit", StringType(), nullable=True),
    StructField("resolution", StringType(), nullable=True),
])

BRONZE_SCHEMA = StructType([
    StructField("kafka_topic", StringType(), nullable=False),
    StructField("kafka_partition", IntegerType(), nullable=False),
    StructField("kafka_offset", LongType(), nullable=False),
    StructField("kafka_timestamp", TimestampType(), nullable=False),
    StructField("raw_payload", StringType(), nullable=False),
    StructField("ingestion_timestamp", TimestampType(), nullable=False),
    StructField("source_zone", StringType(), nullable=False),
])

SILVER_SCHEMA = StructType([
    StructField("event_id", StringType(), nullable=False),
    StructField("document_id", StringType(), nullable=False),
    StructField("zone_code", StringType(), nullable=False),
    StructField("bidding_zone_eic", StringType(), nullable=False),
    StructField("period_start", TimestampType(), nullable=False),
    StructField("period_end", TimestampType(), nullable=False),
    StructField("price_eur_mwh", DecimalType(10, 4), nullable=False),
    StructField("currency", StringType(), nullable=True),
    StructField("resolution", StringType(), nullable=True),
    StructField("created_datetime", TimestampType(), nullable=True),
    StructField("processed_timestamp", TimestampType(), nullable=False),
    StructField("bronze_ingestion_ts", TimestampType(), nullable=True),
])

GOLD_SCHEMA = StructType([
    StructField("window_start", TimestampType(), nullable=False),
    StructField("window_end", TimestampType(), nullable=False),
    StructField("zone_code", StringType(), nullable=False),
    StructField("avg_price_eur_mwh", DecimalType(10, 4), nullable=False),
    StructField("max_price_eur_mwh", DecimalType(10, 4), nullable=False),
    StructField("min_price_eur_mwh", DecimalType(10, 4), nullable=False),
    StructField("rolling_avg_24h", DecimalType(10, 4), nullable=True),
    StructField("price_zscore", DecimalType(10, 4), nullable=True),
    StructField("is_price_spike", BooleanType(), nullable=False),
    StructField("pt_es_spread", DecimalType(10, 4), nullable=True),
    StructField("is_spread_alert", BooleanType(), nullable=False),
    StructField("alert_type", StringType(), nullable=False),
    StructField("processed_timestamp", TimestampType(), nullable=False),
])
