from __future__ import annotations
import asyncio, hashlib, json, statistics, time
from world_harness import AsyncioLock, MemoryEventBus, MemorySnapshotStore, RngService, TickEngine
from .domain import CityDomain
from .humans import HumanHarness, build_humans, needs_tick
from .memory import Memory, MemoryStream
from .cognition import L1Worker


class CitySimulation:
    def __init__(self, seed=20261217, count=30, l1_worker=None):
        self.seed, self.domain = seed, CityDomain()
        self.humans = build_humans(count)
        self.memory, self.worker = MemoryStream(), l1_worker or L1Worker()
        self.tick_no, self.events, self.trace = 0, [], []
        self.entries_by_place = {p: 0 for p in self.domain.places}
        self.dwell_ticks_by_place = {p: 0 for p in self.domain.places}
        self._entries_by_agent_day = {}
        self.queue_observations, self._same_spot_ticks, self._last_state = 0, {}, {}
        self.waiting, self.stuck = {}, set()
        self.invite = None
        self.week_min = {key:100 for key in self.humans[0].needs}
        self.ledger = dict(wages=0., spending=0.)
        self._loop = asyncio.new_event_loop()
        # world-harness constructs asyncio locks during assembly. Register the
        # simulation-owned loop before creating the TickEngine so callers that
        # used asyncio.run() do not leave the process without a current loop.
        asyncio.set_event_loop(self._loop)
        self._rng = RngService(lambda domain, key: f"{self.seed}:{domain}:{key}")
        self._store, self._bus = MemorySnapshotStore(), MemoryEventBus()
        self.harness = HumanHarness(
            pack=self.domain, store=self._store, rng=self._rng, events=self._bus,
            tick_engine=TickEngine(lock=AsyncioLock()), interval=0.0,
            prepare=self._prepare_phase, decide=self._decide_phase,
            settlement=self._settlement(), humans=self.humans)

    def _settlement(self):
        async def noop(*_): return None
        async def publish(rows):
            for event in rows or ():
                await self._bus.publish(event)
                self.events.append(event)
        async def persist(_clock, rows): return rows
        return __import__('world_harness').Settlement(
            snapshot=lambda _ctx: self.snapshot(), social=lambda _ctx, _snap: noop(),
            finalize_snapshot=lambda _snap: None, resources=noop,
            immediate_events=lambda: [], publish_event=self._bus.publish,
            checkpoint=noop, publish_rows=publish, persist_rows=persist,
            after=lambda: None, retention=10000)

    async def _prepare_phase(self, ctx):
        ctx.clock={'tick':self.tick_no}

    async def _decide_phase(self, ctx):
        self._run_domain_tick(ctx)

    def _target(self, h, minute):
        urgent = h.needs["health"] < 25
        if self.tick_no < h.commit_until_tick and (not urgent or h.activity=='care'):
            return h.place, h.spot, h.activity, h.commit_until_tick - self.tick_no
        if urgent or self.tick_no < h.seed_hospital_until_tick:
            return 'hospital', None, 'care', 12
        if self.invite and self.invite.wants_bar(h,self.tick_no):
            return 'bar', None, 'social', 12
        plan = getattr(h, 'next_plan', None)
        valid = plan and plan['version']==h.plan_version and plan['day']==self.tick_no//288
        for slot in (plan['slots'] if valid else h.schedule):
            if slot["start"] <= minute < slot["end"]:
                duration = max(1, (slot["end"] - minute + 4) // 5)
                if slot["activity"] in ("exercise", "social"): duration = max(6, duration)
                return slot["place"], None, slot["activity"], duration
        return "home", None, "sleep", 1

    def _run_domain_tick(self, ctx):
        started = time.perf_counter(); minute = (self.tick_no * 5) % 1440
        occupancy, queues = {}, {}
        targets = {h.id:self._target(h, minute) for h in self.humans}
        # Reserve ongoing commitments before serving pending requests in FIFO order.
        def priority(h):
            return (targets[h.id][1] is None, self.waiting.get(h.id,(self.tick_no,))[0], h.id)
        for h in sorted(self.humans,key=priority):
            place, preferred, activity, duration = targets[h.id]
            since, requested, destination = self.waiting.pop(h.id,(self.tick_no,None,place))
            if destination!=place:
                since,requested=self.tick_no,None
            first=self.domain.spot(place, h.home if place=='home' else preferred or requested,
                                   agent_id=h.id,tick=self.tick_no,rng=ctx.rng)
            spot=next((self.domain.index[k] for k in (first.id,*first.reroute)
                       if occupancy.get(k,0)<self.domain.index[k].capacity),None)
            if spot is None:
                self.queue_observations += 1
                if self.tick_no-since<first.wait_limit_ticks and queues.get(first.id,0)<first.queue_limit:
                    self.waiting[h.id]=(since,first.id,place)
                    queues[first.id]=queues.get(first.id,0)+1
                    place,activity,duration=h.place,'wait',1
                else:
                    place,activity,duration='home','relax',12
                    spot=self.domain.index[h.home]
            if spot:
                occupancy[spot.id]=occupancy.get(spot.id,0)+1
                if occupancy[spot.id]>spot.capacity:
                    raise RuntimeError(spot.id)
            old_place, old_spot, old_activity = h.place, h.spot, h.activity
            h.place, h.spot, h.activity, h.currently = place, spot.id if spot else None, activity, activity
            h.commit_until_tick = self.tick_no + duration
            before=h.needs['money']
            self.harness.needs_decay(h,5)
            change=h.needs['money']-before
            self.ledger['wages' if change>0 else 'spending']+=abs(change)
            for k,v in h.needs.items():
                self.week_min[k]=min(self.week_min[k],v)
            self.dwell_ticks_by_place[place] += 1
            # Moving between seats cannot hide a full day without activity progress.
            state = (place, activity)
            if old_place != place:
                self.entries_by_place[place] += 1
                day_entries = self._entries_by_agent_day.setdefault((self.tick_no // 288, h.id), 0)
                self._entries_by_agent_day[(self.tick_no // 288, h.id)] = day_entries + 1
                eid = f"e-{self.tick_no:06d}-{h.id:03d}"
                event = {"id": eid, "type": "entry", "tick": self.tick_no, "agent_id": h.id, "place": place, "spot": spot.id, "activity": activity}
                ctx.events.append(event)
                self.memory.append(Memory(id=f"m-{eid}", kind="event", agent_id=h.id, created_tick=self.tick_no, content=f"{activity} at {place}", poignancy=.25, evidence_ids=[eid]))
            if state == self._last_state.get(h.id): self._same_spot_ticks[h.id] = self._same_spot_ticks.get(h.id, 0) + 1
            else: self._same_spot_ticks[h.id] = 0
            self._last_state[h.id] = state
            if self._same_spot_ticks[h.id]>=288 or (activity=='wait' and self._same_spot_ticks[h.id]>=6):
                self.stuck.add(h.id)
        self._occupancy = occupancy
        if self.invite:
            self.invite.observe(self,ctx)
        self.trace.append({"tick": self.tick_no, "minute": minute, "agents": [[h.id, h.place, h.spot, h.activity, dict(h.needs)] for h in self.humans]})
        self.tick_no += 1
        return time.perf_counter() - started

    def tick(self):
        started = time.perf_counter()
        self._loop.run_until_complete(self.harness.tick())
        return time.perf_counter() - started

    def run(self, ticks):
        samples = [self.tick() for _ in range(ticks)]
        report = self.report()
        if samples:
            report.update({"tick_p50": round(statistics.median(samples), 6), "tick_p95": round(sorted(samples)[max(0, int(len(samples)*.95)-1)], 6), "tick_p99": round(sorted(samples)[max(0, int(len(samples)*.99)-1)], 6), "sample_count": len(samples)})
        return report

    def snapshot(self):
        agents = []
        for h in self.humans:
            memories = self.memory.recall(h.id, h.currently or h.place, self.tick_no, limit=5)
            agents.append({"id": h.id, "name": h.name, "persona": {"occupation": h.occupation, "age": h.age, "traits": h.traits},
                           "needs": dict(h.needs), "currently": h.currently, "place": h.place, "spot": h.spot,
                           "schedule": h.schedule, "plan_version": h.plan_version, "relations": dict(h.relations),
                           "memory_summary": [m.content for m in memories]})
        events = []
        for event in self.events[-200:]:
            row = dict(event)
            if "description" not in row:
                name = next((h.name for h in self.humans if h.id == row.get("agent_id")), f"居民{row.get('agent_id', '')}")
                row["description"] = f"{name} 在 {row.get('place', '城市')} 进行 {row.get('activity', row.get('type', '活动'))}"
            events.append(row)
        return {"clock": {"tick": self.tick_no, "minute": (self.tick_no * 5) % 1440}, "agents": agents,
                "places": self.domain.as_dict(), "events": events, "conversations": [e for e in self.events if e.get("type") == "dialogue"][-50:]}

    def trajectory_hash(self):
        return hashlib.sha256(json.dumps(self.trace, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()

    def report(self):
        values = {key: [h.needs[key] for h in self.humans] for key in ("energy", "hunger", "social", "fun", "money", "health")}
        stuck = sorted(self.stuck)
        average_dwell = {place: round(self.dwell_ticks_by_place[place] / self.entries_by_place[place], 3) if self.entries_by_place[place] else 0 for place in self.domain.places}
        needs = {}
        for key, vals in values.items():
            needs[f"{key}_min"] = round(min(vals), 3)
            needs[f"{key}_mean"] = round(statistics.mean(vals), 3)
        return {'week_min':self.week_min.copy(),'ledger':{k:round(v,3) for k,v in self.ledger.items()},
                'journal_hash':hashlib.sha256(json.dumps(self.events,sort_keys=True).encode()).hexdigest(),
                "seed": self.seed, "ticks": self.tick_no, "trajectory_hash": self.trajectory_hash(), "entries_by_place": self.entries_by_place, "dwell_ticks_by_place": self.dwell_ticks_by_place, "average_dwell_ticks": average_dwell, "max_entries_per_agent_per_day": max(self._entries_by_agent_day.values(), default=0), "queue_observations": self.queue_observations, "needs": needs, "stuck_agents": stuck, "events": len(self.events), "fallbacks": self.worker.fallbacks}


def run_probe(count=30, days=7, seed=20261217, l1_worker=None, exercise_l1=False):
    sim = CitySimulation(seed, count, l1_worker=l1_worker)
    if exercise_l1:
        sim.worker.outside_tick(sim.humans, 0)
    return sim.run(days * 288)
