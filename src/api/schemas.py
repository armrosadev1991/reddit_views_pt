"""Pydantic response models for the energy-monitor API."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


# ── Prices ────────────────────────────────────────────────────────────────────

class PricePoint(BaseModel):
    window_start: datetime
    window_end: datetime
    zone_code: str
    avg_price_eur_mwh: float
    min_price_eur_mwh: float | None = None
    max_price_eur_mwh: float | None = None
    price_zscore: float | None = None
    is_price_spike: bool | None = None
    pt_es_spread: float | None = None
    alert_type: str = "NONE"


class AlertSummary(BaseModel):
    total: int
    by_type: dict[str, int]
    by_zone: dict[str, int]
    latest: datetime | None


class PricesResponse(BaseModel):
    points: list[PricePoint]
    latest_per_zone: dict[str, PricePoint]
    alerts: AlertSummary
    generated_at: datetime


# ── Generation ────────────────────────────────────────────────────────────────

class GenerationPoint(BaseModel):
    timestamp: datetime
    zone: str
    psr_type: str
    label: str
    category: str
    mw: float


class GenerationCategoryPoint(BaseModel):
    timestamp: datetime
    zone: str
    category: str
    mw: float


class RenewableSharePoint(BaseModel):
    timestamp: datetime
    zone: str
    renewable_pct: float | None = None
    total_mw: float
    renewable_mw: float


class Co2Point(BaseModel):
    timestamp: datetime
    zone: str
    co2_g_per_kwh: float | None = None
    total_mw: float


class GenerationResponse(BaseModel):
    raw: list[GenerationPoint]
    by_category: list[GenerationCategoryPoint]
    renewable_share: list[RenewableSharePoint]
    co2_intensity: list[Co2Point]
    generated_at: datetime


# ── WebSocket payloads ────────────────────────────────────────────────────────

class WsPriceUpdate(BaseModel):
    type: Literal["price_update"] = "price_update"
    new_points: list[PricePoint]
    latest_per_zone: dict[str, PricePoint]
    alerts: AlertSummary


class WsHello(BaseModel):
    type: Literal["hello"] = "hello"
    server_time: datetime
    poll_seconds: float
