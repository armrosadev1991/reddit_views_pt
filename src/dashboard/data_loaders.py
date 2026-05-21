"""Cached data loaders shared by all dashboard pages."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.dashboard.theme import GOLD_PATH, REFRESH_INTERVAL_SECONDS


@st.cache_data(ttl=REFRESH_INTERVAL_SECONDS, show_spinner=False)
def load_gold() -> pd.DataFrame:
    """Read the Gold Delta table — hourly price analytics with z-score and spread."""
    from deltalake import DeltaTable

    dt = DeltaTable(GOLD_PATH)
    df = dt.to_pandas()
    df["window_start"] = pd.to_datetime(df["window_start"], utc=True)
    df["window_end"] = pd.to_datetime(df["window_end"], utc=True)
    df["avg_price_eur_mwh"] = df["avg_price_eur_mwh"].astype(float)
    df["pt_es_spread"] = df["pt_es_spread"].astype(float)
    return df.sort_values("window_start").reset_index(drop=True)
