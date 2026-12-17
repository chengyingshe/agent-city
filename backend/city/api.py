"""Optional FastAPI adapter for the in-memory simulation state."""
from __future__ import annotations

try:
    from fastapi import FastAPI
except ImportError:  # pragma: no cover
    FastAPI = None

from .simulation import CitySimulation


def create_app(simulation: CitySimulation | None = None):
    if FastAPI is None:
        raise RuntimeError("install fastapi to use the HTTP adapter")
    sim = simulation or CitySimulation(seed=20261217)
    app = FastAPI(title="Agent City")

    @app.get("/healthz")
    def healthz():
        return {"ok": True, "llm": False}

    @app.get("/snapshot")
    def snapshot():
        return sim.snapshot()

    @app.get("/events")
    def events():
        return sim.events[-200:]

    return app
