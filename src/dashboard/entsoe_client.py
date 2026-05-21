"""
ENTSO-E Transparency Platform REST client for the dashboard.

Fetches actual generation per production type (A75) and day-ahead prices
(A44) directly from the API, returns pandas DataFrames, and caches results
via Streamlit so the API isn't hammered on every rerun.

Token comes from the ENTSOE_SECURITY_TOKEN env var.
"""

from __future__ import annotations

import os
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

import pandas as pd
import requests
import streamlit as st

ZONE_EIC = {
    "PT": "10YPT-REN------W",
    "ES": "10YES-REE------0",
}

# ENTSO-E PsrType codes → human-friendly label + category (used for colors & CO2)
PSR_TYPES: dict[str, dict[str, str]] = {
    "B01": {"label": "Biomass", "category": "biomass"},
    "B02": {"label": "Fossil Brown Coal / Lignite", "category": "fossil_coal"},
    "B03": {"label": "Fossil Coal-derived Gas", "category": "fossil_gas"},
    "B04": {"label": "Fossil Gas", "category": "fossil_gas"},
    "B05": {"label": "Fossil Hard Coal", "category": "fossil_coal"},
    "B06": {"label": "Fossil Oil", "category": "fossil_oil"},
    "B07": {"label": "Fossil Oil Shale", "category": "fossil_oil"},
    "B08": {"label": "Fossil Peat", "category": "fossil_coal"},
    "B09": {"label": "Geothermal", "category": "geothermal"},
    "B10": {"label": "Hydro Pumped Storage", "category": "hydro"},
    "B11": {"label": "Hydro Run-of-river", "category": "hydro"},
    "B12": {"label": "Hydro Reservoir", "category": "hydro"},
    "B13": {"label": "Marine", "category": "marine"},
    "B14": {"label": "Nuclear", "category": "nuclear"},
    "B15": {"label": "Other Renewable", "category": "other_renewable"},
    "B16": {"label": "Solar", "category": "solar"},
    "B17": {"label": "Waste", "category": "waste"},
    "B18": {"label": "Wind Offshore", "category": "wind"},
    "B19": {"label": "Wind Onshore", "category": "wind"},
    "B20": {"label": "Other", "category": "other"},
}

# kg CO2 per MWh of electricity generated, by category.
# Operational lifecycle emissions, IPCC AR5 median values (rounded).
CO2_FACTORS_KG_PER_MWH: dict[str, float] = {
    "biomass": 230,
    "fossil_coal": 1000,
    "fossil_gas": 490,
    "fossil_oil": 720,
    "geothermal": 38,
    "hydro": 0,
    "marine": 0,
    "nuclear": 0,
    "other_renewable": 0,
    "solar": 0,
    "waste": 700,
    "wind": 0,
    "other": 500,
}

RENEWABLE_CATEGORIES = {"biomass", "hydro", "marine", "other_renewable", "solar", "wind", "geothermal"}

# Visual colors per category — used by chart helpers.
CATEGORY_COLORS: dict[str, str] = {
    "solar": "#f1c40f",
    "wind": "#3498db",
    "hydro": "#1abc9c",
    "nuclear": "#9b59b6",
    "fossil_gas": "#e67e22",
    "fossil_coal": "#34495e",
    "fossil_oil": "#7f8c8d",
    "biomass": "#27ae60",
    "geothermal": "#c0392b",
    "marine": "#16a085",
    "other_renewable": "#2ecc71",
    "waste": "#95a5a6",
    "other": "#bdc3c7",
}

_BASE_URL = "https://web-api.tp.entsoe.eu/api"
_NS = "urn:iec62325.351:tc57wg16:451-6:generationloaddocument:3:0"
_NS_PRICE = "urn:iec62325.351:tc57wg16:451-3:publicationdocument:7:3"


class ENTSOEError(RuntimeError):
    pass


def _token() -> str:
    tok = os.environ.get("ENTSOE_SECURITY_TOKEN", "").strip()
    if not tok:
        raise ENTSOEError("ENTSOE_SECURITY_TOKEN is not set on the dashboard container.")
    return tok


def _fmt(dt: datetime) -> str:
    return dt.strftime("%Y%m%d%H%M")


def _fetch(params: dict) -> str:
    params = {**params, "securityToken": _token()}
    resp = requests.get(_BASE_URL, params=params, timeout=30)
    if resp.status_code != 200:
        raise ENTSOEError(f"ENTSO-E API {resp.status_code}: {resp.text[:300]}")
    return resp.text


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[1] if "}" in tag else tag


def _findall_any_ns(parent: ET.Element, name: str) -> list[ET.Element]:
    return [el for el in parent if _strip_ns(el.tag) == name]


def _find_any_ns(parent: ET.Element, name: str) -> ET.Element | None:
    found = _findall_any_ns(parent, name)
    return found[0] if found else None


def _parse_iso(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def _resolution_to_timedelta(res: str) -> timedelta:
    # ENTSO-E uses ISO-8601 durations like PT15M, PT30M, PT60M
    if res.startswith("PT") and res.endswith("M"):
        return timedelta(minutes=int(res[2:-1]))
    if res == "PT1H":
        return timedelta(hours=1)
    return timedelta(hours=1)


# ──────────────────────────────────────────────────────────────────────────────
# Public API
# ──────────────────────────────────────────────────────────────────────────────

@st.cache_data(ttl=900, show_spinner=False)
def fetch_generation_per_type(
    zone: str,
    period_start: datetime,
    period_end: datetime,
) -> pd.DataFrame:
    """
    Fetch actual generation per production type (A75) for one zone.

    Returns a long-format DataFrame with columns:
      timestamp, zone, psr_type, label, category, mw
    """
    xml_text = _fetch({
        "documentType": "A75",
        "processType": "A16",
        "in_Domain": ZONE_EIC[zone],
        "periodStart": _fmt(period_start),
        "periodEnd": _fmt(period_end),
    })
    return _parse_generation_xml(xml_text, zone)


def _parse_generation_xml(xml_text: str, zone: str) -> pd.DataFrame:
    root = ET.fromstring(xml_text)
    rows: list[dict] = []

    for ts in _findall_any_ns(root, "TimeSeries"):
        mrid_el = _find_any_ns(ts, "MktPSRType")
        psr_code = None
        if mrid_el is not None:
            psr = _find_any_ns(mrid_el, "psrType")
            psr_code = psr.text if psr is not None else None
        if psr_code is None or psr_code not in PSR_TYPES:
            continue
        meta = PSR_TYPES[psr_code]

        in_dom = _find_any_ns(ts, "inBiddingZone_Domain.mRID")
        is_consumption = in_dom is None  # only inBiddingZone present means generation

        for period in _findall_any_ns(ts, "Period"):
            interval = _find_any_ns(period, "timeInterval")
            if interval is None:
                continue
            start_el = _find_any_ns(interval, "start")
            if start_el is None or start_el.text is None:
                continue
            start = _parse_iso(start_el.text)
            res_el = _find_any_ns(period, "resolution")
            step = _resolution_to_timedelta(res_el.text if res_el is not None else "PT60M")

            for point in _findall_any_ns(period, "Point"):
                pos_el = _find_any_ns(point, "position")
                qty_el = _find_any_ns(point, "quantity")
                if pos_el is None or qty_el is None:
                    continue
                pos = int(pos_el.text)
                qty = float(qty_el.text)
                if is_consumption:
                    qty = -qty
                ts_dt = start + step * (pos - 1)
                rows.append({
                    "timestamp": ts_dt,
                    "zone": zone,
                    "psr_type": psr_code,
                    "label": meta["label"],
                    "category": meta["category"],
                    "mw": qty,
                })

    if not rows:
        return pd.DataFrame(columns=["timestamp", "zone", "psr_type", "label", "category", "mw"])

    df = pd.DataFrame(rows)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    # Resample sub-hourly resolutions to hourly average per (psr_type, label, category).
    df = (
        df.set_index("timestamp")
          .groupby(["zone", "psr_type", "label", "category"])
          .resample("1h")["mw"].mean()
          .reset_index()
    )
    df = df.dropna(subset=["mw"])
    return df


def fetch_generation_both_zones(hours_back: int = 24) -> pd.DataFrame:
    """Convenience: fetch the last `hours_back` hours of generation for PT and ES."""
    end = datetime.now(tz=timezone.utc).replace(minute=0, second=0, microsecond=0)
    start = end - timedelta(hours=hours_back)
    frames = []
    for zone in ("PT", "ES"):
        try:
            frames.append(fetch_generation_per_type(zone, start, end))
        except ENTSOEError as exc:
            st.warning(f"Generation fetch failed for {zone}: {exc}")
    if not frames:
        return pd.DataFrame(columns=["timestamp", "zone", "psr_type", "label", "category", "mw"])
    return pd.concat(frames, ignore_index=True)


def renewable_share(df: pd.DataFrame) -> pd.DataFrame:
    """
    From a long-format generation DataFrame, compute % renewable per (zone, timestamp).
    Returns DataFrame with columns: timestamp, zone, renewable_pct, total_mw, renewable_mw.
    """
    if df.empty:
        return pd.DataFrame(columns=["timestamp", "zone", "renewable_pct", "total_mw", "renewable_mw"])
    d = df.copy()
    d["is_renewable"] = d["category"].isin(RENEWABLE_CATEGORIES)
    d["mw_pos"] = d["mw"].clip(lower=0)  # ignore consumption / negative dispatch
    agg = (
        d.groupby(["zone", "timestamp"])
         .apply(lambda g: pd.Series({
             "total_mw": g["mw_pos"].sum(),
             "renewable_mw": g.loc[g["is_renewable"], "mw_pos"].sum(),
         }), include_groups=False)
         .reset_index()
    )
    agg["renewable_pct"] = (agg["renewable_mw"] / agg["total_mw"].replace(0, pd.NA)) * 100
    return agg


def co2_intensity(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute average operational CO2 intensity (gCO2/kWh = kgCO2/MWh) per (zone, timestamp).
    Returns DataFrame with columns: timestamp, zone, co2_g_per_kwh, total_mw.
    """
    if df.empty:
        return pd.DataFrame(columns=["timestamp", "zone", "co2_g_per_kwh", "total_mw"])
    d = df.copy()
    d["mw_pos"] = d["mw"].clip(lower=0)
    d["co2_kg"] = d.apply(
        lambda r: r["mw_pos"] * CO2_FACTORS_KG_PER_MWH.get(r["category"], 0),
        axis=1,
    )
    agg = (
        d.groupby(["zone", "timestamp"])
         .apply(lambda g: pd.Series({
             "total_mw": g["mw_pos"].sum(),
             "total_co2_kg": g["co2_kg"].sum(),
         }), include_groups=False)
         .reset_index()
    )
    agg["co2_g_per_kwh"] = agg["total_co2_kg"] / agg["total_mw"].replace(0, pd.NA)
    return agg[["timestamp", "zone", "co2_g_per_kwh", "total_mw"]]


def aggregate_by_category(df: pd.DataFrame) -> pd.DataFrame:
    """Collapse psr_types into broader categories per (zone, timestamp)."""
    if df.empty:
        return pd.DataFrame(columns=["timestamp", "zone", "category", "mw"])
    d = df.copy()
    d["mw"] = d["mw"].clip(lower=0)
    return (
        d.groupby(["zone", "timestamp", "category"])["mw"]
         .sum()
         .reset_index()
    )
