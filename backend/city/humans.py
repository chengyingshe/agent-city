from __future__ import annotations
from dataclasses import dataclass, field
try:
    from world_harness import NPCHarness
    from world_harness.activity import ActivityDef
except Exception:
    NPCHarness = object
    ActivityDef = None

@dataclass
class Human:
    id:int; name:str; age:int; occupation:str; home:str; work_place:str; decision_minutes:int
    traits:tuple[str,...]; needs:dict[str,float]=field(default_factory=lambda:{"energy":80.0,"hunger":20.0,"social":55.0,"fun":45.0,"money":80.0,"health":85.0})
    place:str="home"; spot:str="home.bedroom"; activity:str="sleep"; plan_version:int=0; currently:str="sleeping"
    schedule:list[dict]=field(default_factory=list); relations:dict[int,float]=field(default_factory=dict)
    commit_until_tick:int=0; seed_hospital_until_tick:int=0

def default_schedule(h):
    work=h.work_place
    return [{"start":0,"end":360,"activity":"sleep","place":"home"},{"start":360,"end":420,"activity":"eat","place":"home"},{"start":420,"end":480,"activity":"commute","place":work},{"start":480,"end":960,"activity":"work","place":work},{"start":960,"end":1080,"activity":"exercise" if h.id%3 else "social","place":"gym" if h.id%3 else "bar"},{"start":1080,"end":1140,"activity":"eat","place":"home"},{"start":1140,"end":1440,"activity":"sleep","place":"home"}]

def build_humans(count=30):
    jobs=[("student","school"),("teacher","school"),("engineer","company"),("sales","company"),("trainer","gym"),("bartender","bar"),("doctor","hospital"),("nurse","hospital"),("patient","hospital"),("designer","company")]
    rows=[]
    for i in range(count):
        occupation, work=jobs[i%len(jobs)]
        if work == "hospital": work = "company"
        h=Human(i+1,f"Resident {i+1}",20+(i%35),occupation,f"home.{i//3+1}",work,(i*5)%60,("curious","social") if i%2 else ("steady","kind"))
        if h.id == 9: h.seed_hospital_until_tick = 12
        h.schedule=default_schedule(h); rows.append(h)
    return rows

def needs_tick(h, minutes=5):
    h.needs["energy"]-=.025*minutes; h.needs["hunger"]+=.024*minutes; h.needs["social"]-=.012*minutes; h.needs["fun"]-=.008*minutes; h.needs["health"]-=.002*minutes
    if h.activity=="sleep": h.needs["energy"]+=.045*minutes
    if h.activity=="eat": h.needs["hunger"]-=.25*minutes; h.needs["health"]+=.01*minutes
    if h.activity=="exercise": h.needs["health"]+=.015*minutes; h.needs["fun"]+=.05*minutes; h.needs["social"]+=.04*minutes
    if h.activity=="social": h.needs["social"]+=.14*minutes; h.needs["fun"]+=.10*minutes
    if h.activity in ("work", "commute"): h.needs["social"]+=.025*minutes; h.needs["fun"]+=.02*minutes
    if h.activity=="care": h.needs["health"]+=.20*minutes
    for key in h.needs: h.needs[key]=max(0,min(100,round(h.needs[key],3)))

class HumanHarness(NPCHarness):
    """world-harness assembly boundary. Fixed engine operations remain inherited."""
    def __init__(self,*args,humans=None,**kwargs): self.humans=humans or build_humans(); super().__init__(*args,**kwargs)
    def activities(self): return [ActivityDef(key) for key in ("sleep","eat","work","exercise","social","care","commute","queue-reroute")] if ActivityDef else []
    def needs_decay(self,agent,minutes): needs_tick(agent,minutes)
    def persona_factory(self,data): return dict(data)
