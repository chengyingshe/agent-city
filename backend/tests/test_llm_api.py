from fastapi.testclient import TestClient

from city.api import create_app
from city.simulation import CitySimulation


def test_healthz_reports_configured_provider_without_key(monkeypatch):
    monkeypatch.setenv("CITY_LLM_BASE_URL", "https://provider.invalid/v1")
    monkeypatch.setenv("CITY_LLM_API_KEY", "secret-test-only")
    monkeypatch.setenv("CITY_LLM_MODEL", "city-test-model")
    with TestClient(create_app(CitySimulation(seed=7, count=2))) as client:
        health = client.get("/healthz").json()
        assert health == {"ok": True, "llm": True, "model": "city-test-model"}
        assert "secret" not in str(health)
