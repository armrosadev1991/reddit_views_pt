"""
Price Simulator entrypoint.

Reads configuration from environment variables and runs the simulation loop,
publishing synthetic ENTSO-E day-ahead price events to Kafka indefinitely.

Environment variables:
  KAFKA_BOOTSTRAP_SERVERS  — default: kafka:9092
  SIMULATION_INTERVAL_SECONDS — default: 10
  SPIKE_PROBABILITY        — default: 0.05
"""

from __future__ import annotations

import os
import signal
import time

import structlog

from src.simulator.producer import SimulatorProducer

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

    log.info(
        "simulator_starting",
        bootstrap_servers=bootstrap_servers,
        interval_seconds=interval,
        spike_probability=spike_prob,
    )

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
