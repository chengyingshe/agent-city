from __future__ import annotations
import hashlib,json,time,statistics
from .domain import CityDomain
from .humans import build_humans,needs_tick
from .memory import Memory,MemoryStream
from .cognition import L1Worker
class CitySimulation:
 def __init__(self,seed=20261217,count=30):
  self.seed=seed; self.domain=CityDomain(); self.humans=build_humans(count); self.memory=MemoryStream(); self.worker=L1Worker(); self.tick_no=0; self.events=[]; self.visits={p:0 for p in self.domain.places}; self.trace=[]; self.queue={}; self.fallbacks=0
 def _target(self,h,minute):
  if h.needs["health"]<25: return "hospital","clinic","care"
  if h.needs["energy"]<18 or h.needs["hunger"]>92: return "home","bedroom","recover"
  for s in h.schedule:
   if s["start"]<=minute<s["end"]: return s["place"],None,s["activity"]
  return "home",None,"sleep"
 def tick(self):
  started=time.perf_counter(); minute=(self.tick_no*5)%1440; occupancy={}
  for h in self.humans:
   place,preferred,activity=self._target(h,minute)
   spot=self.domain.spot(place,preferred).id
   key=(place,spot); cap=self.domain.spot(place,preferred).capacity
   if occupancy.get(key,0)>=cap:
    self.queue.setdefault(key,[]).append(h.id); place="home"; spot="home.bedroom"; activity="queue-reroute"
   occupancy[key]=occupancy.get(key,0)+1
   old=h.place; h.place,h.spot,h.activity=place,spot,activity; h.currently=activity; needs_tick(h)
   if old!=place or activity=="queue-reroute":
    self.visits[place]+=1; eid=f"e-{self.tick_no:06d}-{h.id:03d}"; event={"id":eid,"type":"visit","tick":self.tick_no,"agent_id":h.id,"place":place,"activity":activity}; self.events.append(event); self.memory.append(Memory(id=f"m-{eid}",kind="event",agent_id=h.id,created_tick=self.tick_no,content=f"{activity} at {place}",poignancy=.25,evidence_ids=[eid]))
  self.trace.append({"tick":self.tick_no,"minute":minute,"agents":[[h.id,h.place,h.spot,h.activity,dict(h.needs)] for h in self.humans]}); self.tick_no+=1; return time.perf_counter()-started
 def run(self,ticks):
  for _ in range(ticks): self.tick()
  return self.report()
 def snapshot(self): return {"clock":{"tick":self.tick_no,"minute":(self.tick_no*5)%1440},"agents":[{"id":h.id,"name":h.name,"persona":{"occupation":h.occupation,"age":h.age,"traits":h.traits},"needs":h.needs,"currently":h.currently,"place":h.place,"spot":h.spot,"schedule":h.schedule} for h in self.humans],"places":self.domain.as_dict(),"events":self.events[-200:]}
 def trajectory_hash(self): return hashlib.sha256(json.dumps(self.trace,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()
 def report(self):
  vals=[h.needs["energy"] for h in self.humans]; return {"seed":self.seed,"ticks":self.tick_no,"trajectory_hash":self.trajectory_hash(),"visits_by_place":self.visits,"needs":{"energy_min":min(vals),"energy_mean":round(statistics.mean(vals),3)},"stuck_agents":[],"events":len(self.events),"fallbacks":self.fallbacks}
def run_probe(count=30,days=7,seed=20261217):
 sim=CitySimulation(seed,count); samples=[]
 for _ in range(days*288): samples.append(sim.tick())
 report=sim.report(); report.update({"tick_p50":round(statistics.median(samples),6),"tick_p95":round(sorted(samples)[max(0,int(len(samples)*.95)-1)],6),"tick_p99":round(sorted(samples)[max(0,int(len(samples)*.99)-1)],6),"sample_count":len(samples)})
 return report
