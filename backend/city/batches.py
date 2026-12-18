"""One off-tick planning pass per simulation day, with batch-atomic publication."""
import asyncio
import inspect
from time import perf_counter

ACTIVITIES = {'sleep', 'eat', 'commute', 'work', 'exercise', 'social', 'care', 'shop', 'relax'}


class DemoProvider:
    """Local deterministic adjustment of social venues, without network access."""
    async def generate(self, group, *, day):
        plans = {}
        for row in group:
            slots = row['slots']
            for slot in slots:
                if slot['activity'] == 'social' and day % 2 == 0:
                    slot['place'] = {'bar': 'cafe', 'cafe': 'bar'}.get(slot['place'], slot['place'])
            plans[row['id']] = slots
        return plans


def validate(slots, places):
    if type(slots) is not list or not 1 <= len(slots) <= 288:
        raise ValueError
    cursor, clean = 0, []
    for slot in slots:
        if type(slot) is not dict:
            raise ValueError
        start, end = slot.get('start'), slot.get('end')
        if (type(start) is not int or type(end) is not int or start != cursor
                or not start < end <= 1440 or end % 5 or slot.get('place') not in places
                or slot.get('activity') not in ACTIVITIES):
            raise ValueError
        clean.append(dict(start=start, end=end, place=slot['place'], activity=slot['activity']))
        cursor = end
    if cursor != 1440:
        raise ValueError
    return clean


def cohorts(people):
    buckets = {'school': {}, 'company': {}, 'household': {}}
    for h in people:
        key = h.work_place if h.work_place in ('school', 'company') else 'household'
        unit = h.home if key == 'household' else h.id
        buckets[key].setdefault(unit, []).append(h)
    for key, residents in buckets.items():
        batch = []
        for unit in residents.values():
            if batch and len(batch) + len(unit) > 30:
                yield key, batch
                batch = []
            batch.extend(unit)
        if batch:
            yield key, batch


class Batches:
    def __init__(self, provider, *, limit=6, timeout=2):
        if type(limit) is not int or not 0 <= limit <= 6 or not timeout > 0:
            raise ValueError('invalid batch budget or timeout')
        self.provider, self.limit, self.timeout = provider, limit, timeout

    async def _generate(self, group, day):
        generate = self.provider.generate
        if inspect.iscoroutinefunction(generate):
            return await generate(group, day=day)
        return await asyncio.to_thread(generate, group, day=day)

    async def run(self, sim):
        tick = sim.tick_no
        day = tick // 288
        people = sorted(sim.humans, key=lambda h: (h.work_place, h.home, h.id))
        stats = dict(day=day, agents=len(people), batches=0, calls=0, planned=0, fallbacks=0, reasons={}, groups=[], audit=[])
        if getattr(sim, '_batch_day', -1) >= day:
            return stats
        # Reserve the pass before yielding so concurrent workers cannot double-spend.
        sim._batch_day = day
        versions = {h.id: h.plan_version for h in people}
        for category, members in cohorts(people):
            stats['groups'].append(dict(category=category, size=len(members)))
            stats['batches'] += 1
            if sim.tick_no != tick:
                reason = 'stale'
            elif stats['calls'] >= self.limit:
                reason = 'budget'
            else:
                started = perf_counter()
                group = [dict(id=h.id, name=h.name, category=category, household=h.home,
                              workplace=h.work_place, persona=dict(occupation=h.occupation, age=h.age, traits=h.traits),
                              needs=dict(h.needs), relations=dict(h.relations), version=versions[h.id],
                              slots=[dict(s) for s in h.schedule]) for h in members]
                stats['calls'] += 1
                try:
                    raw = await asyncio.wait_for(self._generate(group, day), self.timeout)
                except asyncio.TimeoutError:
                    reason = 'timeout'
                except Exception:
                    reason = 'provider'
                else:
                    try:
                        if (type(raw) is not dict or any(type(k) is not int for k in raw)
                                or set(raw) != {h.id for h in members}):
                            raise ValueError
                        plans = {k: validate(v, sim.domain.places) for k, v in raw.items()}
                    except (ValueError, TypeError):
                        reason = 'invalid'
                    else:
                        if sim.tick_no == tick and all(h.plan_version == versions[h.id] for h in members):
                            for h in members:
                                h.plan_version += 1
                                h.next_plan = dict(day=day, version=h.plan_version, slots=plans[h.id])
                            stats['planned'] += len(members)
                            stats['audit'].append(dict(category=category, agents=len(members), provider=type(self.provider).__name__, status='planned', latency_ms=round((perf_counter()-started)*1000, 3)))
                            continue
                        reason = 'stale'
            stats['fallbacks'] += 1
            stats['reasons'][reason] = stats['reasons'].get(reason, 0) + 1
            stats['audit'].append(dict(category=category, agents=len(members), provider=type(self.provider).__name__, status='fallback', reason=reason, latency_ms=round((perf_counter()-started)*1000, 3) if 'started' in locals() else 0))
            sim.events.append(dict(type='cognition_fallback', tick=sim.tick_no, day=day,
                                   batch=stats['batches'], reason=reason, agent_ids=[h.id for h in members]))
        return stats
