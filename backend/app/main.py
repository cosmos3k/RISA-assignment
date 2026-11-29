"""SponsorOS FastAPI app. Serves the API and (if built) the React frontend from one origin."""
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .api import access, active, copilot, historical, planner
from .config import FRONTEND_DIST, strategy
from . import database
from .database import db, init_schema, rows
from .services import historical as H
from .services import seed

def _warm():
    """Pre-load the in-memory snapshots (and the DB pool) in the background so the first visitor gets a fast page. Failures are harmless."""
    try:
        from .services import analytics as A
        with db() as c:
            A.Ctx(c)
        H.summary()
    except Exception:
        pass


@asynccontextmanager
async def lifespan(_app):
    _startup()
    threading.Thread(target=_warm, daemon=True, name="sponsoros-warmup").start()
    yield
    database.close_pool()


app = FastAPI(title="SponsorOS API", version="1.0", lifespan=lifespan,
              description="Sponsorship Growth Center. Structured, reusable services for dashboards and a future AI copilot.")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"], allow_methods=["*"], allow_headers=["*"])


def _startup():
    """Idempotent: creates tables, imports the workbook once, seeds the demo once. Never resets existing data."""
    init_schema()
    H.import_workbook(force=False)
    with db() as c:
        seed.seed_active(c, reset=False)


app.middleware("http")(access.write_guard)
app.include_router(access.router)
app.include_router(active.router)
app.include_router(historical.router)
app.include_router(planner.router)
app.include_router(copilot.router)


@app.get("/api/health")
def health():
    """Reports which database back-end is active (never the connection details) and whether it answers."""
    ok = database.ping()
    return {"status": "ok" if ok else "degraded", "database": database.BACKEND, "database_ok": ok}


@app.get("/api/config")
def config():
    return strategy()


@app.get("/api/methodology")
def methodology():
    with db() as c:
        return {"validation": H.validation_report(), "deprioritized_check": H.deprioritized_check(), "config": strategy(),
                "historical_kpis": H.summary()["kpis"],
                "counts": {t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ["h_brands", "h_contacts", "h_campaigns", "h_interactions", "h_qualification", "h_opportunities", "h_opp_history", "h_activations"]}}


if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        if path.startswith("api/"):
            raise HTTPException(404, "Not found")
        f = FRONTEND_DIST / path
        if path and f.is_file():
            return FileResponse(f)
        # index.html must never be cached, otherwise a browser can keep running a stale build
        return FileResponse(FRONTEND_DIST / "index.html", headers={"Cache-Control": "no-cache, no-store, must-revalidate"})
