from city.batches import Batches, DemoProvider
from city.simulation import CitySimulation


def test_next_plan_consumed_then_expired():
    sim=CitySimulation(42,6)
    sim._loop.run_until_complete(Batches(DemoProvider()).run(sim))
    sim.run(193)
    assert sim.humans[1].place=='cafe'
    sim.run(288)
    assert sim.humans[1].place=='bar'
