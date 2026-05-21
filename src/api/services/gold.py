"""Gold Delta table reader + alert summary helpers."""

from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd

from src.api.config import settings
from src.api.schemas import AlertSummary, PricePoint


def _safe(value, transform=lambda x: x):
    if value is None or pd.isna(value):
        return None
    try:
        return transform(value)
    except (TypeError, ValueError):
        return None


def read_gold() -> pd.DataFrame:
    """Read the Gold Delta table as a sorted pandas DataFrame.

    Returns an empty DataFrame (with the right columns) when the table
    doesn't exist yet so the API can still respond.
    """
    from deltalake import DeltaTable

    try:
        dt = DeltaTable(settings.gold_path)
        df = dt.to_pandas()
    except Exception:
        return pd.DataFrame(columns=[
            "window_start", "window_end", "zone_code",
            "avg_price_eur_mwh", "min_price_eur_mwh", "max_price_eur_mwh",
            "price_zscore", "is_price_spike", "pt_es_spread", "alert_type",
        ])

    if df.empty:
        return df

    df["window_start"] = pd.to_datetime(df["window_start"], utc=True)
    df["window_end"] = pd.to_datetime(df["window_end"], utc=True)
    for col in ("avg_price_eur_mwh", "min_price_eur_mwh", "max_price_eur_mwh",
                "price_zscore", "pt_es_spread"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    if "alert_type" in df.columns:
        df["alert_type"] = df["alert_type"].fillna("NONE").astype(str)
    if "is_price_spike" in df.columns:
        df["is_price_spike"] = df["is_price_spike"].fillna(False).astype(bool)
    return df.sort_values("window_start").reset_index(drop=True)


def df_to_points(df: pd.DataFrame) -> list[PricePoint]:
    if df.empty:
        return []
    out: list[PricePoint] = []
    for r in df.to_dict(orient="records"):
        out.append(PricePoint(
            window_start=r["window_start"].to_pydatetime() if hasattr(r["window_start"], "to_pydatetime") else r["window_start"],
            window_end=r["window_end"].to_pydatetime() if hasattr(r["window_end"], "to_pydatetime") else r["window_end"],
            zone_code=r["zone_code"],
            avg_price_eur_mwh=float(r["avg_price_eur_mwh"]),
            min_price_eur_mwh=_safe(r.get("min_price_eur_mwh"), float),
            max_price_eur_mwh=_safe(r.get("max_price_eur_mwh"), float),
            price_zscore=_safe(r.get("price_zscore"), float),
            is_price_spike=_safe(r.get("is_price_spike"), bool),
            pt_es_spread=_safe(r.get("pt_es_spread"), float),
            alert_type=r.get("alert_type", "NONE") or "NONE",
        ))
    return out


def alert_summary(df: pd.DataFrame) -> AlertSummary:
    if df.empty or "alert_type" not in df.columns:
        return AlertSummary(total=0, by_type={}, by_zone={}, latest=None)
    a = df[df["alert_type"] != "NONE"]
    if a.empty:
        return AlertSummary(total=0, by_type={}, by_zone={}, latest=None)
    return AlertSummary(
        total=int(len(a)),
        by_type=a["alert_type"].value_counts().to_dict(),
        by_zone=a["zone_code"].value_counts().to_dict(),
        latest=a["window_start"].max().to_pydatetime(),
    )


def latest_per_zone(df: pd.DataFrame) -> dict[str, PricePoint]:
    if df.empty:
        return {}
    latest = df.sort_values("window_start").groupby("zone_code").last().reset_index()
    return {row.zone_code: row for row in df_to_points(latest)}


def max_window_start(df: pd.DataFrame) -> datetime | None:
    if df.empty or "window_start" not in df.columns:
        return None
    ts = df["window_start"].max()
    if pd.isna(ts):
        return None
    return ts.to_pydatetime().astimezone(timezone.utc)
