"""Run from the project root: python3 scripts/probe_batches.py"""
import asyncio
import json
import sys

sys.path[:0] = ['backend', 'backend/vendor']
from city.batches import Batches, DemoProvider
from city.simulation import CitySimulation


class Faults:
    def __init__(self):
        self.calls = 0

    async def generate(self, group, *, day):
        self.calls += 1
        if self.calls == 1:
            raise RuntimeError('probe')
        if self.calls == 2:
            await asyncio.sleep(1)
        return {}


def probe():
    sim = CitySimulation(42, 120)
    try:
        run = sim._loop.run_until_complete
        demo = Batches(DemoProvider())
        result = run(demo.run(sim))
        assert result['calls'] == 4 and result['planned'] == 120
        changed = sum(h.next_plan['slots'] != h.schedule for h in sim.humans)
        assert changed and all(h.next_plan['version'] == 1 for h in sim.humans)
        repeat = run(demo.run(sim))
        assert repeat['calls'] == 0
        sim.run(288)
        failures = run(Batches(Faults(), limit=3, timeout=.05).run(sim))
        events = [e['reason'] for e in sim.events if e['type'] == 'cognition_fallback']
        assert events == ['provider', 'timeout', 'invalid', 'budget']
        assert all(h.next_plan['day'] == 0 and h.plan_version == 1 for h in sim.humans)
        sim.run(288)
        assert sim.tick_no == 576
        return dict(seed=42, demo=result, changed=changed, same_day_repeat=repeat,
                    fault_injection=failures, fallback_events=events, ticks=sim.tick_no)
    finally:
        sim._loop.close()


if __name__ == '__main__':
    print(json.dumps(probe(), indent=2))
