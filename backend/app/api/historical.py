"""Historical (CampusFest 2025) read-only API. No write endpoints exist for h_* data."""
from fastapi import APIRouter, HTTPException, Query

from ..database import db, rows
from ..services import historical as H

router = APIRouter(prefix="/api/historical", tags=["historical"])
Cut = Query(None, description="YYYY-MM-DD; end of that day in Asia/Kolkata. Defaults to last covered day.")


@router.get("/summary")
def summary(cutoff: str | None = Cut):
    return H.summary(cutoff)


@router.get("/campaigns")
def campaigns(cutoff: str | None = Cut):
    return {"campaigns": H.campaigns(cutoff), "deprioritized_check": H.deprioritized_check(cutoff)}


@router.get("/brands")
def brands(search: str = "", cutoff: str | None = Cut):
    return H.brands(search, cutoff)


@router.get("/brands/{brand_id}")
def brand(brand_id: str, cutoff: str | None = Cut):
    r = H.brand_detail(brand_id, cutoff)
    if not r:
        raise HTTPException(404, "Brand not found")
    return r


@router.get("/opportunities")
def opps(cutoff: str | None = Cut):
    return H.opportunities(cutoff)


@router.get("/opportunities/{oid}/history")
def opp_history(oid: str, cutoff: str | None = Cut):
    return H.opportunity_history(oid, cutoff)


@router.get("/timeline")
def timeline(cutoff: str | None = Cut):
    return H.timeline(cutoff)


@router.get("/validation")
def validation():
    return H.validation_report()


@router.get("/activations")
def activations():
    with db() as c:
        return rows(c, "SELECT * FROM h_activations")
