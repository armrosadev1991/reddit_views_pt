"""Reusable Altair chart builders used across the dashboard pages."""

from __future__ import annotations

import altair as alt
import pandas as pd

from src.dashboard import theme
from src.dashboard.entsoe_client import CATEGORY_COLORS, PSR_TYPES

CATEGORY_ORDER = [
    "nuclear", "hydro", "wind", "solar", "biomass", "geothermal", "marine",
    "other_renewable", "fossil_gas", "fossil_coal", "fossil_oil", "waste", "other",
]

CATEGORY_LABELS: dict[str, str] = {
    "solar": "Solar", "wind": "Wind", "hydro": "Hydro", "nuclear": "Nuclear",
    "fossil_gas": "Gas", "fossil_coal": "Coal / Lignite", "fossil_oil": "Oil",
    "biomass": "Biomass", "geothermal": "Geothermal", "marine": "Marine",
    "other_renewable": "Other Renewable", "waste": "Waste", "other": "Other",
}


def _category_scale() -> alt.Scale:
    return alt.Scale(
        domain=CATEGORY_ORDER,
        range=[CATEGORY_COLORS[c] for c in CATEGORY_ORDER],
    )


def _zone_scale() -> alt.Scale:
    return alt.Scale(domain=["PT", "ES"], range=[theme.PT_COLOR, theme.ES_COLOR])


# ── Iberia map ───────────────────────────────────────────────────────────────

def iberia_map(height: int = 260) -> alt.Chart:
    topo = "https://cdn.jsdelivr.net/npm/world-atlas@2/countries-110m.json"
    source = alt.topo_feature(topo, "countries")

    background = alt.Chart(source).mark_geoshape(
        fill="#dce9f5", stroke="#b0c4d8", strokeWidth=0.4
    )
    iberia = (
        alt.Chart(source)
        .mark_geoshape(stroke="white", strokeWidth=1.5)
        .transform_calculate(zone="datum.id == 620 ? 'PT' : datum.id == 724 ? 'ES' : null")
        .transform_filter("datum.zone != null")
        .encode(
            color=alt.Color(
                "zone:N",
                scale=_zone_scale(),
                legend=alt.Legend(title="Zone"),
            ),
            tooltip=[alt.Tooltip("zone:N", title="Country")],
        )
    )
    return (background + iberia).project(
        type="mercator", scale=1800, center=[-4, 40]
    ).properties(height=height)


# ── Price charts ─────────────────────────────────────────────────────────────

def price_line(df: pd.DataFrame, height: int = 280) -> alt.Chart:
    return (
        alt.Chart(df)
        .mark_line(point=alt.OverlayMarkDef(size=40, filled=True))
        .encode(
            x=alt.X("window_start:T", title="Hour"),
            y=alt.Y("avg_price_eur_mwh:Q", title="Avg price (€/MWh)"),
            color=alt.Color("zone_code:N", scale=_zone_scale(), legend=alt.Legend(title="Zone")),
            tooltip=[
                alt.Tooltip("window_start:T", title="Hour", format="%Y-%m-%d %H:%M"),
                alt.Tooltip("zone_code:N", title="Zone"),
                alt.Tooltip("avg_price_eur_mwh:Q", title="€/MWh", format=".2f"),
            ],
        )
        .properties(height=height)
    )


def spread_bars(df: pd.DataFrame, threshold: float = 15.0, height: int = 250) -> alt.LayerChart:
    spread_df = df[df["zone_code"] == "PT"][["window_start", "pt_es_spread"]].dropna().copy()
    spread_df["color"] = spread_df["pt_es_spread"].apply(
        lambda x: theme.ACCENT_RED if abs(x) > threshold else theme.ACCENT_BLUE
    )
    bars = (
        alt.Chart(spread_df)
        .mark_bar()
        .encode(
            x=alt.X("window_start:T", title="Hour"),
            y=alt.Y("pt_es_spread:Q", title="PT − ES spread (€/MWh)"),
            color=alt.Color("color:N", scale=None, legend=None),
            tooltip=[
                alt.Tooltip("window_start:T", title="Hour", format="%Y-%m-%d %H:%M"),
                alt.Tooltip("pt_es_spread:Q", title="Spread €/MWh", format=".2f"),
            ],
        )
        .properties(height=height)
    )
    rule_pos = alt.Chart(pd.DataFrame({"y": [threshold]})).mark_rule(
        color=theme.ACCENT_RED, strokeDash=[6, 3]
    ).encode(y="y:Q")
    rule_neg = alt.Chart(pd.DataFrame({"y": [-threshold]})).mark_rule(
        color=theme.ACCENT_RED, strokeDash=[6, 3]
    ).encode(y="y:Q")
    return bars + rule_pos + rule_neg


def price_heatmap(df: pd.DataFrame, height: int = 240) -> alt.Chart:
    """Hour-of-day × day-of-month heatmap of avg price, faceted by zone."""
    d = df.copy()
    d["hour"] = d["window_start"].dt.hour
    d["day"] = d["window_start"].dt.strftime("%Y-%m-%d")
    return (
        alt.Chart(d)
        .mark_rect()
        .encode(
            x=alt.X("hour:O", title="Hour of day"),
            y=alt.Y("day:O", title="Day", sort="descending"),
            color=alt.Color(
                "avg_price_eur_mwh:Q",
                title="€/MWh",
                scale=alt.Scale(scheme="inferno"),
            ),
            tooltip=[
                alt.Tooltip("day:N", title="Day"),
                alt.Tooltip("hour:O", title="Hour"),
                alt.Tooltip("zone_code:N", title="Zone"),
                alt.Tooltip("avg_price_eur_mwh:Q", title="€/MWh", format=".2f"),
            ],
        )
        .properties(height=height)
        .facet(column=alt.Column("zone_code:N", title=None, sort=["PT", "ES"]))
    )


def price_histogram(df: pd.DataFrame, height: int = 220) -> alt.Chart:
    return (
        alt.Chart(df)
        .mark_bar(opacity=0.7)
        .encode(
            x=alt.X(
                "avg_price_eur_mwh:Q",
                bin=alt.Bin(maxbins=40),
                title="€/MWh",
            ),
            y=alt.Y("count():Q", title="Hours", stack=None),
            color=alt.Color("zone_code:N", scale=_zone_scale(), legend=alt.Legend(title="Zone")),
            tooltip=[
                alt.Tooltip("zone_code:N", title="Zone"),
                alt.Tooltip("count():Q", title="Hours"),
            ],
        )
        .properties(height=height)
    )


def hour_of_day_profile(df: pd.DataFrame, height: int = 240) -> alt.Chart:
    """Average price by hour-of-day per zone — reveals the duck-curve."""
    d = df.copy()
    d["hour"] = d["window_start"].dt.hour
    return (
        alt.Chart(d)
        .mark_line(point=True)
        .encode(
            x=alt.X("hour:O", title="Hour of day (UTC)"),
            y=alt.Y("mean(avg_price_eur_mwh):Q", title="Avg €/MWh"),
            color=alt.Color("zone_code:N", scale=_zone_scale(), legend=alt.Legend(title="Zone")),
            tooltip=[
                alt.Tooltip("hour:O", title="Hour"),
                alt.Tooltip("zone_code:N", title="Zone"),
                alt.Tooltip("mean(avg_price_eur_mwh):Q", title="Avg €/MWh", format=".2f"),
            ],
        )
        .properties(height=height)
    )


# ── Generation charts ────────────────────────────────────────────────────────

def generation_stacked_area(df: pd.DataFrame, zone: str, height: int = 320) -> alt.Chart:
    """Stacked area of generation MW by category for one zone."""
    d = df[df["zone"] == zone].copy()
    if d.empty:
        return alt.Chart(pd.DataFrame({"x": [], "y": []})).mark_area()
    d["category_label"] = d["category"].map(CATEGORY_LABELS).fillna(d["category"])
    return (
        alt.Chart(d)
        .mark_area(opacity=0.85)
        .encode(
            x=alt.X("timestamp:T", title="Hour"),
            y=alt.Y("mw:Q", title="MW", stack="zero"),
            color=alt.Color(
                "category:N",
                title="Source",
                scale=_category_scale(),
                sort=CATEGORY_ORDER,
            ),
            order=alt.Order("category:N", sort="ascending"),
            tooltip=[
                alt.Tooltip("timestamp:T", title="Hour", format="%Y-%m-%d %H:%M"),
                alt.Tooltip("category_label:N", title="Source"),
                alt.Tooltip("mw:Q", title="MW", format=",.0f"),
            ],
        )
        .properties(height=height, title=f"{zone} generation by source")
    )


def generation_donut(df: pd.DataFrame, zone: str, height: int = 280) -> alt.Chart:
    """Donut chart of latest-hour generation by category for one zone."""
    d = df[df["zone"] == zone].copy()
    if d.empty:
        return alt.Chart(pd.DataFrame({"x": []})).mark_arc()
    latest_ts = d["timestamp"].max()
    snap = d[d["timestamp"] == latest_ts].copy()
    snap["category_label"] = snap["category"].map(CATEGORY_LABELS).fillna(snap["category"])
    total = snap["mw"].sum()
    snap["share"] = snap["mw"] / total * 100 if total else 0

    return (
        alt.Chart(snap)
        .mark_arc(innerRadius=70, outerRadius=110, stroke="white", strokeWidth=2)
        .encode(
            theta=alt.Theta("mw:Q", stack=True),
            color=alt.Color(
                "category:N",
                scale=_category_scale(),
                sort=CATEGORY_ORDER,
                legend=alt.Legend(title="Source"),
            ),
            order=alt.Order("category:N"),
            tooltip=[
                alt.Tooltip("category_label:N", title="Source"),
                alt.Tooltip("mw:Q", title="MW", format=",.0f"),
                alt.Tooltip("share:Q", title="Share %", format=".1f"),
            ],
        )
        .properties(height=height, title=f"{zone} — current mix")
    )


def renewable_share_line(df: pd.DataFrame, height: int = 240) -> alt.Chart:
    if df.empty:
        return alt.Chart(pd.DataFrame({"x": []})).mark_line()
    return (
        alt.Chart(df)
        .mark_line(point=True)
        .encode(
            x=alt.X("timestamp:T", title="Hour"),
            y=alt.Y("renewable_pct:Q", title="% renewable", scale=alt.Scale(domain=[0, 100])),
            color=alt.Color("zone:N", scale=_zone_scale(), legend=alt.Legend(title="Zone")),
            tooltip=[
                alt.Tooltip("timestamp:T", title="Hour", format="%Y-%m-%d %H:%M"),
                alt.Tooltip("zone:N", title="Zone"),
                alt.Tooltip("renewable_pct:Q", title="% renewable", format=".1f"),
                alt.Tooltip("total_mw:Q", title="Total MW", format=",.0f"),
            ],
        )
        .properties(height=height)
    )


def co2_intensity_line(df: pd.DataFrame, height: int = 240) -> alt.Chart:
    if df.empty:
        return alt.Chart(pd.DataFrame({"x": []})).mark_line()
    return (
        alt.Chart(df)
        .mark_line(point=True)
        .encode(
            x=alt.X("timestamp:T", title="Hour"),
            y=alt.Y("co2_g_per_kwh:Q", title="gCO₂ / kWh"),
            color=alt.Color("zone:N", scale=_zone_scale(), legend=alt.Legend(title="Zone")),
            tooltip=[
                alt.Tooltip("timestamp:T", title="Hour", format="%Y-%m-%d %H:%M"),
                alt.Tooltip("zone:N", title="Zone"),
                alt.Tooltip("co2_g_per_kwh:Q", title="gCO₂ / kWh", format=".0f"),
            ],
        )
        .properties(height=height)
    )


def top_sources_bars(df: pd.DataFrame, zone: str, height: int = 260) -> alt.Chart:
    """Latest-hour MW per psr_type for one zone, horizontal bars."""
    d = df[df["zone"] == zone].copy()
    if d.empty:
        return alt.Chart(pd.DataFrame({"x": []})).mark_bar()
    latest_ts = d["timestamp"].max()
    snap = d[d["timestamp"] == latest_ts].copy()
    snap = snap[snap["mw"] > 0].sort_values("mw", ascending=False)
    snap["pretty"] = snap["psr_type"].map({k: v["label"] for k, v in PSR_TYPES.items()})
    return (
        alt.Chart(snap)
        .mark_bar()
        .encode(
            y=alt.Y("pretty:N", title=None, sort="-x"),
            x=alt.X("mw:Q", title="MW"),
            color=alt.Color(
                "category:N",
                scale=_category_scale(),
                sort=CATEGORY_ORDER,
                legend=None,
            ),
            tooltip=[
                alt.Tooltip("pretty:N", title="Source"),
                alt.Tooltip("mw:Q", title="MW", format=",.0f"),
            ],
        )
        .properties(height=height, title=f"{zone} — sources right now")
    )
