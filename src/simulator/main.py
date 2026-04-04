"""
Price producer entrypoint.

Reads configuration from environment variables and runs the producer loop,
publishing ENTSO-E day-ahead price events to Kafka indefinitely.

Environment variables:
  KAFKA_BOOTSTRAP_SERVERS       — default: kafka:9092
  SIMULATION_INTERVAL_SECONDS   — default: 10
  SPIKE_PROBABILITY             — default: 0.05  (SimulatorProducer only)
  PRODUCER_MODE                 — "simulator" (default) | "entsoe"
  ENTSOE_SECURITY_TOKEN         — required when PRODUCER_MODE=entsoe
"""

from __future__ import annotations

import os
import signal
import time

import structlog

from src.simulator.producer import ENTSOEApiProducer, SimulatorProducer

log = structlog.get_logger()

_running = True


def _handle_signal(sig, frame) -> None:
    global _running
    log.info("shutdown_signal_received", signal=sig)
    _running = False


def main() -> None:
    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    bootstrap_servers = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
    interval = int(os.environ.get("SIMULATION_INTERVAL_SECONDS", "10"))
    spike_prob = float(os.environ.get("SPIKE_PROBABILITY", "0.05"))
    producer_mode = os.environ.get("PRODUCER_MODE", "simulator").lower()
    security_token = os.environ.get("ENTSOE_SECURITY_TOKEN", "")

    log.info(
        "producer_starting",
        bootstrap_servers=bootstrap_servers,
        interval_seconds=interval,
        producer_mode=producer_mode,
    )

    if producer_mode == "entsoe":
        if not security_token:
            raise RuntimeError("ENTSOE_SECURITY_TOKEN must be set when PRODUCER_MODE=entsoe")
        producer = ENTSOEApiProducer(
            bootstrap_servers=bootstrap_servers,
            security_token=security_token,
        )
    else:
        producer = SimulatorProducer(
            bootstrap_servers=bootstrap_servers,
            spike_probability=spike_prob,
        )

    try:
        while _running:
            try:
                producer.produce()
                producer.flush()
            except Exception as exc:
                log.error("produce_error", error=str(exc))
            time.sleep(interval)
    finally:
        producer.close()
        log.info("simulator_stopped")


if __name__ == "__main__":
    main()
