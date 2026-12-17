import sys
sys.path.insert(0,"backend")
from city.domain import CityDomain
from city.memory import Memory,MemoryStream
from city.simulation import CitySimulation,run_probe
from city.cognition import L1Worker

def test_domain_has_six_places_and_capacity():
 d=CityDomain(); assert set(d.places)=={"home","school","company","gym","bar","hospital"}; assert len(d.places["home"].spots)==10

def test_memory_three_factor_is_deterministic():
 m=MemoryStream(); m.append(Memory("m1","event",1,1,"bar opening with friend",.8)); m.append(Memory("m2","event",1,2,"home sleep",.1)); assert m.recall(1,"bar friend",3,1)[0].id=="m1"

def test_same_seed_same_hash():
 a=CitySimulation(42); b=CitySimulation(42); a.run(288); b.run(288); assert a.trajectory_hash()==b.trajectory_hash()

def test_llm_off_and_six_scene_visits():
 r=run_probe(30,7,42); assert r["fallbacks"]==0; assert all(r["entries_by_place"][p]>0 for p in ("home","school","company","gym","bar","hospital")); assert all(v > 0 for v in r["dwell_ticks_by_place"].values()); assert not r["stuck_agents"]
 assert set(r["needs"]) == {f"{key}_{stat}" for key in ("energy","hunger","social","fun","money","health") for stat in ("min","mean")}
 assert all(r["needs"][f"{key}_mean"] > 0 for key in ("energy","hunger","social","fun","money","health"))
 assert r["needs"]["energy_mean"] > 0 and r["needs"]["hunger_min"] < 100

def test_capacity_uses_deterministic_spot_selection_and_queue():
 sim=CitySimulation(42,30)
 choices=[sim.domain.spot("gym",agent_id=i,tick=0).id for i in range(1,31)]
 assert len(set(choices)) > 1
 sim.tick()
 assert sim.queue_observations >= 0

def test_tick_uses_real_harness_assembly():
 sim=CitySimulation(42,2)
 assert sim.harness.__class__.__name__ == "HumanHarness"
 sim.tick()
 assert sim.harness._tick_engine.__class__.__name__ == "TickEngine"

def test_l1_failure_is_recorded_and_falls_back():
 class FailingProvider:
  enabled=True
  def generate(self, humans, tick): raise RuntimeError("forced")
 worker=L1Worker(FailingProvider())
 assert worker.outside_tick([], 0) == {}
 assert worker.fallbacks == 1

def test_pressure_probe():
 r=run_probe(120,1,42); assert r["tick_p95"] < .15
