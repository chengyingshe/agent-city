from __future__ import annotations
from dataclasses import dataclass, field
import math
@dataclass
class Memory:
    id:str; kind:str; agent_id:int; created_tick:int; content:str; poignancy:float; expire_tick:int|None=None; accessed_tick:int|None=None; evidence_ids:list[str]=field(default_factory=list)
class MemoryStream:
    def __init__(self): self.items={}
    def append(self, m): self.items.setdefault(m.agent_id,[]).append(m)
    def recall(self, agent_id, query, tick, limit=5):
        terms=set(str(query).lower().split()); rows=[]
        for m in self.items.get(agent_id,[]):
            if m.expire_tick is not None and m.expire_tick < tick: continue
            recency=math.exp(-max(0,tick-m.created_tick)/288)
            relevance=sum(t in m.content.lower() for t in terms)/max(1,len(terms))
            score=.5*recency+3*relevance+2*min(1,m.poignancy)
            rows.append((score,m.created_tick,m.id,m))
        rows.sort(key=lambda x:(-x[0],-x[1],x[2]))
        for _,_,_,m in rows[:limit]: m.accessed_tick=tick
        return [m for _,_,_,m in rows[:limit]]
