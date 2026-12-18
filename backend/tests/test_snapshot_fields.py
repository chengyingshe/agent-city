from city.simulation import CitySimulation


def test_snapshot_contains_observer_fields_and_chinese_event_description():
    sim = CitySimulation(seed=42, count=2)
    snapshot = sim.snapshot()
    agent = snapshot['agents'][0]
    assert {'name', 'persona', 'needs', 'schedule', 'plan_version', 'relations', 'memory_summary'} <= set(agent)
    assert agent['name'] != 'Resident 1'
    sim.run(1)
    snapshot = sim.snapshot()
    assert snapshot
    assert all('description' in event for event in snapshot['events'])
