"""
Kafka producer abstraction for price events.

SimulatorProducer — generates synthetic ENTSO-E-like day-ahead prices.
ENTSOEApiProducer — fetches real day-ahead prices from the ENTSO-E
    Transparency Platform REST API (document type A44).

Select which producer to use via the PRODUCER_MODE env var in main.py.
"""

from __future__ import annotations

import hashlib
import random
import uuid
import xml.etree.ElementTree as ET
from abc import ABC, abstractmethod
from datetime import date, datetime, timedelta, timezone

import requests
import structlog
from kafka import KafkaProducer
from kafka.errors import KafkaError

from src.simulator.models import PriceEvent
from src.zones import KAFKA_TOPIC_FOR_ZONE, ZONE_CODES, ZONE_EIC_MAP

log = structlog.get_logger()


# Per-zone synthetic price distribution (mean, std) — used by SimulatorProducer.
# Numbers are illustrative; the simulator is only meant to exercise the
# pipeline when ENTSO-E isn't available.
PRICE_DISTRIBUTIONS: dict[str, dict[str, float]] = {
    "PT":    {"mean": 65.0, "std": 20.0},
    "ES":    {"mean": 60.0, "std": 18.0},
    "FR":    {"mean": 70.0, "std": 22.0},
    "DE_LU": {"mean": 80.0, "std": 28.0},
    "IT_N":  {"mean": 90.0, "std": 26.0},
    "NL":    {"mean": 75.0, "std": 24.0},
    "BE":    {"mean": 78.0, "std": 24.0},
}


class BaseProducer(ABC):
    @abstractmethod
    def produce(self) -> list[PriceEvent]:
        """Return a batch of price events and publish them to Kafka."""


class SimulatorProducer(BaseProducer):
    """
    Generates synthetic day-ahead price auctions for every configured zone.

    Each call to produce() simulates one full 24-hour auction result
    (24 hourly slots × N zones) and publishes them to Kafka.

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
        dist = PRICE_DISTRIBUTIONS.get(zone, {"mean": 70.0, "std": 22.0})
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

        for zone in ZONE_CODES:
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

        log.info("batch_published", events=len(events), zones=len(ZONE_CODES))
        return events

    def _publish(self, zone: str, event: PriceEvent) -> None:
        topic = KAFKA_TOPIC_FOR_ZONE[zone]
        try:
            self._kafka.send(topic, value=event.to_kafka_payload())
        except KafkaError as exc:
            log.error("kafka_publish_failed", topic=topic, error=str(exc))
            raise

    def flush(self) -> None:
        self._kafka.flush()

    def close(self) -> None:
        self._kafka.close()


class ENTSOEApiProducer(BaseProducer):
    """
    Fetches real day-ahead prices from the ENTSO-E Transparency Platform
    REST API (document type A44) and publishes them to Kafka.

    The API is queried once per auction day (D+1). Subsequent calls within
    the same day are no-ops — the same prices are not re-published.

    Environment variable consumed by main.py:
      ENTSOE_SECURITY_TOKEN — your personal API security token
    """

    _BASE_URL = "https://web-api.tp.entsoe.eu/api"
    _NS = "urn:iec62325.351:tc57wg16:451-3:publicationdocument:7:3"

    def __init__(self, bootstrap_servers: str, security_token: str) -> None:
        self._kafka = KafkaProducer(
            bootstrap_servers=bootstrap_servers,
            value_serializer=lambda v: v.encode("utf-8"),
            retries=5,
            acks="all",
        )
        self._token = security_token
        self._session = requests.Session()
        self._last_auction_date: date | None = None

    # ── API helpers ──────────────────────────────────────────────────────────

    def _fetch_xml(self, zone: str, period_start: datetime, period_end: datetime) -> str:
        params = {
            "securityToken": self._token,
            "documentType": "A44",
            "in_Domain": ZONE_EIC_MAP[zone],
            "out_Domain": ZONE_EIC_MAP[zone],
            "periodStart": period_start.strftime("%Y%m%d%H%M"),
            "periodEnd": period_end.strftime("%Y%m%d%H%M"),
        }
        resp = self._session.get(self._BASE_URL, params=params, timeout=30)
        resp.raise_for_status()
        return resp.text

    def _parse_xml(self, xml_text: str, zone: str) -> list[PriceEvent]:
        """Parse ENTSO-E Publication_MarketDocument XML into PriceEvent list."""
        root = ET.fromstring(xml_text)
        ns = {"ns": self._NS}

        doc_id_el = root.find("ns:mRID", ns)
        doc_id = doc_id_el.text if doc_id_el is not None else "UNKNOWN"

        created_el = root.find("ns:createdDateTime", ns)
        created_dt = (
            datetime.fromisoformat(created_el.text.replace("Z", "+00:00"))
            if created_el is not None
            else datetime.now(tz=timezone.utc)
        )

        events: list[PriceEvent] = []
        for ts in root.findall("ns:TimeSeries", ns):
            for period in ts.findall("ns:Period", ns):
                interval = period.find("ns:timeInterval", ns)
                if interval is None:
                    continue
                start_el = interval.find("ns:start", ns)
                if start_el is None or start_el.text is None:
                    continue
                interval_start = datetime.fromisoformat(start_el.text.replace("Z", "+00:00"))

                for point in period.findall("ns:Point", ns):
                    pos_el = point.find("ns:position", ns)
                    price_el = point.find("ns:price.amount", ns)
                    if pos_el is None or price_el is None:
                        continue

                    position = int(pos_el.text)
                    price_amount = float(price_el.text)
                    period_start = interval_start + timedelta(hours=position - 1)
                    period_end = period_start + timedelta(hours=1)

                    events.append(
                        PriceEvent(
                            document_id=doc_id,
                            created_datetime=created_dt,
                            period_start=period_start,
                            period_end=period_end,
                            bidding_zone_eic=ZONE_EIC_MAP[zone],
                            zone_code=zone,
                            price_amount=price_amount,
                        )
                    )
        return events

    # ── BaseProducer interface ───────────────────────────────────────────────

    def produce(self) -> list[PriceEvent]:
        now = datetime.now(tz=timezone.utc)
        auction_date = (now + timedelta(days=1)).date()

        if self._last_auction_date == auction_date:
            log.info("entsoe_auction_already_fetched", date=str(auction_date))
            return []

        # Fetch a 3-day window centred on today (D-1, D, D+1). This means we
        # backfill recent prices on first launch instead of only seeing
        # tomorrow's auction (which often hasn't been published yet by 11:00 UTC).
        today_00 = datetime(now.year, now.month, now.day, 0, 0, tzinfo=timezone.utc)
        period_start = today_00 - timedelta(days=1)
        period_end = today_00 + timedelta(days=2) - timedelta(minutes=1)

        events: list[PriceEvent] = []
        fetched_zones: list[str] = []
        for zone in ZONE_CODES:
            try:
                xml_text = self._fetch_xml(zone, period_start, period_end)
                zone_events = self._parse_xml(xml_text, zone)
                for event in zone_events:
                    self._publish(zone, event)
                events.extend(zone_events)
                fetched_zones.append(zone)
                log.info("entsoe_zone_fetched", zone=zone, events=len(zone_events))
            except Exception as exc:
                log.error("entsoe_fetch_failed", zone=zone, error=str(exc))

        if fetched_zones:
            self._last_auction_date = auction_date
        log.info(
            "entsoe_batch_published",
            events=len(events),
            zones=len(fetched_zones),
            auction_date=str(auction_date),
        )
        return events

    def _publish(self, zone: str, event: PriceEvent) -> None:
        topic = KAFKA_TOPIC_FOR_ZONE[zone]
        try:
            self._kafka.send(topic, value=event.to_kafka_payload())
        except KafkaError as exc:
            log.error("kafka_publish_failed", topic=topic, error=str(exc))
            raise

    def flush(self) -> None:
        self._kafka.flush()

    def close(self) -> None:
        self._kafka.close()
