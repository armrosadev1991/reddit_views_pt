"""
Generation Mix — deep-dive page.

Live generation data pulled from the ENTSO-E API (A75 — Actual Generation
per Production Type), shown for Portugal and Spain.

What's here:
  • KPI strip: total generation, renewable %, CO₂ intensity
  • Per-zone donut of current mix and bar chart of sources
  • Stacked area of generation by category over the selected window
  • Renewable share line (% renewable over time)
  • CO₂ operational intensity line (gCO₂/kWh)
  • Source-by-source detail table
"""

from __future__ import annotations

import time

import pandas as pd
import streamlit as st

from src.dashboard import charts, theme
from src.dashboard.entsoe_client import (
    CO2_FACTORS_KG_PER_MWH,
    ENTSOEError,
    PSR_TYPES,
    RENEWABLE_CATEGORIES,
    aggregate_by_category,
    co2_intensity,
    fetch_generation_both_zones,
    renewable_share,
)

theme.setup_page("Generation Mix", icon="🔋")

st.title("🔋 Generation Mix")
st.caption(
    "Live electricity generation by source from the ENTSO-E Transparency Platform · "
    "data cached 15 min — refresh interval longer than other pages"
)

# ── Controls ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### Window")
    hours_back = st.slider(
        "Hours of history to load",
        min_value=6, max_value=168, value=48, step=6,
        help="How far back to pull generation data. Longer windows are slower to load but cached for 15 min.",
    )
    st.divider()
    st.markdown("### CO₂ factors (kg/MWh)")
    st.caption("Operational lifecycle, IPCC AR5 medians. Adjust here for sensitivity analysis.")
    overrides = {}
    for cat, default in sorted(CO2_FACTORS_KG_PER_MWH.items()):
        overrides[cat] = st.number_input(
            cat, value=float(default), step=10.0, min_value=0.0, max_value=2000.0,
        )
    # Apply overrides for this run only
    for cat, val in overrides.items():
        CO2_FACTORS_KG_PER_MWH[cat] = val

# ── Fetch ─────────────────────────────────────────────────────────────────────
try:
    df_raw = fetch_generation_both_zones(hours_back=hours_back)
except ENTSOEError as exc:
    st.error(
        f"Couldn't load generation data from ENTSO-E: {exc}\n\n"
        "Check that `ENTSOE_SECURITY_TOKEN` is set on the dashboard container."
    )
    st.stop()

if df_raw.empty:
    st.info(
        "No generation data returned by ENTSO-E yet. "
        "The platform usually has a 1–2 hour lag for actual generation. Try widening the window or refreshing in a few minutes."
    )
    st.stop()

df_cat = aggregate_by_category(df_raw)
renew_df = renewable_share(df_raw)
co2_df = co2_intensity(df_raw)


# ── Latest-hour KPIs ──────────────────────────────────────────────────────────
def _latest(d: pd.DataFrame, zone: str, col: str) -> float | None:
    z = d[d["zone"] == zone].sort_values("timestamp")
    if z.empty:
        return None
    return float(z[col].iloc[-1])


def _fmt(v: float | None, suffix: str = "", decimals: int = 0) -> str:
    if v is None or pd.isna(v):
        return "—"
    return f"{v:,.{decimals}f}{suffix}"


c1, c2, c3, c4, c5, c6 = st.columns(6)
with c1:
    st.metric("PT total gen", _fmt(_latest(renew_df, "PT", "total_mw"), " MW"))
with c2:
    st.metric("ES total gen", _fmt(_latest(renew_df, "ES", "total_mw"), " MW"))
with c3:
    st.metric("PT renewable", _fmt(_latest(renew_df, "PT", "renewable_pct"), " %", 1))
with c4:
    st.metric("ES renewable", _fmt(_latest(renew_df, "ES", "renewable_pct"), " %", 1))
with c5:
    st.metric("PT CO₂", _fmt(_latest(co2_df, "PT", "co2_g_per_kwh"), " g/kWh"))
with c6:
    st.metric("ES CO₂", _fmt(_latest(co2_df, "ES", "co2_g_per_kwh"), " g/kWh"))

st.divider()

# ── Current mix per zone ──────────────────────────────────────────────────────
st.subheader("Current generation mix")
mix_l, mix_r = st.columns(2)
with mix_l:
    st.altair_chart(charts.generation_donut(df_cat, "PT", height=280), use_container_width=True)
with mix_r:
    st.altair_chart(charts.generation_donut(df_cat, "ES", height=280), use_container_width=True)

# ── Top sources (latest hour) ─────────────────────────────────────────────────
st.subheader("Sources right now")
src_l, src_r = st.columns(2)
with src_l:
    st.altair_chart(charts.top_sources_bars(df_raw, "PT", height=300), use_container_width=True)
with src_r:
    st.altair_chart(charts.top_sources_bars(df_raw, "ES", height=300), use_container_width=True)

st.divider()

# ── Stacked area by category over time ────────────────────────────────────────
st.subheader("Generation by source over time")
area_l, area_r = st.columns(2)
with area_l:
    st.altair_chart(charts.generation_stacked_area(df_cat, "PT", height=320), use_container_width=True)
with area_r:
    st.altair_chart(charts.generation_stacked_area(df_cat, "ES", height=320), use_container_width=True)

st.divider()

# ── Renewable share + CO₂ over time ───────────────────────────────────────────
st.subheader("Renewable share — % of generation that's clean")
st.caption(
    f"Renewable = {', '.join(sorted(RENEWABLE_CATEGORIES))}. "
    "Negative-MW slots (pumped-storage charging) are excluded from totals."
)
st.altair_chart(charts.renewable_share_line(renew_df, height=260), use_container_width=True)

st.subheader("CO₂ operational intensity")
st.caption("Weighted average emission factor across the current generation mix.")
st.altair_chart(charts.co2_intensity_line(co2_df, height=260), use_container_width=True)

st.divider()

# ── Detail table ──────────────────────────────────────────────────────────────
with st.expander("Per-source detail (latest hour)"):
    if df_raw.empty:
        st.write("No data.")
    else:
        latest_ts = df_raw["timestamp"].max()
        snap = df_raw[df_raw["timestamp"] == latest_ts].copy()
        snap["renewable"] = snap["category"].isin(RENEWABLE_CATEGORIES)
        snap["co2_kg_per_mwh"] = snap["category"].map(CO2_FACTORS_KG_PER_MWH).fillna(0)
        snap["co2_kg_hour"] = snap["mw"].clip(lower=0) * snap["co2_kg_per_mwh"]
        snap["psr_label"] = snap["psr_type"].map({k: v["label"] for k, v in PSR_TYPES.items()})
        cols = ["zone", "psr_label", "category", "mw", "renewable", "co2_kg_per_mwh", "co2_kg_hour"]
        st.dataframe(
            snap[cols].sort_values(["zone", "mw"], ascending=[True, False]).reset_index(drop=True),
            use_container_width=True,
        )

# ── Auto-refresh ──────────────────────────────────────────────────────────────
# Generation page refreshes less aggressively because the ENTSO-E API has a
# multi-minute publishing cadence and we cache responses for 15 min anyway.
REFRESH = 5 * 60  # 5 minutes
st.caption(f"Page refreshes every {REFRESH // 60} min.")
time.sleep(REFRESH)
st.rerun()
