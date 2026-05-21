"""Generation-mix endpoints, fetched live from ENTSO-E (A75)."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query

from src.api.schemas import GenerationResponse
from src.api.services import entsoe as svc

router = APIRouter(prefix="/api/generation", tags=["generation"])


@router.get("", response_model=GenerationResponse)
def get_generation(
    hours_back: int = Query(48, ge=1, le=720),
):
    """Generation per source for PT + ES, with derived renewable share and CO₂ intensity."""
    try:
        raw = svc.fetch_both_zones(hours_back=hours_back)
    except svc.ENTSOEError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    by_cat = svc.aggregate_by_category(raw)
    renew = svc.renewable_share(raw)
    co2 = svc.co2_intensity(raw)

    def _records(df, dt_cols=("timestamp",)):
        if df.empty:
            return []
        out = []
        for r in df.to_dict(orient="records"):
            for c in dt_cols:
                if c in r and hasattr(r[c], "to_pydatetime"):
                    r[c] = r[c].to_pydatetime()
            out.append(r)
        return out

    return GenerationResponse(
        raw=_records(raw),
        by_category=_records(by_cat),
        renewable_share=_records(renew),
        co2_intensity=_records(co2),
        generated_at=datetime.now(tz=timezone.utc),
    )


@router.get("/meta")
def get_meta():
    """Static lookups the frontend uses for labels, colors, and CO₂ factors."""
    return {
        "psr_types": svc.PSR_TYPES,
        "co2_factors": svc.CO2_FACTORS_KG_PER_MWH,
        "renewable_categories": sorted(svc.RENEWABLE_CATEGORIES),
    }
