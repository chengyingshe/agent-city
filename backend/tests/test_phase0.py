import sys
sys.path.insert(0,"backend")
from city.domain import CityDomain
from city.memory import Memory,MemoryStream
from city.simulation import CitySimulation,run_probe

def test_domain_has_six_places_and_capacity():
 d=CityDomain(); assert set(d.places)=={"home","school","company","gym","bar","hospital"}; assert len(d.places["home"].spots)==10

def test_memory_three_factor_is_deterministic():
 m=MemoryStream(); m.append(Memory("m1","event",1,1,"bar opening with friend",.8)); m.append(Memory("m2","event",1,2,"home sleep",.1)); assert m.recall(1,"bar friend",3,1)[0].id=="m1"

def test_same_seed_same_hash():
 a=CitySimulation(42); b=CitySimulation(42); a.run(288); b.run(288); assert a.trajectory_hash()==b.trajectory_hash()

def test_llm_off_and_six_scene_visits():
 r=run_probe(30,7,42); assert r["fallbacks"]==0; assert all(r["visits_by_place"][p]>0 for p in ("home","school","company","gym","bar","hospital")); assert not r["stuck_agents"]

def test_pressure_probe():
 r=run_probe(120,1,42); assert r["tick_p95"] < .15
