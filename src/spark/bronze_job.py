"""
Bronze streaming job — Kafka → Delta Bronze.

Reads raw JSON price events from both Kafka topics and lands them
as-is into /data/bronze/prices with Kafka metadata attached.
No transformation, no schema enforcement — append-only.
"""

import os

from pyspark.sql import functions as F

from src.spark.session import create_spark_session


def run(spark=None) -> None:
    if spark is None:
        spark = create_spark_session("bronze-ingestion")

    bootstrap_servers = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
    trigger_interval = os.environ.get("BRONZE_TRIGGER_INTERVAL", "5 seconds")
    checkpoint = os.environ.get("CHECKPOINT_ROOT", "/checkpoints") + "/bronze"
    data_root = os.environ.get("DATA_ROOT", "/data")

    raw_stream = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", bootstrap_servers)
        .option("subscribe", "energy.prices.PT,energy.prices.ES")
        .option("startingOffsets", "earliest")
        .option("failOnDataLoss", "false")
        .load()
    )

    bronze_df = raw_stream.select(
        F.col("topic").alias("kafka_topic"),
        F.col("partition").alias("kafka_partition"),
        F.col("offset").alias("kafka_offset"),
        F.col("timestamp").alias("kafka_timestamp"),
        F.col("value").cast("string").alias("raw_payload"),
        F.current_timestamp().alias("ingestion_timestamp"),
        F.split(F.col("topic"), "\\.").getItem(2).alias("source_zone"),
    )

    query = (
        bronze_df.writeStream.format("delta")
        .outputMode("append")
        .option("checkpointLocation", checkpoint)
        .trigger(processingTime=trigger_interval)
        .start(f"{data_root}/bronze/prices")
    )
    query.awaitTermination()


if __name__ == "__main__":
    run()
