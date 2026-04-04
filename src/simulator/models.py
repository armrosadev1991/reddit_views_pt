"""
Pydantic models for ENTSO-E day-ahead electricity price events.

The schema mirrors the ENTSO-E Transparency Platform Publication_MarketDocument
for Day-Ahead prices (document type A44). When the live API token becomes
available, replace SimulatorProducer with ENTSOEApiProducer — these models
remain unchanged.

ENTSO-E EIC codes used:
  PT — 10YPT-REN------W  (REN - Redes Energéticas Nacionais)
  ES — 10YES-REE------0  (REE - Red Eléctrica de España)
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


ZONE_EIC_MAP: dict[str, str] = {
    "PT": "10YPT-REN------W",
    "ES": "10YES-REE------0",
}


class PriceEvent(BaseModel):
    """One hourly day-ahead price slot for a single bidding zone."""

    document_id: str = Field(description="Unique document reference")
    created_datetime: datetime = Field(description="Auction document creation time (UTC)")
    period_start: datetime = Field(description="Start of the hour this price applies to (UTC)")
    period_end: datetime = Field(description="End of the hour this price applies to (UTC)")
    bidding_zone_eic: str = Field(description="ENTSO-E EIC code of the bidding zone")
    zone_code: Literal["PT", "ES"] = Field(description="Short zone identifier")
    price_amount: float = Field(description="Day-ahead price in EUR/MWh (can be negative)")
    currency: Literal["EUR"] = Field(default="EUR")
    price_measure_unit: Literal["MWh"] = Field(default="MWh")
    resolution: Literal["PT60M"] = Field(default="PT60M", description="ISO 8601 duration — hourly")

    @field_validator("bidding_zone_eic")
    @classmethod
    def eic_must_match_zone(cls, v: str, info) -> str:
        zone = info.data.get("zone_code")
        if zone and ZONE_EIC_MAP.get(zone) != v:
            raise ValueError(f"EIC {v!r} does not match zone_code {zone!r}")
        return v

    def to_kafka_payload(self) -> str:
        return self.model_dump_json()
