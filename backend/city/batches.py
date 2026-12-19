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


def repair_slots(raw_slots, original_slots, places):
    """Repair common model omissions while preserving the deterministic skeleton."""
    if not isinstance(raw_slots, list):
        return validate(original_slots, places)
    repaired = []
    cursor = 0
    for index, original in enumerate(original_slots):
        candidate = raw_slots[index] if index < len(raw_slots) and isinstance(raw_slots[index], dict) else {}
        if 'end' in candidate and (not isinstance(candidate['end'], int) or candidate['end'] <= cursor or candidate['end'] > 1440 or candidate['end'] % 5):
            raise ValueError('invalid-explicit-slot')
        start = candidate.get('start', cursor)
        end = candidate.get('end', original.get('end', cursor))
        if not isinstance(start, int) or start != cursor:
            start = cursor
        if not isinstance(end, int) or end <= start or end > 1440 or end % 5:
            end = original.get('end', start + 5)
        end = max(start + 5, min(1440, end - end % 5))
        if end <= start:
            end = min(1440, start + 5)
        repaired.append(dict(start=start, end=end,
                             place=candidate.get('place', original.get('place')),
                             activity=candidate.get('activity', original.get('activity'))))
        cursor = end
        if cursor >= 1440:
            break
    if not repaired or repaired[-1]['end'] != 1440:
        return validate(original_slots, places)
    return validate(repaired, places)


def cohorts(people, max_group_size=10):
    buckets = {'school': {}, 'company': {}, 'household': {}}
    for h in people:
        key = h.work_place if h.work_place in ('school', 'company') else 'household'
        unit = h.home if key == 'household' else h.id
        buckets[key].setdefault(unit, []).append(h)
    for key, residents in buckets.items():
        batch = []
        for unit in residents.values():
            if batch and len(batch) + len(unit) > max_group_size:
                yield key, batch
                batch = []
            batch.extend(unit)
        if batch:
            yield key, batch


class Batches:
    def __init__(self, provider, *, limit=16, timeout=300):
        if type(limit) is not int or not 0 <= limit <= 24 or not timeout > 0:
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
        groups = list(cohorts(people, max_group_size=10))
        stats['batches'] = len(groups)
        for category, members in groups:
            stats['groups'].append(dict(category=category, size=len(members)))

        semaphore = asyncio.Semaphore(6)
        async def process(index, category, members):
            async with semaphore:
                started = perf_counter()
                if sim.tick_no != tick:
                    return index, category, members, 'stale', None
                if index >= self.limit:
                    return index, category, members, 'budget', None
                stats['calls'] += 1
                group = [dict(id=h.id, name=h.name, category=category, household=h.home,
                              workplace=h.work_place, persona=dict(occupation=h.occupation, age=h.age, traits=h.traits),
                              needs=dict(h.needs), relations=dict(h.relations), version=versions[h.id],
                              slots=[dict(s) for s in h.schedule]) for h in members]
                try:
                    raw = await asyncio.wait_for(self._generate(group, day), self.timeout)
                    if type(raw) is not dict or any(type(k) is not int for k in raw):
                        raise ValueError
                    member_by_id = {h.id: h for h in members}
                    if any(key not in member_by_id for key in raw):
                        raise ValueError
                    # A model may omit a member key. Preserve that resident's
                    # deterministic schedule and repair the rest as a batch.
                    plans = {h.id: repair_slots(raw.get(h.id, h.schedule), h.schedule, sim.domain.places)
                             for h in members}
                    if sim.tick_no != tick or any(h.plan_version != versions[h.id] for h in members):
                        raise RuntimeError('stale')
                    return index, category, members, None, dict(category=category, agents=len(members), provider=type(self.provider).__name__, status='planned', latency_ms=round((perf_counter()-started)*1000, 3), plans=plans)
                except asyncio.TimeoutError:
                    reason = 'timeout'
                except RuntimeError as exc:
                    reason = 'stale' if str(exc) == 'stale' else 'provider'
                except (ValueError, TypeError):
                    reason = 'invalid'
                except Exception:
                    reason = 'provider'
                return index, category, members, reason, dict(category=category, agents=len(members), provider=type(self.provider).__name__, status='fallback', reason=reason, latency_ms=round((perf_counter()-started)*1000, 3))

        results = await asyncio.gather(*(process(i, category, members) for i, (category, members) in enumerate(groups)))
        for index, category, members, reason, audit in results:
            if reason is None:
                for h in members:
                    h.plan_version += 1
                    h.next_plan = dict(day=day, version=h.plan_version, slots=audit['plans'][h.id])
                stats['planned'] += len(members)
            else:
                stats['fallbacks'] += 1
                stats['reasons'][reason] = stats['reasons'].get(reason, 0) + 1
                sim.events.append(dict(type='cognition_fallback', tick=sim.tick_no, day=day,
                                       batch=index, reason=reason, agent_ids=[h.id for h in members]))
            if audit:
                stats['audit'].append({k: v for k, v in audit.items() if k != 'plans'})
        return stats
