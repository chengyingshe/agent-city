"""Day-one bar opening. Only local conversations can produce new invitations."""
from .memory import Memory

TOPIC = 'bar.opening.invite'
OPEN, CLOSE = 216, 228
SEEDS = (1, 4, 7)


class Invite:
    def __init__(self):
        self.receipts = {}
        self.arrived = set()

    def wants_bar(self, h, tick):
        receipt = self.receipts.get(h.id)
        return OPEN <= tick < CLOSE and receipt is not None and receipt.created_tick < tick

    def _emit(self, sim, ctx, h, action, sender=None):
        source = sender if sender else h
        parent = self.receipts.get(source.id)
        evidence = [parent.evidence_ids[0]] if parent else []
        eid = f'{TOPIC}-{action}-{h.id}'
        ctx.events.append(dict(id=eid, type=TOPIC, action=action, tick=sim.tick_no,
                               agent_id=h.id, sender=sender.id if sender else None,
                               place=h.place, spot=h.spot, evidence_ids=evidence))
        if action == 'arrival':
            self.arrived.add(h.id)
            return
        text = '酒吧今天 18:00 开业，一起来吗？'
        receipt = Memory(f'm-{eid}', 'chat' if sender else 'event', h.id, sim.tick_no,
                         f'{sender.id}：{text}' if sender else text, .85,
                         expire_tick=CLOSE, evidence_ids=[eid] + evidence)
        sim.memory.append(receipt)
        self.receipts[h.id] = receipt
        if sender:
            sim.memory.append(Memory(f'm-{eid}-sent', 'chat', sender.id, sim.tick_no,
                                     f'邀请 {h.id}：{text}', .6, evidence_ids=[eid] + evidence))

    def observe(self, sim, ctx):
        if sim.tick_no == 0 and not self.receipts:
            residents = {h.id: h for h in sim.humans}
            if not all(i in residents for i in SEEDS):
                raise ValueError('missing seed residents')
            for i in SEEDS:
                self._emit(sim, ctx, residents[i], 'seed')
        # Breakfast, work and leisure each allow one conversation per resident.
        # Pair from a frozen partition to prevent forwarding within one tick.
        elif sim.tick_no in (72, 96, 192):
            groups = {}
            for h in sorted(sim.humans, key=lambda person: person.id):
                if h.activity in ('sleep', 'care', 'queue-reroute') or not h.spot:
                    continue
                speakers, listeners = groups.setdefault((h.place, h.spot), ([], []))
                (speakers if h.id in self.receipts else listeners).append(h)
            for speakers, listeners in groups.values():
                for sender, h in zip(speakers, listeners):
                    self._emit(sim, ctx, h, 'chat', sender)
        elif OPEN <= sim.tick_no < CLOSE:
            for h in sim.humans:
                if h.place == 'bar' and h.id not in self.arrived and self.wants_bar(h, sim.tick_no):
                    self._emit(sim, ctx, h, 'arrival')


def replay(events):
    """Reconstruct unique recipients and actual arrivals from journal alone."""
    seeds, chains, receipts, arrivals = [], {}, {}, set()
    first = None
    for row in events:
        if row['type'] != TOPIC:
            continue
        who, action, tick = row['agent_id'], row['action'], row['tick']
        if row['id'] != f'{TOPIC}-{action}-{who}':
            raise ValueError('inconsistent invitation id')
        if action == 'seed':
            if tick != 0 or row['sender'] is not None or row['evidence_ids'] or who in seeds:
                raise ValueError('invalid seed')
            seeds.append(who)
            chains[who] = [who]
        else:
            source = row['sender'] if action == 'chat' else who
            parent = receipts.get(source)
            if not parent or parent['tick'] >= tick or row['evidence_ids'] != [parent['id']]:
                raise ValueError('broken invitation chain')
            if action == 'arrival':
                if not OPEN <= tick < CLOSE or row['place'] != 'bar' or who in arrivals:
                    raise ValueError('invalid arrival')
                arrivals.add(who)
                continue
            if action != 'chat' or who in receipts or tick >= OPEN:
                raise ValueError('invalid invitation')
            chains[who] = chains[source] + [who]
            first = tick if first is None else min(first, tick)
        receipts[who] = row
    if sorted(seeds) != list(SEEDS):
        raise ValueError('incomplete or unexpected seed set')
    return dict(seed_ids=seeds, informed=len(chains), transmissions=len(chains)-len(seeds),
                first_spread_tick=first, max_depth=max(map(len, chains.values()))-1,
                attendees=len(arrivals), attendee_ids=sorted(arrivals),
                non_seed_attendees=len(arrivals.difference(seeds)),
                attendance_rate=len(arrivals)/len(chains),
                chains={str(k): v for k, v in chains.items()})
