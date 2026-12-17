"""Run from repository root: python3 scripts/probe_dialogue.py"""
import json
import sys
from threading import Event

sys.path[:0] = ['backend', 'backend/vendor']
from city.dialogue import DemoProvider, DialogueLimits, DialogueService
from city.simulation import CitySimulation


def main():
    sim = CitySimulation(count=120, seed=42)
    release = Event()

    class FaultDemo(DemoProvider):
        def respond(self, prompt, context):
            if prompt == 'error':
                raise RuntimeError('forced')
            if prompt == 'invalid':
                return []
            if prompt == 'slow':
                release.wait(2)
            return super().respond(prompt, context)

    service = DialogueService(sim, FaultDemo(), {1, 2}, DialogueLimits(timeout_seconds=.1))
    assert service.start_dialogue(1, 3, 'hi').reason == 'focus-only'
    for prompt in ['开业邀请'] * 17 + ['error', 'invalid', 'slow']:
        service.start_dialogue(1, 2, prompt)
        if sim.tick_no == 0:
            assert service.start_dialogue(2, 1, prompt).reason == 'cooldown'
        sim.run(12)
    release.set()
    assert service.start_dialogue(1, 2, 'hi').reason == 'daily-budget'
    stats = service.stats()
    assert stats['provider_calls'] == 20 and stats['completed'] == 17
    sim.run(48)
    baseline = CitySimulation(count=120, seed=42).run(288)
    assert sim.trajectory_hash() == baseline['trajectory_hash']
    assert service.stats()['daily_segments'] == 0
    print(json.dumps({'command': 'python3 scripts/probe_dialogue.py', 'seed': 42,
                      'agents': len(sim.humans), 'ticks': sim.tick_no, 'provider': 'local FaultDemo',
                      'day0': stats, 'day1': service.stats(), 'l0_hash': baseline['trajectory_hash'],
                      'with_dialogue_hash': sim.trajectory_hash(), 'audit': service.audit}, indent=2))


if __name__ == '__main__':
    main()
