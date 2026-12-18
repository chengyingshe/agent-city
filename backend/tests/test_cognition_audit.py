from city.api import create_app
from city.simulation import CitySimulation
from fastapi.testclient import TestClient


def test_advance_publishes_l1_audit_and_l2_dialogue_metadata():
    sim = CitySimulation(seed=11, count=30)
    with TestClient(create_app(sim)) as client:
        response = client.post('/advance', params={'ticks': 73})
        assert response.status_code == 200
        payload = response.json()
        assert payload['metrics']['l1_audit']
        assert payload['metrics']['l2_audit']
        assert any(event['type'] == 'dialogue' for event in payload['events'])
