from fastapi.testclient import TestClient
from city.api import create_app


def test_observer():
    with TestClient(create_app()) as client:
        initial = client.get('/snapshot').json()
        assert len(initial['agents']) == 120
        assert client.post('/advance?ticks=289').status_code == 422
        snap = client.post('/advance?ticks=217').json()
        assert snap['clock']['tick']==217
        assert snap['metrics']['chains'] and snap['metrics']['batches']<=16
        events = client.get('/events').json()
        assert any(e.get('action')=='arrival' for e in events)
        assert client.get('/snapshot').json()==snap
        print('tick',snap['clock']['tick'],'metrics',snap['metrics'],'events',len(events))
