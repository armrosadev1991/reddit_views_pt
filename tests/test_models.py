"""Unit tests for PriceEvent Pydantic model."""

from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from src.simulator.models import PriceEvent, ZONE_EIC_MAP


def _valid_event(**overrides) -> dict:
    base = {
        "document_id": "TEST0001",
        "created_datetime": datetime(2026, 4, 2, 10, 0, tzinfo=timezone.utc),
        "period_start": datetime(2026, 4, 3, 0, 0, tzinfo=timezone.utc),
        "period_end": datetime(2026, 4, 3, 1, 0, tzinfo=timezone.utc),
        "bidding_zone_eic": "10YPT-REN------W",
        "zone_code": "PT",
        "price_amount": 67.43,
    }
    base.update(overrides)
    return base


def test_valid_pt_event():
    event = PriceEvent(**_valid_event())
    assert event.zone_code == "PT"
    assert event.bidding_zone_eic == ZONE_EIC_MAP["PT"]
    assert event.currency == "EUR"
    assert event.resolution == "PT60M"


def test_valid_es_event():
    event = PriceEvent(**_valid_event(
        bidding_zone_eic=ZONE_EIC_MAP["ES"],
        zone_code="ES",
    ))
    assert event.zone_code == "ES"


def test_negative_price_rejected():
    with pytest.raises(ValidationError):
        PriceEvent(**_valid_event(price_amount=-5.0))


def test_eic_zone_mismatch_rejected():
    with pytest.raises(ValidationError):
        PriceEvent(**_valid_event(
            zone_code="ES",
            bidding_zone_eic=ZONE_EIC_MAP["PT"],
        ))


def test_invalid_zone_rejected():
    with pytest.raises(ValidationError):
        PriceEvent(**_valid_event(zone_code="DE", bidding_zone_eic="10Y1001A1001A83F"))


def test_to_kafka_payload_is_json_string():
    import json
    event = PriceEvent(**_valid_event())
    payload = event.to_kafka_payload()
    parsed = json.loads(payload)
    assert parsed["zone_code"] == "PT"
    assert parsed["price_amount"] == 67.43


def test_zero_price_is_allowed():
    event = PriceEvent(**_valid_event(price_amount=0.0))
    assert event.price_amount == 0.0
