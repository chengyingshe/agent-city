from __future__ import annotations
import json
from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class Spot:
    id: str; zone: str; x: float; y: float; capacity: int; queue_limit: int; wait_limit_ticks: int; reroute: tuple[str,...]
@dataclass(frozen=True)
class Place:
    id: str; district: str; spots: tuple[Spot, ...]

class CityDomain:
    def __init__(self, manifest_path=None):
        path = Path(manifest_path or Path(__file__).parents[2]/"assets/scene-manifest.json")
        data=json.loads(path.read_text())
        self.status=data["status"]; self.canvas=data["canvas"]
        self.places = {}
        self.index = {}
        for row in data['scenes']:
            pid = row['scene_id']
            spots = tuple(Spot(**{**s, 'reroute':tuple(s['reroute'])}) for s in row['spots'])
            ids = {s.id for s in spots}
            if not spots or pid in self.places or len(ids)!=len(spots) or ids.intersection(self.index):
                raise ValueError(pid)
            for s in spots:
                if not (0<=s.x<=1 and 0<=s.y<=1 and s.reroute and set(s.reroute)<=ids-{s.id}
                        and all(type(v) is int and v>0 for v in (s.capacity,s.queue_limit,s.wait_limit_ticks))):
                    raise ValueError(s.id)
                self.index[s.id]=s
            self.places[pid]=Place(pid,row['district'],spots)

    def spot(self, place_id, preferred=None, *, agent_id=None, tick=0, rng=None, occupied=None):
        spots=self.places[place_id].spots
        if preferred:
            selected=next((s for s in spots if s.id==preferred), None)
            if selected is not None: return selected
        ordered=list(spots)
        if agent_id is not None:
            if rng is not None:
                ordered=rng.shuffle("spot-selection", f"{place_id}:{agent_id}:{tick}", ordered)
            elif ordered:
                offset=(agent_id + tick) % len(ordered)
                ordered=ordered[offset:]+ordered[:offset]
        if occupied is not None:
            for candidate in ordered:
                used = occupied.get((place_id, candidate.id), occupied.get(candidate.id, 0))
                if used < candidate.capacity:
                    return candidate
        return ordered[0]
    def as_dict(self):
        return {"status":self.status,"canvas":self.canvas,"places":{p.id:{"district":p.district,"spots":[s.__dict__ for s in p.spots]} for p in self.places.values()}}
