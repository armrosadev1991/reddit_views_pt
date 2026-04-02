"""
Kafka producer abstraction for price events.

SimulatorProducer — generates synthetic ENTSO-E-like day-ahead prices.
When the real ENTSO-E API token is available, implement ENTSOEApiProducer
following the same BaseProducer interface and swap it in main.py.
"""

from __future__ import annotations

import hashlib
import random
import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone

import structlog
from kafka import KafkaProducer
from kafka.errors import KafkaError

from src.simulator.models import PriceEvent, ZONE_EIC_MAP

log = structlog.get_logger()

TOPIC_MAP = {
    "PT": "energy.prices.PT",
    "ES": "energy.prices.ES",
}

PRICE_DISTRIBUTIONS = {
    "PT": {"mean": 65.0, "std": 20.0},
    "ES": {"mean": 60.0, "std": 18.0},
}


class BaseProducer(ABC):
    @abstractmethod
    def produce(self) -> list[PriceEvent]:
        """Return a batch of price events and publish them to Kafka."""


class SimulatorProducer(BaseProducer):
    """
    Generates synthetic day-ahead price auctions for PT and ES.

    Each call to produce() simulates one full 24-hour auction result
    (24 hourly slots × 2 zones = 48 events) and publishes them to Kafka.

    spike_probability: chance that any given slot has a 3–5× price spike
    injected, allowing the Gold anomaly detection to be exercised.
    """

    def __init__(
        self,
        bootstrap_servers: str,
        spike_probability: float = 0.05,
    ) -> None:
        self._kafka = KafkaProducer(
            bootstrap_servers=bootstrap_servers,
            value_serializer=lambda v: v.encode("utf-8"),
            retries=5,
            acks="all",
        )
        self._spike_probability = spike_probability

    def _generate_price(self, zone: str, is_spike: bool) -> float:
        dist = PRICE_DISTRIBUTIONS[zone]
        price = random.gauss(dist["mean"], dist["std"])
        if is_spike:
            price *= random.uniform(3.0, 5.0)
        return max(0.01, round(price, 4))

    def _make_document_id(self, zone: str, auction_date: datetime) -> str:
        raw = f"{zone}_{auction_date.date()}_{uuid.uuid4().hex[:6]}"
        return hashlib.sha256(raw.encode()).hexdigest()[:16].upper()

    def produce(self) -> list[PriceEvent]:
        now = datetime.now(tz=timezone.utc)
        auction_date = now + timedelta(days=1)
        events: list[PriceEvent] = []

        for zone in ("PT", "ES"):
            doc_id = self._make_document_id(zone, auction_date)
            for hour in range(24):
                period_start = auction_date.replace(
                    hour=hour, minute=0, second=0, microsecond=0
                )
                is_spike = random.random() < self._spike_probability
                event = PriceEvent(
                    document_id=doc_id,
                    created_datetime=now,
                    period_start=period_start,
                    period_end=period_start + timedelta(hours=1),
                    bidding_zone_eic=ZONE_EIC_MAP[zone],
                    zone_code=zone,
                    price_amount=self._generate_price(zone, is_spike),
                )
                events.append(event)
                self._publish(zone, event)

        log.info("batch_published", events=len(events))
        return events

    def _publish(self, zone: str, event: PriceEvent) -> None:
        topic = TOPIC_MAP[zone]
        try:
            self._kafka.send(topic, value=event.to_kafka_payload())
        except KafkaError as exc:
            log.error("kafka_publish_failed", topic=topic, error=str(exc))
            raise

    def flush(self) -> None:
        self._kafka.flush()

    def close(self) -> None:
        self._kafka.close()
