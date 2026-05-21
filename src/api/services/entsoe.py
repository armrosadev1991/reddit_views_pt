"""ENTSO-E REST client for the API service (no Streamlit dependency).

Mirrors src/dashboard/entsoe_client.py but uses functools.lru_cache instead
of @st.cache_data so the FastAPI process owns the cache.
"""

from __future__ import annotations

import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

import pandas as pd
import requests

from src.api.config import settings
from src.zones import ZONE_CODES, ZONE_EIC_MAP

ZONE_EIC = dict(ZONE_EIC_MAP)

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

CO2_FACTORS_KG_PER_MWH: dict[str, float] = {
    "biomass": 230, "fossil_coal": 1000, "fossil_gas": 490, "fossil_oil": 720,
    "geothermal": 38, "hydro": 0, "marine": 0, "nuclear": 0,
    "other_renewable": 0, "solar": 0, "waste": 700, "wind": 0, "other": 500,
}

RENEWABLE_CATEGORIES = {
    "biomass", "hydro", "marine", "other_renewable",
    "solar", "wind", "geothermal",
}

_BASE_URL = "https://web-api.tp.entsoe.eu/api"

# Tiny in-process TTL cache so repeated /api/generation calls don't hammer ENTSO-E.
_CACHE: dict[tuple, tuple[float, pd.DataFrame]] = {}
_CACHE_TTL_SECONDS = 900


class ENTSOEError(RuntimeError):
    pass


def _fmt(dt: datetime) -> str:
    return dt.strftime("%Y%m%d%H%M")


def _fetch(params: dict) -> str:
    if not settings.entsoe_token:
        raise ENTSOEError("ENTSOE_SECURITY_TOKEN is not configured.")
    params = {**params, "securityToken": settings.entsoe_token}
    resp = requests.get(_BASE_URL, params=params, timeout=30)
    if resp.status_code != 200:
        raise ENTSOEError(f"ENTSO-E {resp.status_code}: {resp.text[:300]}")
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
    if res.startswith("PT") and res.endswith("M"):
        return timedelta(minutes=int(res[2:-1]))
    if res == "PT1H":
        return timedelta(hours=1)
    return timedelta(hours=1)


def fetch_generation_per_type(
    zone: str,
    period_start: datetime,
    period_end: datetime,
) -> pd.DataFrame:
    """Fetch actual generation per production type (A75) for one zone."""
    key = (zone, period_start, period_end)
    now = time.time()
    cached = _CACHE.get(key)
    if cached and now - cached[0] < _CACHE_TTL_SECONDS:
        return cached[1].copy()

    xml_text = _fetch({
        "documentType": "A75",
        "processType": "A16",
        "in_Domain": ZONE_EIC[zone],
        "periodStart": _fmt(period_start),
        "periodEnd": _fmt(period_end),
    })
    df = _parse_generation_xml(xml_text, zone)
    _CACHE[key] = (now, df.copy())
    return df


def _parse_generation_xml(xml_text: str, zone: str) -> pd.DataFrame:
    root = ET.fromstring(xml_text)
    rows: list[dict] = []

    for ts in _findall_any_ns(root, "TimeSeries"):
        psr_code = None
        psr_node = _find_any_ns(ts, "MktPSRType")
        if psr_node is not None:
            psr_el = _find_any_ns(psr_node, "psrType")
            psr_code = psr_el.text if psr_el is not None else None
        if psr_code is None or psr_code not in PSR_TYPES:
            continue
        meta = PSR_TYPES[psr_code]

        in_dom = _find_any_ns(ts, "inBiddingZone_Domain.mRID")
        is_consumption = in_dom is None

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
                qty = float(qty_el.text)
                if is_consumption:
                    qty = -qty
                ts_dt = start + step * (int(pos_el.text) - 1)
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
    df = (
        df.set_index("timestamp")
          .groupby(["zone", "psr_type", "label", "category"])
          .resample("1h")["mw"].mean()
          .reset_index()
    )
    return df.dropna(subset=["mw"])


def fetch_all_zones(hours_back: int, zones: list[str] | None = None) -> pd.DataFrame:
    end = datetime.now(tz=timezone.utc).replace(minute=0, second=0, microsecond=0)
    start = end - timedelta(hours=hours_back)
    frames = []
    for zone in zones or ZONE_CODES:
        try:
            frames.append(fetch_generation_per_type(zone, start, end))
        except ENTSOEError:
            # Some bidding zones (eg. IT-North) don't always publish A75 for all
            # production types. Skip the zone but keep going.
            continue
    if not frames:
        return pd.DataFrame(columns=["timestamp", "zone", "psr_type", "label", "category", "mw"])
    return pd.concat(frames, ignore_index=True)


# Back-compat alias for the previous callsite.
fetch_both_zones = fetch_all_zones


def renewable_share(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["timestamp", "zone", "renewable_pct", "total_mw", "renewable_mw"])
    d = df.copy()
    d["is_renewable"] = d["category"].isin(RENEWABLE_CATEGORIES)
    d["mw_pos"] = d["mw"].clip(lower=0)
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
    if df.empty:
        return pd.DataFrame(columns=["timestamp", "zone", "category", "mw"])
    d = df.copy()
    d["mw"] = d["mw"].clip(lower=0)
    return (
        d.groupby(["zone", "timestamp", "category"])["mw"]
         .sum()
         .reset_index()
    )
