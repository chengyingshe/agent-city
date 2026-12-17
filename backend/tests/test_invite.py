from city.memory import MemoryStream
from world_harness import TickContext


def test_invitation_requires_contact_and_traces_actual_attendance():
    from city.invite import Invite, replay

    class Person:
        place = 'home'
        activity = 'eat'

        def __init__(self, n):
            self.id = n
            self.spot = str(n)

    class City:
        humans = [Person(i) for i in range(1, 8)]
        tick_no = 0
        memory = MemoryStream()

    sim, ctx, invite = City(), TickContext(), Invite()
    invite.observe(sim, ctx)
    assert len(ctx.events) == 3
    a, b, c = sim.humans[:3]
    assert not invite.wants_bar(b, 216)
    b.spot = a.spot
    sim.tick_no = 72
    invite.observe(sim, ctx)
    assert invite.wants_bar(b, 216) and not invite.wants_bar(b, 215)
    assert not invite.wants_bar(c, 216)
    assert sim.memory.items[b.id][0].kind == 'chat'
    assert sim.memory.items[b.id][0].evidence_ids[0] == ctx.events[-1]['id']
    sim.tick_no = 96
    b.place = c.place = 'school'
    b.spot = c.spot = 'class'
    invite.observe(sim, ctx)
    assert not invite.wants_bar(c, 228)
    c.place, c.spot = 'bar', 'bar.counter'
    for sim.tick_no in (216, 217):
        invite.observe(sim, ctx)
    result = replay(ctx.events)
    assert result['chains']['3'] == [1, 2, 3]
    assert result['max_depth'] == 2 and result['first_spread_tick'] == 72
    assert result['attendees'] == result['non_seed_attendees'] == 1
    assert result['transmissions'] == 2
    try:
        replay(ctx.events[:3] + ctx.events[4:])
    except ValueError:
        pass
    else:
        raise AssertionError('missing transmission accepted')
