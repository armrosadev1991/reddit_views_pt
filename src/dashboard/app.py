"""
Streamlit dashboard for the Gold layer of the Real-Time Energy Monitor.

Reads the Gold Delta table directly (no Spark needed — uses deltalake + pandas)
and displays hourly prices, anomaly flags, and the PT/ES spread.

Auto-refreshes every 30 seconds.
"""

import os
import time

import altair as alt
import pandas as pd
import streamlit as st

DATA_ROOT = os.environ.get("DATA_ROOT", "/data")
GOLD_PATH = f"{DATA_ROOT}/gold/price_analytics"
REFRESH_INTERVAL = 30  # seconds

# Shared zone colours — used in map, price chart and spread chart
PT_COLOR = "#27ae60"
ES_COLOR = "#c0392b"


st.set_page_config(
    page_title="Energy Monitor",
    page_icon="⚡",
    layout="wide",
)

st.title("⚡ Real-Time Energy Monitor")
st.caption("Gold layer — PT & ES day-ahead prices · auto-refreshes every 30 s")

# ── Iberian Peninsula map ─────────────────────────────────────────────────────
_topo = "https://cdn.jsdelivr.net/npm/world-atlas@2/countries-110m.json"
_source = alt.topo_feature(_topo, "countries")

_background = alt.Chart(_source).mark_geoshape(
    fill="#dce9f5", stroke="#b0c4d8", strokeWidth=0.4
)

_iberia = (
    alt.Chart(_source)
    .mark_geoshape(stroke="white", strokeWidth=1.5)
    .transform_calculate(zone="datum.id == 620 ? 'PT' : datum.id == 724 ? 'ES' : null")
    .transform_filter("datum.zone != null")
    .encode(
        color=alt.Color(
            "zone:N",
            scale=alt.Scale(domain=["PT", "ES"], range=[PT_COLOR, ES_COLOR]),
            legend=alt.Legend(title="Zone"),
        ),
        tooltip=[alt.Tooltip("zone:N", title="Country")],
    )
)

st.altair_chart(
    (_background + _iberia)
    .project(type="mercator", scale=1800, center=[-4, 40])
    .properties(height=260),
    use_container_width=True,
)


@st.cache_data(ttl=REFRESH_INTERVAL)
def load_gold() -> pd.DataFrame:
    from deltalake import DeltaTable
    dt = DeltaTable(GOLD_PATH)
    df = dt.to_pandas()
    df["window_start"] = pd.to_datetime(df["window_start"], utc=True)
    df["window_end"] = pd.to_datetime(df["window_end"], utc=True)
    df["avg_price_eur_mwh"] = df["avg_price_eur_mwh"].astype(float)
    df["pt_es_spread"] = df["pt_es_spread"].astype(float)
    return df.sort_values("window_start")


try:
    df = load_gold()
except Exception as exc:
    st.warning(f"Gold table not ready yet — waiting for data. ({exc})")
    time.sleep(5)
    st.rerun()

# ── KPI row ──────────────────────────────────────────────────────────────────
latest = df.groupby("zone_code").last().reset_index()
col1, col2, col3, col4 = st.columns(4)

pt_row = latest[latest["zone_code"] == "PT"]
es_row = latest[latest["zone_code"] == "ES"]

with col1:
    val = pt_row["avg_price_eur_mwh"].values[0] if not pt_row.empty else None
    st.metric("PT latest avg price", f"€{val:.2f}/MWh" if val is not None else "—")

with col2:
    val = es_row["avg_price_eur_mwh"].values[0] if not es_row.empty else None
    st.metric("ES latest avg price", f"€{val:.2f}/MWh" if val is not None else "—")

with col3:
    spread = pt_row["pt_es_spread"].values[0] if not pt_row.empty else None
    st.metric("PT/ES spread", f"€{spread:.2f}/MWh" if spread is not None else "—")

with col4:
    alerts = df[df["alert_type"] != "NONE"]
    st.metric("Active alerts", len(alerts))

st.divider()

# ── Price chart ───────────────────────────────────────────────────────────────
st.subheader("Hourly avg price — PT vs ES")

price_chart = (
    alt.Chart(df)
    .mark_line(point=True)
    .encode(
        x=alt.X("window_start:T", title="Hour"),
        y=alt.Y("avg_price_eur_mwh:Q", title="Avg price (€/MWh)"),
        color=alt.Color(
            "zone_code:N",
            scale=alt.Scale(domain=["PT", "ES"], range=[PT_COLOR, ES_COLOR]),
            legend=alt.Legend(title="Zone"),
        ),
        tooltip=[
            alt.Tooltip("window_start:T", title="Hour", format="%Y-%m-%d %H:%M"),
            alt.Tooltip("zone_code:N", title="Zone"),
            alt.Tooltip("avg_price_eur_mwh:Q", title="Avg price €/MWh", format=".2f"),
        ],
    )
    .properties(height=280)
)

st.altair_chart(price_chart, use_container_width=True)

# ── PT/ES Spread ──────────────────────────────────────────────────────────────
st.subheader("PT / ES price spread (€/MWh)")
st.caption("How much PT and ES prices differ each hour. Red bars = spread alert (> €15/MWh).")

SPREAD_THRESHOLD = 15.0

spread_df = (
    df[df["zone_code"] == "PT"][["window_start", "pt_es_spread"]]
    .dropna()
    .reset_index(drop=True)
)
spread_df["color"] = spread_df["pt_es_spread"].apply(
    lambda x: "#e74c3c" if x > SPREAD_THRESHOLD else "#3498db"
)

spread_chart = (
    alt.Chart(spread_df)
    .mark_bar()
    .encode(
        x=alt.X("window_start:T", title="Hour"),
        y=alt.Y("pt_es_spread:Q", title="Spread (€/MWh)"),
        color=alt.Color("color:N", scale=None, legend=None),
        tooltip=[
            alt.Tooltip("window_start:T", title="Hour", format="%Y-%m-%d %H:%M"),
            alt.Tooltip("pt_es_spread:Q", title="Spread €/MWh", format=".2f"),
        ],
    )
    .properties(height=250)
)

threshold_line = (
    alt.Chart(pd.DataFrame({"y": [SPREAD_THRESHOLD]}))
    .mark_rule(color="red", strokeDash=[6, 3], strokeWidth=1.5)
    .encode(y="y:Q")
)

st.altair_chart(spread_chart + threshold_line, use_container_width=True)

# ── Alerts table ──────────────────────────────────────────────────────────────
st.subheader("Anomaly alerts")

if alerts.empty:
    st.success("No anomalies detected.")
else:
    display_cols = ["window_start", "zone_code", "avg_price_eur_mwh", "price_zscore", "pt_es_spread", "alert_type"]
    st.dataframe(
        alerts[display_cols]
        .sort_values("window_start", ascending=False)
        .reset_index(drop=True),
        use_container_width=True,
    )

# ── Full Gold table ───────────────────────────────────────────────────────────
with st.expander("Full Gold table"):
    st.dataframe(df.sort_values("window_start", ascending=False).reset_index(drop=True), use_container_width=True)

# ── Auto-refresh ──────────────────────────────────────────────────────────────
time.sleep(REFRESH_INTERVAL)
st.rerun()
