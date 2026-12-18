from __future__ import annotations
from dataclasses import dataclass, field
from world_harness import NPCHarness
from world_harness.activity import ActivityDef

@dataclass
class Human:
    id:int; name:str; age:int; occupation:str; home:str; work_place:str; decision_minutes:int
    traits:tuple[str,...]; needs:dict[str,float]=field(default_factory=lambda:{"energy":80.0,"hunger":20.0,"social":55.0,"fun":45.0,"money":80.0,"health":85.0})
    place:str="home"; spot:str="home.bedroom"; activity:str="sleep"; plan_version:int=0; currently:str="sleeping"
    schedule:list[dict]=field(default_factory=list); relations:dict[int,float]=field(default_factory=dict)
    commit_until_tick:int=0; seed_hospital_until_tick:int=0

def default_schedule(h):
    leisure = [('gym','exercise'), ('bar','social'), ('park','exercise'),
               ('library','relax'), ('supermarket','shop'), ('cafe','social')]
    place, activity = leisure[(h.id-1)%len(leisure)]
    slots = [(360,'sleep','home'), (420,'eat','home'), (480,'commute','station'),
             (960,'work',h.work_place), (1080,activity,place),
             (1140,'eat','home'), (1440,'sleep','home')]
    return [dict(start=start,end=end,activity=a,place=p)
            for start,(end,a,p) in zip([0]+[s[0] for s in slots],slots)]


def build_humans(count=30):
    names = ['林晓','周宁','陈默','苏然','顾言','沈悦','许安','唐可','陆川','叶青']
    jobs = [('student','school'), ('teacher','school'), ('engineer','company'),
            ('sales','company'), ('operator','factory'), ('technician','factory'),
            ('designer','company'), ('accountant','company')]
    rows=[]
    for i in range(count):
        job,work=jobs[i%len(jobs)]
        h=Human(i+1,f'{names[i%len(names)]}{i//len(names)+1}',20+i%35,job,f'home.bedroom.{i//3+1}',work,i*5%60,
                ('curious','social') if i%2 else ('steady','kind'))
        h.spot=h.home
        h.needs.update(energy=68+i%8,hunger=30+i%10)
        if h.id==9:
            h.seed_hospital_until_tick=12
        h.schedule=default_schedule(h)
        rows.append(h)
    return rows


def needs_tick(h, minutes=5):
    n,a=h.needs,h.activity
    n['energy'] += minutes*(.029 if a=='sleep' else -.025)
    n['hunger'] += minutes*(.024-(.28 if a=='eat' else 0))
    n['health'] += minutes*({'exercise':.015,'care':.20,'eat':.01}.get(a,0)-.002)
    social,fun={'work':(.025,.011),'commute':(.02,.01),'exercise':(.04,.05),
                'social':(.055,.055),'relax':(.03,.06),'shop':(.04,.04)}.get(a,(0,0))
    n['social'] += minutes*(social-.012)
    n['fun'] += minutes*(fun-.008)
    # Five-minute wage accrual (student stipend), meals and shopping.
    n['money'] += minutes*{'work':.014,'eat':-.06,'shop':-.02}.get(a,0)
    for key in n:
        n[key]=max(0,min(100,round(n[key],3)))

class HumanHarness(NPCHarness):
    """world-harness assembly boundary. Fixed engine operations remain inherited."""
    def __init__(self,*args,humans=None,**kwargs): self.humans=humans or build_humans(); super().__init__(*args,**kwargs)
    def activities(self): return [ActivityDef(key) for key in ("sleep","eat","work","exercise","social","care","commute","wait","relax","shop")]
    def needs_decay(self,agent,minutes): needs_tick(agent,minutes)
    def persona_factory(self,data): return dict(data)
