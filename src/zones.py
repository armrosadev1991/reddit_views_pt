"""Central registry of every bidding zone the pipeline knows about.

A single source of truth shared by:
  • the simulator/producer (which EICs to fetch from ENTSO-E)
  • the Spark Silver job (the set of accepted zone codes)
  • the API services (ENTSO-E lookups, schema)
  • indirectly the React app via /api/generation/meta

Notes on bidding zones vs. countries:
  • IT-N is the Italian "North" bidding zone; the country shape on the map
    still shows the whole of Italy. That's an intentional simplification.
  • DE-LU is the combined Germany + Luxembourg zone (single EIC).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Zone:
    code: str                  # short code we use in topic names / Delta columns
    eic: str                   # ENTSO-E EIC identifier
    display_name: str          # human-friendly label
    color: str                 # default chart color
    country_id: str            # ISO numeric, used by world-atlas TopoJSON


ZONES: list[Zone] = [
    Zone("PT",    "10YPT-REN------W", "Portugal",            "#1abc9c", "620"),
    Zone("ES",    "10YES-REE------0", "Spain",               "#e74c3c", "724"),
    Zone("FR",    "10YFR-RTE------C", "France",              "#3aa0ff", "250"),
    Zone("DE_LU", "10Y1001A1001A82H", "Germany–Luxembourg",  "#f39c12", "276"),
    Zone("IT_N",  "10Y1001A1001A73I", "Italy (North)",       "#f1c40f", "380"),
    Zone("NL",    "10YNL----------L", "Netherlands",         "#9b59b6", "528"),
    Zone("BE",    "10YBE----------2", "Belgium",             "#e84393", "056"),
]

ZONE_CODES: list[str] = [z.code for z in ZONES]
ZONE_BY_CODE: dict[str, Zone] = {z.code: z for z in ZONES}
ZONE_EIC_MAP: dict[str, str] = {z.code: z.eic for z in ZONES}
ZONE_COUNTRY_IDS: dict[str, str] = {z.code: z.country_id for z in ZONES}

KAFKA_TOPIC_FOR_ZONE: dict[str, str] = {
    z.code: f"energy.prices.{z.code}" for z in ZONES
}
ZONE_FROM_KAFKA_TOPIC: dict[str, str] = {v: k for k, v in KAFKA_TOPIC_FOR_ZONE.items()}
