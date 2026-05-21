"""
Energy Monitor — Overview page.

This is the home page of the multi-page Streamlit app. It combines
price signals from the Gold Delta layer with live generation-mix data
pulled from the ENTSO-E API, giving an at-a-glance snapshot of the
Iberian electricity market.

Other pages:
  pages/1_Prices.py          — deep-dive price charts and anomalies
  pages/2_Generation_Mix.py  — generation by source, renewables, CO₂

Auto-refreshes every 30 seconds.
"""

from __future__ import annotations

import time

import pandas as pd
import streamlit as st

from src.dashboard import charts, theme
from src.dashboard.data_loaders import load_gold
from src.dashboard.entsoe_client import (
    ENTSOEError,
    co2_intensity,
    fetch_generation_both_zones,
    renewable_share,
)

theme.setup_page("Overview", icon="⚡")

# ── Header ────────────────────────────────────────────────────────────────────
st.title("⚡ Real-Time Energy Monitor")
st.caption(
    "Live snapshot of the Iberian electricity market — "
    "day-ahead prices from the Lakehouse pipeline, generation mix from ENTSO-E API · auto-refreshes every 30 s"
)

# ── Load data ─────────────────────────────────────────────────────────────────
try:
    price_df = load_gold()
except Exception as exc:
    st.warning(f"Gold table not ready yet — waiting for data. ({exc})")
    time.sleep(5)
    st.rerun()

try:
    gen_df = fetch_generation_both_zones(hours_back=24)
    gen_error = None
except ENTSOEError as exc:
    gen_df = pd.DataFrame()
    gen_error = str(exc)

# ── Headline KPI strip ────────────────────────────────────────────────────────
latest_prices = price_df.groupby("zone_code").last().reset_index()
pt_row = latest_prices[latest_prices["zone_code"] == "PT"]
es_row = latest_prices[latest_prices["zone_code"] == "ES"]

renew_df = renewable_share(gen_df)
co2_df = co2_intensity(gen_df)

current_renew = {}
current_co2 = {}
current_total = {}
for zone in ("PT", "ES"):
    z_renew = renew_df[renew_df["zone"] == zone].sort_values("timestamp")
    z_co2 = co2_df[co2_df["zone"] == zone].sort_values("timestamp")
    if not z_renew.empty:
        current_renew[zone] = float(z_renew["renewable_pct"].iloc[-1])
        current_total[zone] = float(z_renew["total_mw"].iloc[-1])
    if not z_co2.empty:
        current_co2[zone] = float(z_co2["co2_g_per_kwh"].iloc[-1])


def _fmt(v: float | None, suffix: str = "", decimals: int = 2) -> str:
    if v is None or pd.isna(v):
        return "—"
    return f"{v:.{decimals}f}{suffix}"


c1, c2, c3, c4, c5, c6 = st.columns(6)
with c1:
    st.metric(
        "PT price",
        _fmt(pt_row["avg_price_eur_mwh"].values[0] if not pt_row.empty else None, " €/MWh"),
    )
with c2:
    st.metric(
        "ES price",
        _fmt(es_row["avg_price_eur_mwh"].values[0] if not es_row.empty else None, " €/MWh"),
    )
with c3:
    spread = pt_row["pt_es_spread"].values[0] if not pt_row.empty else None
    st.metric("PT − ES spread", _fmt(spread, " €/MWh") if spread is not None else "—")
with c4:
    alerts = price_df[price_df["alert_type"] != "NONE"]
    st.metric("Active alerts", len(alerts))
with c5:
    # Combined renewable share across both zones, weighted by generation volume
    if current_renew:
        total_mw = sum(current_total.values())
        weighted = sum(current_renew[z] * current_total[z] for z in current_renew) / total_mw if total_mw else 0
        st.metric("Renewable share (Iberia)", _fmt(weighted, " %", 1))
    else:
        st.metric("Renewable share (Iberia)", "—")
with c6:
    if current_co2:
        total_mw = sum(current_total.values())
        weighted = sum(current_co2[z] * current_total[z] for z in current_co2) / total_mw if total_mw else 0
        st.metric("CO₂ intensity", _fmt(weighted, " g/kWh", 0))
    else:
        st.metric("CO₂ intensity", "—")

st.divider()

# ── Map + price sparkline side by side ───────────────────────────────────────
left, right = st.columns([1, 2])

with left:
    st.subheader("Iberian Peninsula")
    st.altair_chart(charts.iberia_map(height=280), use_container_width=True)

with right:
    st.subheader("Recent prices")
    st.altair_chart(charts.price_line(price_df, height=280), use_container_width=True)

st.divider()

# ── Generation snapshot ───────────────────────────────────────────────────────
st.subheader("Live generation snapshot")
if gen_error:
    st.error(
        f"Couldn't load generation data from ENTSO-E: {gen_error}\n\n"
        "Check that `ENTSOE_SECURITY_TOKEN` is set on the dashboard container and that the token is activated."
    )
elif gen_df.empty:
    st.info("No generation data returned yet — the ENTSO-E API may not yet have data for this hour. Try again in a few minutes.")
else:
    g1, g2 = st.columns(2)
    with g1:
        st.altair_chart(charts.generation_donut(gen_df, "PT", height=260), use_container_width=True)
    with g2:
        st.altair_chart(charts.generation_donut(gen_df, "ES", height=260), use_container_width=True)

    st.subheader("Renewable share — last 24 h")
    st.altair_chart(charts.renewable_share_line(renew_df, height=240), use_container_width=True)

st.divider()

# ── Alert summary ─────────────────────────────────────────────────────────────
st.subheader("Recent anomaly alerts")
if alerts.empty:
    st.success("No anomalies detected in the recent window.")
else:
    cols = ["window_start", "zone_code", "avg_price_eur_mwh", "price_zscore", "pt_es_spread", "alert_type"]
    st.dataframe(
        alerts[cols].sort_values("window_start", ascending=False).head(10).reset_index(drop=True),
        use_container_width=True,
    )
    st.caption("See the **Prices** page for the full alert history and deep-dive charts.")

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### Navigation")
    st.markdown(
        "- **Overview** (this page)\n"
        "- **Prices** — heatmap, distribution, full alert history\n"
        "- **Generation Mix** — by source, forecasting, CO₂ intensity"
    )
    st.divider()
    st.markdown("### Data sources")
    st.markdown(
        "- **Prices** — Bronze→Silver→Gold pipeline (Kafka + Spark + Delta)\n"
        "- **Generation** — live ENTSO-E API (cached 15 min)"
    )
    st.divider()
    st.caption(f"Page auto-refreshes every {theme.REFRESH_INTERVAL_SECONDS} s.")

# ── Auto-refresh ──────────────────────────────────────────────────────────────
time.sleep(theme.REFRESH_INTERVAL_SECONDS)
st.rerun()
