"""Run from the repository root using python3 scripts/probe_invite.py."""
import json
import sys

sys.path[:0] = ['backend', 'backend/vendor']
from city.invite import Invite, OPEN, CLOSE, TOPIC, replay
from city.simulation import CitySimulation


def run(enabled):
    sim = CitySimulation(seed=42, count=120)
    sim.invite = Invite() if enabled else None
    present = set()
    for tick in range(288):
        sim.tick()
        if OPEN <= tick < CLOSE:
            present.update(h.id for h in sim.humans if h.place == 'bar')
    journal = [e for e in sim.events if e['type'] == TOPIC]
    return sim, journal, present


def probe():
    _, baseline, control = run(False)
    sim, journal, present = run(True)
    result = replay(json.loads(json.dumps(journal)))
    assert not baseline and not control
    assert result['attendee_ids'] == sorted(present)
    assert result['non_seed_attendees'] > 0
    assert result['max_depth'] >= 2 and result['transmissions'] >= 2
    assert result['attendance_rate'] >= .5
    for event in journal:
        if event['action'] == 'arrival':
            continue
        for person in (event['agent_id'], event['sender']):
            if person is not None:
                assert any(m.evidence_ids and m.evidence_ids[0] == event['id']
                           for m in sim.memory.items[person])
    return dict(seed=42, population=120, ticks=288, control_attendees=len(control),
                trajectory_hash=sim.trajectory_hash(), journal=journal, **result)


if __name__ == '__main__':
    print(json.dumps(probe(), indent=2, sort_keys=True))
