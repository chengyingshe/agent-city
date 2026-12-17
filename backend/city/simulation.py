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
        self._occupancy = {}
        self._loop = asyncio.new_event_loop()
        self._rng = RngService(lambda domain, key: f"{self.seed}:{domain}:{key}")
        self._store, self._bus = MemorySnapshotStore(), MemoryEventBus()
        self.harness = HumanHarness(
            pack=self.domain, store=self._store, rng=self._rng, events=self._bus,
            tick_engine=TickEngine(lock=AsyncioLock()), interval=0.0,
            prepare=self._prepare_phase, decide=self._decide_phase,
            settlement=self._settlement(), humans=self.humans)

    def _settlement(self):
        async def noop(*_): return None
        async def publish(event): self.events.append(event)
        async def persist(_clock, rows): return rows
        return __import__('world_harness').Settlement(
            snapshot=lambda _ctx: self.snapshot(), social=lambda _ctx, _snap: noop(),
            finalize_snapshot=lambda _snap: None, resources=noop,
            immediate_events=lambda: [], publish_event=publish,
            checkpoint=noop, publish_rows=noop, persist_rows=persist,
            after=lambda: None, retention=200)

    async def _prepare_phase(self, ctx):
        self._run_domain_tick(ctx)

    async def _decide_phase(self, ctx):
        return None

    def _target(self, h, minute):
        urgent = h.needs["health"] < 25
        if urgent or self.tick_no < h.seed_hospital_until_tick:
            return "hospital", "clinic", "care", max(6, h.seed_hospital_until_tick - self.tick_no)
        if self.tick_no < h.commit_until_tick:
            return h.place, h.spot, h.activity, h.commit_until_tick - self.tick_no
        for slot in h.schedule:
            if slot["start"] <= minute < slot["end"]:
                duration = max(1, (slot["end"] - minute + 4) // 5)
                if slot["activity"] in ("exercise", "social"): duration = max(6, duration)
                return slot["place"], None, slot["activity"], duration
        return "home", None, "sleep", 1

    def _run_domain_tick(self, ctx):
        started = time.perf_counter(); minute = (self.tick_no * 5) % 1440
        occupancy = {}
        for h in self.humans:
            place, preferred, activity, duration = self._target(h, minute)
            spot = self.domain.spot(place, preferred, agent_id=h.id, tick=self.tick_no, rng=self._rng, occupied=occupancy)
            key = (place, spot.id)
            if occupancy.get(key, 0) >= spot.capacity:
                self.queue_observations += 1
                spot = self.domain.spot("home", agent_id=h.id, tick=self.tick_no, rng=self._rng, occupied=occupancy)
                place, activity = "home", "queue-reroute"
                duration = 1
                key = (place, spot.id)
            occupancy[key] = occupancy.get(key, 0) + 1
            old_place, old_spot, old_activity = h.place, h.spot, h.activity
            h.place, h.spot, h.activity, h.currently = place, spot.id, activity, activity
            h.commit_until_tick = max(h.commit_until_tick, self.tick_no + duration)
            needs_tick(h)
            self.dwell_ticks_by_place[place] += 1
            state = (place, spot.id, activity)
            if old_place != place:
                self.entries_by_place[place] += 1
                day_entries = self._entries_by_agent_day.setdefault((self.tick_no // 288, h.id), 0)
                self._entries_by_agent_day[(self.tick_no // 288, h.id)] = day_entries + 1
                eid = f"e-{self.tick_no:06d}-{h.id:03d}"
                event = {"id": eid, "type": "entry", "tick": self.tick_no, "agent_id": h.id, "place": place, "spot": spot.id, "activity": activity}
                self.events.append(event); ctx.events.append(event)
                self.memory.append(Memory(id=f"m-{eid}", kind="event", agent_id=h.id, created_tick=self.tick_no, content=f"{activity} at {place}", poignancy=.25, evidence_ids=[eid]))
            if state == self._last_state.get(h.id): self._same_spot_ticks[h.id] = self._same_spot_ticks.get(h.id, 0) + 1
            else: self._same_spot_ticks[h.id] = 0
            self._last_state[h.id] = state
        self._occupancy = occupancy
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
        return {"clock": {"tick": self.tick_no, "minute": (self.tick_no * 5) % 1440}, "agents": [{"id": h.id, "name": h.name, "persona": {"occupation": h.occupation, "age": h.age, "traits": h.traits}, "needs": h.needs, "currently": h.currently, "place": h.place, "spot": h.spot, "schedule": h.schedule} for h in self.humans], "places": self.domain.as_dict(), "events": self.events[-200:]}

    def trajectory_hash(self):
        return hashlib.sha256(json.dumps(self.trace, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()

    def report(self):
        values = {key: [h.needs[key] for h in self.humans] for key in ("energy", "hunger", "social", "fun", "money", "health")}
        stuck = [h.id for h in self.humans if self._same_spot_ticks.get(h.id, 0) > 500]
        average_dwell = {place: round(self.dwell_ticks_by_place[place] / self.entries_by_place[place], 3) if self.entries_by_place[place] else 0 for place in self.domain.places}
        needs = {}
        for key, vals in values.items():
            needs[f"{key}_min"] = round(min(vals), 3)
            needs[f"{key}_mean"] = round(statistics.mean(vals), 3)
        return {"seed": self.seed, "ticks": self.tick_no, "trajectory_hash": self.trajectory_hash(), "entries_by_place": self.entries_by_place, "dwell_ticks_by_place": self.dwell_ticks_by_place, "average_dwell_ticks": average_dwell, "max_entries_per_agent_per_day": max(self._entries_by_agent_day.values(), default=0), "queue_observations": self.queue_observations, "needs": needs, "stuck_agents": stuck, "events": len(self.events), "fallbacks": self.worker.fallbacks}


def run_probe(count=30, days=7, seed=20261217, l1_worker=None, exercise_l1=False):
    sim = CitySimulation(seed, count, l1_worker=l1_worker)
    if exercise_l1:
        sim.worker.outside_tick(sim.humans, 0)
    return sim.run(days * 288)
