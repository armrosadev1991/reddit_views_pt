"""Price + alert endpoints, served from the Gold Delta table."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Query

from src.api.schemas import PricesResponse
from src.api.services.gold import (
    alert_summary,
    df_to_points,
    latest_per_zone,
    read_gold,
)

router = APIRouter(prefix="/api/prices", tags=["prices"])


@router.get("", response_model=PricesResponse)
def get_prices(
    zone: str | None = Query(None, description="Filter to a single zone (PT or ES)"),
    limit: int | None = Query(None, ge=1, le=10_000),
) -> PricesResponse:
    """Return Gold price analytics, latest-per-zone snapshot, and alert summary."""
    df = read_gold()
    if zone:
        df = df[df["zone_code"] == zone.upper()]
    if limit is not None and not df.empty:
        df = df.tail(limit)
    return PricesResponse(
        points=df_to_points(df),
        latest_per_zone=latest_per_zone(df),
        alerts=alert_summary(df),
        generated_at=datetime.now(tz=timezone.utc),
    )


@router.get("/alerts")
def get_alerts(
    zone: str | None = Query(None),
    limit: int = Query(200, ge=1, le=10_000),
):
    df = read_gold()
    if df.empty:
        return {"alerts": [], "summary": alert_summary(df)}
    df = df[df["alert_type"] != "NONE"]
    if zone:
        df = df[df["zone_code"] == zone.upper()]
    df = df.sort_values("window_start", ascending=False).head(limit)
    return {
        "alerts": df_to_points(df),
        "summary": alert_summary(df),
    }
