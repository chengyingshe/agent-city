from __future__ import annotations
from dataclasses import dataclass, field
try:
    import sys
    if sys.version_info < (3, 10): raise ImportError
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

def default_schedule(h):
    work=h.work_place
    return [{"start":0,"end":360,"activity":"sleep","place":"home"},{"start":360,"end":480,"activity":"commute","place":work},{"start":480,"end":960,"activity":"work","place":work},{"start":960,"end":1080,"activity":"exercise" if h.id%3 else "social","place":"gym" if h.id%3 else "bar"},{"start":1080,"end":1440,"activity":"sleep","place":"home"}]

def build_humans(count=30):
    jobs=[("student","school"),("teacher","school"),("engineer","company"),("sales","company"),("trainer","gym"),("bartender","bar"),("doctor","hospital"),("nurse","hospital"),("patient","hospital"),("designer","company")]
    rows=[]
    for i in range(count):
        occupation, work=jobs[i%len(jobs)]
        h=Human(i+1,f"Resident {i+1}",20+(i%35),occupation,f"home.{i//3+1}",work,(i*5)%60,("curious","social") if i%2 else ("steady","kind"))
        h.schedule=default_schedule(h); rows.append(h)
    return rows

def needs_tick(h, minutes=5):
    h.needs["energy"]-=.025*minutes; h.needs["hunger"]+=.035*minutes; h.needs["social"]-=.018*minutes; h.needs["fun"]-=.012*minutes
    if h.activity=="sleep": h.needs["energy"]+=.18*minutes; h.needs["hunger"]-=.01*minutes
    if h.activity=="exercise": h.needs["health"]+=.01*minutes; h.needs["fun"]+=.03*minutes
    if h.activity=="social": h.needs["social"]+=.08*minutes; h.needs["fun"]+=.05*minutes
    for key in h.needs: h.needs[key]=max(0,min(100,round(h.needs[key],3)))

class HumanHarness(NPCHarness):
    """world-harness assembly boundary. Fixed engine operations remain inherited."""
    def __init__(self,*args,humans=None,**kwargs): self.humans=humans or build_humans(); super().__init__(*args,**kwargs)
    def activities(self): return [ActivityDef(key) for key in ("sleep","work","exercise","social","care","commute")] if ActivityDef else []
    def needs_decay(self,agent,minutes): needs_tick(agent,minutes)
    def persona_factory(self,data): return dict(data)
