"""
Silver streaming job — Bronze Delta → Silver Delta.

Reads the Bronze Delta table as a streaming source, parses the raw JSON
payload into typed columns, deduplicates on event_id (zone + period_start),
and writes clean records to /data/silver/prices via foreachBatch + MERGE INTO.
"""

import os

from delta.tables import DeltaTable
from pyspark.sql import DataFrame, SparkSession, functions as F

from src.spark.schemas import PRICE_EVENT_SCHEMA
from src.spark.session import create_spark_session
from src.zones import ZONE_CODES


def _event_id(zone_col: F.Column, period_start_col: F.Column) -> F.Column:
    return F.sha2(F.concat_ws("_", zone_col, period_start_col.cast("string")), 256)


def _parse_bronze(df: DataFrame) -> DataFrame:
    parsed = df.select(
        F.col("ingestion_timestamp").alias("bronze_ingestion_ts"),
        F.from_json(F.col("raw_payload"), PRICE_EVENT_SCHEMA).alias("p"),
    ).select(
        "bronze_ingestion_ts",
        F.col("p.document_id"),
        F.col("p.zone_code"),
        F.col("p.bidding_zone_eic"),
        F.col("p.period_start"),
        F.col("p.period_end"),
        F.col("p.price_amount").alias("price_eur_mwh"),
        F.col("p.currency"),
        F.col("p.resolution"),
        F.col("p.created_datetime"),
    )

    return (
        parsed
        .filter(
            F.col("price_eur_mwh").isNotNull()
            & F.col("zone_code").isin(*ZONE_CODES)
            & F.col("period_start").isNotNull()
        )
        .withColumn("event_id", _event_id(F.col("zone_code"), F.col("period_start")))
        .withColumn("processed_timestamp", F.current_timestamp())
    )


def _merge_into_silver(batch_df: DataFrame, batch_id: int) -> None:
    spark = batch_df.sparkSession
    silver_path = os.environ.get("DATA_ROOT", "/data") + "/silver/prices"

    if not DeltaTable.isDeltaTable(spark, silver_path):
        batch_df.write.format("delta").mode("overwrite").save(silver_path)
        return

    silver_table = DeltaTable.forPath(spark, silver_path)
    (
        silver_table.alias("target")
        .merge(
            batch_df.alias("source"),
            "target.event_id = source.event_id",
        )
        .whenNotMatchedInsertAll()
        .execute()
    )


def run(spark: SparkSession = None) -> None:
    if spark is None:
        spark = create_spark_session("silver-transformation")

    trigger_interval = os.environ.get("SILVER_TRIGGER_INTERVAL", "10 seconds")
    checkpoint = os.environ.get("CHECKPOINT_ROOT", "/checkpoints") + "/silver"
    data_root = os.environ.get("DATA_ROOT", "/data")

    bronze_stream = (
        spark.readStream.format("delta")
        .option("ignoreChanges", "true")
        .load(f"{data_root}/bronze/prices")
    )

    query = (
        _parse_bronze(bronze_stream).writeStream
        .foreachBatch(_merge_into_silver)
        .option("checkpointLocation", checkpoint)
        .trigger(processingTime=trigger_interval)
        .start()
    )
    query.awaitTermination()


if __name__ == "__main__":
    run()
