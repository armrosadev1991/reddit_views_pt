"""
Gold streaming job — Silver Delta → Gold Delta.

Reads the Silver Delta table as a streaming source, applies 1-hour tumbling
window aggregations per zone, computes rolling 24-hour z-scores to flag
price spikes, and joins PT and ES windows to detect cross-zone spread alerts.

Anomaly logic:
  is_price_spike  — abs(z-score) > PRICE_SPIKE_ZSCORE_THRESHOLD (default 2.0)
  is_spread_alert — |PT_avg - ES_avg| > SPREAD_ALERT_THRESHOLD_EUR (default 15.0)
  alert_type      — "PRICE_SPIKE" | "SPREAD_ALERT" | "PRICE_SPIKE,SPREAD_ALERT" | "NONE"
"""

import os

from pyspark.sql import DataFrame, SparkSession, functions as F
from pyspark.sql.window import Window

from src.spark.session import create_spark_session


def _window_aggregations(df: DataFrame) -> DataFrame:
    return df.groupBy(
        F.window(F.col("period_start"), "1 hour").alias("w"),
        F.col("zone_code"),
    ).agg(
        F.avg("price_eur_mwh").cast("decimal(10,4)").alias("avg_price_eur_mwh"),
        F.max("price_eur_mwh").cast("decimal(10,4)").alias("max_price_eur_mwh"),
        F.min("price_eur_mwh").cast("decimal(10,4)").alias("min_price_eur_mwh"),
    ).select(
        F.col("w.start").alias("window_start"),
        F.col("w.end").alias("window_end"),
        F.col("zone_code"),
        F.col("avg_price_eur_mwh"),
        F.col("max_price_eur_mwh"),
        F.col("min_price_eur_mwh"),
    )


def _compute_zscore(df: DataFrame) -> DataFrame:
    rolling_window = (
        Window.partitionBy("zone_code")
        .orderBy(F.col("window_start").cast("long"))
        .rangeBetween(-24 * 3600, 0)
    )
    df = df.withColumn("rolling_avg_24h", F.avg("avg_price_eur_mwh").over(rolling_window))
    df = df.withColumn("rolling_std_24h", F.stddev("avg_price_eur_mwh").over(rolling_window))
    df = df.withColumn(
        "price_zscore",
        F.when(
            F.col("rolling_std_24h").isNotNull() & (F.col("rolling_std_24h") > 0),
            (F.col("avg_price_eur_mwh") - F.col("rolling_avg_24h")) / F.col("rolling_std_24h"),
        ).otherwise(F.lit(0.0)),
    ).drop("rolling_std_24h")
    return df


def _apply_anomaly_flags(df: DataFrame, zscore_threshold: float, spread_threshold: float) -> DataFrame:
    df = df.withColumn(
        "is_price_spike",
        F.abs(F.col("price_zscore")) > zscore_threshold,
    )

    pt = df.filter(F.col("zone_code") == "PT").select(
        "window_start", F.col("avg_price_eur_mwh").alias("pt_price")
    )
    es = df.filter(F.col("zone_code") == "ES").select(
        "window_start", F.col("avg_price_eur_mwh").alias("es_price")
    )
    spread = pt.join(es, on="window_start", how="inner").withColumn(
        "pt_es_spread",
        F.abs(F.col("pt_price") - F.col("es_price")).cast("decimal(10,4)"),
    ).select("window_start", "pt_es_spread")

    df = df.join(spread, on="window_start", how="left")
    df = df.withColumn(
        "is_spread_alert",
        F.col("pt_es_spread").isNotNull() & (F.col("pt_es_spread") > spread_threshold),
    )
    df = df.withColumn(
        "alert_type",
        F.when(F.col("is_price_spike") & F.col("is_spread_alert"), F.lit("PRICE_SPIKE,SPREAD_ALERT"))
        .when(F.col("is_price_spike"), F.lit("PRICE_SPIKE"))
        .when(F.col("is_spread_alert"), F.lit("SPREAD_ALERT"))
        .otherwise(F.lit("NONE")),
    )
    return df


def _write_gold_batch(batch_df: DataFrame, batch_id: int) -> None:
    data_root = os.environ.get("DATA_ROOT", "/data")
    zscore_threshold = float(os.environ.get("PRICE_SPIKE_ZSCORE_THRESHOLD", "2.0"))
    spread_threshold = float(os.environ.get("SPREAD_ALERT_THRESHOLD_EUR", "15.0"))

    agg = _window_aggregations(batch_df)
    scored = _compute_zscore(agg)
    flagged = _apply_anomaly_flags(scored, zscore_threshold, spread_threshold)
    final = flagged.withColumn("processed_timestamp", F.current_timestamp())

    (
        final.write.format("delta")
        .mode("append")
        .option("mergeSchema", "true")
        .save(f"{data_root}/gold/price_analytics")
    )


def run(spark: SparkSession = None) -> None:
    if spark is None:
        spark = create_spark_session("gold-analytics")

    trigger_interval = os.environ.get("GOLD_TRIGGER_INTERVAL", "30 seconds")
    checkpoint = os.environ.get("CHECKPOINT_ROOT", "/checkpoints") + "/gold"
    data_root = os.environ.get("DATA_ROOT", "/data")

    silver_stream = (
        spark.readStream.format("delta")
        .option("ignoreChanges", "true")
        .load(f"{data_root}/silver/prices")
    )

    query = (
        silver_stream.writeStream
        .foreachBatch(_write_gold_batch)
        .option("checkpointLocation", checkpoint)
        .trigger(processingTime=trigger_interval)
        .start()
    )
    query.awaitTermination()


if __name__ == "__main__":
    run()
