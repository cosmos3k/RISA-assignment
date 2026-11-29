"""Growth Planner (what-if model from Slide 1) + saved scenarios."""
import json

from fastapi import APIRouter

from ..config import today_iso
from ..database import db, next_id, rows
from ..schemas import models as S
from ..services import forecasting as FC
from . import crud

router = APIRouter(prefix="/api/planner", tags=["planner"])


@router.get("/presets")
def presets():
    return {"base": FC.preset("base"), "stretch": FC.preset("stretch")}


@router.post("/calc")
def calc(body: S.ScenarioInputs):
    return FC.scenario(body.model_dump())


@router.get("/scenarios")
def list_scenarios():
    with db() as c:
        return [{**r, "inputs": json.loads(r["inputs"]), "results": json.loads(r["results"] or "{}")} for r in rows(c, "SELECT * FROM a_scenarios ORDER BY created_at DESC, id DESC")]


@router.post("/scenarios")
def save_scenario(body: S.ScenarioSave):
    inputs = body.inputs.model_dump()
    with db() as c:
        sid = next_id(c, "a_scenarios", "SCN")
        crud.insert(c, "a_scenarios", {"id": sid, "name": body.name, "inputs": json.dumps(inputs), "results": json.dumps(FC.scenario(inputs)), "created_at": today_iso()})
        return {"id": sid}


@router.delete("/scenarios/{sid}")
def delete_scenario(sid: str):
    with db() as c:
        crud.need(c, "a_scenarios", sid, "scenario")
        c.execute("DELETE FROM a_scenarios WHERE id=?", (sid,))
        return {"ok": True}
