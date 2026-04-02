FROM apache/spark:3.5.3

USER root

RUN pip install --no-cache-dir \
    delta-spark==3.2.0 \
    kafka-python==2.0.2 \
    pydantic==2.7.1 \
    pydantic-settings==2.2.1 \
    structlog==24.1.0 \
    requests==2.31.0

COPY docker/spark/spark-defaults.conf /opt/spark/conf/spark-defaults.conf

WORKDIR /app
COPY src/ /app/src/
