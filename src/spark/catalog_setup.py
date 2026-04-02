"""
Lists all Delta tables across Bronze / Silver / Gold layers.

Since Unity Catalog was removed, this script uses DeltaTable.forPath()
to inspect each table and prints basic metadata — useful for verifying
the pipeline is writing data correctly.
"""

import os

from delta.tables import DeltaTable
import structlog

from src.spark.session import create_spark_session

log = structlog.get_logger()

TABLES = {
    "bronze/prices": "Raw Kafka events (append-only)",
    "silver/prices": "Cleaned + deduplicated price records",
    "gold/price_analytics": "Aggregations + anomaly flags",
}


def describe_tables(spark=None) -> None:
    if spark is None:
        spark = create_spark_session("catalog-inspect")

    data_root = os.environ.get("DATA_ROOT", "/data")

    for rel_path, description in TABLES.items():
        full_path = f"{data_root}/{rel_path}"
        if DeltaTable.isDeltaTable(spark, full_path):
            dt = DeltaTable.forPath(spark, full_path)
            count = dt.toDF().count()
            log.info("table_found", path=full_path, description=description, row_count=count)
        else:
            log.warning("table_not_found", path=full_path)


if __name__ == "__main__":
    describe_tables()
