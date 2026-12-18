"""Run redacted LLM health/L1/L2 evidence when CITY_LLM_* is configured."""
from __future__ import annotations

import asyncio
import json
import os
import sys

from city.api import create_app
from city.simulation import CitySimulation
from fastapi.testclient import TestClient


def main() -> int:
    required = ("CITY_LLM_BASE_URL", "CITY_LLM_API_KEY", "CITY_LLM_MODEL")
    missing = [name for name in required if not os.getenv(name)]
    if missing:
        print(json.dumps({"status": "blocked", "missing": missing}, ensure_ascii=False))
        return 2
    sim = CitySimulation(seed=20261217, count=30)
    client = TestClient(create_app(sim))
    health = client.get("/healthz").json()
    if not health.get("llm"):
        print(json.dumps({"status": "blocked", "healthz": {"llm": False, "model": health.get("model")}}, ensure_ascii=False))
        return 2
    # Planning is invoked by /advance at the start of a simulation day.
    planned = client.post("/advance", params={"ticks": 73}).json()
    dialogue = next((event for event in reversed(sim.events) if event.get("type") == "dialogue"), None)
    l1 = next((event for event in reversed(sim.events) if event.get("type") == "cognition_audit" and event.get("level") == "L1"), None)
    print(json.dumps({
        "status": "ok",
        "healthz": {"llm": health.get("llm"), "model": health.get("model")},
        "plan": {"agents": len(planned.get("agents", [])), "planned": l1.get("planned", 0) if l1 else 0,
                 "fallbacks": l1.get("fallbacks", 0) if l1 else 0, "provider": planned.get("provider")},
        "dialogue": {"type": dialogue.get("type"), "level": dialogue.get("level"),
                     "text": dialogue.get("text", ""), "fallback": dialogue.get("fallback", False)} if dialogue else {"status": "not-triggered"},
        "redacted": True,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
