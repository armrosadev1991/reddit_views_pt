"""
Prices — deep-dive page.

Detailed view of day-ahead prices from the Gold Delta table:
  • full price timeline PT vs ES
  • hour-of-day price profile
  • day × hour heatmap
  • PT/ES spread bars
  • distribution histogram
  • full alert history
"""

from __future__ import annotations

import time

import streamlit as st

from src.dashboard import charts, theme
from src.dashboard.data_loaders import load_gold

theme.setup_page("Prices", icon="💶")

st.title("💶 Prices — deep dive")
st.caption("Day-ahead price analytics from the Gold Delta table · auto-refreshes every 30 s")

try:
    df = load_gold()
except Exception as exc:
    st.warning(f"Gold table not ready yet — waiting for data. ({exc})")
    time.sleep(5)
    st.rerun()

# ── KPI row ───────────────────────────────────────────────────────────────────
latest = df.groupby("zone_code").last().reset_index()
pt_row = latest[latest["zone_code"] == "PT"]
es_row = latest[latest["zone_code"] == "ES"]
alerts = df[df["alert_type"] != "NONE"]

c1, c2, c3, c4, c5, c6 = st.columns(6)
with c1:
    val = pt_row["avg_price_eur_mwh"].values[0] if not pt_row.empty else None
    st.metric("PT latest", f"€{val:.2f}" if val is not None else "—")
with c2:
    val = es_row["avg_price_eur_mwh"].values[0] if not es_row.empty else None
    st.metric("ES latest", f"€{val:.2f}" if val is not None else "—")
with c3:
    spread = pt_row["pt_es_spread"].values[0] if not pt_row.empty else None
    st.metric("Spread", f"€{spread:.2f}" if spread is not None else "—")
with c4:
    st.metric("Alerts (total)", len(alerts))
with c5:
    pt_prices = df[df["zone_code"] == "PT"]["avg_price_eur_mwh"]
    st.metric("PT mean (window)", f"€{pt_prices.mean():.2f}" if not pt_prices.empty else "—")
with c6:
    es_prices = df[df["zone_code"] == "ES"]["avg_price_eur_mwh"]
    st.metric("ES mean (window)", f"€{es_prices.mean():.2f}" if not es_prices.empty else "—")

st.divider()

# ── Price line ────────────────────────────────────────────────────────────────
st.subheader("Hourly avg price")
st.altair_chart(charts.price_line(df, height=320), use_container_width=True)

# ── Side-by-side: hour-of-day profile + distribution ─────────────────────────
left, right = st.columns(2)
with left:
    st.subheader("Hour-of-day profile")
    st.caption("Average price by hour — reveals daily peaks (morning/evening) and the solar midday dip.")
    st.altair_chart(charts.hour_of_day_profile(df, height=260), use_container_width=True)

with right:
    st.subheader("Price distribution")
    st.caption("How often each price band shows up in the window.")
    st.altair_chart(charts.price_histogram(df, height=260), use_container_width=True)

st.divider()

# ── Heatmap ───────────────────────────────────────────────────────────────────
st.subheader("Day × hour price heatmap")
st.caption("Hot cells = expensive hours. Use it to spot recurring peak windows by zone.")
st.altair_chart(charts.price_heatmap(df, height=260), use_container_width=True)

st.divider()

# ── Spread ────────────────────────────────────────────────────────────────────
st.subheader("PT − ES spread")
st.caption("Difference in €/MWh between zones each hour. Red dashed lines mark the ±€15 alert threshold.")
st.altair_chart(charts.spread_bars(df, threshold=15.0, height=260), use_container_width=True)

st.divider()

# ── Alerts ────────────────────────────────────────────────────────────────────
st.subheader("Anomaly alerts — full history")

if alerts.empty:
    st.success("No anomalies in the current window.")
else:
    f1, f2 = st.columns([1, 3])
    with f1:
        zone_filter = st.multiselect(
            "Zone", options=sorted(alerts["zone_code"].unique()),
            default=sorted(alerts["zone_code"].unique()),
        )
    with f2:
        type_filter = st.multiselect(
            "Alert type", options=sorted(alerts["alert_type"].unique()),
            default=sorted(alerts["alert_type"].unique()),
        )
    view = alerts[alerts["zone_code"].isin(zone_filter) & alerts["alert_type"].isin(type_filter)]

    cols = ["window_start", "zone_code", "avg_price_eur_mwh", "price_zscore", "pt_es_spread", "alert_type"]
    st.dataframe(
        view[cols].sort_values("window_start", ascending=False).reset_index(drop=True),
        use_container_width=True,
        height=320,
    )

with st.expander("Raw Gold table"):
    st.dataframe(
        df.sort_values("window_start", ascending=False).reset_index(drop=True),
        use_container_width=True,
    )

# ── Auto-refresh ──────────────────────────────────────────────────────────────
time.sleep(theme.REFRESH_INTERVAL_SECONDS)
st.rerun()
