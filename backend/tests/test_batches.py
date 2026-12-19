import asyncio
import sys
sys.path.insert(0, "backend")
from city.batches import Batches, DemoProvider
from city.simulation import CitySimulation


def test_batches_injects_versioned_read_only_plans():
    sim = CitySimulation(42, 4)
    result = sim._loop.run_until_complete(Batches(DemoProvider()).run(sim))
    assert result["agents"] == 4
    assert result["planned"] == 4
    assert all(h.plan_version == 1 for h in sim.humans)
    assert all(h.next_plan["day"] == 0 for h in sim.humans)
    assert all(h.next_plan["version"] == h.plan_version for h in sim.humans)
    assert all(slot["start"] % 5 == 0 and slot["end"] % 5 == 0 for h in sim.humans for slot in h.next_plan["slots"])


def test_batches_accepts_provider_failure_without_tick_mutation():
    class Failing:
        def generate(self, groups, *, day):
            raise RuntimeError("forced")
    sim = CitySimulation(42, 2)
    result = sim._loop.run_until_complete(Batches(Failing()).run(sim))
    assert result["fallbacks"] == 1
    assert all(h.plan_version == 0 for h in sim.humans)
    assert sim.tick_no == 0


def test_batch_boundaries():
    groups = []

    class Recording(DemoProvider):
        async def generate(self, group, *, day):
            groups.append(({r['workplace'] for r in group}, len(group)))
            return await super().generate(group, day=day)

    sim = CitySimulation(42, 120)
    sim._loop.run_until_complete(Batches(Recording()).run(sim))
    assert len(groups) == 12
    assert all(size <= 10 for _, size in groups)


def test_daily_budget_and_duplicate_run():
    sim = CitySimulation(42, 120)
    run = sim._loop.run_until_complete
    assert run(Batches(DemoProvider(), limit=1).run(sim))['reasons'] == {'budget': 11}
    assert run(Batches(DemoProvider()).run(sim))['calls'] == 0
    assert sum(h.plan_version for h in sim.humans) == 10
    sim.tick_no = 288
    assert run(Batches(DemoProvider()).run(sim))['planned'] == 120
    assert all(h.next_plan['day'] == 1 for h in sim.humans)


def test_invalid_stale_and_timeout_leave_whole_batch_unpublished():
    class Bad:
        async def generate(self, group, *, day):
            if case == 'timeout':
                await asyncio.sleep(1)
            if case == 'stale':
                sim.humans[0].plan_version += 1
            if case == 'invalid':
                group[-1]['slots'][0]['end'] = 11
            return {row['id']: row['slots'] for row in group}

    for case in ('invalid', 'timeout', 'stale'):
        sim = CitySimulation(42, 2)
        result = sim._loop.run_until_complete(Batches(Bad(), timeout=.02).run(sim))
        assert result['reasons'] == {case: 1}
        assert sim.events[-1]['type'] == 'cognition_fallback'
        assert all(not getattr(h, 'next_plan', None) for h in sim.humans)
        assert all(h.schedule[0]['end'] != 11 for h in sim.humans)


def test_plan_repair_fills_missing_slot_fields():
    class Partial(DemoProvider):
        async def generate(self, group, *, day):
            return {row['id']: [{"start": 0, "end": 1440, "place": "home"}] for row in group}
    sim = CitySimulation(42, 2)
    result = sim._loop.run_until_complete(Batches(Partial()).run(sim))
    assert result['planned'] == 2
    assert all(h.next_plan['slots'][0]['activity'] == 'sleep' for h in sim.humans)


def test_missing_agent_key_uses_original_schedule():
    class Missing(DemoProvider):
        async def generate(self, group, *, day):
            return {group[0]['id']: group[0]['slots']}
    sim = CitySimulation(42, 2)
    result = sim._loop.run_until_complete(Batches(Missing()).run(sim))
    assert result['planned'] == 2
    assert all(h.plan_version == 1 for h in sim.humans)
